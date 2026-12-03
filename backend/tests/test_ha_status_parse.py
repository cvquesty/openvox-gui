"""Pacemaker / Corosync / DRBD status parsing for Settings → Services."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from app.services import cluster_health
from app.services.ha_status_parse import (
    CRITICAL,
    DEGRADED,
    HEALTHY,
    NEUTRAL,
    UNKNOWN,
    pacemaker_legacy_fields,
    parse_corosync,
    parse_corosync_links,
    parse_corosync_quorum,
    parse_drbd_status,
    parse_pacemaker_status,
    worst_level,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ha_status"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def by_name(rows, name):
    return [r for r in rows if r["name"] == name]


# ───────────── worst_level ─────────────

def test_worst_level_orders_severity():
    assert worst_level([HEALTHY, DEGRADED, NEUTRAL]) == DEGRADED
    assert worst_level([HEALTHY, CRITICAL, DEGRADED]) == CRITICAL
    assert worst_level([NEUTRAL]) == HEALTHY
    assert worst_level([HEALTHY, UNKNOWN]) == UNKNOWN
    assert worst_level([]) == UNKNOWN
    assert worst_level([None]) == UNKNOWN


# ───────────── Pacemaker ─────────────

def test_pacemaker_healthy_pcmk2():
    p = parse_pacemaker_status(fixture("pcs_healthy_pcmk2.txt"))
    assert p["parsed"] is True
    assert p["level"] == HEALTHY
    assert p["problems"] == []
    assert p["cluster_name"] == "ovca"
    assert p["dc"] == "ovca1.example.com"
    assert p["dc_version"].startswith("2.1.7")
    assert p["quorum"] is True
    assert p["nodes_configured"] == 2
    assert p["resources_configured"] == 7
    assert [(n["name"], n["state"]) for n in p["nodes"]] == [
        ("ovca1.example.com", "online"),
        ("ovca2.example.com", "online"),
    ]
    drbd = by_name(p["resources"], "drbd_ca-clone")
    assert {(r["state"], r["node"]) for r in drbd} == {
        ("Promoted", "ovca1.example.com"),
        ("Unpromoted", "ovca2.example.com"),
    }
    assert all(r["promotable"] for r in drbd)
    vip = by_name(p["resources"], "ca_vip")[0]
    assert vip == {**vip, "agent": "ocf:heartbeat:IPaddr2", "state": "Started",
                   "node": "ovca1.example.com", "group": "ca_group", "level": HEALTHY}
    assert by_name(p["resources"], "fence_ovca1")[0]["group"] is None
    assert [d["name"] for d in p["daemons"]] == ["corosync", "pacemaker", "pcsd"]
    assert all(d["level"] == HEALTHY for d in p["daemons"])

    legacy = pacemaker_legacy_fields(p)
    assert legacy["primary_node"] == "ovca1.example.com"
    assert legacy["drbd_promoted"] == "ovca1.example.com"
    assert legacy["vip_node"] == "ovca1.example.com"
    assert legacy["online"] == ["ovca1.example.com", "ovca2.example.com"]
    assert legacy["offline"] == []
    assert legacy["healthy"] is True


def test_pacemaker_degraded_pcmk2_flags_failed_offline_and_actions():
    p = parse_pacemaker_status(fixture("pcs_degraded_pcmk2.txt"))
    assert p["parsed"] is True
    assert p["level"] == CRITICAL
    assert p["resources_disabled"] == 1
    nodes = {n["name"]: n for n in p["nodes"]}
    assert nodes["ovca2.example.com"]["state"] == "offline"
    assert nodes["ovca2.example.com"]["level"] == DEGRADED

    ps = by_name(p["resources"], "puppetserver")[0]
    assert (ps["state"], ps["node"], ps["level"]) == ("FAILED", "ovca1.example.com", CRITICAL)
    stopped_clone = [r for r in by_name(p["resources"], "drbd_ca-clone") if r["state"] == "Stopped"]
    assert stopped_clone[0]["node"] == "ovca2.example.com"
    assert stopped_clone[0]["level"] == DEGRADED
    assert by_name(p["resources"], "fence_ovca1")[0]["level"] == CRITICAL
    disabled = by_name(p["resources"], "maint_report")[0]
    assert disabled["disabled"] is True
    assert disabled["level"] == NEUTRAL

    fa = p["failed_actions"]
    assert len(fa) == 2
    assert fa[0]["resource"] == "puppetserver"
    assert fa[0]["operation"] == "30s-interval monitor"
    assert fa[0]["node"] == "ovca1.example.com"
    assert fa[0]["reason"] == "not running"
    assert fa[0]["when"] == "Wed Dec  2 16:58:10 2026"
    assert fa[1]["exit_reason"] == "Unable to connect to vCenter"

    pcsd = [d for d in p["daemons"] if d["name"] == "pcsd"][0]
    assert pcsd["level"] == DEGRADED

    texts = [x["text"] for x in p["problems"]]
    assert "Node ovca2.example.com is OFFLINE" in texts
    assert "Resource puppetserver is FAILED on ovca1.example.com" in texts
    assert any(t.startswith("2 failed resource actions") for t in texts)
    assert not any("maint_report" in t for t in texts)
    assert pacemaker_legacy_fields(p)["healthy"] is False


def test_pacemaker_1_1_no_quorum_unclean_and_old_failed_actions():
    p = parse_pacemaker_status(fixture("pcs_noquorum_pcmk1.txt"))
    assert p["parsed"] is True
    assert p["quorum"] is False
    assert p["level"] == CRITICAL
    assert p["problems"][0] == {"level": CRITICAL, "text": "Cluster partition has NO quorum"}
    nodes = {n["name"]: n for n in p["nodes"]}
    assert nodes["ovca1"]["state"] == "unclean"
    assert nodes["ovca1"]["level"] == CRITICAL
    assert nodes["ovca2"]["state"] == "online"
    assert nodes["ovca3"]["state"] == "offline"

    slaves = [r for r in by_name(p["resources"], "drbd_ca-clone") if r["state"] == "Unpromoted"]
    assert slaves[0]["node"] == "ovca2"
    ca_fs = by_name(p["resources"], "ca_fs")[0]
    assert (ca_fs["state"], ca_fs["node"], ca_fs["group"], ca_fs["level"]) == (
        "Stopped", None, "ca_group", CRITICAL)

    fa = p["failed_actions"][0]
    assert fa["resource"] == "ca_fs"
    assert fa["operation"] == "start"
    assert fa["node"] == "ovca2"
    assert fa["reason"] == "unknown error"
    assert fa["exit_reason"].startswith("Couldn't mount device")
    assert fa["when"] == "Wed Dec  2 17:01:05 2026"
    assert "last-rc-change" in fa["raw"]

    legacy = pacemaker_legacy_fields(p)
    assert legacy["primary_node"] is None
    assert legacy["offline"] == ["ovca1", "ovca3"]


def test_pacemaker_standby_maintenance_and_unmanaged():
    text = "\n".join([
        "Cluster Summary:",
        "  * Current DC: a.example.com (version 2.1.6) - partition with quorum",
        "Node List:",
        "  * Node b.example.com: standby (with active resources)",
        "  * Node c.example.com: maintenance",
        "  * Online: [ a.example.com ]",
        "Full List of Resources:",
        "  * vip\t(ocf:heartbeat:IPaddr2):\t Started a.example.com (unmanaged)",
        "  * web\t(systemd:httpd):\t Started [ a.example.com b.example.com ]",
    ])
    p = parse_pacemaker_status(text)
    states = {n["name"]: n["state"] for n in p["nodes"]}
    assert states == {"b.example.com": "standby", "c.example.com": "maintenance",
                      "a.example.com": "online"}
    vip = by_name(p["resources"], "vip")[0]
    assert vip["unmanaged"] is True
    assert vip["level"] == DEGRADED
    web = by_name(p["resources"], "web")
    assert [r["node"] for r in web] == ["a.example.com", "b.example.com"]
    assert p["level"] == DEGRADED


def test_pacemaker_no_dc_is_critical():
    text = "Cluster name: x\nStack: corosync\nCurrent DC: NONE\n1 node configured\n" \
           "Node a: UNCLEAN (offline)\n\nNo resources\n"
    p = parse_pacemaker_status(text)
    assert p["parsed"] is True
    assert p["dc"] is None
    assert p["level"] == CRITICAL
    texts = [x["text"] for x in p["problems"]]
    assert "No Designated Controller (DC) elected" in texts
    assert "No cluster nodes are online" in texts


@pytest.mark.parametrize("text, needle", [
    (None, "returned no output"),
    ("", "returned no output"),
    ("bash: pcs: command not found", "not available on this host"),
    ("Error: error running crm_mon, is pacemaker running?", "Could not interpret"),
    ("\x1b[31mgarbage\x1b[0m line\nmore", "Could not interpret"),
])
def test_pacemaker_unparseable_degrades_gracefully(text, needle):
    p = parse_pacemaker_status(text)
    assert p["parsed"] is False
    assert p["level"] == UNKNOWN
    assert needle in p["error"]
    assert p["nodes"] == [] and p["resources"] == []
    legacy = pacemaker_legacy_fields(p)
    assert legacy["healthy"] is False
    assert legacy["primary_node"] is None


def test_pacemaker_error_text_strips_ansi():
    p = parse_pacemaker_status("\x1b[31mError: cluster is not currently running on this node\x1b[0m")
    assert "\x1b" not in p["error"]
    assert "cluster is not currently running" in p["error"]


# ───────────── Corosync ─────────────

def test_corosync_knet_links_healthy():
    links = parse_corosync_links(fixture("cfgtool_knet_healthy.txt"))
    assert links["parsed"] is True
    assert links["level"] == HEALTHY
    assert links["local_node_id"] == 1
    assert links["transport"] == "knet"
    assert [lk["id"] for lk in links["links"]] == [0, 1]
    lk0 = links["links"][0]
    assert lk0["address"] == "192.0.2.11"
    assert [(p["nodeid"], p["status"], p["level"]) for p in lk0["peers"]] == [
        (1, "this node", NEUTRAL), (2, "connected", HEALTHY)]


@pytest.mark.parametrize("name", ["cfgtool_knet_disconnected.txt", "cfgtool_corosync30_flags.txt"])
def test_corosync_disconnected_peer_is_critical(name):
    links = parse_corosync_links(fixture(name))
    assert links["level"] == CRITICAL
    peers = {p["nodeid"]: p for p in links["links"][0]["peers"]}
    assert peers[1]["status"] == "this node"
    assert peers[2]["status"] == "disconnected"
    assert peers[2]["level"] == CRITICAL


def test_corosync2_faulty_ring():
    links = parse_corosync_links(fixture("cfgtool_corosync2_ring_faulty.txt"))
    assert [(lk["kind"], lk["id"], lk["level"]) for lk in links["links"]] == [
        ("ring", 0, HEALTHY), ("ring", 1, CRITICAL)]
    assert links["level"] == CRITICAL


def test_corosync_quorum_healthy_and_members():
    q = parse_corosync_quorum(fixture("quorum_healthy.txt"))
    assert q["parsed"] is True
    assert q["quorate"] is True
    assert q["level"] == HEALTHY
    assert (q["expected_votes"], q["total_votes"], q["quorum"]) == (2, 2, 1)
    assert q["flags"] == ["2Node", "Quorate", "WaitForAll"]
    assert q["members"] == [
        {"nodeid": 1, "votes": 1, "qdevice": None, "name": "ovca1.example.com", "local": True},
        {"nodeid": 2, "votes": 1, "qdevice": None, "name": "ovca2.example.com", "local": False},
    ]


def test_corosync_quorum_missing_votes_is_degraded():
    q = parse_corosync_quorum(fixture("quorum_degraded.txt"))
    assert q["quorate"] is True
    assert q["level"] == DEGRADED


def test_corosync_quorum_not_quorate_is_critical():
    q = parse_corosync_quorum(fixture("quorum_not_quorate.txt"))
    assert q["quorate"] is False
    assert q["activity_blocked"] is True
    assert q["quorum"] == 2
    assert q["level"] == CRITICAL


def test_corosync_quorum_qdevice_column():
    q = parse_corosync_quorum(fixture("quorum_qdevice.txt"))
    assert q["level"] == HEALTHY
    assert q["members"][0]["qdevice"] == "A,V,NMW"
    assert q["members"][2] == {"nodeid": 0, "votes": 1, "qdevice": None,
                               "name": "Qdevice", "local": False}


def test_corosync_combined_problems():
    c = parse_corosync(fixture("cfgtool_knet_disconnected.txt"), fixture("quorum_degraded.txt"))
    assert c["parsed"] is True
    assert c["level"] == CRITICAL
    texts = [p["text"] for p in c["problems"]]
    assert "Only 1 of 2 expected quorum votes present" in texts
    assert "Link 0: node 2 is DISCONNECTED" in texts


def test_corosync_partial_parse_keeps_error():
    c = parse_corosync(fixture("cfgtool_knet_healthy.txt"), fixture("quorum_error.txt"))
    assert c["parsed"] is True
    assert c["quorum"]["parsed"] is False
    assert "Cannot initialize QUORUM service" in c["error"]
    assert c["level"] == HEALTHY


def test_corosync_unparseable():
    c = parse_corosync("corosync-cfgtool: command not found", "")
    assert c["parsed"] is False
    assert c["level"] == UNKNOWN
    assert "not available on this host" in c["error"]


# ───────────── DRBD ─────────────

def test_drbd_healthy():
    d = parse_drbd_status(fixture("drbd_healthy.txt"))
    assert d["parsed"] is True
    assert d["format"] == "drbd9"
    assert d["level"] == HEALTHY
    assert d["problems"] == []
    assert d["local_role"] == "Primary"
    res = d["resources"][0]
    assert res["name"] == "ca_data"
    assert res["volumes"][0]["disk"] == "UpToDate"
    peer = res["peers"][0]
    assert (peer["name"], peer["role"], peer["connection"]) == (
        "ovca2.example.com", "Secondary", "Connected")
    assert peer["volumes"][0]["peer_disk"] == "UpToDate"


def test_drbd_syncing_reports_progress():
    d = parse_drbd_status(fixture("drbd_syncing.txt"))
    assert d["level"] == DEGRADED
    vol = d["resources"][0]["peers"][0]["volumes"][0]
    assert vol["replication"] == "SyncSource"
    assert vol["sync_percent"] == 42.2
    assert vol["peer_disk"] == "Inconsistent"
    assert vol["level"] == DEGRADED
    assert "42.2% done" in d["problems"][0]["text"]


def test_drbd_standalone_is_critical():
    d = parse_drbd_status(fixture("drbd_standalone.txt"))
    assert d["level"] == CRITICAL
    peer = d["resources"][0]["peers"][0]
    assert peer["connection"] == "StandAlone"
    assert peer["level"] == CRITICAL
    assert "split-brain" in d["problems"][0]["text"]


def test_drbd_connecting_outdated_is_degraded():
    d = parse_drbd_status(fixture("drbd_connecting.txt"))
    assert d["level"] == DEGRADED
    res = d["resources"][0]
    assert res["role"] == "Secondary"
    assert res["volumes"][0]["level"] == DEGRADED
    assert res["peers"][0]["connection"] == "Connecting"


def test_drbd_multi_resource_multi_volume():
    d = parse_drbd_status(fixture("drbd_multi.txt"))
    names = [r["name"] for r in d["resources"]]
    assert names == ["r0", "r1"]
    r0, r1 = d["resources"]
    assert [v["volume"] for v in r0["volumes"]] == ["0", "1"]
    assert [v["level"] for v in r0["peers"][0]["volumes"]] == [HEALTHY, DEGRADED]
    assert r0["level"] == DEGRADED
    assert r1["suspended"] == "user"
    assert r1["level"] == CRITICAL
    assert d["level"] == CRITICAL


def test_drbd_split_brain_text_is_critical():
    text = fixture("drbd_healthy.txt") + "\nca_data: Split-Brain detected but unresolved, dropping connection!\n"
    d = parse_drbd_status(text)
    assert d["level"] == CRITICAL
    assert d["problems"][0]["text"] == "DRBD split-brain reported"


def test_proc_drbd_84_syncing():
    d = parse_drbd_status(fixture("proc_drbd_syncing.txt"))
    assert d["parsed"] is True
    assert d["format"] == "proc_drbd"
    res = d["resources"][0]
    assert res["role"] == "Primary"
    peer = res["peers"][0]
    assert peer["role"] == "Secondary"
    assert peer["connection"] == "Connected"
    assert peer["volumes"][0]["replication"] == "SyncSource"
    assert peer["volumes"][0]["sync_percent"] == 25.1
    assert d["level"] == DEGRADED


@pytest.mark.parametrize("text, needle", [
    (fixture("drbd_error.txt"), "Could not interpret"),
    ("bash: drbdadm: command not found", "not available"),
    ("", "returned no output"),
])
def test_drbd_unparseable(text, needle):
    d = parse_drbd_status(text)
    assert d["parsed"] is False
    assert d["level"] == UNKNOWN
    assert needle in d["error"]


# ───────────── cluster_health wiring ─────────────

def _bolt_output(pcs: str, cfg: str, quorum: str, drbd: str) -> str:
    return (
        f"{pcs}\n---COROSYNC-CFG---\n{cfg}\n---COROSYNC-QUORUM---\n{quorum}\n"
        f"---DRBD---\n{drbd}\n"
    )


def test_split_marked_sections():
    out = _bolt_output("P", "C", "Q", "D")
    sections = cluster_health._split_marked_sections(out)
    assert sections["PCS"].strip() == "P"
    assert sections["COROSYNC-CFG"].strip() == "C"
    assert sections["COROSYNC-QUORUM"].strip() == "Q"
    assert sections["DRBD"].strip() == "D"


def test_bolt_stdout_unwraps_json_items():
    payload = json.dumps({"items": [{"value": {"stdout": "hello"}}]})
    assert cluster_health._bolt_stdout(payload) == "hello"
    assert cluster_health._bolt_stdout("plain text") == "plain text"
    assert cluster_health._bolt_stdout("{not json") == "{not json"


def test_apply_bolt_output_builds_all_sections():
    result: dict = {}
    out = _bolt_output(
        fixture("pcs_healthy_pcmk2.txt"),
        fixture("cfgtool_knet_healthy.txt"),
        fixture("quorum_healthy.txt"),
        fixture("drbd_syncing.txt"),
    )
    cluster_health._apply_bolt_ha_output(result, out, "ovca1.example.com")
    assert result["pcs"]["parsed"] is True
    assert result["pcs"]["primary_node"] == "ovca1.example.com"
    assert result["pcs"]["command"] == "pcs status (via Bolt on ovca1.example.com)"
    assert "---" not in result["pcs"]["raw"]
    assert result["corosync"]["level"] == HEALTHY
    assert "$ corosync-quorumtool -s" in result["corosync"]["raw"]
    assert result["drbd"]["level"] == DEGRADED
    assert result["level"] == DEGRADED


def test_apply_bolt_output_legacy_two_section_script():
    result: dict = {}
    out = fixture("pcs_healthy_pcmk2.txt") + "\n---DRBD---\n" + fixture("drbd_healthy.txt")
    cluster_health._apply_bolt_ha_output(result, out, "ovca1.example.com")
    assert result.get("corosync") is None
    assert result["drbd"]["parsed"] is True
    assert result["level"] == HEALTHY


def test_probe_ha_cluster_local_commands(monkeypatch):
    outputs = {
        "pcs": fixture("pcs_degraded_pcmk2.txt"),
        "corosync-cfgtool": fixture("cfgtool_knet_disconnected.txt"),
        "corosync-quorumtool": fixture("quorum_degraded.txt"),
        "drbdadm": fixture("drbd_standalone.txt"),
    }

    def fake_which(name):
        return f"/usr/sbin/{name}" if name in outputs else None

    async def fake_run(cmd, timeout=20.0):
        tool = cmd[0].rsplit("/", 1)[-1]
        return {"cmd": " ".join(cmd), "returncode": 0, "stdout": outputs[tool], "stderr": ""}

    monkeypatch.setattr(cluster_health.shutil, "which", fake_which)
    monkeypatch.setattr(cluster_health, "_run_cmd", fake_run)
    ha = asyncio.run(cluster_health.probe_ha_cluster({}))
    assert ha["method"] == "local_pcs"
    assert ha["available"] is True
    assert ha["pcs"]["level"] == CRITICAL
    assert ha["pcs"]["vip_node"] == "ovca1.example.com"
    assert ha["corosync"]["level"] == CRITICAL
    assert ha["drbd"]["level"] == CRITICAL
    assert ha["drbd"]["returncode"] == 0
    assert ha["level"] == CRITICAL


def test_probe_ha_cluster_local_pcs_error_and_missing_tools(monkeypatch):
    def fake_which(name):
        return "/usr/sbin/pcs" if name == "pcs" else None

    async def fake_run(cmd, timeout=20.0):
        return {"cmd": " ".join(cmd), "returncode": 1, "stdout": "",
                "stderr": fixture("pcs_not_running.txt")}

    monkeypatch.setattr(cluster_health.shutil, "which", fake_which)
    monkeypatch.setattr(cluster_health, "_run_cmd", fake_run)
    ha = asyncio.run(cluster_health.probe_ha_cluster({}))
    assert ha["available"] is False
    assert "is pacemaker running" in ha["error"]
    assert ha["pcs"]["parsed"] is False
    assert "is pacemaker running" in ha["pcs"]["raw"]
    assert ha["corosync"]["parsed"] is False
    assert "not available on this host" in ha["corosync"]["error"]
    assert ha["drbd"] is None
    assert ha["level"] == UNKNOWN
