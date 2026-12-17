"""
Cluster health probes for multi-server OpenVox estates.

When deployment_mode is clustered, operators need more than a VIP ping:

* Compilers / CA: Puppet Server status APIs on each FQDN :8140
* OpenVoxDB: PuppetDB status + meta APIs on each FQDN :8081
* CA HA: pcs / corosync / DRBD summary and which node is Promoted (primary)

Probes use mTLS certs from settings (same as other GUI → Puppet paths).
PCS is run locally when ``pcs`` is available (GUI on a CA node), and via
``bolt command run`` against one member of every other CA HA cluster (one
cluster per DNS domain, next member on failure). CA member rows combine the
HTTP probe with Pacemaker's view, so a healthy standby (nothing on :8140)
reports ``standby`` instead of failed; see ``ca_member_state``.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import ssl
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from ..config import settings
from ..routers.bolt_runtime import find_bolt, run_bolt_command
from .ca_member_state import (
    ACTIVE,
    FAILED,
    STANDBY,
    active_nodes,
    apply_ca_states,
    ca_state_counts,
    members_in_cluster,
)
from .ha_status_parse import (
    UNKNOWN,
    pacemaker_legacy_fields,
    parse_corosync,
    parse_drbd_status,
    parse_pacemaker_status,
    worst_level,
)
from .estate_inventory import cluster_cfg_for_probes, discover_serving_estate
from .probe_errors import describe_probe_error

logger = logging.getLogger(__name__)

_RAW_LIMIT = 8000
_MARKER_RE = re.compile(r"^---([A-Z][A-Z0-9_-]*)---$")
_BOLT_HA_SCRIPT = (
    "pcs status 2>&1; "
    "echo '---COROSYNC-CFG---'; corosync-cfgtool -s 2>&1; "
    "echo '---COROSYNC-QUORUM---'; corosync-quorumtool -s 2>&1; "
    "echo '---DRBD---'; drbdadm status 2>&1 || true"
)


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=settings.puppet_ssl_ca)
    try:
        ctx.load_cert_chain(
            certfile=settings.puppet_ssl_cert,
            keyfile=settings.puppet_ssl_key,
        )
    except Exception as e:
        logger.debug("mTLS cert chain not loaded for cluster health: %s", e)
    return ctx


def _describe(client: httpx.AsyncClient, url: str, exc: BaseException) -> str:
    try:
        port = httpx.URL(url).port
    except Exception:
        port = None
    return describe_probe_error(exc, port=port, timeout=client.timeout)


async def _get_json(
    client: httpx.AsyncClient, url: str
) -> Dict[str, Any]:
    try:
        r = await client.get(url)
        text = (r.text or "").strip()
        data: Any
        try:
            data = r.json() if text.startswith("{") or text.startswith("[") else text
        except Exception:
            data = text[:500]
        return {
            "url": url,
            "http_status": r.status_code,
            "ok": r.status_code == 200,
            "body": data if not isinstance(data, str) else data[:500],
            "error": None if r.status_code == 200 else f"HTTP {r.status_code}",
        }
    except Exception as e:
        return {
            "url": url,
            "http_status": None,
            "ok": False,
            "body": None,
            "error": _describe(client, url, e),
            "error_raw": str(e) or type(e).__name__,
        }


async def _get_text(client: httpx.AsyncClient, url: str) -> Dict[str, Any]:
    try:
        r = await client.get(url)
        body = (r.text or "").strip()[:300]
        healthy = r.status_code == 200 and (
            body in ("running", "ok", "true") or "running" in body.lower()
        )
        return {
            "url": url,
            "http_status": r.status_code,
            "body": body,
            "healthy": healthy,
            "error": None if healthy else (body or f"HTTP {r.status_code}"),
        }
    except Exception as e:
        return {
            "url": url,
            "http_status": None,
            "body": "",
            "healthy": False,
            "error": _describe(client, url, e),
            "error_raw": str(e) or type(e).__name__,
        }


async def probe_compiler(client: httpx.AsyncClient, fqdn: str) -> Dict[str, Any]:
    """Puppet Server health on a compiler FQDN."""
    base = f"https://{fqdn}:8140"
    simple = await _get_text(client, f"{base}/status/v1/simple")
    # Some OpenVox/Puppet Server builds only answer /simple/master (or return
    # a non-"running" body on /simple). Try the master endpoint before failing.
    if not simple.get("healthy"):
        simple_m = await _get_text(client, f"{base}/status/v1/simple/master")
        if simple_m.get("healthy"):
            simple = simple_m
    services = await _get_json(client, f"{base}/status/v1/services")
    # master service state if present
    master_state = None
    if isinstance(services.get("body"), dict):
        body = services["body"]
        for key in ("master", "pe-master", "puppetlabs.services.master.master-service/master-service"):
            if key in body and isinstance(body[key], dict):
                master_state = body[key].get("state") or body[key].get("status")
                break
        # generic: any service state
        if master_state is None:
            for _k, v in body.items():
                if isinstance(v, dict) and "state" in v:
                    master_state = v.get("state")
                    break

    healthy = bool(simple.get("healthy"))
    return {
        "fqdn": fqdn,
        "role": "compiler",
        "port": 8140,
        "healthy": healthy,
        "simple": simple,
        "services": {
            "ok": services.get("ok"),
            "http_status": services.get("http_status"),
            "error": services.get("error"),
            "master_state": master_state,
            # keep payload small for UI
            "service_keys": list(services["body"].keys())[:20]
            if isinstance(services.get("body"), dict)
            else [],
        },
        "error": simple.get("error") if not healthy else None,
        "error_raw": simple.get("error_raw") if not healthy else None,
    }


async def probe_ca(client: httpx.AsyncClient, fqdn: str) -> Dict[str, Any]:
    """CA / Puppet Server health on a CA FQDN (or VIP)."""
    base = f"https://{fqdn}:8140"
    simple = await _get_text(client, f"{base}/status/v1/simple")
    services = await _get_json(client, f"{base}/status/v1/services")
    ca_state = None
    if isinstance(services.get("body"), dict):
        body = services["body"]
        for key, v in body.items():
            if not isinstance(v, dict):
                continue
            kl = str(key).lower()
            if "ca" in kl or "certificate" in kl:
                ca_state = v.get("state") or v.get("status")
                break

    # CA certificate endpoint (public)
    ca_cert = await _get_text(client, f"{base}/puppet-ca/v1/certificate/ca")
    ca_cert_ok = bool(ca_cert.get("http_status") == 200) or (
        ca_cert.get("body") or ""
    ).startswith("-----BEGIN")

    healthy = bool(simple.get("healthy"))
    return {
        "fqdn": fqdn,
        "role": "ca",
        "port": 8140,
        "healthy": healthy,
        "simple": simple,
        "services": {
            "ok": services.get("ok"),
            "http_status": services.get("http_status"),
            "error": services.get("error"),
            "ca_state": ca_state,
            "service_keys": list(services["body"].keys())[:20]
            if isinstance(services.get("body"), dict)
            else [],
        },
        "ca_certificate_endpoint": {
            "ok": ca_cert_ok,
            "http_status": ca_cert.get("http_status"),
            "error": ca_cert.get("error"),
        },
        "error": simple.get("error") if not healthy else None,
        "error_raw": simple.get("error_raw") if not healthy else None,
    }


async def probe_puppetdb(client: httpx.AsyncClient, fqdn: str) -> Dict[str, Any]:
    """OpenVoxDB / PuppetDB health on an application host FQDN."""
    base = f"https://{fqdn}:8081"
    simple = await _get_text(client, f"{base}/status/v1/simple")
    services = await _get_json(client, f"{base}/status/v1/services")
    version = await _get_json(client, f"{base}/pdb/meta/v1/version")
    # Lightweight query proves DB path (empty result is fine)
    nodes = await _get_json(client, f"{base}/pdb/query/v4/nodes?limit=1")

    pdb_svc_state = None
    if isinstance(services.get("body"), dict):
        body = services["body"]
        for key, v in body.items():
            if isinstance(v, dict) and ("puppetdb" in str(key).lower() or "status" in v):
                pdb_svc_state = v.get("state") or v.get("status")
                break

    version_str = None
    if isinstance(version.get("body"), dict):
        version_str = version["body"].get("version")

    query_ok = bool(nodes.get("ok"))
    healthy = bool(simple.get("healthy")) and query_ok

    return {
        "fqdn": fqdn,
        "role": "puppetdb",
        "port": 8081,
        "healthy": healthy,
        "simple": simple,
        "services": {
            "ok": services.get("ok"),
            "http_status": services.get("http_status"),
            "error": services.get("error"),
            "state": pdb_svc_state,
        },
        "version": version_str,
        "query_nodes": {
            "ok": query_ok,
            "http_status": nodes.get("http_status"),
            "error": nodes.get("error"),
        },
        "error": None
        if healthy
        else (simple.get("error") or nodes.get("error") or "unhealthy"),
        "error_raw": None if healthy else (simple.get("error_raw") or nodes.get("error_raw")),
    }


def _parse_pcs_status(text: str, command: str = "pcs status") -> Dict[str, Any]:
    """Structured ``pcs status`` plus the legacy keys older consumers read."""
    out = parse_pacemaker_status(text)
    out.update(pacemaker_legacy_fields(out))
    out["raw"] = (text or "")[:_RAW_LIMIT]
    out["command"] = command
    return out


def _parse_corosync(cfgtool: str, quorum: str, command_suffix: str = "") -> Dict[str, Any]:
    out = parse_corosync(cfgtool, quorum)
    out["raw"] = (
        f"$ corosync-cfgtool -s{command_suffix}\n{(cfgtool or '').rstrip()}\n\n"
        f"$ corosync-quorumtool -s{command_suffix}\n{(quorum or '').rstrip()}\n"
    )[:_RAW_LIMIT]
    out["command"] = "corosync-cfgtool -s; corosync-quorumtool -s"
    return out


def _parse_drbd(text: str, command: str = "drbdadm status") -> Dict[str, Any]:
    out = parse_drbd_status(text)
    out["raw"] = (text or "")[:_RAW_LIMIT]
    out["command"] = command
    return out


def _split_marked_sections(text: str) -> Dict[str, str]:
    """Split Bolt output on ``---NAME---`` marker lines; text before any marker is ``PCS``."""
    sections: Dict[str, List[str]] = {"PCS": []}
    current = "PCS"
    for line in (text or "").splitlines():
        m = _MARKER_RE.match(line.strip())
        if m:
            current = m.group(1)
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


def _cmd_text(run: Optional[Dict[str, Any]], tool: str) -> str:
    if run is None:
        return f"{tool}: command not found on this host"
    return run["stdout"] or run["stderr"] or ""


def _bolt_stdout(out: str) -> str:
    """Unwrap ``bolt command run --format json`` to the target's stdout."""
    if not out.strip().startswith("{"):
        return out
    try:
        data = json.loads(out[out.find("{"):])
        items = data.get("items") or []
        if items and isinstance(items[0], dict):
            val = items[0].get("value") or {}
            return str(val.get("stdout") or val.get("merged_output") or out)
    except Exception:
        pass
    return out


