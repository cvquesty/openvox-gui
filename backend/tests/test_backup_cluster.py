"""Backups behind a load-balanced VIP: two consoles, node-local archives.

Each console is an in-process FastAPI app with its own data directory.
Peer HTTP between them goes through an httpx transport that dispatches on
the console hostname, so the forwarding code runs for real.
"""
from __future__ import annotations

import contextvars
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.config import settings
from app.routers import backups as backups_router
from app.services import backup as backup_mod
from app.services import backup_cluster as cluster
from app.services.backup import BackupService

CONSOLE_A = "console-a.example.com"
CONSOLE_B = "console-b.example.com"


@pytest.fixture(autouse=True)
def _fast_scrypt(monkeypatch):
    monkeypatch.setenv("OPENVOX_BACKUP_SCRYPT_LOGN", "10")
    monkeypatch.setenv("OPENVOX_GUI_BACKUP_RESTART", "0")


def _console_service(base: Path) -> BackupService:
    root = base / "install"
    data = root / "data"
    (root / "config").mkdir(parents=True)
    (data / "reports").mkdir(parents=True)
    conf = root / "config" / "backup.conf"
    conf.write_text("passphrase=" + secrets.token_urlsafe(18) + "\n")
    conf.chmod(0o600)
    (root / "config" / ".env").write_text("OPENVOX_GUI_SECRET_KEY=" + secrets.token_hex(8) + "\n")
    db = data / "openvox_gui.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
    con.commit()
    con.close()
    return BackupService(install_root=root, data_dir=data, database_url="sqlite+aiosqlite:///" + str(db))


def _console_app(name: str, current: contextvars.ContextVar) -> FastAPI:
    app = FastAPI()

    @app.middleware("http")
    async def as_console(request: Request, call_next):
        token = current.set(name)
        try:
            request.state.user = {"user_id": "tester", "role": "admin", "token_type": "service"}
            return await call_next(request)
        finally:
            current.reset(token)

    app.include_router(backups_router.router)
    return app


@pytest.fixture
def consoles(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "puppet_ssl_cert", "")
    monkeypatch.setattr(settings, "puppet_ssl_key", "")
    monkeypatch.setattr(settings, "ssl_cert_path", None)
    monkeypatch.setattr(settings, "ssl_key_path", None)
    monkeypatch.setattr(settings, "puppet_codedir", str(tmp_path / "code"))
    monkeypatch.setattr(backup_mod, "run_alembic_upgrade", lambda: None)
    current: contextvars.ContextVar = contextvars.ContextVar("console", default=CONSOLE_A)
    services = {CONSOLE_A: _console_service(tmp_path / "a"), CONSOLE_B: _console_service(tmp_path / "b")}
    apps = {name: _console_app(name, current) for name in services}
    reachable = set(services)
    seen = []

    class ConsoleTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            host = request.url.host
            seen.append((request.method, host, request.url.path, request.headers.get(cluster.FORWARDED_HEADER)))
            if host not in reachable:
                raise httpx.ConnectError("unreachable", request=request)
            return await httpx.ASGITransport(app=apps[host]).handle_async_request(request)

    monkeypatch.setattr(
        cluster,
        "load_cluster_config",
        lambda: {"deployment_mode": "clustered", "consoles": [CONSOLE_A, CONSOLE_B], "enc_api_urls": []},
    )
    monkeypatch.setattr(cluster, "self_node", lambda: current.get())
    monkeypatch.setattr(backups_router, "build_service", lambda: services[current.get()])
    monkeypatch.setattr(
        cluster, "make_client", lambda timeout: httpx.AsyncClient(transport=ConsoleTransport(), timeout=timeout)
    )
    clients = {name: TestClient(app) for name, app in apps.items()}
    yield SimpleNamespace(clients=clients, services=services, reachable=reachable, seen=seen)
    for client in clients.values():
        client.close()


