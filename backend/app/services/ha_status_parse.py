"""
Parse Pacemaker, Corosync and DRBD status text into structured health.

Inputs are the human text of ``pcs status`` / ``crm_mon -1``,
``corosync-cfgtool -s``, ``corosync-quorumtool -s`` and ``drbdadm status``
(DRBD 9) or ``/proc/drbd`` (DRBD 8.4). Output layouts differ between
releases, so every parser is best effort and never raises. Unrecognised
input returns ``parsed: False`` plus an ``error`` message, and the raw text
is always kept so the UI can fall back to it.

Every item carries a ``level``:

* ``healthy``  — running as intended
* ``degraded`` — redundancy lost or transitional (standby, syncing, peer down)
* ``critical`` — outage or data risk (no quorum, FAILED, StandAlone, split-brain)
* ``neutral``  — informational (intentionally disabled, this node)
* ``unknown``  — the text did not say
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

HEALTHY = "healthy"
DEGRADED = "degraded"
CRITICAL = "critical"
UNKNOWN = "unknown"
NEUTRAL = "neutral"

_RANK = {NEUTRAL: 0, HEALTHY: 0, UNKNOWN: 1, DEGRADED: 2, CRITICAL: 3}

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_NOT_INSTALLED_RE = re.compile(
    r"command not found|No such file or directory|not installed|"
    r"Unknown command 'status'",
    re.I,
)


def worst_level(levels: Iterable[Optional[str]]) -> str:
    """Most severe level in ``levels``; ``unknown`` when there are none."""
    worst: Optional[str] = None
    for lv in levels:
        if not lv:
            continue
        if worst is None or _RANK.get(lv, 1) > _RANK.get(worst, 1):
            worst = lv
    if worst is None:
        return UNKNOWN
    return HEALTHY if worst == NEUTRAL else worst


def _clean(text: Optional[str]) -> str:
    return _ANSI_RE.sub("", (text or "").replace("\r", ""))


def _first_meaningful_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:300]
    return ""


def _unparsed_error(tool: str, text: str) -> str:
    if not text.strip():
        return f"{tool} returned no output."
    if _NOT_INSTALLED_RE.search(text):
        return f"{tool} is not available on this host: {_first_meaningful_line(text)}"
    return (
        f"Could not interpret {tool} output (unexpected format or command error): "
        f"{_first_meaningful_line(text)}"
    )


# ───────────────────────────── Pacemaker ─────────────────────────────

_PCMK_NODE_LIST_RE = re.compile(
    r"^(Online|OFFLINE|Standby|Maintenance|Pending|"
    r"RemoteOnline|RemoteOFFLINE|GuestOnline|GuestOFFLINE)\s*:\s*\[\s*([^\]]*)\]",
    re.I,
)
_PCMK_NODE_LINE_RE = re.compile(
    r"^(?:Remote|Guest)?Node\s+(\S+?)(?:\s+\(\d+\))?\s*:\s*(\S.*)$", re.I
)
_PCMK_SECTION_RE = re.compile(
    r"^(Cluster Summary|Node List|Full List of Resources|Active Resources|"
    r"Inactive Resources|Failed (?:Resource )?Actions|Daemon Status|"
    r"Node Attributes|Migration Summary|Tickets|Fencing History|"
    r"Pending Fencing Actions|Failed Fencing Actions|PCSD Status|WARNINGS?)\s*:?\s*$",
    re.I,
)
_PCMK_CONTAINER_RE = re.compile(
    r"^(Resource Group|Clone Set|Master/Slave Set|Bundle(?: Set)?|Container)\s*:\s*(\S+)(.*)$",
    re.I,
)
_PCMK_PRIMITIVE_RE = re.compile(r"^(\S+)\s+\(([^)]*)\)\s*:\s*(.*)$")
_PCMK_CLONE_LIST_RE = re.compile(
    r"^(Started|Stopped|Promoted|Unpromoted|Masters|Slaves|FAILED)"
    r"(\s*\([^)]*\))?\s*:\s*\[\s*([^\]]*)\]",
    re.I,
)
_PCMK_STATES = {
    "started", "stopped", "promoted", "unpromoted", "master", "slave",
    "starting", "stopping", "promoting", "demoting", "migrating", "monitoring",
    "unknown", "orphaned",
}
_PCMK_ROLE_ALIASES = {"master": "Promoted", "masters": "Promoted",
                      "slave": "Unpromoted", "slaves": "Unpromoted"}
_PCMK_OPS = (
    "start|stop|monitor|promote|demote|notify|migrate_to|migrate_from|"
    "reload|reload-agent|meta-data|validate-all|probe"
)
_PCMK_FAILED_OLD_RE = re.compile(
    rf"^(\S+?)_({_PCMK_OPS})_(\d+)\s+on\s+(\S+)\s+'([^']*)'(?:\s*\((\d+)\))?", re.I
)
_PCMK_FAILED_NEW_RE = re.compile(
    r"^(\S+)\s+(.+?)\s+on\s+(\S+)\s+(?:returned|could not be executed)"
    r"(?:\s+'([^']*)')?(.*)$",
    re.I,
)


def _section_key(heading: str) -> str:
    h = heading.lower()
    if "resources" in h:
        return "resources"
    if "fencing" in h:
        return "other"
    if "actions" in h:
        return "failed"
    if h.startswith("daemon"):
        return "daemons"
    if h.startswith("warning"):
        return "warnings"
    if h in ("node list", "cluster summary"):
        return "nodes"
    return "other"


def _node_state_from_text(text: str) -> Tuple[str, str]:
    t = text.lower()
    if "unclean" in t:
        return "unclean", CRITICAL
    if "offline" in t:
        return "offline", DEGRADED
    if "standby" in t:
        return "standby", DEGRADED
    if "maintenance" in t:
        return "maintenance", DEGRADED
    if "pending" in t:
        return "pending", DEGRADED
    if "online" in t:
        return "online", HEALTHY
    return text.strip().split(",")[0].strip().lower() or "unknown", UNKNOWN


def _norm_role(word: str) -> str:
    return _PCMK_ROLE_ALIASES.get(word.lower(), word[:1].upper() + word[1:].lower())


def _parse_resource_status(status: str) -> Dict[str, Any]:
    """Split ``FAILED Promoted node1 (unmanaged)`` into its parts."""
    flags = [p.strip().lower() for p in re.findall(r"\(([^)]*)\)", status)]
    rest = re.sub(r"\([^)]*\)", " ", status)
    nodes: List[str] = []
    bm = re.search(r"\[([^\]]*)\]", rest)
    if bm:
        nodes = bm.group(1).split()
        rest = rest[: bm.start()] + rest[bm.end():]
    tokens = rest.split()
    failed = bool(tokens) and tokens[0].upper() == "FAILED"
    if failed:
        tokens.pop(0)
    role = None
    if tokens and tokens[0].lower() in _PCMK_STATES:
        role = _norm_role(tokens.pop(0))
    if tokens and not nodes:
        nodes = [tokens[0]]
    if failed:
        state = "FAILED"
    else:
        state = role or "Unknown"
    return {
        "state": state,
        "role": role if failed else None,
        "nodes": nodes,
        "unmanaged": any("unmanaged" in f for f in flags),
        "disabled": any("disabled" in f for f in flags),
        "blocked": any("blocked" in f for f in flags),
        "flags": flags,
    }


def _resource_level(state: str, *, disabled: bool, unmanaged: bool,
                    blocked: bool, clone_instance: bool) -> str:
    s = state.lower()
    if s == "failed" or blocked:
        return CRITICAL
    if s == "stopped":
        if disabled:
            return NEUTRAL
        return DEGRADED if clone_instance else CRITICAL
    if s in ("starting", "stopping", "promoting", "demoting", "migrating"):
        return DEGRADED
    if s in ("started", "promoted", "unpromoted", "monitoring"):
        return DEGRADED if unmanaged else HEALTHY
    return UNKNOWN


def _parse_failed_action(text: str) -> Dict[str, Any]:
    body = text.strip().lstrip("*").strip()
    out: Dict[str, Any] = {
        "resource": None, "operation": None, "node": None,
        "reason": None, "exit_reason": None, "when": None, "raw": body,
    }
    m = _PCMK_FAILED_OLD_RE.match(body)
    if m:
        out.update(resource=m.group(1), node=m.group(4), reason=m.group(5))
        interval = int(m.group(3))
        op = m.group(2)
        out["operation"] = f"{op} (every {interval // 1000}s)" if interval else op
        em = re.search(r"exitreason='(.*?)'(?:,|\s*$)", body)
        if em and em.group(1):
            out["exit_reason"] = em.group(1)
        wm = re.search(r"last-rc-change='([^']*)'", body)
        if wm:
            out["when"] = wm.group(1)
        return out
    m = _PCMK_FAILED_NEW_RE.match(body)
    if m:
        out.update(resource=m.group(1), operation=m.group(2), node=m.group(3),
                   reason=m.group(4))
        tail = m.group(5) or ""
        em = re.match(r"\s*\(([^)]*)\)", tail)
        if em and em.group(1):
            out["exit_reason"] = em.group(1)
        wm = re.search(r"\bat\s+(.+?)(?:\s+after\s+\S+)?\s*$", tail)
        if wm:
            out["when"] = wm.group(1)
    return out


def parse_pacemaker_status(text: Optional[str]) -> Dict[str, Any]:
    """Parse ``pcs status`` / ``crm_mon -1`` (Pacemaker 1.1 and 2.x layouts)."""
    raw = _clean(text)
    out: Dict[str, Any] = {
        "parsed": False,
        "level": UNKNOWN,
        "problems": [],
        "error": None,
        "cluster_name": None,
        "stack": None,
        "dc": None,
        "dc_version": None,
        "quorum": None,
        "last_updated": None,
        "nodes_configured": None,
        "resources_configured": None,
        "resources_disabled": None,
        "nodes": [],
        "resources": [],
        "failed_actions": [],
        "daemons": [],
        "warnings": [],
    }
    nodes: Dict[str, Dict[str, Any]] = {}
    section = "nodes"
    containers: List[Dict[str, Any]] = []
    recognised = False

    for line in raw.splitlines():
        if not line.strip():
            continue
        indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())
        body = line.strip()
        bulleted = body.startswith("*")
        if bulleted:
            body = body.lstrip("*").strip()

        sm = _PCMK_SECTION_RE.match(body)
        if sm and not bulleted:
            section = _section_key(sm.group(1))
            containers = []
            recognised = True
            continue

        m = re.match(r"Cluster name:\s*(\S+)", body, re.I)
        if m:
            out["cluster_name"] = m.group(1)
            continue
        m = re.match(r"Stack:\s*(.+)$", body, re.I)
        if m:
            out["stack"] = m.group(1).strip()
            recognised = True
            continue
        m = re.match(r"Current DC:\s*(.+)$", body, re.I)
        if m:
            recognised = True
            dc_text = m.group(1).strip()
            if dc_text.upper().startswith("NONE"):
                out["dc"] = None
                out["quorum"] = False if "without quorum" in dc_text.lower() else out["quorum"]
                out["problems"].append(
                    {"level": CRITICAL, "text": "No Designated Controller (DC) elected"}
                )
            else:
                out["dc"] = dc_text.split()[0]
                vm = re.search(r"\(version\s+([^)]+)\)", dc_text)
                if vm:
                    out["dc_version"] = vm.group(1)
            qm = re.search(r"partition\s+(with|WITHOUT)\s+quorum", dc_text, re.I)
            if qm:
                out["quorum"] = qm.group(1).lower() == "with"
            continue
        m = re.match(r"Last updated:\s*(.+)$", body, re.I)
        if m:
            out["last_updated"] = m.group(1).strip()
            continue
        if re.match(r"Last change:", body, re.I):
            continue
        m = re.match(r"(\d+)\s+nodes?\s+(?:and\s+\d+\s+resources?\s+)?configured", body, re.I)
        if m:
            out["nodes_configured"] = int(m.group(1))
            rm = re.search(r"and\s+(\d+)\s+resources?\s+configured", body, re.I)
            if rm:
                out["resources_configured"] = int(rm.group(1))
            recognised = True
            continue
        m = re.match(r"(\d+)\s+resource(?:\s+instance)?s?\s+configured", body, re.I)
        if m:
            out["resources_configured"] = int(m.group(1))
            dm = re.search(r"\((\d+)\s+DISABLED\)", body, re.I)
            if dm:
                out["resources_disabled"] = int(dm.group(1))
            continue

        if section == "warnings":
            out["warnings"].append(body)
            continue

        if section == "daemons":
            m = re.match(r"(\S+?):\s*(\S+)", body)
            if m:
                name, state = m.group(1), m.group(2)
                active = state.split("/")[0].lower()
                if active == "active":
                    level = HEALTHY
                elif name == "pcsd":
                    level = DEGRADED
                else:
                    level = CRITICAL
                out["daemons"].append({"name": name, "state": state, "level": level})
            continue

        if section == "failed":
            if bulleted or not out["failed_actions"]:
                out["failed_actions"].append(_parse_failed_action(body))
            else:
                prev = out["failed_actions"][-1]
                prev["raw"] = f"{prev['raw']} {body}"
                if not prev.get("when"):
                    wm = re.search(r"last-rc-change='([^']*)'", body)
                    if wm:
                        prev["when"] = wm.group(1)
            continue

        if section == "other":
            continue

        if section == "nodes":
            m = _PCMK_NODE_LIST_RE.match(body)
            if m:
                recognised = True
                state, level = _node_state_from_text(m.group(1))
                for name in m.group(2).split():
                    nodes[name] = {"name": name, "state": state, "level": level}
                continue
            m = _PCMK_NODE_LINE_RE.match(body)
            if m:
                recognised = True
                name = m.group(1)
                state, level = _node_state_from_text(m.group(2))
                nodes[name] = {"name": name, "state": state, "level": level,
                               "detail": m.group(2).strip()}
                continue
            if re.match(r"No (active )?resources|NO resources configured", body, re.I):
                section = "resources"
            elif _PCMK_CONTAINER_RE.match(body) or _PCMK_PRIMITIVE_RE.match(body):
                section = "resources"
            else:
                continue

        recognised = True
        if re.match(r"No (active )?resources|NO resources configured", body, re.I):
            continue

        while containers and indent <= containers[-1]["indent"]:
            containers.pop()

        m = _PCMK_CONTAINER_RE.match(body)
        if m:
            kind = m.group(1).lower()
            rest = (m.group(3) or "").lower()
            containers.append({
                "indent": indent,
                "name": m.group(2).rstrip(":"),
                "kind": "group" if kind.startswith("resource group") else "clone",
                "promotable": "promotable" in rest or kind.startswith("master"),
                "disabled": "disabled" in rest,
                "unmanaged": "unmanaged" in rest,
            })
            continue

        group = next((c["name"] for c in reversed(containers) if c["kind"] == "group"), None)
        clone = next((c for c in reversed(containers) if c["kind"] == "clone"), None)

        m = _PCMK_CLONE_LIST_RE.match(body)
        if m and clone is not None:
            word = m.group(1).lower()
            if word == "failed":
                state = "FAILED"
            else:
                state = _norm_role(word)
            disabled = "disabled" in (m.group(2) or "").lower() or clone["disabled"]
            for node in m.group(3).split():
                out["resources"].append({
                    "name": clone["name"],
                    "agent": None,
                    "state": state,
                    "role": None,
                    "node": node,
                    "nodes": [node],
                    "group": group,
                    "clone": clone["name"],
                    "promotable": clone["promotable"],
                    "unmanaged": clone["unmanaged"],
                    "disabled": disabled,
                    "level": _resource_level(state, disabled=disabled,
                                             unmanaged=clone["unmanaged"], blocked=False,
                                             clone_instance=True),
                    "detail": body,
                })
            continue

        m = _PCMK_PRIMITIVE_RE.match(body)
        if m:
            name, agent, status = m.group(1), m.group(2), m.group(3)
            st = _parse_resource_status(status)
            disabled = st["disabled"] or any(c["disabled"] for c in containers)
            unmanaged = st["unmanaged"] or any(c["unmanaged"] for c in containers)
            node_list = st["nodes"] or [None]
            for node in node_list:
                out["resources"].append({
                    "name": name,
                    "agent": agent,
                    "state": st["state"],
                    "role": st["role"],
                    "node": node,
                    "nodes": st["nodes"],
                    "group": group,
                    "clone": clone["name"] if clone else None,
                    "promotable": bool(clone and clone["promotable"]),
                    "unmanaged": unmanaged,
                    "disabled": disabled,
                    "level": _resource_level(st["state"], disabled=disabled,
                                             unmanaged=unmanaged, blocked=st["blocked"],
                                             clone_instance=clone is not None),
                    "detail": status.strip(),
                })

    out["nodes"] = list(nodes.values())
    out["parsed"] = recognised and bool(
        out["nodes"] or out["dc"] or out["resources"] or out["quorum"] is not None
    )
    if not out["parsed"]:
        out["error"] = _unparsed_error("Pacemaker status", raw)
        return out

    problems: List[Dict[str, str]] = out["problems"]
    if out["quorum"] is False:
        problems.insert(0, {"level": CRITICAL, "text": "Cluster partition has NO quorum"})
    if out["nodes"] and not any(n["state"] == "online" for n in out["nodes"]):
        problems.append({"level": CRITICAL, "text": "No cluster nodes are online"})
    for n in out["nodes"]:
        if n["level"] in (DEGRADED, CRITICAL):
            problems.append({"level": n["level"], "text": f"Node {n['name']} is {n['state'].upper()}"})
    for r in out["resources"]:
        if r["level"] in (DEGRADED, CRITICAL):
            where = f" on {r['node']}" if r.get("node") else ""
            label = r["state"] + (f" ({r['role']})" if r.get("role") else "")
            if r.get("unmanaged") and r["state"].lower() != "failed":
                label += ", unmanaged"
            problems.append({"level": r["level"], "text": f"Resource {r['name']} is {label}{where}"})
    if out["failed_actions"]:
        n = len(out["failed_actions"])
        problems.append({
            "level": DEGRADED,
            "text": f"{n} failed resource action{'s' if n != 1 else ''} recorded "
                    "(clear with 'pcs resource cleanup' once fixed)",
        })
    for d in out["daemons"]:
        if d["level"] in (DEGRADED, CRITICAL):
            problems.append({"level": d["level"], "text": f"Daemon {d['name']} is {d['state']}"})
    for w in out["warnings"]:
        problems.append({"level": DEGRADED, "text": w})

    levels = [p["level"] for p in problems]
    out["level"] = worst_level(levels) if levels else HEALTHY
    return out


def pacemaker_legacy_fields(p: Dict[str, Any]) -> Dict[str, Any]:
    """Fields the Services summary and ``/infra`` rows have always read."""
    online = [n["name"] for n in p.get("nodes") or [] if n["state"] == "online"]
    offline = [n["name"] for n in p.get("nodes") or []
               if n["state"] in ("offline", "unclean")]
    primary = None
    drbd_promoted = None
    vip_node = None
    for r in p.get("resources") or []:
        if r["state"] == "Promoted" and r.get("node"):
            is_drbd = "drbd" in (r.get("agent") or "").lower() or "drbd" in r["name"].lower()
            if is_drbd and drbd_promoted is None:
                drbd_promoted = r["node"]
            if primary is None:
                primary = r["node"]
        looks_vip = "ipaddr" in (r.get("agent") or "").lower() or "vip" in r["name"].lower()
        if looks_vip and r["state"] == "Started" and r.get("node") and vip_node is None:
            vip_node = r["node"]
    primary = drbd_promoted or primary
    if primary:
        summary = f"primary={primary} online={','.join(online)}"
    else:
        summary = f"online={','.join(online) or 'unknown'}"
    return {
        "online": online,
        "offline": offline,
        "primary_node": primary,
        "drbd_promoted": drbd_promoted or primary,
        "vip_node": vip_node,
        "healthy": p.get("level") == HEALTHY,
        "summary": summary if p.get("parsed") else (p.get("error") or "unparsed"),
    }


# ───────────────────────────── Corosync ─────────────────────────────

_CS_LINK_RE = re.compile(r"^(LINK|RING)\s+ID\s+(\d+)(?:\s+(\S+))?", re.I)
_CS_PEER_RE = re.compile(r"^nodeid:?\s*(\d+)\s*:\s*(.+)$", re.I)


def _cs_peer_level(status: str) -> Tuple[str, str]:
    s = status.lower()
    if "localhost" in s:
        return "this node", NEUTRAL
    cm = re.search(r"connected:\s*(\d)", s)
    if cm:
        return ("connected", HEALTHY) if cm.group(1) == "1" else ("disconnected", CRITICAL)
    if "disconnected" in s or "down" in s:
        return "disconnected", CRITICAL
    if "connected" in s:
        return "connected", HEALTHY
    return status.strip(), UNKNOWN


def parse_corosync_links(text: Optional[str]) -> Dict[str, Any]:
    """Parse ``corosync-cfgtool -s`` (corosync 2 rings and corosync 3 knet links)."""
    raw = _clean(text)
    out: Dict[str, Any] = {
        "parsed": False, "level": UNKNOWN, "error": None,
        "local_node_id": None, "transport": None, "links": [],
    }
    link: Optional[Dict[str, Any]] = None
    for line in raw.splitlines():
        body = line.strip()
        if not body:
            continue
        m = re.match(r"Local node ID\s+(\d+)(?:,\s*transport\s+(\S+))?", body, re.I)
        if m:
            out["local_node_id"] = int(m.group(1))
            if m.group(2):
                out["transport"] = m.group(2)
            continue
        m = _CS_LINK_RE.match(body)
        if m:
            link = {
                "kind": m.group(1).lower(),
                "id": int(m.group(2)),
                "transport": m.group(3),
                "address": None,
                "status_text": None,
                "peers": [],
                "level": UNKNOWN,
            }
            out["links"].append(link)
            continue
        if link is None:
            continue
        m = re.match(r"(?:addr|id)\s*=\s*(\S+)", body, re.I)
        if m:
            link["address"] = m.group(1)
            continue
        m = re.match(r"status\s*=\s*(.+)$", body, re.I)
        if m:
            st = m.group(1).strip()
            link["status_text"] = st
            if "faulty" in st.lower():
                link["level"] = CRITICAL
            elif "no faults" in st.lower():
                link["level"] = HEALTHY
            continue
        m = _CS_PEER_RE.match(body)
        if m:
            state, level = _cs_peer_level(m.group(2))
            link["peers"].append({"nodeid": int(m.group(1)), "status": state, "level": level,
                                  "detail": m.group(2).strip()})

    for lk in out["links"]:
        for p in lk["peers"]:
            if p["nodeid"] == out["local_node_id"]:
                p["status"], p["level"] = "this node", NEUTRAL
        if lk["peers"]:
            lk["level"] = worst_level([p["level"] for p in lk["peers"]])
    out["parsed"] = bool(out["links"])
    if not out["parsed"]:
        out["error"] = _unparsed_error("corosync-cfgtool", raw)
        return out
    out["level"] = worst_level(lk["level"] for lk in out["links"])
    return out


def _int_prefix(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    m = re.match(r"\s*(\d+)", value)
    return int(m.group(1)) if m else None


def parse_corosync_quorum(text: Optional[str]) -> Dict[str, Any]:
    """Parse ``corosync-quorumtool -s``."""
    raw = _clean(text)
    out: Dict[str, Any] = {
        "parsed": False, "level": UNKNOWN, "error": None,
        "quorate": None, "provider": None, "node_count": None, "node_id": None,
        "ring_id": None, "expected_votes": None, "highest_expected": None,
        "total_votes": None, "quorum": None, "activity_blocked": False,
        "flags": [], "members": [],
    }
    in_members = False
    has_qdevice_col = False
    for line in raw.splitlines():
        body = line.strip()
        if not body or set(body) <= {"-"}:
            continue
        if body.lower().startswith("membership information"):
            in_members = True
            continue
        if in_members:
            if re.match(r"Nodeid\s+Votes", body, re.I):
                has_qdevice_col = "qdevice" in body.lower()
                continue
            tokens = body.split()
            if len(tokens) >= 3 and re.match(r"^(\d+|0x[0-9a-f]+)$", tokens[0], re.I) \
                    and tokens[1].isdigit():
                local = "(local)" in body
                tokens = [t for t in tokens if t != "(local)"]
                qdev = None
                if has_qdevice_col and len(tokens) >= 4:
                    qdev = tokens[2]
                    name = " ".join(tokens[3:])
                else:
                    name = " ".join(tokens[2:])
                nid = tokens[0]
                out["members"].append({
                    "nodeid": int(nid, 16) if nid.lower().startswith("0x") else int(nid),
                    "votes": int(tokens[1]),
                    "qdevice": qdev,
                    "name": name,
                    "local": local,
                })
            continue
        m = re.match(r"([A-Za-z][A-Za-z ]*?):\s+(.+?)\s*$", body)
        if not m:
            continue
        key, val = m.group(1).lower(), m.group(2)
        if key == "quorate":
            out["quorate"] = val.lower().startswith("yes")
        elif key == "quorum provider":
            out["provider"] = val
        elif key == "nodes":
            out["node_count"] = _int_prefix(val)
        elif key == "node id":
            out["node_id"] = _int_prefix(val)
        elif key == "ring id":
            out["ring_id"] = val
        elif key == "expected votes":
            out["expected_votes"] = _int_prefix(val)
        elif key == "highest expected":
            out["highest_expected"] = _int_prefix(val)
        elif key == "total votes":
            out["total_votes"] = _int_prefix(val)
        elif key == "quorum":
            out["quorum"] = _int_prefix(val)
            out["activity_blocked"] = "blocked" in val.lower()
        elif key == "flags":
            out["flags"] = val.split()

    out["parsed"] = out["quorate"] is not None
    if not out["parsed"]:
        out["error"] = _unparsed_error("corosync-quorumtool", raw)
        return out
    if not out["quorate"] or out["activity_blocked"]:
        out["level"] = CRITICAL
    elif (out["total_votes"] is not None and out["expected_votes"] is not None
          and out["total_votes"] < out["expected_votes"]):
        out["level"] = DEGRADED
    else:
        out["level"] = HEALTHY
    return out


def parse_corosync(cfgtool_text: Optional[str], quorum_text: Optional[str]) -> Dict[str, Any]:
    """Combine link and quorum views into one Corosync health block."""
    links = parse_corosync_links(cfgtool_text)
    quorum = parse_corosync_quorum(quorum_text)
    problems: List[Dict[str, str]] = []
    if quorum["parsed"]:
        if not quorum["quorate"]:
            problems.append({"level": CRITICAL, "text": "Corosync reports this partition is NOT quorate"})
        elif quorum["activity_blocked"]:
            problems.append({"level": CRITICAL, "text": "Quorum activity is blocked"})
        elif quorum["level"] == DEGRADED:
            problems.append({
                "level": DEGRADED,
                "text": f"Only {quorum['total_votes']} of {quorum['expected_votes']} "
                        "expected quorum votes present",
            })
    for lk in links["links"]:
        label = f"{'Ring' if lk['kind'] == 'ring' else 'Link'} {lk['id']}"
        if lk["status_text"] and lk["level"] == CRITICAL:
            problems.append({"level": CRITICAL, "text": f"{label} is FAULTY: {lk['status_text']}"})
        for p in lk["peers"]:
            if p["level"] in (DEGRADED, CRITICAL):
                problems.append({"level": p["level"],
                                 "text": f"{label}: node {p['nodeid']} is {p['status'].upper()}"})
    parts = [x for x in (links, quorum) if x["parsed"]]
    level = worst_level([p["level"] for p in problems] + [x["level"] for x in parts]) \
        if parts else UNKNOWN
    errors = [x["error"] for x in (links, quorum) if x.get("error")]
    return {
        "parsed": bool(parts),
        "level": level,
        "problems": problems,
        "error": "\n".join(errors) if errors else None,
        "links": links,
        "quorum": quorum,
    }


# ───────────────────────────── DRBD ─────────────────────────────

_DRBD_SYNCING = ("syncsource", "synctarget", "pausedsyncs", "pausedsynct",
                 "wfbitmaps", "wfbitmapt", "startingsyncs", "startingsynct", "wfsyncuuid")


def _kv(tokens: Iterable[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for t in tokens:
        if ":" in t:
            k, v = t.split(":", 1)
            out[k.lower()] = v
    return out


def _done(kv: Dict[str, str]) -> Optional[float]:
    try:
        return round(float(kv["done"]), 1) if "done" in kv else None
    except ValueError:
        return None


def _disk_level(disk: Optional[str], *, syncing: bool, peer: bool) -> str:
    d = (disk or "").lower()
    if d == "uptodate":
        return HEALTHY
    if d == "failed":
        return CRITICAL
    if d == "inconsistent":
        return DEGRADED if syncing or peer else CRITICAL
    if d == "diskless":
        return DEGRADED if peer else CRITICAL
    if d in ("outdated", "consistent", "attaching", "detaching", "negotiating", "dunknown"):
        return DEGRADED
    return UNKNOWN


def _connection_level(conn: str) -> str:
    c = conn.lower()
    if c in ("connected", "established"):
        return HEALTHY
    if c == "standalone":
        return CRITICAL
    if c in _DRBD_SYNCING:
        return HEALTHY
    return DEGRADED


def _replication_level(rep: Optional[str]) -> str:
    r = (rep or "").lower()
    if r in _DRBD_SYNCING:
        return DEGRADED
    if not r or r in ("established", "off") or r.startswith("verify"):
        return HEALTHY
    return UNKNOWN


def _parse_drbd9(raw: str) -> List[Dict[str, Any]]:
    resources: List[Dict[str, Any]] = []
    res: Optional[Dict[str, Any]] = None
    peer: Optional[Dict[str, Any]] = None
    peer_indent = 0
    for line in raw.splitlines():
        if not line.strip():
            continue
        expanded = line.expandtabs(4)
        indent = len(expanded) - len(expanded.lstrip())
        tokens = line.split()
        first_is_kv = ":" in tokens[0]
        if indent == 0 and not first_is_kv:
            kv = _kv(tokens[1:])
            if "role" not in kv:
                res = None
                continue
            res = {
                "name": tokens[0],
                "role": kv.get("role"),
                "suspended": kv.get("suspended") if kv.get("suspended", "no") != "no" else None,
                "quorum": kv.get("quorum"),
                "volumes": [],
                "peers": [],
            }
            resources.append(res)
            peer = None
            continue
        if res is None:
            continue
        if not first_is_kv:
            kv = _kv(tokens[1:])
            peer = {
                "name": tokens[0],
                "role": kv.get("role"),
                "connection": kv.get("connection") or ("Connected" if "role" in kv else "Unknown"),
                "congested": kv.get("congested"),
                "volumes": [],
            }
            peer_indent = indent
            res["peers"].append(peer)
            continue
        kv = _kv(tokens)
        if peer is not None and indent > peer_indent:
            peer["volumes"].append({
                "volume": kv.get("volume", "0"),
                "peer_disk": kv.get("peer-disk"),
                "replication": kv.get("replication"),
                "sync_percent": _done(kv),
                "resync_suspended": kv.get("resync-suspended"),
            })
        else:
            peer = None
            res["volumes"].append({
                "volume": kv.get("volume", "0"),
                "disk": kv.get("disk"),
                "quorum": kv.get("quorum"),
                "client": kv.get("client"),
                "sync_percent": _done(kv),
            })
    return resources


_PROC_DRBD_RE = re.compile(
    r"^\s*(\d+):\s+cs:(\S+)\s+ro:([^/\s]+)/(\S+)\s+ds:([^/\s]+)/(\S+)", re.I
)


def _parse_proc_drbd(raw: str) -> List[Dict[str, Any]]:
    resources: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for line in raw.splitlines():
        m = _PROC_DRBD_RE.match(line)
        if m:
            minor, cs, ro_l, ro_p, ds_l, ds_p = m.groups()
            syncing = cs.lower() in _DRBD_SYNCING
            current = {
                "name": f"minor {minor}",
                "role": ro_l,
                "suspended": None,
                "quorum": None,
                "volumes": [{"volume": "0", "disk": ds_l, "quorum": None, "client": None,
                             "sync_percent": None}],
                "peers": [{
                    "name": "peer",
                    "role": ro_p,
                    "connection": "Connected" if syncing else cs,
                    "congested": None,
                    "volumes": [{"volume": "0", "peer_disk": ds_p,
                                 "replication": cs if syncing else None,
                                 "sync_percent": None, "resync_suspended": None}],
                }],
            }
            resources.append(current)
            continue
        sm = re.search(r"sync'?ed:\s*([\d.]+)%", line)
        if sm and current is not None:
            pct = round(float(sm.group(1)), 1)
            current["peers"][0]["volumes"][0]["sync_percent"] = pct
    return resources


def parse_drbd_status(text: Optional[str]) -> Dict[str, Any]:
    """Parse ``drbdadm status`` (DRBD 9) or ``/proc/drbd`` (DRBD 8.4)."""
    raw = _clean(text)
    out: Dict[str, Any] = {
        "parsed": False, "level": UNKNOWN, "problems": [], "error": None,
        "format": None, "resources": [], "local_role": None,
    }
    resources = _parse_drbd9(raw)
    fmt = "drbd9"
    if not resources:
        resources = _parse_proc_drbd(raw)
        fmt = "proc_drbd"
    if not resources:
        out["error"] = _unparsed_error("drbdadm status", raw)
        if re.search(r"split[- ]brain", raw, re.I):
            out["level"] = CRITICAL
            out["problems"].append({"level": CRITICAL, "text": "DRBD split-brain reported"})
        return out

    problems: List[Dict[str, str]] = out["problems"]
    for res in resources:
        rname = res["name"]
        res_levels: List[str] = []
        role = (res.get("role") or "").lower()
        res["role_level"] = HEALTHY if role in ("primary", "secondary") else UNKNOWN
        if res["suspended"]:
            res_levels.append(CRITICAL)
            problems.append({"level": CRITICAL,
                             "text": f"{rname}: I/O suspended ({res['suspended']})"})
        if (res.get("quorum") or "").lower() == "no":
            res_levels.append(CRITICAL)
            problems.append({"level": CRITICAL, "text": f"{rname}: DRBD quorum lost"})
        peer_syncing = any(
            (v.get("replication") or "").lower() in _DRBD_SYNCING
            for p in res["peers"] for v in p["volumes"]
        )
        for vol in res["volumes"]:
            if (vol.get("client") or "").lower() == "yes" and (vol.get("disk") or "").lower() == "diskless":
                vol["level"] = NEUTRAL
            else:
                vol["level"] = _disk_level(vol.get("disk"), syncing=peer_syncing, peer=False)
            if (vol.get("quorum") or "").lower() == "no":
                vol["level"] = CRITICAL
            res_levels.append(vol["level"])
            if vol["level"] in (DEGRADED, CRITICAL):
                problems.append({"level": vol["level"],
                                 "text": f"{rname} volume {vol['volume']}: local disk is {vol.get('disk')}"})
        for peer in res["peers"]:
            conn = peer["connection"] or "Unknown"
            peer["connection_level"] = _connection_level(conn)
            peer_levels = [peer["connection_level"]]
            if conn.lower() == "standalone":
                problems.append({
                    "level": CRITICAL,
                    "text": f"{rname}: connection to {peer['name']} is StandAlone — replication "
                            "stopped (often after split-brain)",
                })
            elif peer["connection_level"] != HEALTHY:
                problems.append({"level": peer["connection_level"],
                                 "text": f"{rname}: connection to {peer['name']} is {conn}"})
            if role == "primary" and (peer.get("role") or "").lower() == "primary":
                peer_levels.append(DEGRADED)
                problems.append({"level": DEGRADED,
                                 "text": f"{rname}: both this node and {peer['name']} are Primary — "
                                         "verify dual-primary is intended"})
            for v in peer["volumes"]:
                rep = v.get("replication")
                syncing = (rep or "").lower() in _DRBD_SYNCING
                disk_level = _disk_level(v.get("peer_disk"), syncing=syncing, peer=True)
                if peer["connection_level"] != HEALTHY and (v.get("peer_disk") or "").lower() == "dunknown":
                    disk_level = peer["connection_level"]
                v["level"] = worst_level([disk_level, _replication_level(rep)])
                peer_levels.append(v["level"])
                if syncing:
                    pct = f" ({v['sync_percent']}% done)" if v.get("sync_percent") is not None else ""
                    problems.append({"level": DEGRADED,
                                     "text": f"{rname} volume {v['volume']}: resync {rep} with "
                                             f"{peer['name']}{pct}"})
                elif v["level"] in (DEGRADED, CRITICAL) and peer["connection_level"] == HEALTHY:
                    problems.append({"level": v["level"],
                                     "text": f"{rname} volume {v['volume']}: peer disk on "
                                             f"{peer['name']} is {v.get('peer_disk')}"})
            peer["level"] = worst_level(peer_levels)
            res_levels.append(peer["level"])
        if not res["peers"]:
            res_levels.append(DEGRADED)
            problems.append({"level": DEGRADED, "text": f"{rname}: no peer connection listed"})
        res["level"] = worst_level(res_levels)

    if re.search(r"split[- ]brain", raw, re.I):
        problems.insert(0, {"level": CRITICAL, "text": "DRBD split-brain reported"})

    out["parsed"] = True
    out["format"] = fmt
    out["resources"] = resources
    out["local_role"] = resources[0].get("role")
    out["level"] = worst_level([r["level"] for r in resources] + [p["level"] for p in problems])
    return out