def _apply_bolt_ha_output(result: Dict[str, Any], out: str, target: str) -> None:
    sections = _split_marked_sections(out)
    via = f" (via Bolt on {target})"
    result["pcs"] = _parse_pcs_status(sections.get("PCS", ""), f"pcs status{via}")
    if "COROSYNC-CFG" in sections or "COROSYNC-QUORUM" in sections:
        result["corosync"] = _parse_corosync(
            sections.get("COROSYNC-CFG", ""), sections.get("COROSYNC-QUORUM", ""), via
        )
    drbd_text = sections.get("DRBD", "")
    result["drbd"] = _parse_drbd(drbd_text, f"drbdadm status{via}") if drbd_text.strip() else None
    _ha_overall(result)


def _ha_overall(result: Dict[str, Any]) -> None:
    parts = [result.get(k) for k in ("pcs", "corosync", "drbd")]
    parsed = [p for p in parts if isinstance(p, dict) and p.get("parsed")]
    result["level"] = worst_level(p.get("level") for p in parsed) if parsed else UNKNOWN


async def _run_cmd(cmd: List[str], timeout: float = 20.0) -> Dict[str, Any]:
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        return {
            "cmd": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
        }
    except Exception as e:
        return {
            "cmd": " ".join(cmd),
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
        }


