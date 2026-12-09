"""Review-gate tests for encrypted GUI backups.

Postgres is not required. The dump/restore command builder is tested with a
generated password that must stay out of argv, and a fake ``pg_dump`` /
``pg_restore`` on ``PATH`` exercises the subprocess seam. SQLite uses the
real online backup API.
"""
from __future__ import annotations

import errno
import io
import json
import logging
import os
import secrets
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.config import settings
from app.routers import backups as backups_router
from app.services import backup as backup_mod
from app.services import backup_allowlist
from app.services.backup import BackupService
from app.services.backup_format import (
    BackupCompatibilityError,
    BackupCryptoError,
    BackupError,
    BackupVerifyError,
    MemberBytes,
    age_decrypt,
    age_encrypt,
    pack_tar_zst,
    scrypt_log_n,
    unpack_tar_zst,
    zstd_compress,
)

# Runtime-generated stand-ins for key and certificate files (nothing is stored in git).
_KEY_BODY = secrets.token_hex(16).encode() + b"\n"
_CERT_BODY = secrets.token_hex(16).encode() + b"\n"


@pytest.fixture(autouse=True)
def _fast_scrypt(monkeypatch):
    monkeypatch.setenv("OPENVOX_BACKUP_SCRYPT_LOGN", "10")
    monkeypatch.setenv("OPENVOX_GUI_BACKUP_RESTART", "0")


@pytest.fixture
def tree(tmp_path, monkeypatch):
    root = tmp_path / "install"
    data = root / "data"
    (root / "config").mkdir(parents=True)
    (data / "reports").mkdir(parents=True)
    (data / "backups").mkdir()
    (root / "logs").mkdir()
    (root / "venv").mkdir()
    (root / "frontend" / "dist").mkdir(parents=True)
    passphrase = secrets.token_urlsafe(18)
    conf = root / "config" / "backup.conf"
    conf.write_text("passphrase=" + passphrase + "\n")
    conf.chmod(0o600)
    marker = secrets.token_hex(8)
    env = root / "config" / ".env"
    env.write_text("OPENVOX_GUI_SECRET_KEY=" + marker + "\n")
    cred = secrets.token_urlsafe(12)
    (root / "config" / ".credentials").write_text(cred + "\n")
    (root / "logs" / "app.log").write_text("log-line\n")
    (root / "venv" / "pyvenv.cfg").write_text("home\n")
    (root / "frontend" / "dist" / "index.js").write_text("bundle\n")
    (data / "maintenance.flag").write_text("flag")
    (data / "maintenance.json").write_text('{"enabled": false}\n')
    (data / "backups" / "old-copy").write_text("not-an-archive\n")
    (data / "reports" / "note.txt").write_text("report-body\n")
    (root / "config" / "openvox-gui.service").write_text("[Service]\nExecStart=/bin/true\n")
    cert = root / "puppet.pem"
    key = root / "puppet.key"
    cert.write_bytes(_CERT_BODY)
    key.write_bytes(_KEY_BODY)
    monkeypatch.setattr(settings, "puppet_ssl_cert", str(cert))
    monkeypatch.setattr(settings, "puppet_ssl_key", str(key))
    monkeypatch.setattr(settings, "ssl_cert_path", None)
    monkeypatch.setattr(settings, "ssl_key_path", None)
    monkeypatch.setattr(settings, "puppet_codedir", str(root / "code"))
    db = data / "openvox_gui.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, note TEXT)")
    con.execute("INSERT INTO sample (note) VALUES (?)", ("row-one",))
    con.commit()
    con.close()
    url = "sqlite+aiosqlite:///" + str(db)
    svc = BackupService(install_root=root, data_dir=data, database_url=url)
    return SimpleNamespace(
        svc=svc, root=root, data=data, db=db, passphrase=passphrase,
        marker=marker, cred=cred, env=env,
    )


def _rows(db: Path):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT note FROM sample").fetchall()
    finally:
        con.close()


def _repack(blob: bytes, passphrase: str, mutate) -> bytes:
    members = unpack_tar_zst(age_decrypt(blob, passphrase))
    manifest = json.loads(members["manifest.json"])
    mutate(manifest, members)
    members["manifest.json"] = (json.dumps(manifest, sort_keys=True) + "\n").encode()
    packed = [MemberBytes(name, data) for name, data in members.items()]
    return age_encrypt(pack_tar_zst(packed), passphrase, log_n=scrypt_log_n())


def test_round_trip_sqlite_and_exclusions(tree, monkeypatch, caplog):
    calls = []
    monkeypatch.setattr(backup_mod, "run_alembic_upgrade", lambda: calls.append("upgrade head"))
    caplog.set_level(logging.DEBUG)
    created = tree.svc.create(scope="gui", label="nightly", created_by="admin")
    manifest = tree.svc.show(created["id"])
    paths = [entry["path"] for entry in manifest["entries"]]
    assert manifest["format_version"] == 1
    assert manifest["scope"] == "gui"
    assert manifest["mode"] == "single"
    assert manifest["label"] == "nightly"
    assert manifest["created_by"] == "admin"
    assert manifest["gui_version"]
    assert any(path.endswith("config/.env") for path in paths)
    assert any(path == "db/openvox_gui.sqlite" for path in paths)
    assert any(path.endswith("reports/note.txt") for path in paths)
    assert any(path.endswith("puppet.pem") for path in paths)
    joined = "\n".join(paths)
    assert "backup.conf" not in joined
    assert ".credentials" not in joined
    assert "/venv/" not in joined and not joined.endswith("/venv")
    assert "frontend/dist" not in joined
    assert "/logs/" not in joined
    assert "maintenance" not in joined
    assert "/backups/" not in joined
    blob = tree.svc.archive_path(created["id"]).read_bytes()
    assert tree.passphrase.encode() not in blob
    plain = age_decrypt(blob, tree.passphrase)
    assert tree.passphrase.encode() not in plain
    assert tree.cred.encode() not in plain
    assert tree.passphrase not in caplog.text
    for entry in manifest["entries"]:
        assert entry["sha256"]
        assert entry["mode"]
        assert ":" in entry["owner"]

    tree.env.write_text("wiped\n")
    con = sqlite3.connect(tree.db)
    con.execute("DELETE FROM sample")
    con.commit()
    con.close()
    preview = tree.svc.restore(backup_id=created["id"], dry_run=True, created_by="admin")
    assert preview["plan"]["database"] == "sqlite"
    assert preview["confirm_token"]
    applied = tree.svc.restore(
        backup_id=created["id"],
        confirm_token=preview["confirm_token"],
        created_by="admin",
    )
    assert applied["ok"] is True
    assert applied["pre_restore_id"]
    assert tree.marker in tree.env.read_text()
    assert _rows(tree.db) == [("row-one",)]
    assert calls == ["upgrade head"]
    assert not (tree.data / "maintenance.json").exists()


