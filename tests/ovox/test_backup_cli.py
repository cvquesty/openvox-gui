"""ovox backup / ovox restore exit codes and JSON output."""
from __future__ import annotations

import json
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ovox"))
sys.path.insert(0, str(ROOT / "backend"))

from ovox.client import OvoxAPIError  # noqa: E402
from ovox.main import cli  # noqa: E402
from app.config import settings  # noqa: E402
from app.services.backup import BackupService  # noqa: E402
from app.services.backup_format import (  # noqa: E402
    MemberBytes,
    age_decrypt,
    age_encrypt,
    pack_tar_zst,
    scrypt_log_n,
    unpack_tar_zst,
)

runner = CliRunner()


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setenv("OPENVOX_BACKUP_SCRYPT_LOGN", "10")
    monkeypatch.setenv("OPENVOX_GUI_BACKUP_RESTART", "0")


@pytest.fixture
def archive(tmp_path, monkeypatch):
    root = tmp_path / "install"
    data = root / "data"
    (root / "config").mkdir(parents=True)
    (data / "reports").mkdir(parents=True)
    passphrase = secrets.token_urlsafe(16)
    conf = root / "config" / "backup.conf"
    conf.write_text("passphrase=" + passphrase + "\n")
    conf.chmod(0o600)
    (root / "config" / ".env").write_text("MARKER=present\n")
    db = data / "openvox_gui.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, note TEXT)")
    con.execute("INSERT INTO sample (note) VALUES ('row-one')")
    con.commit()
    con.close()
    monkeypatch.setattr(settings, "data_dir", str(data))
    monkeypatch.setattr(settings, "database_url", "sqlite+aiosqlite:///" + str(db))
    monkeypatch.setattr(settings, "puppet_ssl_cert", "")
    monkeypatch.setattr(settings, "puppet_ssl_key", "")
    monkeypatch.setattr(settings, "ssl_cert_path", None)
    monkeypatch.setattr(settings, "ssl_key_path", None)
    monkeypatch.setenv("OPENVOX_GUI_ROOT", str(root))
    svc = BackupService(install_root=root, data_dir=data, database_url="sqlite+aiosqlite:///" + str(db))
    created = svc.create(created_by="admin", created_at=datetime(2026, 1, 2, tzinfo=timezone.utc), apply_retention=False)
    path = svc.archive_path(created["id"])
    return {"svc": svc, "path": path, "passphrase": passphrase, "id": created["id"], "root": root}


def _repack(path: Path, passphrase: str, mutate) -> None:
    members = unpack_tar_zst(age_decrypt(path.read_bytes(), passphrase))
    manifest = json.loads(members["manifest.json"])
    mutate(manifest, members)
    members["manifest.json"] = (json.dumps(manifest) + "\n").encode()
    packed = [MemberBytes(name, data) for name, data in members.items()]
    path.write_bytes(age_encrypt(pack_tar_zst(packed), passphrase, log_n=scrypt_log_n()))