def _empty_ha(members: Optional[List[str]] = None, site: str = "") -> Dict[str, Any]:
    return {
        "available": False,
        "method": None,
        "level": UNKNOWN,
        "pcs": None,
        "corosync": None,
        "drbd": None,
        "error": None,
        "members": list(members or []),
        "site": site,
        "name": site or None,
        "active_nodes": [],
        "attempts": [],
    }


def _site_of(fqdn: str) -> str:
    """DNS domain of a CA member; each HA pair is assumed to share one."""
    parts = (fqdn or "").lower().split(".", 1)
    return parts[1] if len(parts) == 2 else ""


def _finish_cluster(result: Dict[str, Any]) -> Dict[str, Any]:
    pcs = result.get("pcs") or {}
    result["active_nodes"] = active_nodes(pcs) if pcs.get("parsed") else []
    result["name"] = pcs.get("cluster_name") or result.get("site") or None
    return result


async def _probe_ha_local(pcs_bin: str) -> Dict[str, Any]:
    result = _empty_ha()
    pcs_run = await _run_cmd([pcs_bin, "status"], timeout=25.0)
    result["method"] = "local_pcs"
    pcs_text = pcs_run["stdout"] or pcs_run["stderr"]
    result["pcs"] = _parse_pcs_status(pcs_text)
    result["available"] = pcs_run["returncode"] == 0 or bool(result["pcs"]["parsed"])
    if pcs_run["returncode"] != 0:
        result["error"] = (pcs_run["stderr"] or pcs_run["stdout"] or "pcs status failed")[:500]

    cfgtool = shutil.which("corosync-cfgtool")
    quorumtool = shutil.which("corosync-quorumtool")
    cfg_run = await _run_cmd([cfgtool, "-s"], timeout=10.0) if cfgtool else None
    q_run = await _run_cmd([quorumtool, "-s"], timeout=10.0) if quorumtool else None
    result["corosync"] = _parse_corosync(
        _cmd_text(cfg_run, "corosync-cfgtool"),
        _cmd_text(q_run, "corosync-quorumtool"),
    )

    drbd = shutil.which("drbdadm")
    if drbd:
        drbd_run = await _run_cmd([drbd, "status"], timeout=15.0)
        result["drbd"] = _parse_drbd(drbd_run["stdout"] or drbd_run["stderr"])
        result["drbd"]["returncode"] = drbd_run["returncode"]
    _ha_overall(result)
    return result