def test_wrong_passphrase_touches_nothing(tree):
    created = tree.svc.create(label="once", created_by="admin")
    before_env = tree.env.read_bytes()
    before_rows = _rows(tree.db)
    before_names = sorted(p.name for p in tree.data.rglob("*"))
    conf = tree.root / "config" / "backup.conf"
    conf.write_text("passphrase=" + secrets.token_urlsafe(18) + "\n")
    conf.chmod(0o600)
    with pytest.raises(BackupCryptoError):
        tree.svc.restore(backup_id=created["id"], dry_run=False, confirm_token="nope", created_by="admin")
    assert tree.env.read_bytes() == before_env
    assert _rows(tree.db) == before_rows
    assert sorted(p.name for p in tree.data.rglob("*")) == before_names


def test_tampered_archive_fails_checksum(tree):
    created = tree.svc.create(created_by="admin")
    path = tree.svc.archive_path(created["id"])
    blob = path.read_bytes()

    def mutate(_manifest, members):
        target = next(name for name in members if name.endswith("config/.env"))
        members[target] = members[target] + b"\n"

    path.write_bytes(_repack(blob, tree.passphrase, mutate))
    with pytest.raises(BackupVerifyError, match="checksum"):
        tree.svc.verify(created["id"])


def test_newer_schema_and_other_mode_rejected(tree):
    created = tree.svc.create(created_by="admin")
    path = tree.svc.archive_path(created["id"])
    original = path.read_bytes()

    def newer(manifest, _members):
        manifest["format_version"] = 99

    path.write_bytes(_repack(original, tree.passphrase, newer))
    with pytest.raises(BackupCompatibilityError, match="newer"):
        tree.svc.verify(created["id"])

    def other_mode(manifest, _members):
        manifest["mode"] = "clustered"

    path.write_bytes(_repack(original, tree.passphrase, other_mode))
    with pytest.raises(BackupCompatibilityError, match="mode"):
        tree.svc.restore(backup_id=created["id"], dry_run=True, created_by="admin")
    assert tree.marker in tree.env.read_text()


def test_unsafe_paths_and_symlinks_rejected(tree, tmp_path):
    passphrase = tree.passphrase

    def seal_tar(items) -> bytes:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:") as tar:
            for info, payload in items:
                tar.addfile(info, io.BytesIO(payload) if payload is not None else None)
        return age_encrypt(zstd_compress(buf.getvalue()), passphrase, log_n=scrypt_log_n())

    cases = []
    traversal = tarfile.TarInfo(name="files/../../tmp/pwned")
    traversal.size = 4
    traversal.type = tarfile.REGTYPE
    cases.append((traversal, b"pwn\n"))

    absolute = tarfile.TarInfo(name="/tmp/absolute-ovbk")
    absolute.size = 4
    absolute.type = tarfile.REGTYPE
    cases.append((absolute, b"abs\n"))

    link = tarfile.TarInfo(name="files/opt/link")
    link.type = tarfile.SYMTYPE
    link.linkname = "/tmp/elsewhere"
    cases.append((link, None))

    for info, payload in cases:
        blob = seal_tar([(info, payload)])
        target = tmp_path / (secrets.token_hex(4) + ".ovbk")
        target.write_bytes(blob)
        before = tree.env.read_bytes()
        with pytest.raises(BackupVerifyError):
            tree.svc.restore(file_path=target, dry_run=True, created_by="admin")
        assert tree.env.read_bytes() == before


def test_destination_symlink_is_not_followed(tree, tmp_path):
    created = tree.svc.create(created_by="admin")
    outside = tmp_path / "outside.txt"
    outside.write_text("untouched\n")
    tree.env.unlink()
    tree.env.symlink_to(outside)
    preview = tree.svc.restore(backup_id=created["id"], dry_run=True, created_by="admin")
    with pytest.raises(BackupVerifyError, match="symlink"):
        tree.svc.restore(backup_id=created["id"], confirm_token=preview["confirm_token"], created_by="admin")
    assert outside.read_text() == "untouched\n"
    assert tree.env.is_symlink()


def test_retention_keeps_last_five(tree):
    tree.svc.set_policy(100, "nightly")
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ids = []
    for offset in range(7):
        created = tree.svc.create(
            created_by="admin",
            created_at=base + timedelta(days=offset),
            apply_retention=False,
        )
        ids.append(created["id"])
    result = tree.svc.prune(keep=5)
    remaining = [row["id"] for row in tree.svc.list_backups()]
    assert result["remaining"] == 5
    assert remaining == ids[-5:]
    assert len(list(tree.svc.system_dir.glob("*.ovbk"))) == 5


def test_passphrase_file_must_be_mode_0600(tree):
    conf = tree.root / "config" / "backup.conf"
    conf.chmod(0o644)
    with pytest.raises(BackupError, match="0600"):
        tree.svc.create(created_by="admin")


def test_estate_scope_is_scaffolded(tree):
    created = tree.svc.create(scope="estate", created_by="admin")
    manifest = tree.svc.show(created["id"])
    assert manifest["scope"] == "estate"
    assert manifest["estate"]["status"] == "scaffolded"
    paths = [entry["path"] for entry in manifest["entries"]]
    assert "estate/plan.json" in paths
    assert "estate/code-refs.json" in paths


