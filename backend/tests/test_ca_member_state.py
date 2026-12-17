"""CA member health in Pacemaker active/passive pairs (Settings → Services, ovox infra health)."""
from __future__ import annotations

import asyncio
import builtins
import json
import re
import socket
import ssl
from pathlib import Path
from typing import Dict, List

import httpx
import pytest

from app.routers import config as config_router
from app.routers import infra as infra_router
from app.services import cluster_config, cluster_health, estate_inventory
from app.services.ca_member_state import (
    ACTIVE,
    FAILED,
    STANDBY,
    active_nodes,
    classify_ca_member,
    same_host,
)
from app.services.ha_status_parse import HEALTHY
from app.services.probe_errors import describe_probe_error
from app.services.puppetdb import puppetdb_service
from app.services.puppetserver import puppetserver_service

FIXTURES = Path(__file__).parent / "fixtures" / "ha_status"
REFUSED = "Port 8140 closed (connection refused)"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def pcs_for(domain: str, name: str = "pcs_healthy_pcmk2.txt") -> str:
    return fixture(name).replace("example.com", domain)


def without_puppetserver_running(text: str) -> str:
    return re.sub(r"(\(systemd:puppetserver\):\s+)Started \S+", r"\1Stopped", text)


def bolt_output(pcs_text: str) -> str:
    stdout = (
        f"{pcs_text}\n---COROSYNC-CFG---\n{fixture('cfgtool_knet_healthy.txt')}"
        f"\n---COROSYNC-QUORUM---\n{fixture('quorum_healthy.txt')}"
        f"\n---DRBD---\n{fixture('drbd_healthy.txt')}"
    )
    return json.dumps({"items": [{"target": "x", "value": {"stdout": stdout}}]})


class Estate:
    """Fakes for HTTP probes and Bolt, keyed by FQDN."""

    def __init__(
        self,
        serving: List[str],
        pcs_by_target: Dict[str, str],
        *,
        bolt: bool = True,
    ) -> None:
        self.serving = set(serving)
        self.pcs_by_target = pcs_by_target
        self.bolt = bolt
        self.bolt_targets: List[str] = []
        self.probe_calls = 0

    async def probe_ca(self, client, fqdn: str) -> dict:
        self.probe_calls += 1
        ok = fqdn in self.serving
        return {
            "fqdn": fqdn,
            "role": "ca",
            "port": 8140,
            "healthy": ok,
            "simple": {"body": "running" if ok else "", "http_status": 200 if ok else None},
            "services": {},
            "error": None if ok else REFUSED,
            "error_raw": None if ok else "All connection attempts failed",
        }

    async def run_bolt(self, args, timeout=45):
        target = args[args.index("--targets") + 1]
        self.bolt_targets.append(target)
        if target not in self.pcs_by_target:
            return {"returncode": 1, "stdout": "", "stderr": f"Failed to connect to {target}"}
        return {"returncode": 0, "stdout": bolt_output(self.pcs_by_target[target]), "stderr": ""}

    def install(self, monkeypatch) -> None:
        monkeypatch.setattr(cluster_health, "_ssl_context", ssl.create_default_context)
        monkeypatch.setattr(cluster_health, "probe_ca", self.probe_ca)
        monkeypatch.setattr(cluster_health, "run_bolt_command", self.run_bolt)
        monkeypatch.setattr(cluster_health, "find_bolt", lambda: "/opt/puppetlabs/bin/bolt" if self.bolt else None)
        monkeypatch.setattr(cluster_health.shutil, "which", lambda name: None)


def run_full(ca_nodes: List[str]) -> dict:
    return asyncio.run(
        cluster_health.probe_cluster_full({"deployment_mode": "clustered", "ca_nodes": ca_nodes})
    )


def by_fqdn(full: dict) -> Dict[str, dict]:
    return {m["fqdn"]: m for m in full["ca_nodes"]}


def test_healthy_pair_reports_standby_not_failed(monkeypatch):
    est = Estate(["ovca1.example.com"], {"ovca1.example.com": fixture("pcs_healthy_pcmk2.txt")})
    est.install(monkeypatch)
    full = run_full(["ovca1.example.com", "ovca2.example.com"])
    rows = by_fqdn(full)

    assert rows["ovca1.example.com"]["state"] == ACTIVE
    standby = rows["ovca2.example.com"]
    assert standby["state"] == STANDBY
    assert standby["healthy"] is True
    assert standby["probe_healthy"] is False
    assert standby["state_detail"] == "Standby (Pacemaker) — puppetserver active on ovca1.example.com"
    assert standby["error"] == REFUSED
    assert standby["error_raw"] == "All connection attempts failed"

    s = full["summary"]
    assert (s["ca_active"], s["ca_standby"], s["ca_failed"]) == (1, 1, 0)
    assert s["ca_healthy"] == 2
    assert s["ha_level"] == HEALTHY
    assert est.bolt_targets == ["ovca1.example.com"]
    assert full["ha_clusters"][0]["members"] == ["ovca1.example.com", "ovca2.example.com"]
    assert full["ha_clusters"][0]["active_nodes"] == ["ovca1.example.com"]