async def _probe_ha_bolt(target: str) -> Dict[str, Any]:
    # Bolt targets the CA *member* (not VIP). Inventory is generated under
    # /opt/openvox-gui/data from cluster_config FQDNs — never /etc inventory.yaml.
    result = _empty_ha()
    result["method"] = f"bolt:{target}"
    try:
        bolt_run = await run_bolt_command(
            [
                "command",
                "run",
                _BOLT_HA_SCRIPT,
                "--targets",
                target,
                "--run-as",
                "root",
                "--format",
                "json",
            ],
            timeout=45,
        )
    except Exception as e:
        result["error"] = f"bolt HA probe failed: {e}"[:500]
        return result
    out = _bolt_stdout(bolt_run.get("stdout") or bolt_run.get("stderr") or "")
    _apply_bolt_ha_output(result, out, target)
    result["available"] = bolt_run.get("returncode") == 0 and bool(
        (result.get("pcs") or {}).get("parsed")
    )
    if not result["available"]:
        result["error"] = (
            bolt_run.get("stderr")
            or (result.get("pcs") or {}).get("error")
            or "bolt pcs status failed"
        )[:500]
    return result


async def _collect_site(site: str, members: List[str]) -> List[Dict[str, Any]]:
    """HA clusters among one site's CA members.

    Asks each member in turn until one returns parsed ``pcs status``; the
    nodes that cluster reports are then covered. Members it does not list are
    asked again (another cluster in the same domain).
    """
    clusters: List[Dict[str, Any]] = []
    remaining = list(members)
    tried: set = set()
    attempts: List[Dict[str, Any]] = []
    while remaining:
        found = None
        for target in remaining:
            if target in tried:
                continue
            tried.add(target)
            res = await _probe_ha_bolt(target)
            if res["available"]:
                found = res
                break
            attempts.append({"target": target, "error": res.get("error")})
        if found is None:
            failed = _empty_ha(remaining, site)
            failed["attempts"] = attempts
            tried_txt = "; ".join(
                f"{a['target']}: {(a['error'] or 'no output').splitlines()[0][:160]}"
                for a in attempts
            )
            failed["error"] = (
                f"Could not collect Pacemaker status from any CA member"
                f"{' in ' + site if site else ''}. {tried_txt}"
            )[:1000]
            clusters.append(_finish_cluster(failed))
            break
        target = found["method"].split(":", 1)[1]
        covered = members_in_cluster(remaining, found["pcs"]) or [target]
        if target not in covered:
            covered.append(target)
        found.update(members=covered, site=site, attempts=list(attempts))
        clusters.append(_finish_cluster(found))
        remaining = [m for m in remaining if m not in covered]
    return clusters