def test_verify_json_ok(archive):
    result = runner.invoke(cli, ["backup", "verify", str(archive["path"]), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert archive["passphrase"] not in result.stdout


def test_verify_tampered_exits_2(archive):
    def mutate(_manifest, members):
        target = next(name for name in members if name.endswith(".env"))
        members[target] = b"changed\n"

    _repack(archive["path"], archive["passphrase"], mutate)
    result = runner.invoke(cli, ["backup", "verify", str(archive["path"]), "--json"])
    assert result.exit_code == 2, result.output
    assert json.loads(result.stdout)["exit_code"] == 2


def test_verify_wrong_passphrase_exits_2(archive):
    conf = archive["root"] / "config" / "backup.conf"
    conf.write_text("passphrase=" + secrets.token_urlsafe(16) + "\n")
    conf.chmod(0o600)
    result = runner.invoke(cli, ["backup", "verify", str(archive["path"]), "--json"])
    assert result.exit_code == 2, result.output


def test_restore_wrong_passphrase_exits_1(archive):
    conf = archive["root"] / "config" / "backup.conf"
    conf.write_text("passphrase=" + secrets.token_urlsafe(16) + "\n")
    conf.chmod(0o600)
    result = runner.invoke(cli, ["restore", str(archive["path"]), "--json"])
    assert result.exit_code == 1, result.output


def test_restore_other_mode_exits_3(archive):
    def mutate(manifest, _members):
        manifest["mode"] = "clustered"

    _repack(archive["path"], archive["passphrase"], mutate)
    result = runner.invoke(cli, ["restore", str(archive["path"]), "--dry-run", "--json"])
    assert result.exit_code == 3, result.output
    body = json.loads(result.stdout)
    assert body["exit_code"] == 3


def test_online_list_and_create_json(monkeypatch):
    from unittest.mock import MagicMock, patch

    client = MagicMock()
    client.get.return_value = {"backups": [], "policy": {"retention": 5, "schedule": "nightly"}}
    client.post.return_value = {"id": "20260102T000000Z-gui-host", "scope": "gui", "mode": "single"}
    with patch("ovox.commands.backup.get_client", return_value=client):
        listed = runner.invoke(cli, ["backup", "list", "--json"])
        created = runner.invoke(cli, ["backup", "create", "--scope", "gui", "--label", "nightly", "--json"])
    assert listed.exit_code == 0, listed.output
    assert json.loads(listed.stdout)["policy"]["retention"] == 5
    assert created.exit_code == 0, created.output
    assert "20260102T000000Z-gui-host" in created.stdout


def test_online_verify_and_restore_exit_codes(monkeypatch):
    from unittest.mock import MagicMock, patch

    password = secrets.token_urlsafe(8)
    monkeypatch.setenv("OPENVOX_REAUTH", password)
    client = MagicMock()

    def post(path, **kwargs):
        if path.endswith("/verify"):
            raise OvoxAPIError(400, "bad", {"code": "verify_failed", "message": "archive checksum mismatch"})
        raise OvoxAPIError(409, "bad", {"code": "mode_mismatch", "message": "backup mode clustered does not match"})

    client.post.side_effect = post
    with patch("ovox.commands.backup.get_client", return_value=client):
        verified = runner.invoke(cli, ["backup", "verify", "20260102T000000Z-gui-host", "--json"])
        restored = runner.invoke(cli, ["restore", "20260102T000000Z-gui-host", "--yes", "--json"])
    assert verified.exit_code == 2, verified.output
    assert restored.exit_code == 3, restored.output
    assert password not in verified.stdout
    assert password not in restored.stdout


def test_online_prune_keeps_newest_per_console():
    from unittest.mock import MagicMock, patch

    def row(day: int, node: str) -> dict:
        return {"id": f"2026010{day}T000000Z-gui-{node}", "created_at": f"2026-01-0{day}T00:00:00Z", "node": node}

    rows = [row(1, "a.example.com"), row(2, "a.example.com"), row(3, "a.example.com"), row(4, "b.example.com")]
    client = MagicMock()
    client.get.return_value = {"backups": rows, "policy": {"retention": 2, "schedule": "nightly"}}
    with patch("ovox.commands.backup.get_client", return_value=client):
        result = runner.invoke(cli, ["backup", "prune", "--keep", "2", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["removed"] == [rows[0]["id"]]
    client.delete.assert_called_once_with(f"/api/v1/backups/{rows[0]['id']}", params={"node": "a.example.com"})


def test_online_failure_exits_1():
    from unittest.mock import MagicMock, patch

    client = MagicMock()
    client.post.side_effect = OvoxAPIError(400, "bad", {"code": "error", "message": "scope must be gui or estate"})
    with patch("ovox.commands.backup.get_client", return_value=client):
        result = runner.invoke(cli, ["backup", "create", "--scope", "nope", "--json"])
    assert result.exit_code == 1, result.output
    assert json.loads(result.stdout)["ok"] is False