def test_two_sites_each_pair_collected(monkeypatch):
    atlc = ["ovca1.atlc.example.com", "ovca2.atlc.example.com"]
    pdxc = ["ovca1.pdxc.example.com", "ovca2.pdxc.example.com"]
    est = Estate(
        [atlc[0], pdxc[1]],
        {
            atlc[0]: pcs_for("atlc.example.com"),
            pdxc[0]: pcs_for("pdxc.example.com").replace(
                "Started ovca1.pdxc.example.com\n  * fence_ovca1",
                "Started ovca2.pdxc.example.com\n  * fence_ovca1",
            ),
        },
    )
    est.install(monkeypatch)
    full = run_full(atlc + pdxc)
    rows = by_fqdn(full)

    assert [rows[f]["state"] for f in atlc] == [ACTIVE, STANDBY]
    assert [rows[f]["state"] for f in pdxc] == [STANDBY, ACTIVE]
    assert "puppetserver active on ovca2.pdxc.example.com" in rows[pdxc[0]]["state_detail"]
    assert sorted(est.bolt_targets) == [atlc[0], pdxc[0]]
    assert sorted(c["site"] for c in full["ha_clusters"]) == ["atlc.example.com", "pdxc.example.com"]
    s = full["summary"]
    assert (s["ca_active"], s["ca_standby"], s["ca_failed"]) == (2, 2, 0)
    assert len(s["ha_clusters"]) == 2


def test_falls_back_to_next_member_when_first_unreachable(monkeypatch):
    est = Estate(["ovca1.example.com"], {"ovca2.example.com": fixture("pcs_healthy_pcmk2.txt")})
    est.install(monkeypatch)
    full = run_full(["ovca1.example.com", "ovca2.example.com"])

    assert est.bolt_targets == ["ovca1.example.com", "ovca2.example.com"]
    cluster = full["ha_clusters"][0]
    assert cluster["method"] == "bolt:ovca2.example.com"
    assert cluster["attempts"][0]["target"] == "ovca1.example.com"
    assert by_fqdn(full)["ovca2.example.com"]["state"] == STANDBY


def test_active_node_down_is_failed(monkeypatch):
    est = Estate([], {"ovca1.example.com": fixture("pcs_healthy_pcmk2.txt")})
    est.install(monkeypatch)
    full = run_full(["ovca1.example.com", "ovca2.example.com"])
    rows = by_fqdn(full)

    assert rows["ovca1.example.com"]["state"] == FAILED
    assert rows["ovca1.example.com"]["healthy"] is False
    assert rows["ovca1.example.com"]["state_detail"].startswith(
        "Active node (Pacemaker), but Puppet Server is not answering: Port 8140 closed"
    )
    assert rows["ovca2.example.com"]["state"] == STANDBY
    assert full["summary"]["ca_failed"] == 1


def test_node_offline_in_pcs_is_failed(monkeypatch):
    est = Estate([], {"ovca1.example.com": fixture("pcs_degraded_pcmk2.txt")})
    est.install(monkeypatch)
    rows = by_fqdn(run_full(["ovca1.example.com", "ovca2.example.com"]))

    assert rows["ovca2.example.com"]["state"] == FAILED
    assert rows["ovca2.example.com"]["state_detail"].startswith("OFFLINE in Pacemaker (cluster ovca)")
    # puppetserver is FAILED on the promoted node, so nothing is serving.
    assert rows["ovca1.example.com"]["state"] == FAILED
    assert "no node in cluster ovca is running puppetserver" in rows["ovca1.example.com"]["state_detail"]


def test_standby_without_active_node_is_failed(monkeypatch):
    text = without_puppetserver_running(fixture("pcs_healthy_pcmk2.txt"))
    est = Estate([], {"ovca1.example.com": text})
    est.install(monkeypatch)
    rows = by_fqdn(run_full(["ovca1.example.com", "ovca2.example.com"]))

    assert rows["ovca2.example.com"]["state"] == FAILED
    assert rows["ovca2.example.com"]["state_detail"] == (
        "Standby, but no node in cluster ovca is running puppetserver"
    )