def _configured_ca_nodes(cfg: Dict[str, Any]) -> List[str]:
    ca_nodes = list(cfg.get("ca_nodes") or [])
    if ca_nodes:
        return ca_nodes
    try:
        return list(discover_serving_estate().get("ca_nodes") or [])
    except Exception:
        return []


async def probe_ha_clusters(
    cfg: Dict[str, Any], ca_nodes: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Pacemaker/corosync/DRBD health for every CA HA cluster.

    Local ``pcs status`` covers the cluster this host belongs to (GUI on a CA
    node). Remaining CA members are grouped by DNS domain (one HA pair per
    site) and asked over Bolt, falling back to the next member of a site when
    one cannot be reached. Each result lists the CA ``members`` it covers.
    """
    nodes = list(ca_nodes) if ca_nodes is not None else _configured_ca_nodes(cfg)
    clusters: List[Dict[str, Any]] = []
    remaining = list(nodes)

    pcs_bin = shutil.which("pcs")
    if pcs_bin:
        local = await _probe_ha_local(pcs_bin)
        covered = members_in_cluster(nodes, local.get("pcs"))
        local["members"] = covered
        local["site"] = _site_of(covered[0]) if covered else ""
        clusters.append(_finish_cluster(local))
        remaining = [m for m in nodes if m not in covered]

    if not remaining:
        return clusters or [_finish_cluster(_no_ha_source([]))]

    try:
        has_bolt = bool(find_bolt())
    except Exception as e:
        logger.debug("bolt lookup failed: %s", e)
        has_bolt = False
    if not has_bolt:
        clusters.append(_finish_cluster(_no_ha_source(remaining)))
        return clusters

    sites: Dict[str, List[str]] = {}
    for m in remaining:
        sites.setdefault(_site_of(m), []).append(m)
    per_site = await asyncio.gather(*(_collect_site(s, ms) for s, ms in sites.items()))
    for found in per_site:
        clusters.extend(found)
    return clusters


def _no_ha_source(members: List[str]) -> Dict[str, Any]:
    out = _empty_ha(members)
    out["error"] = (
        "pcs not on this console and Bolt could not reach a CA member. "
        "Configure ca_nodes in Settings → Cluster and ensure bolt SSH "
        "(user bolt) works to those hosts. Static inventory.yaml is not used."
    )
    return out


def primary_ha(clusters: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The single ``ha`` block older consumers read: first collected cluster."""
    for c in clusters:
        if c.get("available"):
            return c
    return clusters[0] if clusters else _finish_cluster(_no_ha_source([]))


async def probe_ha_cluster(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Pacemaker/corosync/DRBD health of the first CA cluster (see :func:`probe_ha_clusters`)."""
    return primary_ha(await probe_ha_clusters(cfg))


def cluster_member_rows(full: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flat member list for the Services table, derived from :func:`probe_cluster_full`."""
    rows: List[Dict[str, Any]] = []
    for m in full.get("compilers") or []:
        rows.append(
            {
                "fqdn": m["fqdn"],
                "role": "compiler",
                "port": "8140",
                "healthy": m.get("healthy"),
                "state": "active" if m.get("healthy") else FAILED,
                "body": (m.get("simple") or {}).get("body"),
                "http_status": (m.get("simple") or {}).get("http_status"),
                "error": m.get("error"),
                "error_raw": m.get("error_raw"),
                "detail": m.get("services"),
            }
        )
    for m in full.get("puppetdb_nodes") or []:
        rows.append(
            {
                "fqdn": m["fqdn"],
                "role": "puppetdb",
                "port": "8081",
                "healthy": m.get("healthy"),
                "state": "active" if m.get("healthy") else FAILED,
                "body": (m.get("simple") or {}).get("body"),
                "http_status": (m.get("simple") or {}).get("http_status"),
                "error": m.get("error"),
                "error_raw": m.get("error_raw"),
                "version": m.get("version"),
                "query_nodes": m.get("query_nodes"),
            }
        )
    for m in full.get("ca_nodes") or []:
        rows.append(
            {
                "fqdn": m["fqdn"],
                "role": "ca",
                "port": "8140",
                "healthy": m.get("healthy"),
                "probe_healthy": m.get("probe_healthy"),
                "state": m.get("state") or ("active" if m.get("healthy") else FAILED),
                "state_detail": m.get("state_detail"),
                "ha_role": m.get("ha_role"),
                "ha_cluster": m.get("ha_cluster"),
                "pacemaker_state": m.get("pacemaker_state"),
                "active_nodes": m.get("active_nodes") or [],
                "body": (m.get("simple") or {}).get("body"),
                "http_status": (m.get("simple") or {}).get("http_status"),
                "error": m.get("error"),
                "error_raw": m.get("error_raw"),
                "detail": m.get("services"),
            }
        )
    return rows


async def probe_cluster_members(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Backward-compatible flat list used by Services UI (summary rows)."""
    return cluster_member_rows(await probe_cluster_full(cfg))


async def probe_gui_console(client: httpx.AsyncClient, fqdn: str) -> Dict[str, Any]:
    """OpenVox GUI health on :4567 (console members / console VIP)."""
    base = f"https://{fqdn}:4567"
    simple = await _get_text(client, f"{base}/health")
    # /health may return JSON {"status":"ok"} — treat 200 as healthy
    healthy = bool(simple.get("healthy")) or simple.get("http_status") == 200
    if not healthy:
        # try without relying on body text "running"
        try:
            r = await client.get(f"{base}/health")
            healthy = r.status_code == 200
            simple = {
                "healthy": healthy,
                "http_status": r.status_code,
                "body": (r.text or "")[:200],
            }
        except Exception as e:
            simple = {
                "healthy": False,
                "error": _describe(client, f"{base}/health", e),
                "error_raw": str(e) or type(e).__name__,
            }
            healthy = False
    return {
        "fqdn": fqdn,
        "role": "console",
        "port": 4567,
        "healthy": healthy,
        "simple": simple,
        "error": simple.get("error") if not healthy else None,
        "error_raw": simple.get("error_raw") if not healthy else None,
    }


async def probe_cluster_full(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Full estate health document for APIs, UI, and ``ovox infra health``.

    Probes **members and VIPs**:
      - compilers + compiler_vips (8140)
      - puppetdb_nodes + puppetdb_vips (8081)
      - ca_nodes + ca_vips (8140)
      - consoles + console_vips (4567) when provided
    """
    # Prefer expanded inventory when caller passed raw cluster_config only
    compilers = list(cfg.get("compilers") or [])
    compiler_vips = list(cfg.get("compiler_vips") or [])
    pdb_nodes = list(cfg.get("puppetdb_nodes") or [])
    pdb_vips = list(cfg.get("puppetdb_vips") or [])
    ca_nodes = list(cfg.get("ca_nodes") or [])
    ca_vips = list(cfg.get("ca_vips") or [])
    consoles = list(cfg.get("consoles") or [])
    console_vips = list(cfg.get("console_vips") or [])

    if not any([compilers, compiler_vips, pdb_nodes, ca_nodes]):
        try:
            expanded = cluster_cfg_for_probes()
            compilers = expanded.get("compilers") or compilers
            compiler_vips = expanded.get("compiler_vips") or compiler_vips
            pdb_nodes = expanded.get("puppetdb_nodes") or pdb_nodes
            pdb_vips = expanded.get("puppetdb_vips") or pdb_vips
            ca_nodes = expanded.get("ca_nodes") or ca_nodes
            ca_vips = expanded.get("ca_vips") or ca_vips
            consoles = expanded.get("consoles") or consoles
            console_vips = expanded.get("console_vips") or console_vips
        except Exception as e:
            logger.debug("estate expand skipped: %s", e)

    verify = _ssl_context()
    timeout = httpx.Timeout(8.0, connect=4.0)

    # Pacemaker collection (Bolt, up to 45s per member) runs alongside the HTTP probes.
    ha_task = asyncio.ensure_future(probe_ha_clusters(cfg, ca_nodes or None))
    async with httpx.AsyncClient(
        verify=verify, timeout=timeout, trust_env=False
    ) as client:
        c_tasks = [probe_compiler(client, f) for f in compilers]
        cv_tasks = [probe_compiler(client, f) for f in compiler_vips]
        p_tasks = [probe_puppetdb(client, f) for f in pdb_nodes]
        pv_tasks = [probe_puppetdb(client, f) for f in pdb_vips]
        ca_tasks = [probe_ca(client, f) for f in ca_nodes]
        vip_tasks = [probe_ca(client, f) for f in ca_vips]
        gui_tasks = [probe_gui_console(client, f) for f in consoles]
        guiv_tasks = [probe_gui_console(client, f) for f in console_vips]

        (
            c_res,
            cv_res,
            p_res,
            pv_res,
            ca_res,
            vip_res,
            gui_res,
            guiv_res,
        ) = await asyncio.gather(
            asyncio.gather(*c_tasks) if c_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*cv_tasks) if cv_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*p_tasks) if p_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*pv_tasks) if pv_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*ca_tasks) if ca_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*vip_tasks) if vip_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*gui_tasks) if gui_tasks else asyncio.sleep(0, result=[]),
            asyncio.gather(*guiv_tasks) if guiv_tasks else asyncio.sleep(0, result=[]),
        )

    # Tag VIP probe results
    def _tag(rows, role: str):
        out = []
        for r in rows or []:
            if isinstance(r, dict):
                rr = dict(r)
                rr["role"] = role
                out.append(rr)
        return out

    ha_clusters = await ha_task
    ha = primary_ha(ha_clusters)

    c_list = list(c_res) if c_res else []
    cv_list = _tag(cv_res, "compiler-vip")
    p_list = list(p_res) if p_res else []
    pv_list = _tag(pv_res, "puppetdb-vip")
    ca_list = apply_ca_states(list(ca_res) if ca_res else [], ha_clusters)
    ca_counts = ca_state_counts(ca_list)
    ha_levels = [c.get("level") for c in ha_clusters]
    cav_list = _tag(vip_res, "ca-vip")
    gui_list = _tag(gui_res, "console")
    guiv_list = _tag(guiv_res, "console-vip")

    return {
        "deployment_mode": cfg.get("deployment_mode", "single"),
        "compilers": c_list,
        "compiler_vips": cv_list,
        "puppetdb_nodes": p_list,
        "puppetdb_vips": pv_list,
        "ca_nodes": ca_list,
        "ca_vips": cav_list,
        "consoles": gui_list,
        "console_vips": guiv_list,
        "ha": ha,
        "ha_clusters": ha_clusters,
        "inventory": {
            "compilers": compilers,
            "compiler_vips": compiler_vips,
            "puppetdb_nodes": pdb_nodes,
            "puppetdb_vips": pdb_vips,
            "ca_nodes": ca_nodes,
            "ca_vips": ca_vips,
            "consoles": consoles,
            "console_vips": console_vips,
        },
        "summary": {
            "compilers_healthy": sum(1 for x in c_list if x.get("healthy")),
            "compilers_total": len(compilers),
            "compiler_vips_healthy": sum(1 for x in cv_list if x.get("healthy")),
            "compiler_vips_total": len(compiler_vips),
            "puppetdb_healthy": sum(1 for x in p_list if x.get("healthy")),
            "puppetdb_total": len(pdb_nodes),
            "puppetdb_vips_healthy": sum(1 for x in pv_list if x.get("healthy")),
            "puppetdb_vips_total": len(pdb_vips),
            "ca_healthy": sum(1 for x in ca_list if x.get("healthy")),
            "ca_active": ca_counts[ACTIVE],
            "ca_standby": ca_counts[STANDBY],
            "ca_failed": ca_counts[FAILED],
            "ca_total": len(ca_nodes),
            "ca_vips_healthy": sum(1 for x in cav_list if x.get("healthy")),
            "ca_vips_total": len(ca_vips),
            "ha_primary": (ha.get("pcs") or {}).get("primary_node"),
            "ha_vip_node": (ha.get("pcs") or {}).get("vip_node"),
            "ha_available": ha.get("available"),
            "ha_level": worst_level(ha_levels) if ha_levels else UNKNOWN,
            "ha_clusters": [
                {
                    "name": c.get("name"),
                    "site": c.get("site"),
                    "members": c.get("members") or [],
                    "active_nodes": c.get("active_nodes") or [],
                    "available": c.get("available"),
                    "level": c.get("level"),
                }
                for c in ha_clusters
            ],
        },
    }