def test_alembic_upgrade_command(monkeypatch):
    seen = {}

    def fake_run(cmd, **_kwargs):
        seen["cmd"] = cmd

        class Result:
            returncode = 0
            stderr = ""

        return Result()

    monkeypatch.setattr(backup_mod.subprocess, "run", fake_run)
    backup_mod.run_alembic_upgrade()
    assert seen["cmd"][-2:] == ["upgrade", "head"]


@pytest.fixture
def pg_bin(tmp_path, monkeypatch):
    """Only fake pg tools are visible, and the server-version preflight is stubbed."""
    bindir = tmp_path / "pgbin"
    bindir.mkdir()
    coreutils = tmp_path / "coreutils"
    coreutils.mkdir()
    for tool in ("cp", "sleep", "touch"):
        found = shutil.which(tool)
        assert found, tool
        (coreutils / tool).symlink_to(found)
    monkeypatch.setattr(backup_mod, "_PG_BIN_GLOBS", ())
    monkeypatch.delenv("OPENVOX_GUI_PG_BINDIR", raising=False)
    monkeypatch.setenv("PATH", str(bindir) + os.pathsep + str(coreutils))
    server = {"major": None}
    monkeypatch.setattr(backup_mod, "postgres_server_major", lambda _url: server["major"])

    def install(name: str, body: str, version: str | None = "17.2") -> Path:
        path = bindir / name
        head = "#!/bin/sh\n"
        if version is not None:
            head += f'if [ "$1" = "--version" ]; then echo "{name} (PostgreSQL) {version}"; exit 0; fi\n'
        path.write_text(head + body)
        path.chmod(0o755)
        return path

    return SimpleNamespace(dir=bindir, install=install, server=server)


def _pg_url(password: str) -> str:
    return "postgresql://appuser:" + password + "@db.example.com:5432/openvox_gui"


def test_postgres_password_stays_out_of_argv_and_round_trip(tree, tmp_path, monkeypatch, caplog, pg_bin):
    password = secrets.token_urlsafe(12)
    url = "postgresql+asyncpg://appuser:" + password + "@db.example.com:5432/openvox_gui"
    cmd, env = backup_mod.postgres_dump_command(url, tmp_path / "out.pgdump")
    assert "--format=custom" in cmd
    assert "--schema=public" in cmd
    assert password not in " ".join(cmd)
    assert env["PGPASSWORD"] == password
    assert env["PGHOST"] == "db.example.com"
    assert env["PGUSER"] == "appuser"
    restore_cmd, restore_env = backup_mod.postgres_restore_command(url, tmp_path / "dump")
    assert password not in " ".join(restore_cmd)
    assert restore_env["PGPASSWORD"] == password

    side = tmp_path / "pwlen"
    argv = tmp_path / "argv"
    pg_bin.install(
        "pg_dump",
        "printf '%s' \"${#PGPASSWORD}\" > " + repr(str(side)) + "\n"
        "echo \"$@\" > " + repr(str(argv)) + "\n"
        "for a in \"$@\"; do case \"$a\" in --file=*) out=\"${a#--file=}\";; esac; done\n"
        "printf 'PGDMP' > \"$out\"\n",
    )
    restored = tmp_path / "restored"
    pg_bin.install(
        "pg_restore",
        "last=\nfor a in \"$@\"; do last=\"$a\"; done\ncp \"$last\" " + repr(str(restored)) + "\n",
    )
    pg_bin.server["major"] = 17
    caplog.set_level(logging.DEBUG)
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=url.replace("+asyncpg", ""))
    monkeypatch.setattr(pg, "_postgres_advisory_lock", lambda: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(backup_mod, "run_alembic_upgrade", lambda: None)
    created = pg.create(created_by="admin", apply_retention=False)
    assert side.read_text() == str(len(password))
    assert password not in argv.read_text()
    assert "--schema=public" in argv.read_text()
    assert password not in caplog.text
    manifest = pg.show(created["id"])
    assert manifest["mode"] == "clustered"
    assert any(entry["path"] == "db/openvox_gui.pgdump" for entry in manifest["entries"])
    preview = pg.restore(backup_id=created["id"], dry_run=True, created_by="admin")
    pg.restore(backup_id=created["id"], confirm_token=preview["confirm_token"], created_by="admin")
    assert restored.read_bytes().startswith(b"PGDMP")
    assert password not in caplog.text


def test_pg_dump_missing_names_host_and_server_version(tree, pg_bin):
    pg_bin.server["major"] = 17
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=_pg_url(secrets.token_urlsafe(10)))
    with pytest.raises(BackupError) as caught:
        pg.create(created_by="admin", apply_retention=False)
    message = str(caught.value)
    assert message.startswith("pg_dump not found on ")
    assert backup_mod.socket.getfqdn() in message
    assert "postgresql client package (version 17)" in message
    assert list(pg.system_dir.glob("*.ovbk")) == []


def test_debian_wrapper_without_client_counts_as_missing(tree, pg_bin):
    # postgresql-client-common's /usr/bin/pg_dump exits 1 until postgresql-client-<N> exists.
    pg_bin.install("pg_dump", 'echo "Error: PostgreSQL version 17 is not installed" >&2\nexit 1\n', version=None)
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=_pg_url(secrets.token_urlsafe(10)))
    with pytest.raises(BackupError, match="pg_dump not found on"):
        pg.create(created_by="admin", apply_retention=False)


def test_pg_dump_older_than_server_is_refused_before_running(tree, tmp_path, pg_bin):
    ran = tmp_path / "ran"
    pg_bin.install("pg_dump", "touch " + repr(str(ran)) + "\n", version="15.4")
    pg_bin.server["major"] = 17
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=_pg_url(secrets.token_urlsafe(10)))
    with pytest.raises(BackupError) as caught:
        pg.create(created_by="admin", apply_retention=False)
    assert "pg_dump 15" in str(caught.value)
    assert "PostgreSQL 17 server" in str(caught.value)
    assert not ran.exists()