def test_no_ha_data_keeps_failure_with_clear_wording(monkeypatch):
    est = Estate(["ovca1.example.com"], {}, bolt=False)
    est.install(monkeypatch)
    full = run_full(["ovca1.example.com", "ovca2.example.com"])
    rows = by_fqdn(full)

    assert rows["ovca1.example.com"]["state"] == ACTIVE
    assert rows["ovca1.example.com"]["state_detail"] == "Puppet Server running"
    down = rows["ovca2.example.com"]
    assert down["state"] == FAILED
    assert down["state_detail"] == (
        f"{REFUSED}. No Pacemaker status for this node's cluster, "
        "so it is not known whether this is an HA standby."
    )
    assert full["summary"]["ca_failed"] == 1
    assert "Bolt could not reach a CA member" in full["ha"]["error"]


def test_no_member_answers_bolt_reports_each_attempt(monkeypatch):
    est = Estate(["ovca1.example.com"], {})
    est.install(monkeypatch)
    full = run_full(["ovca1.example.com", "ovca2.example.com"])

    cluster = full["ha_clusters"][0]
    assert cluster["available"] is False
    assert cluster["members"] == ["ovca1.example.com", "ovca2.example.com"]
    assert "ovca1.example.com: Failed to connect" in cluster["error"]
    assert "ovca2.example.com: Failed to connect" in cluster["error"]
    assert by_fqdn(full)["ovca2.example.com"]["state"] == FAILED


def test_local_pcs_covers_its_cluster_and_bolt_covers_the_other_site(monkeypatch):
    atlc = ["ovca1.atlc.example.com", "ovca2.atlc.example.com"]
    pdxc = ["ovca1.pdxc.example.com", "ovca2.pdxc.example.com"]
    est = Estate([atlc[0], pdxc[0]], {pdxc[0]: pcs_for("pdxc.example.com")})
    est.install(monkeypatch)
    local_out = {"pcs": pcs_for("atlc.example.com")}
    monkeypatch.setattr(cluster_health.shutil, "which", lambda n: f"/usr/sbin/{n}" if n == "pcs" else None)

    async def fake_run(cmd, timeout=20.0):
        return {"cmd": " ".join(cmd), "returncode": 0, "stdout": local_out["pcs"], "stderr": ""}

    monkeypatch.setattr(cluster_health, "_run_cmd", fake_run)
    full = run_full(atlc + pdxc)

    assert est.bolt_targets == [pdxc[0]]
    assert [c["method"] for c in full["ha_clusters"]] == ["local_pcs", f"bolt:{pdxc[0]}"]
    assert full["ha"]["method"] == "local_pcs"
    assert full["summary"]["ca_standby"] == 2


def test_short_pcs_node_names_match_fqdns():
    assert same_host("ovca1.atlc.example.com", "ovca1")
    assert same_host("ovca1", "ovca1.atlc.example.com")
    assert not same_host("ovca1.atlc.example.com", "ovca1.pdxc.example.com")
    cluster = {"members": ["ovca2.example.com"], "pcs": {"parsed": True, "cluster_name": "ovca",
               "nodes": [{"name": "ovca1", "state": "online"}, {"name": "ovca2", "state": "online"}],
               "resources": [{"name": "puppetserver", "agent": "systemd:puppetserver",
                              "state": "Started", "node": "ovca1"}]}}
    out = classify_ca_member({"fqdn": "ovca2.example.com", "healthy": False, "error": REFUSED}, cluster)
    assert out["state"] == STANDBY


def test_active_nodes_falls_back_to_vip_without_puppetserver_resource():
    assert active_nodes({"resources": [], "vip_node": "a", "primary_node": "b"}) == ["a"]
    assert active_nodes({"resources": [], "primary_node": "b"}) == ["b"]
    assert active_nodes({}) == []


# ─── Error wording ───