def test_backup_created_on_one_console_is_listed_through_the_other(consoles):
    """The VIP sends the create to console A and the list to console B."""
    created = consoles.clients[CONSOLE_A].post("/api/v1/backups", json={"scope": "gui", "label": "test"})
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["node"] == CONSOLE_A
    assert list(consoles.services[CONSOLE_B].system_dir.glob("*.ovbk")) == []

    listed = consoles.clients[CONSOLE_B].get("/api/v1/backups")
    assert listed.status_code == 200, listed.text
    data = listed.json()
    rows = {row["id"]: row for row in data["backups"]}
    assert body["id"] in rows
    assert rows[body["id"]]["node"] == CONSOLE_A
    assert rows[body["id"]]["label"] == "test"
    assert rows[body["id"]]["scope"] == "gui"
    assert rows[body["id"]]["size"] > 0
    assert data["clustered"] is True
    assert data["node"] == CONSOLE_B
    assert {(n["node"], n["ok"]) for n in data["nodes"]} == {(CONSOLE_A, True), (CONSOLE_B, True)}
    peer_calls = [call for call in consoles.seen if call[2] == "/api/v1/backups"]
    assert peer_calls and all(call[3] == CONSOLE_B for call in peer_calls)


def test_per_backup_actions_run_on_the_owning_console(consoles):
    created = consoles.clients[CONSOLE_A].post("/api/v1/backups", json={"scope": "gui", "label": "owned"}).json()
    backup_id = created["id"]
    via_b = consoles.clients[CONSOLE_B]

    shown = via_b.get(f"/api/v1/backups/{backup_id}", params={"node": CONSOLE_A})
    assert shown.status_code == 200, shown.text
    assert shown.json()["node"] == CONSOLE_A
    assert via_b.post(f"/api/v1/backups/{backup_id}/verify").status_code == 200

    password = secrets.token_urlsafe(8)
    downloaded = via_b.get(
        f"/api/v1/backups/{backup_id}/download",
        params={"node": CONSOLE_A},
        headers={"X-OpenVox-Reauth": password},
    )
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"age-encryption.org/v1")

    preview = via_b.post(
        f"/api/v1/backups/{backup_id}/restore",
        params={"node": CONSOLE_A},
        json={"dry_run": True},
        headers={"X-OpenVox-Reauth": password},
    )
    assert preview.status_code == 200, preview.text
    applied = via_b.post(
        f"/api/v1/backups/{backup_id}/restore",
        params={"node": CONSOLE_A},
        json={"dry_run": False, "confirm_token": preview.json()["confirm_token"]},
        headers={"X-OpenVox-Reauth": password},
    )
    assert applied.status_code == 200, applied.text
    assert list(consoles.services[CONSOLE_B].system_dir.glob("*.ovbk")) == []

    removed = via_b.delete(f"/api/v1/backups/{backup_id}", params={"node": CONSOLE_A})
    assert removed.status_code == 200, removed.text
    assert not (consoles.services[CONSOLE_A].system_dir / f"{backup_id}.ovbk").exists()


def test_unreachable_console_is_reported_not_hidden(consoles):
    consoles.clients[CONSOLE_A].post("/api/v1/backups", json={"scope": "gui", "label": "a"})
    consoles.reachable.discard(CONSOLE_B)
    created_b = consoles.services[CONSOLE_B].create(
        label="b", created_by="admin", created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )
    listed = consoles.clients[CONSOLE_A].get("/api/v1/backups").json()
    assert created_b["id"] not in {row["id"] for row in listed["backups"]}
    peer = next(node for node in listed["nodes"] if node["node"] == CONSOLE_B)
    assert peer["ok"] is False
    assert peer["error"] == "connection failed"

    missing = consoles.clients[CONSOLE_A].post(
        f"/api/v1/backups/{created_b['id']}/verify", params={"node": CONSOLE_B}
    )
    assert missing.status_code == 502
    assert missing.json()["detail"]["code"] == "peer_unreachable"


def test_forwarded_request_is_answered_locally(consoles):
    consoles.clients[CONSOLE_A].post("/api/v1/backups", json={"scope": "gui", "label": "a"})
    listed = consoles.clients[CONSOLE_B].get(
        "/api/v1/backups", headers={cluster.FORWARDED_HEADER: CONSOLE_A}
    ).json()
    assert listed["backups"] == []
    assert listed["clustered"] is False
    assert consoles.seen == []