def test_newest_pg_dump_wins(tmp_path, monkeypatch, pg_bin):
    old = pg_bin.install("pg_dump", "exit 0\n", version="13.9")
    newer = tmp_path / "pgdg" / "bin"
    newer.mkdir(parents=True)
    (newer / "pg_dump").write_text('#!/bin/sh\necho "pg_dump (PostgreSQL) 17.1"\n')
    (newer / "pg_dump").chmod(0o755)
    monkeypatch.setenv("OPENVOX_GUI_PG_BINDIR", str(newer))
    binary, major = backup_mod.find_pg_tool("pg_dump")
    assert (binary, major) == (str(newer / "pg_dump"), 17)
    assert binary != str(old)


def test_pg_dump_failure_returns_scrubbed_stderr_and_exit_code(tree, monkeypatch, caplog, pg_bin):
    password = secrets.token_urlsafe(12)
    url = _pg_url(password)
    stderr = (
        'pg_dump: error: connection to server at "db.example.com" (192.0.2.10), port 5432 failed: '
        'FATAL:  password authentication failed for user "appuser"\n'
        "pg_dump: detail: tried " + url + " password=" + password + "\n"
    )
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr=stderr)

    monkeypatch.setattr(backup_mod, "find_pg_tool", lambda name, server=None: ("/usr/pgsql-17/bin/" + name, 17))
    monkeypatch.setattr(backup_mod.subprocess, "run", fake_run)
    caplog.set_level(logging.DEBUG)
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=url)
    with pytest.raises(BackupError) as caught:
        pg.create(created_by="admin", apply_retention=False)
    message = str(caught.value)
    assert message.startswith("pg_dump failed (exit 1): ")
    assert "password authentication failed" in message
    assert "OPENVOX_GUI_DATABASE_URL" in message
    assert password not in message
    assert password not in caplog.text
    assert "pg_dump failed rc=1" in caplog.text
    cmd, kwargs = calls[0]
    assert password not in " ".join(cmd)
    assert kwargs["env"]["PGPASSWORD"] == password
    assert kwargs["timeout"] == backup_mod.PG_TOOL_TIMEOUT


@pytest.mark.parametrize(
    "stderr, hint",
    [
        ("pg_dump: error: aborting because of server version mismatch", "older than the database server"),
        ('pg_dump: error: FATAL:  no pg_hba.conf entry for host "192.0.2.5"', "pg_hba.conf"),
        ("pg_dump: error: query failed: ERROR:  permission denied for schema app", "cannot read an object"),
        ("pg_dump: error: connection to server failed: Connection refused", "can reach the database host"),
    ],
)
def test_pg_dump_failure_hints(stderr, hint):
    err = backup_mod._pg_failure("pg_dump", 1, stderr, _pg_url(secrets.token_urlsafe(8)))
    assert hint in str(err)


def test_pg_dump_timeout_and_empty_output(tree, monkeypatch, pg_bin):
    pg = BackupService(install_root=tree.root, data_dir=tree.data, database_url=_pg_url(secrets.token_urlsafe(10)))
    pg_bin.install("pg_dump", "exit 0\n")
    with pytest.raises(BackupError, match="wrote no dump file"):
        pg.create(created_by="admin", apply_retention=False)
    pg_bin.install("pg_dump", "sleep 5\n")
    monkeypatch.setattr(backup_mod, "PG_TOOL_TIMEOUT", 1)
    with pytest.raises(BackupError, match="timed out"):
        pg.create(created_by="admin", apply_retention=False)


def test_libpq_env_maps_ssl_and_drops_inherited_password(monkeypatch):
    monkeypatch.setenv("PGPASSWORD", secrets.token_urlsafe(8))
    env = backup_mod._libpq_env("postgresql+asyncpg://appuser@db.example.com/openvox_gui?ssl=require")
    assert env["PGSSLMODE"] == "require"
    assert "PGPASSWORD" not in env
    assert env["PGDATABASE"] == "openvox_gui"
    env = backup_mod._libpq_env(
        "postgresql://appuser@db.example.com:6543/openvox_gui"
        "?sslmode=verify-full&sslrootcert=/etc/pki/pg-ca.pem"
    )
    assert env["PGSSLMODE"] == "verify-full"
    assert env["PGSSLROOTCERT"] == "/etc/pki/pg-ca.pem"
    assert env["PGPORT"] == "6543"