def _chained(outer: Exception, cause: BaseException) -> Exception:
    outer.__cause__ = cause
    return outer


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (
            _chained(httpx.ConnectError("All connection attempts failed"),
                     ConnectionRefusedError(111, "Connect call failed")),
            REFUSED,
        ),
        (httpx.ConnectError("All connection attempts failed"), REFUSED),
        (httpx.ConnectTimeout(""), "No response within 4s (timeout, possible firewall)"),
        (httpx.ReadTimeout(""), "No response within 8s (timeout, possible firewall)"),
        (
            _chained(httpx.ConnectError("[Errno -2] Name or service not known"),
                     socket.gaierror(-2, "Name or service not known")),
            "Hostname did not resolve",
        ),
        (
            _chained(httpx.ConnectError("All connection attempts failed"),
                     OSError(113, "No route to host")),
            "Host unreachable (no network route)",
        ),
        (httpx.ConnectError("something odd happened"), "something odd happened"),
    ],
)
def test_describe_probe_error(exc, expected):
    assert describe_probe_error(exc, port=8140, timeout=httpx.Timeout(8.0, connect=4.0)) == expected


def test_describe_probe_error_tls():
    cert_err = ssl.SSLCertVerificationError(1, "certificate verify failed")
    cert_err.verify_message = "self-signed certificate in certificate chain"
    exc = _chained(httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED]"), cert_err)
    assert describe_probe_error(exc, port=8140) == (
        "TLS/certificate error: self-signed certificate in certificate chain"
    )


def test_describe_probe_error_exception_group_member():
    group = builtins.ExceptionGroup("multiple connection attempts failed", [ConnectionRefusedError(111, "refused")])
    exc = _chained(httpx.ConnectError("All connection attempts failed"), group)
    assert describe_probe_error(exc, port=8081) == "Port 8081 closed (connection refused)"


def test_get_text_against_closed_port_keeps_raw_error():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    async def go():
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.0, connect=1.0)) as client:
            return await cluster_health._get_text(client, f"https://127.0.0.1:{port}/status/v1/simple")

    res = asyncio.run(go())
    assert res["healthy"] is False
    assert res["error"] == f"Port {port} closed (connection refused)"
    assert res["error_raw"]


# ─── Consumers ───


def test_services_endpoint_probes_once_and_reports_standby(monkeypatch):
    est = Estate(["ovca1.example.com"], {"ovca1.example.com": fixture("pcs_healthy_pcmk2.txt")})
    est.install(monkeypatch)
    cfg = {"deployment_mode": "clustered", "ca_nodes": ["ovca1.example.com", "ovca2.example.com"]}
    monkeypatch.setattr(cluster_config, "load_cluster_config", lambda: dict(cfg))
    monkeypatch.setattr(cluster_config, "is_clustered", lambda: True)

    async def remote_health(*a, **k):
        return {"service": "x", "status": "active", "source": "http"}

    monkeypatch.setattr(puppetserver_service, "get_remote_health", remote_health)
    monkeypatch.setattr(puppetdb_service, "get_remote_health", remote_health)
    monkeypatch.setattr(puppetserver_service, "get_service_status",
                        lambda name: {"service": name, "status": "active"})

    payload = asyncio.run(config_router.get_services_status())

    assert est.probe_calls == 2
    assert est.bolt_targets == ["ovca1.example.com"]
    members = {m["fqdn"]: m for m in payload["cluster_members"]}
    assert members["ovca2.example.com"]["state"] == STANDBY
    assert members["ovca2.example.com"]["healthy"] is True
    assert payload["cluster_health"]["summary"]["ca_standby"] == 1


def test_infra_health_counts_standby_as_ok(monkeypatch):
    est = Estate(["ovca1.example.com"], {"ovca1.example.com": fixture("pcs_healthy_pcmk2.txt")})
    est.install(monkeypatch)
    nodes = ["ovca1.example.com", "ovca2.example.com"]
    monkeypatch.setattr(cluster_config, "is_clustered", lambda: True)
    monkeypatch.setattr(estate_inventory, "discover_serving_estate", lambda: {"ca_nodes": nodes})
    monkeypatch.setattr(estate_inventory, "cluster_cfg_for_probes",
                        lambda: {"deployment_mode": "clustered", "ca_nodes": nodes})
    monkeypatch.setattr(puppetserver_service, "get_service_status",
                        lambda name: {"service": name, "status": "active", "host": "console"})

    out = asyncio.run(infra_router.infra_health(_user="admin"))

    assert out["status"] == "ok"
    rows = {(r["role"], r["host"]): r for r in out["components"]}
    standby = rows[("ca", "ovca2.example.com")]
    assert standby["status"] == STANDBY
    assert standby["healthy"] is True
    assert standby["source"] == "http+pcs"
    assert standby["detail"].startswith("Standby (Pacemaker)")
    ha_row = rows[("ha", "ovca1.example.com")]
    assert "puppetserver_on=ovca1.example.com" in ha_row["detail"]