def test_unknown_console_is_refused(consoles):
    response = consoles.clients[CONSOLE_A].get(
        "/api/v1/backups/20260102T000000Z-gui-host", params={"node": "evil.example.net"}
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "unknown_console"
    assert consoles.seen == []


def test_policy_is_applied_on_every_console(consoles):
    saved = consoles.clients[CONSOLE_B].put("/api/v1/backups/policy", json={"retention": 9, "schedule": "weekly"})
    assert saved.status_code == 200, saved.text
    assert all(node["ok"] for node in saved.json()["nodes"])
    for service in consoles.services.values():
        assert service.get_policy() == {"retention": 9, "schedule": "weekly"}


def test_peer_base_url_prefers_enc_api_urls(monkeypatch):
    monkeypatch.setattr(
        cluster,
        "load_cluster_config",
        lambda: {"deployment_mode": "clustered", "consoles": [CONSOLE_A], "enc_api_urls": [f"https://{CONSOLE_A}:8443"]},
    )
    assert cluster.peer_base_url(CONSOLE_A) == f"https://{CONSOLE_A}:8443"
    monkeypatch.setattr(settings, "ssl_enabled", False)
    assert cluster.peer_base_url(CONSOLE_B) == f"http://{CONSOLE_B}:{settings.app_port}"


def test_single_host_has_no_peers(monkeypatch):
    monkeypatch.setattr(cluster, "load_cluster_config", lambda: {"deployment_mode": "single", "consoles": [CONSOLE_A]})
    assert cluster.peer_nodes() == []


@pytest.mark.parametrize(
    "hostname, fqdn, token",
    [
        ("openvox", "openvox.site-a.example.com", "openvox.site-a.example.com"),
        ("openvox.site-b.example.com", "openvox.site-b.example.com", "openvox.site-b.example.com"),
        ("openvox", "localhost", "openvox"),
    ],
)
def test_backup_ids_use_the_fqdn(monkeypatch, hostname, fqdn, token):
    monkeypatch.setattr(backup_mod.socket, "gethostname", lambda: hostname)
    monkeypatch.setattr(backup_mod.socket, "getfqdn", lambda: fqdn)
    assert backup_mod.hostname_token() == token
    assert backup_mod._ID_RE.match(f"20260102T000000Z-gui-{token}")


def test_console_that_reaches_itself_does_not_list_twice(consoles, monkeypatch):
    created = consoles.clients[CONSOLE_A].post("/api/v1/backups", json={"scope": "gui", "label": "a"}).json()
    monkeypatch.setattr(cluster, "peer_nodes", lambda: [CONSOLE_A])
    listed = consoles.clients[CONSOLE_A].get("/api/v1/backups").json()
    assert [row["id"] for row in listed["backups"]] == [created["id"]]


def test_console_name_setting_wins(monkeypatch):
    monkeypatch.setattr(
        cluster, "load_cluster_config", lambda: {"deployment_mode": "clustered", "consoles": [CONSOLE_A, CONSOLE_B]}
    )
    monkeypatch.setattr(cluster, "_local_names", lambda: ["build-host.internal"])
    monkeypatch.setattr(settings, "console_name", CONSOLE_B.upper())
    assert cluster.self_node() == CONSOLE_B
    assert cluster.peer_nodes() == [CONSOLE_A]


def test_self_node_matches_consoles_by_fqdn_or_unique_short_name(monkeypatch):
    monkeypatch.setattr(
        cluster, "load_cluster_config", lambda: {"deployment_mode": "clustered", "consoles": [CONSOLE_A, CONSOLE_B]}
    )
    monkeypatch.setattr(cluster, "_local_names", lambda: [CONSOLE_B])
    assert cluster.self_node() == CONSOLE_B
    assert cluster.peer_nodes() == [CONSOLE_A]
    monkeypatch.setattr(cluster, "_local_names", lambda: ["console-a"])
    assert cluster.self_node() == CONSOLE_A