def test_sqlite_backup_never_looks_for_pg_tools(tree, monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("SQLite installs must not need pg_dump")

    monkeypatch.setattr(backup_mod, "find_pg_tool", boom)
    monkeypatch.setattr(backup_mod, "postgres_server_major", boom)
    created = tree.svc.create(scope="gui", label="sqlite", created_by="admin")
    assert created["mode"] == "single"


def test_cluster_lock_blocks_a_second_restore(tree):
    tree.svc._ensure_dir()
    lock_path = tree.svc.system_dir / "restore.lock"
    proc = subprocess.Popen(
        [sys.executable, "-c", "import fcntl,time; f=open(r'%s','a+'); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(30)" % lock_path]
    )
    try:
        deadline = time.time() + 5
        while time.time() < deadline:
            try:
                held = lock_path.exists() and lock_path.stat().st_size >= 0
            except OSError:
                held = False
            if held:
                # Give the child a moment to take the lock.
                time.sleep(0.2)
                break
            time.sleep(0.05)
        with pytest.raises(BackupError, match="lock"):
            with tree.svc._restore_lock():
                pass
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_advisory_lock_reports_the_other_console(tree, monkeypatch, caplog):
    password = secrets.token_urlsafe(10)
    tree.svc.database_url = "postgresql://appuser:" + password + "@db.example.com/openvox_gui"
    seen = {}

    class Cursor:
        def execute(self, sql, args):
            seen["sql"] = sql
            seen["args"] = args

        def fetchone(self):
            return (False,)

    class Conn:
        def cursor(self):
            return Cursor()

        def close(self):
            seen["closed"] = True

    class FakePsycopg:
        @staticmethod
        def connect(**kwargs):
            seen["keys"] = sorted(kwargs)
            return Conn()

    monkeypatch.setitem(sys.modules, "psycopg2", FakePsycopg())
    caplog.set_level(logging.DEBUG)
    with pytest.raises(BackupError, match="another console"):
        tree.svc._postgres_advisory_lock()
    assert "pg_try_advisory_lock" in seen["sql"]
    assert password not in seen["sql"]
    assert password not in caplog.text
    assert seen["closed"] is True


def _api_app(role):
    app = FastAPI()

    @app.middleware("http")
    async def fake_auth(request: Request, call_next):
        request.state.user = {"user_id": "tester", "role": role["role"], "token_type": "service"}
        return await call_next(request)

    app.include_router(backups_router.router)
    return app


@pytest.fixture
def api(tree, monkeypatch):
    monkeypatch.setattr(backups_router, "build_service", lambda: tree.svc)
    monkeypatch.setattr(backup_mod, "run_alembic_upgrade", lambda: None)
    role = {"role": "admin"}
    with TestClient(_api_app(role)) as client:
        client.role = role
        client.tree = tree
        yield client


def test_api_rbac_reauth_and_restore(api):
    denied = api
    denied.role["role"] = "viewer"
    assert denied.get("/api/v1/backups").status_code == 403
    denied.role["role"] = "admin"
    created = api.post("/api/v1/backups", json={"scope": "gui", "label": "from-api"})
    assert created.status_code == 200, created.text
    backup_id = created.json()["id"]
    assert api.get(f"/api/v1/backups/{backup_id}/download").status_code == 401
    password = secrets.token_urlsafe(8)
    downloaded = api.get(
        f"/api/v1/backups/{backup_id}/download",
        headers={"X-OpenVox-Reauth": password},
    )
    assert downloaded.status_code == 200
    assert downloaded.content[:20] == b"age-encryption.org/v1"[:20] or downloaded.content.startswith(b"age-encryption.org/v1")
    listed = api.get("/api/v1/backups")
    assert listed.status_code == 200
    assert any(row["id"] == backup_id for row in listed.json()["backups"])
    missing = api.post(f"/api/v1/backups/{backup_id}/restore", json={"dry_run": False}, headers={"X-OpenVox-Reauth": password})
    assert missing.status_code == 400
    preview = api.post(
        f"/api/v1/backups/{backup_id}/restore",
        json={"dry_run": True},
        headers={"X-OpenVox-Reauth": password},
    )
    assert preview.status_code == 200, preview.text
    token = preview.json()["confirm_token"]
    applied = api.post(
        f"/api/v1/backups/{backup_id}/restore",
        json={"dry_run": False, "confirm_token": token},
        headers={"X-OpenVox-Reauth": password},
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["pre_restore_id"]
    verified = api.post(f"/api/v1/backups/{backup_id}/verify")
    assert verified.status_code == 200
    policy = api.put("/api/v1/backups/policy", json={"retention": 5, "schedule": "nightly"})
    assert policy.status_code == 200
    assert policy.json()["retention"] == 5
    removed = api.delete(f"/api/v1/backups/{backup_id}")
    assert removed.status_code == 200


def test_unreadable_paths_are_skipped_with_warnings(tree):
    """A mode 000 unit file and directory must not fail the backup."""
    blocked = tree.root / "config" / "openvox-gui.service"
    hidden = tree.data / "host_metrics"
    hidden.mkdir(parents=True, exist_ok=True)
    (hidden / "sample.json").write_text("{}\n")
    readable = tree.data / "reports" / "note.txt"
    blocked.chmod(0)
    hidden.chmod(0)
    try:
        with pytest.raises(PermissionError):
            blocked.read_bytes()
        created = tree.svc.create(scope="gui", label="partial", created_by="admin")
    finally:
        blocked.chmod(0o644)
        hidden.chmod(0o755)
    manifest = tree.svc.show(created["id"])
    paths = [entry["path"] for entry in manifest["entries"]]
    assert any(path.endswith("reports/note.txt") for path in paths)
    assert readable.read_text() == "report-body\n"
    assert not any(path.endswith("openvox-gui.service") for path in paths)
    assert not any("host_metrics" in path for path in paths)
    warnings = manifest["warnings"]
    assert any(str(blocked) in item and "PermissionError" in item for item in warnings)
    assert any(str(hidden) in item and "PermissionError" in item for item in warnings)
    assert created["warnings"] == warnings
    assert "backup.conf" not in "\n".join(paths)


def test_api_create_reports_unreadable_warning(api):
    blocked = api.tree.root / "config" / "openvox-gui.service"
    blocked.chmod(0)
    try:
        with pytest.raises(PermissionError):
            blocked.read_bytes()
        created = api.post("/api/v1/backups", json={"scope": "gui", "label": "partial"})
    finally:
        blocked.chmod(0o644)
    assert created.status_code == 200, created.text
    body = created.json()
    assert any(str(blocked) in item for item in body["warnings"])
    shown = api.get(f"/api/v1/backups/{body['id']}")
    assert shown.status_code == 200, shown.text
    paths = [entry["path"] for entry in shown.json()["entries"]]
    assert not any(path.endswith("openvox-gui.service") for path in paths)
    assert any(str(blocked) in item for item in shown.json()["warnings"])


def test_api_unexpected_exception_is_json_error(api, monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("disk exploded")

    monkeypatch.setattr(api.tree.svc, "create", boom)
    response = api.post("/api/v1/backups", json={"scope": "gui", "label": "nope"})
    assert response.status_code == 500
    assert response.json()["detail"] == {"code": "error", "message": "backup failed"}
    assert "disk exploded" not in response.text
    assert "Traceback" not in response.text


def test_archive_mode_is_owner_only(tree):
    created = tree.svc.create(created_by="admin")
    mode = stat.S_IMODE(tree.svc.archive_path(created["id"]).stat().st_mode)
    assert mode == 0o600


def test_age_cli_can_decrypt_when_present(tree):
    age = __import__("shutil").which("age")
    if not age:
        pytest.skip("age binary is not installed")
    created = tree.svc.create(created_by="admin", apply_retention=False)
    blob_path = tree.svc.archive_path(created["id"])
    # age reads the passphrase from the tty. Drive it with a pty.
    import select

    master, slave = os.openpty()
    try:
        proc = subprocess.Popen(
            [age, "-d", "-o", str(tree.data / "plain.tar.zst"), str(blob_path)],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
        )
        os.close(slave)
        slave = -1

        def pump(timeout):
            ready, _, _ = select.select([master], [], [], timeout)
            if not ready:
                return b""
            try:
                return os.read(master, 4096)
            except OSError:
                return b""

        pump(1)
        os.write(master, (tree.passphrase + "\n").encode())
        rc = proc.wait(timeout=20)
        assert rc == 0
        assert (tree.data / "plain.tar.zst").stat().st_size > 0
    finally:
        if slave >= 0:
            os.close(slave)
        os.close(master)


_REPO_HELPER = Path(__file__).resolve().parents[2] / "scripts" / "backup-root-helper.py"
_LIVE_KEY = "/etc/letsencrypt/live/host.example/privkey.pem"
_ARCHIVE_KEY = "/etc/letsencrypt/archive/host.example/privkey1.pem"


def _enable_helper(monkeypatch):
    monkeypatch.setenv("OPENVOX_GUI_BACKUP_HELPER", str(_REPO_HELPER))


def _sudo_calls(monkeypatch, handler):
    real = backup_mod.subprocess.run
    calls = []

    def spy(cmd, input=None, **kwargs):
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "sudo":
            recorded = list(cmd)
            calls.append((recorded, input))
            return handler(recorded, input)
        return real(cmd, input=input, **kwargs)

    monkeypatch.setattr(backup_mod.subprocess, "run", spy)
    return calls


def _deny_stat(monkeypatch, blocked: str):
    real = Path.stat

    def stat_proxy(self, *, follow_symlinks=True):
        if os.fspath(self) == blocked:
            raise PermissionError(errno.EACCES, "Permission denied", blocked)
        return real(self, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "stat", stat_proxy)


def _members(tree, backup_id):
    blob = tree.svc.archive_path(backup_id).read_bytes()
    return unpack_tar_zst(age_decrypt(blob, tree.passphrase)), blob


def test_permission_error_reads_allowlisted_path_via_sudo(tree, monkeypatch, caplog):
    """An unreadable Let's Encrypt live symlink is stored as the archive file."""
    body = _KEY_BODY
    _enable_helper(monkeypatch)
    _deny_stat(monkeypatch, _LIVE_KEY)
    monkeypatch.setattr(settings, "ssl_key_path", _LIVE_KEY)
    caplog.set_level(logging.DEBUG)

    def handler(cmd, stdin):
        assert cmd[:3] == ["sudo", "-n", str(_REPO_HELPER)]
        joined = "\n".join(cmd)
        assert body.decode() not in joined
        assert tree.passphrase not in joined
        assert stdin in (None, b"")
        if len(cmd) >= 5 and cmd[3] == "read" and cmd[4] == _LIVE_KEY:
            header = f"OVBK1\t0600\troot:root\t{_ARCHIVE_KEY}\n".encode()
            return subprocess.CompletedProcess(cmd, 0, stdout=header + body, stderr=b"")
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"backup-root-helper: not found\n")

    calls = _sudo_calls(monkeypatch, handler)
    created = tree.svc.create(scope="gui", label="le", created_by="admin")
    manifest = tree.svc.show(created["id"])
    paths = [entry["path"] for entry in manifest["entries"]]
    assert "files" + _ARCHIVE_KEY in paths
    assert "files" + _LIVE_KEY not in paths
    members, _blob = _members(tree, created["id"])
    assert members["files" + _ARCHIVE_KEY] == body
    assert not any(_LIVE_KEY in item for item in manifest["warnings"])
    assert body.decode() not in caplog.text
    assert tree.passphrase not in caplog.text
    assert any(cmd[3] == "read" and cmd[4] == _LIVE_KEY for cmd, _stdin in calls)


def test_hostile_helper_path_is_not_stored(tree, monkeypatch, caplog):
    marker = b"shadow-body-marker\n"
    _enable_helper(monkeypatch)
    _deny_stat(monkeypatch, _LIVE_KEY)
    monkeypatch.setattr(settings, "ssl_key_path", _LIVE_KEY)
    caplog.set_level(logging.DEBUG)

    def handler(cmd, _stdin):
        if len(cmd) >= 5 and cmd[4] == _LIVE_KEY:
            header = b"OVBK1\t0600\troot:root\t/etc/shadow\n"
            return subprocess.CompletedProcess(cmd, 0, stdout=header + marker, stderr=b"")
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"no\n")

    _sudo_calls(monkeypatch, handler)
    created = tree.svc.create(scope="gui", label="hostile", created_by="admin")
    manifest = tree.svc.show(created["id"])
    paths = [entry["path"] for entry in manifest["entries"]]
    assert "files/etc/shadow" not in paths
    assert any(_LIVE_KEY in item and "PermissionError" in item for item in manifest["warnings"])
    _members_map, blob = _members(tree, created["id"])
    assert marker not in blob
    assert marker.decode() not in caplog.text


def test_missing_helper_warns_and_does_not_sudo(tree, monkeypatch):
    monkeypatch.delenv("OPENVOX_GUI_BACKUP_HELPER", raising=False)
    _deny_stat(monkeypatch, _LIVE_KEY)
    monkeypatch.setattr(settings, "ssl_key_path", _LIVE_KEY)
    calls = _sudo_calls(monkeypatch, lambda cmd, stdin: subprocess.CompletedProcess(cmd, 0))
    created = tree.svc.create(scope="gui", label="no-helper", created_by="admin")
    manifest = tree.svc.show(created["id"])
    paths = [entry["path"] for entry in manifest["entries"]]
    assert "files" + _LIVE_KEY not in paths
    assert "files" + _ARCHIVE_KEY not in paths
    assert any(_LIVE_KEY in item and "PermissionError" in item for item in manifest["warnings"])
    assert calls == []


def test_sudo_failure_warns(tree, monkeypatch):
    _enable_helper(monkeypatch)
    _deny_stat(monkeypatch, _LIVE_KEY)
    monkeypatch.setattr(settings, "ssl_key_path", _LIVE_KEY)

    def handler(cmd, _stdin):
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"sudo: a password is required\n")

    _sudo_calls(monkeypatch, handler)
    created = tree.svc.create(scope="gui", label="sudo-no", created_by="admin")
    manifest = tree.svc.show(created["id"])
    assert any(_LIVE_KEY in item and "PermissionError" in item for item in manifest["warnings"])
    assert "files" + _ARCHIVE_KEY not in [entry["path"] for entry in manifest["entries"]]


def test_directory_listing_permission_uses_helper(tree, monkeypatch, tmp_path):
    secret_dir = tmp_path / "openvox-dropin"
    secret_dir.mkdir()
    (secret_dir / "unit.conf").write_text("unit-body\n")
    _enable_helper(monkeypatch)
    original = backup_mod.path_is_allowlisted

    def allow(path):
        text = os.fspath(path)
        if text == os.fspath(secret_dir) or text.startswith(os.fspath(secret_dir) + os.sep):
            return True
        return original(path)

    monkeypatch.setattr(backup_mod, "path_is_allowlisted", allow)
    real_paths = tree.svc._gui_paths
    monkeypatch.setattr(tree.svc, "_gui_paths", lambda: real_paths() + [secret_dir])
    real_scandir = os.scandir

    def flaky(path, *args, **kwargs):
        if not isinstance(path, int) and os.fspath(path) == os.fspath(secret_dir):
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(secret_dir))
        return real_scandir(path, *args, **kwargs)

    monkeypatch.setattr(os, "scandir", flaky)

    def handler(cmd, _stdin):
        if len(cmd) >= 5 and cmd[4] == os.fspath(secret_dir) and cmd[3] == "read":
            return subprocess.CompletedProcess(
                cmd, backup_allowlist.EXIT_IS_DIR, stdout=b"", stderr=b"backup-root-helper: path is a directory\n"
            )
        if len(cmd) >= 5 and cmd[4] == os.fspath(secret_dir) and cmd[3] == "list":
            return subprocess.CompletedProcess(cmd, 0, stdout=b'["unit.conf"]\n', stderr=b"")
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"no\n")

    calls = _sudo_calls(monkeypatch, handler)
    created = tree.svc.create(scope="gui", label="dir", created_by="admin")
    members, _blob = _members(tree, created["id"])
    member = "files" + secret_dir.as_posix() + "/unit.conf"
    assert members[member] == b"unit-body\n"
    assert any(cmd[3] == "list" for cmd, _stdin in calls)


def test_readable_le_symlink_is_stored_without_sudo(tree, monkeypatch, tmp_path):
    archive = tmp_path / "privkey1.pem"
    archive.write_bytes(_KEY_BODY)
    link = tmp_path / "privkey.pem"
    link.symlink_to(archive)
    monkeypatch.delenv("OPENVOX_GUI_BACKUP_HELPER", raising=False)
    real_target = backup_allowlist.le_archive_target

    def fake(path, root=Path("/")):
        if os.fspath(path) == os.fspath(link):
            return os.fspath(archive)
        return real_target(path, root)

    monkeypatch.setattr(backup_allowlist, "le_archive_target", fake)
    original = backup_mod.path_is_allowlisted

    def allow(path):
        if os.fspath(path) == os.fspath(archive):
            return True
        return original(path)

    monkeypatch.setattr(backup_mod, "path_is_allowlisted", allow)
    monkeypatch.setattr(settings, "ssl_key_path", str(link))
    calls = _sudo_calls(monkeypatch, lambda cmd, stdin: subprocess.CompletedProcess(cmd, 1))
    created = tree.svc.create(scope="gui", label="readable-le", created_by="admin")
    members, _blob = _members(tree, created["id"])
    assert members["files" + archive.as_posix()] == _KEY_BODY
    assert "files" + link.as_posix() not in members
    assert calls == []


def test_unreadable_helper_script_still_allowlists_and_uses_sudo(tree, monkeypatch, caplog):
    """The 0750 helper is unreadable, and backup still calls it with sudo -n.

    ``path_is_allowlisted`` used to import ``scripts/backup-root-helper.py``.
    That open raises PermissionError for the service user. The allowlist
    check and the sudo invocation must both succeed while the open fails.
    """
    import _io
    import builtins
    import io

    body = _KEY_BODY
    helper = _REPO_HELPER
    previous = stat.S_IMODE(helper.stat().st_mode)
    os.chmod(helper, 0)
    real_open_code = _io.open_code
    real_io_open = io.open
    real_builtin_open = builtins.open

    def _blocked(file) -> bool:
        try:
            text = os.fspath(file)
        except TypeError:
            return False
        return os.path.basename(text) == helper.name

    def guarded_open_code(path):
        if _blocked(path):
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))
        return real_open_code(path)

    def guarded_io_open(file, *args, **kwargs):
        if _blocked(file):
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(file))
        return real_io_open(file, *args, **kwargs)

    def guarded_builtin_open(file, *args, **kwargs):
        if _blocked(file):
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(file))
        return real_builtin_open(file, *args, **kwargs)

    monkeypatch.setattr(_io, "open_code", guarded_open_code)
    monkeypatch.setattr(io, "open", guarded_io_open)
    monkeypatch.setattr(builtins, "open", guarded_builtin_open)
    try:
        with pytest.raises(PermissionError):
            helper.read_bytes()
        assert stat.S_IMODE(helper.stat().st_mode) == 0
        assert backup_mod.path_is_allowlisted(_LIVE_KEY)
        assert backup_mod.path_is_allowlisted(_ARCHIVE_KEY)
        assert not backup_mod.path_is_allowlisted("/etc/shadow")
        assert not backup_mod.path_is_allowlisted("/etc/sudoers")
        assert not backup_mod.path_is_allowlisted("/root/.ssh/id_rsa")

        _enable_helper(monkeypatch)
        _deny_stat(monkeypatch, _LIVE_KEY)
        monkeypatch.setattr(settings, "ssl_key_path", _LIVE_KEY)
        caplog.set_level(logging.DEBUG)

        def handler(cmd, stdin):
            assert cmd[:3] == ["sudo", "-n", str(helper)]
            assert stat.S_IMODE(Path(cmd[2]).stat().st_mode) == 0
            joined = "\n".join(cmd)
            assert body.decode() not in joined
            assert tree.passphrase not in joined
            assert stdin in (None, b"")
            if len(cmd) >= 5 and cmd[3] == "read" and cmd[4] == _LIVE_KEY:
                header = f"OVBK1\t0600\troot:root\t{_ARCHIVE_KEY}\n".encode()
                return subprocess.CompletedProcess(cmd, 0, stdout=header + body, stderr=b"")
            return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"backup-root-helper: not found\n")

        calls = _sudo_calls(monkeypatch, handler)
        created = tree.svc.create(scope="gui", label="unreadable-helper", created_by="admin")
        manifest = tree.svc.show(created["id"])
        paths = [entry["path"] for entry in manifest["entries"]]
        assert "files" + _ARCHIVE_KEY in paths
        assert "files" + _LIVE_KEY not in paths
        members, _blob = _members(tree, created["id"])
        assert members["files" + _ARCHIVE_KEY] == body
        assert not any(_LIVE_KEY in item for item in manifest["warnings"])
        assert body.decode() not in caplog.text
        assert tree.passphrase not in caplog.text
        assert any(cmd[3] == "read" and cmd[4] == _LIVE_KEY for cmd, _stdin in calls)
    finally:
        os.chmod(helper, previous)


def test_unreadable_install_file_does_not_sudo(tree, monkeypatch):
    monkeypatch.delenv("OPENVOX_GUI_BACKUP_HELPER", raising=False)
    blocked = tree.root / "config" / "openvox-gui.service"
    _deny_stat(monkeypatch, os.fspath(blocked))
    calls = _sudo_calls(monkeypatch, lambda cmd, stdin: subprocess.CompletedProcess(cmd, 0))
    created = tree.svc.create(scope="gui", label="local-mode", created_by="admin")
    manifest = tree.svc.show(created["id"])
    assert any(str(blocked) in item and "PermissionError" in item for item in manifest["warnings"])
    assert not any(path.endswith("openvox-gui.service") for path in (entry["path"] for entry in manifest["entries"]))
    assert calls == []


def test_restore_permission_error_uses_helper(tree, monkeypatch, tmp_path):
    dest = tmp_path / "etc" / "puppetlabs" / "bolt" / "inventory.yaml"
    dest.parent.mkdir(parents=True)
    body = b"groups: {}\n"
    _enable_helper(monkeypatch)
    monkeypatch.setattr(backup_mod, "path_is_allowlisted", lambda _path: True)

    def deny_direct(self, target, data, mode, owner):
        raise PermissionError(errno.EACCES, "Permission denied", str(target))

    monkeypatch.setattr(BackupService, "_write_restored_file", deny_direct)

    def handler(cmd, stdin):
        assert stdin == body
        joined = "\n".join(cmd)
        assert body.decode() not in joined
        assert tree.passphrase not in joined
        assert cmd[:3] == ["sudo", "-n", str(_REPO_HELPER)]
        assert cmd[3] == "write"
        assert cmd[4] == dest.as_posix()
        assert cmd[5] == "0640"
        assert cmd[6] == "root:bolt"
        dest.write_bytes(stdin)
        os.chmod(dest, 0o640)
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    calls = _sudo_calls(monkeypatch, handler)
    member = "files" + dest.as_posix()
    tree.svc._apply_files(
        {"entries": [{"path": member, "mode": "0640", "owner": "root:bolt"}]},
        {member: body},
    )
    assert dest.read_bytes() == body
    assert stat.S_IMODE(dest.stat().st_mode) == 0o640
    assert calls


def test_restore_without_helper_raises_backup_error(tree, monkeypatch, tmp_path):
    dest = tmp_path / "etc" / "systemd" / "system" / "openvox-gui.service"
    dest.parent.mkdir(parents=True)
    body = b"[Service]\nExecStart=/bin/true\n"
    monkeypatch.delenv("OPENVOX_GUI_BACKUP_HELPER", raising=False)
    monkeypatch.setattr(backup_mod, "path_is_allowlisted", lambda _path: True)

    def deny_direct(self, target, data, mode, owner):
        raise PermissionError(errno.EACCES, "Permission denied", str(target))

    monkeypatch.setattr(BackupService, "_write_restored_file", deny_direct)
    member = "files" + dest.as_posix()
    with pytest.raises(BackupError, match="backup helper is unavailable") as caught:
        tree.svc._apply_files(
            {"entries": [{"path": member, "mode": "0644", "owner": "root:root"}]},
            {member: body},
        )
    assert not dest.exists()
    assert body.decode() not in str(caught.value)
    assert tree.passphrase not in str(caught.value)


def test_restore_sudo_failure_raises_backup_error(tree, monkeypatch, tmp_path):
    dest = tmp_path / "etc" / "puppetlabs" / "puppet" / "puppet.conf"
    dest.parent.mkdir(parents=True)
    body = b"server = example\n"
    _enable_helper(monkeypatch)
    monkeypatch.setattr(backup_mod, "path_is_allowlisted", lambda _path: True)

    def deny_direct(self, target, data, mode, owner):
        raise PermissionError(errno.EACCES, "Permission denied", str(target))

    monkeypatch.setattr(BackupService, "_write_restored_file", deny_direct)

    def handler(cmd, _stdin):
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"sudo: a password is required\n")

    _sudo_calls(monkeypatch, handler)
    member = "files" + dest.as_posix()
    with pytest.raises(BackupError, match="backup helper is unavailable"):
        tree.svc._apply_files(
            {"entries": [{"path": member, "mode": "0644", "owner": "root:root"}]},
            {member: body},
        )
    assert not dest.exists()


def test_restore_of_writable_file_does_not_sudo(tree, monkeypatch):
    monkeypatch.delenv("OPENVOX_GUI_BACKUP_HELPER", raising=False)
    body = b"OPENVOX_GUI_SECRET_KEY=restored\n"
    calls = _sudo_calls(monkeypatch, lambda cmd, stdin: subprocess.CompletedProcess(cmd, 0))
    member = "files" + tree.env.as_posix()
    tree.svc._apply_files(
        {"entries": [{"path": member, "mode": "0600", "owner": "0:0"}]},
        {member: body},
    )
    assert tree.env.read_bytes() == body
    assert calls == []
