"""OpenVox GUI backup service.

One service backs ``/api/v1/backups`` and the offline ``ovox`` path.
Archives are age-encrypted ``tar.zst`` files under ``data/backups/system/``.
The passphrase is read from ``config/backup.conf`` (mode 0600) and is never
written into the archive, the app database, or a log line.
"""
from __future__ import annotations

import errno
import fcntl
import functools
import json
import logging
import os
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from sqlalchemy.engine.url import make_url

try:
    import psycopg2
except ImportError:  # the offline ovox path can run without the GUI venv extras
    psycopg2 = None

from .. import __version__
from .backup_format import (
    FORMAT_VERSION,
    BackupCompatibilityError,
    BackupCryptoError,
    BackupError,
    BackupVerifyError,
    age_decrypt,
    age_encrypt,
    assert_safe_destination,
    destination_for_member,
    file_mode_owner,
    pack_tar_zst,
    scrypt_log_n,
    sha256_hex,
    unpack_tar_zst,
    validate_member_name,
    MemberBytes,
)

logger = logging.getLogger("openvox_gui.backup")

_ID_RE = re.compile(r"^[0-9]{8}T[0-9]{6}Z-(?:gui|estate)-[A-Za-z0-9._-]+$")
_HOST_RE = re.compile(r"[^A-Za-z0-9._-]")
_SCHEDULE_RE = re.compile(r"^[A-Za-z0-9*:,./_ +-]{1,64}$")
DEFAULT_RETENTION = 5
CONFIRM_TTL_SECONDS = 900
_ADVISORY_LOCK_KEY = 0x4F56424B  # stable key for pg_try_advisory_lock

PG_APP_SCHEMA = "public"
PG_TOOL_TIMEOUT = 1800
_PG_BIN_GLOBS = ("usr/lib/postgresql/*/bin", "usr/pgsql-*/bin")
_PG_VERSION_RE = re.compile(r"\(PostgreSQL\)\s+(\d+)")
_SSLMODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")
_LIBPQ_QUERY_ENV = {
    "sslrootcert": "PGSSLROOTCERT",
    "sslcert": "PGSSLCERT",
    "sslkey": "PGSSLKEY",
    "sslcrl": "PGSSLCRL",
    "target_session_attrs": "PGTARGETSESSIONATTRS",
    "application_name": "PGAPPNAME",
}
_CRED_URL_RE = re.compile(r"(postgres(?:ql)?(?:\+\w+)?://)[^@\s/]*@", re.IGNORECASE)
_PASSWORD_KV_RE = re.compile(r"(password\s*=\s*)\S+", re.IGNORECASE)

# Tier 2 local paths. Remote hosts are recorded, not contacted.
_ESTATE_LOCAL = {
    "ca": [Path("/etc/puppetlabs/puppetserver/ca")],
    "server": [
        Path("/etc/puppetlabs/puppet/puppet.conf"),
        Path("/etc/puppetlabs/puppet/hiera.yaml"),
        Path("/etc/puppetlabs/puppet/custom_trusted_oid_mapping.yaml"),
        Path("/etc/puppetlabs/puppetserver/conf.d"),
        Path("/etc/puppetlabs/r10k/r10k.yaml"),
    ],
    "puppetdb": [Path("/etc/puppetlabs/puppetdb/conf.d")],
}

_SYSTEMD_UNITS = (
    "openvox-gui.service",
    "openvox-gui-fleet-health.service",
    "openvox-gui-fleet-health.timer",
    "openvox-repo-sync.service",
    "openvox-repo-sync.timer",
)
_PKG_CONF = "openvox-pkgs-webserver.conf"
_BOLT_FILES = (
    "inventory.yaml",
    "bolt-project.yaml",
    "openvox-gui-estate.yaml",
    "id_bolt",
    ".bolt_token",
)


def hostname_token() -> str:
    """Host part of a backup id. The full FQDN: clustered consoles often
    share a first label (openvox.site-a…, openvox.site-b…) and run the
    nightly create at the same minute."""
    raw = socket.gethostname()
    if "." not in raw:
        try:
            fqdn = socket.getfqdn()
        except OSError:
            fqdn = ""
        if "." in fqdn and fqdn.split(".")[0] == raw.split(".")[0]:
            raw = fqdn
    cleaned = _HOST_RE.sub("", raw.lower()).strip(".") or "localhost"
    return cleaned[:120]


def sqlite_path(database_url: str) -> Optional[Path]:
    try:
        url = make_url(database_url)
    except Exception:
        return None
    if not url.drivername.startswith("sqlite"):
        return None
    if not url.database or url.database == ":memory:":
        return None
    return Path(url.database)


def uses_postgres(database_url: str) -> bool:
    try:
        return make_url(database_url).drivername.startswith("postgres")
    except Exception:
        return database_url.startswith("postgres")


def _pg_tool_dirs() -> List[Path]:
    """Versioned client directories: Debian/Ubuntu and PGDG RPM layouts."""
    dirs: List[Path] = []
    override = os.environ.get("OPENVOX_GUI_PG_BINDIR", "").strip()
    if override:
        dirs.append(Path(override))
    for pattern in _PG_BIN_GLOBS:
        dirs.extend(sorted(Path("/").glob(pattern)))
    return dirs


def pg_tool_major(binary: str) -> Optional[int]:
    """Major version from ``<tool> --version``, or None when it cannot run."""
    try:
        proc = subprocess.run(
            [binary, "--version"], capture_output=True, text=True, check=False, timeout=15
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = _PG_VERSION_RE.search(proc.stdout or "")
    return int(match.group(1)) if match else None


def pg_client_missing_message(name: str, server_major: Optional[int]) -> str:
    version = f"version {server_major}" if server_major else "matching the database server version"
    return (
        f"{name} not found on {socket.getfqdn()}; install the postgresql client package "
        f"({version}), or run scripts/ensure-pg-client.sh on this console"
    )


def find_pg_tool(name: str, server_major: Optional[int] = None) -> Tuple[str, int]:
    """Newest working ``pg_dump`` / ``pg_restore`` on this host and its major version.

    A systemd service only has the default PATH, and PGDG installs to
    ``/usr/pgsql-<N>/bin``. pg_dump refuses to dump a newer server, so the
    newest client wins. A binary that cannot report its version does not
    count: on Debian and Ubuntu ``/usr/bin/pg_dump`` is the
    postgresql-client-common wrapper, which exits non-zero when no
    ``postgresql-client-<N>`` package is installed.
    """
    candidates: List[str] = []
    for directory in _pg_tool_dirs():
        path = directory / name
        if path.is_file() and os.access(path, os.X_OK):
            candidates.append(str(path))
    on_path = shutil.which(name)
    if on_path:
        candidates.append(on_path)
    best: Optional[Tuple[str, int]] = None
    for candidate in dict.fromkeys(candidates):
        major = pg_tool_major(candidate)
        if major is not None and (best is None or major > best[1]):
            best = (candidate, major)
    if best is None:
        if candidates:
            logger.error("backup %s candidates did not run: %s", name, ", ".join(candidates))
        raise BackupError(pg_client_missing_message(name, server_major))
    return best


def _libpq_env(database_url: str) -> Dict[str, str]:
    """libpq environment for the database URL. The password goes only in ``PGPASSWORD``."""
    url = make_url(database_url)
    env = os.environ.copy()
    for key in ("PGPASSWORD", "PGSERVICE", "PGDATABASE", "PGHOST", "PGPORT", "PGUSER", "PGSSLMODE"):
        env.pop(key, None)
    if url.host:
        env["PGHOST"] = url.host
    if url.port:
        env["PGPORT"] = str(url.port)
    if url.username:
        env["PGUSER"] = url.username
    env["PGDATABASE"] = url.database or "openvox_gui"
    if url.password:
        env["PGPASSWORD"] = str(url.password)
    env.setdefault("PGCONNECT_TIMEOUT", "15")
    query = {key.lower(): value for key, value in url.query.items()}
    ssl = query.get("sslmode") or query.get("ssl")
    if isinstance(ssl, (list, tuple)):
        ssl = ssl[-1] if ssl else None
    if ssl:
        mode = str(ssl).strip().lower()
        mode = {"true": "require", "1": "require", "false": "disable", "0": "disable"}.get(mode, mode)
        if mode in _SSLMODES:
            env["PGSSLMODE"] = mode
    for key, var in _LIBPQ_QUERY_ENV.items():
        value = query.get(key)
        if isinstance(value, (list, tuple)):
            value = value[-1] if value else None
        if value:
            env[var] = str(value)
    return env


def postgres_dump_command(
    database_url: str, dest: Path, binary: str = "pg_dump"
) -> Tuple[List[str], Dict[str, str]]:
    """pg_dump argv and env. The password is only placed in ``PGPASSWORD``.

    Only the application schema is dumped. Replication extensions such as
    Spock keep their catalogs in their own schema, owned by a superuser the
    GUI role cannot read, and they describe one node, not the GUI.
    """
    env = _libpq_env(database_url)
    cmd = [
        binary,
        "--format=custom",
        "--no-password",
        f"--schema={PG_APP_SCHEMA}",
        f"--file={dest}",
        f"--dbname={env['PGDATABASE']}",
    ]
    return cmd, env


def postgres_restore_command(
    database_url: str, dump_path: Path, binary: str = "pg_restore"
) -> Tuple[List[str], Dict[str, str]]:
    env = _libpq_env(database_url)
    cmd = [
        binary,
        "--no-password",
        "--clean",
        "--if-exists",
        f"--dbname={env['PGDATABASE']}",
        str(dump_path),
    ]
    return cmd, env


def postgres_server_major(database_url: str) -> Optional[int]:
    """Server major version, or None when the preflight cannot connect.

    A failed preflight is not fatal: pg_dump then reports the real
    connection error.
    """
    if psycopg2 is None:
        return None
    env = _libpq_env(database_url)
    kwargs = {
        "host": env.get("PGHOST"),
        "port": env.get("PGPORT"),
        "user": env.get("PGUSER"),
        "password": env.get("PGPASSWORD"),
        "dbname": env.get("PGDATABASE"),
        "sslmode": env.get("PGSSLMODE"),
        "sslrootcert": env.get("PGSSLROOTCERT"),
        "sslcert": env.get("PGSSLCERT"),
        "sslkey": env.get("PGSSLKEY"),
        "connect_timeout": env.get("PGCONNECT_TIMEOUT"),
    }
    try:
        conn = psycopg2.connect(**{key: value for key, value in kwargs.items() if value})
    except Exception as exc:
        logger.warning("backup preflight could not connect to Postgres: %s", type(exc).__name__)
        return None
    try:
        return int(conn.server_version) // 10000
    finally:
        conn.close()


def scrub_pg_output(text: str, database_url: str) -> str:
    """Tool output safe for logs and the UI: no password, no credential URL."""
    out = text or ""
    try:
        password = make_url(database_url).password
    except Exception:
        password = None
    if password:
        out = out.replace(str(password), "***")
    out = _CRED_URL_RE.sub(r"\1***@", out)
    out = _PASSWORD_KV_RE.sub(r"\1***", out)
    return out


def _pg_error_summary(stderr: str) -> str:
    lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
    errors = [line for line in lines if "error" in line.lower() or "fatal" in line.lower()]
    picked = errors[-3:] if errors else lines[-3:]
    text = " | ".join(picked)
    return text[:600]


def _pg_hint(stderr: str, tool: str) -> str:
    text = (stderr or "").lower()
    if "server version mismatch" in text or "unsupported version" in text:
        return (
            f"The {tool} client is older than the database server. Install the PostgreSQL "
            "client package that matches the server major version on this console."
        )
    if "password authentication failed" in text or "no password supplied" in text:
        return "Check the user and password in OPENVOX_GUI_DATABASE_URL in config/.env."
    if "no pg_hba.conf entry" in text:
        return "Allow this console in pg_hba.conf on the database server for the openvox_gui database."
    if "permission denied" in text or "must be owner" in text:
        return "The openvox_gui role cannot read an object in the application schema. Grant it on the database server."
    if "ssl" in text:
        return "Check sslmode (or ssl=) in OPENVOX_GUI_DATABASE_URL against the server's SSL settings."
    if "could not connect" in text or "connection refused" in text or "timeout expired" in text or "could not translate host name" in text:
        return "Check that this console can reach the database host and port in OPENVOX_GUI_DATABASE_URL."
    return ""


def _pg_failure(tool: str, rc: int, stderr: str, database_url: str) -> BackupError:
    clean = scrub_pg_output(stderr, database_url)
    logger.error("backup %s failed rc=%s stderr=%s", tool, rc, clean.strip()[:4000])
    summary = _pg_error_summary(clean) or "no error output"
    hint = _pg_hint(clean, tool)
    message = f"{tool} failed (exit {rc}): {summary}"
    if hint:
        message += f". {hint}"
    return BackupError(message)


def _check_client_version(tool: str, binary: str, client: int, server: Optional[int]) -> None:
    if server is not None and client < server:
        raise BackupError(
            f"{tool} {client} ({binary}) on {socket.getfqdn()} is older than the PostgreSQL "
            f"{server} server; install the postgresql client package (version {server}), "
            "or run scripts/ensure-pg-client.sh on this console"
        )


def dump_sqlite(src: Path, dest: Path) -> None:
    """SQLite online backup API. Never a raw file copy of a live database."""
    if not src.is_file():
        raise BackupError("SQLite database is missing")
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(src))
    try:
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def restore_sqlite(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(src))
    try:
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def _run_pg_tool(tool: str, cmd: List[str], env: Dict[str, str], database_url: str) -> None:
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, env=env, check=False, timeout=PG_TOOL_TIMEOUT
        )
    except FileNotFoundError as exc:
        raise BackupError(f"{tool} is not installed on this console") from exc
    except subprocess.TimeoutExpired as exc:
        raise BackupError(f"{tool} timed out after {PG_TOOL_TIMEOUT} seconds") from exc
    except OSError as exc:
        raise BackupError(f"{tool} could not start ({type(exc).__name__})") from exc
    if proc.returncode != 0:
        raise _pg_failure(tool, proc.returncode, proc.stderr or "", database_url)
    if proc.stderr and proc.stderr.strip():
        logger.info("backup %s stderr=%s", tool, scrub_pg_output(proc.stderr, database_url).strip()[:2000])


def dump_postgres(database_url: str, dest: Path) -> None:
    server = postgres_server_major(database_url)
    binary, client = find_pg_tool("pg_dump", server)
    _check_client_version("pg_dump", binary, client, server)
    cmd, env = postgres_dump_command(database_url, dest, binary=binary)
    logger.info(
        "backup pg_dump binary=%s client=%s server=%s host=%s database=%s",
        binary, client, server, env.get("PGHOST") or "local", env.get("PGDATABASE"),
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run_pg_tool("pg_dump", cmd, env, database_url)
    if not dest.is_file() or dest.stat().st_size == 0:
        raise BackupError("pg_dump exited 0 but wrote no dump file")


def restore_postgres(database_url: str, dump_path: Path) -> None:
    server = postgres_server_major(database_url)
    binary, client = find_pg_tool("pg_restore", server)
    _check_client_version("pg_restore", binary, client, server)
    cmd, env = postgres_restore_command(database_url, dump_path, binary=binary)
    logger.info(
        "backup pg_restore binary=%s client=%s server=%s host=%s database=%s",
        binary, client, server, env.get("PGHOST") or "local", env.get("PGDATABASE"),
    )
    _run_pg_tool("pg_restore", cmd, env, database_url)


def alembic_script_revisions() -> set:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    backend = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    return {rev.revision for rev in script.walk_revisions()}


def read_alembic_revision(database_url: str) -> str:
    path = sqlite_path(database_url)
    if path is not None and path.is_file():
        try:
            con = sqlite3.connect(str(path))
            try:
                row = con.execute("SELECT version_num FROM alembic_version").fetchone()
            finally:
                con.close()
        except sqlite3.Error:
            return "none"
        if row and row[0]:
            return str(row[0])
        return "none"
    return "unknown"


def run_alembic_upgrade() -> None:
    """Apply ``alembic upgrade head`` against the database in the environment."""
    backend = Path(__file__).resolve().parents[2]
    cmd = [sys.executable, "-m", "alembic", "upgrade", "head"]
    proc = subprocess.run(cmd, cwd=str(backend), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        logger.error("alembic upgrade head failed rc=%s", proc.returncode)
        raise BackupError("alembic upgrade head failed")


def schedule_restart() -> bool:
    """Ask systemd to restart the GUI after a restore, when that is enabled.

    ``OPENVOX_GUI_BACKUP_RESTART=0`` skips the restart (tests and operators
    who restart by hand). The default attempts ``systemd-run`` and ignores
    a missing init system.
    """
    flag = os.environ.get("OPENVOX_GUI_BACKUP_RESTART", "1").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    systemd_run = shutil.which("systemd-run")
    if not systemd_run:
        return False
    try:
        subprocess.Popen(
            [systemd_run, "--on-active=2s", "systemctl", "restart", "openvox-gui.service"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        logger.warning("Could not schedule openvox-gui restart after restore")
        return False
    return True


def check_compatible(manifest: Dict[str, Any], current_mode: str) -> None:
    try:
        version = int(manifest.get("format_version") or 0)
    except (TypeError, ValueError) as exc:
        raise BackupCompatibilityError("backup format is not supported") from exc
    if version > FORMAT_VERSION:
        raise BackupCompatibilityError("backup format is newer than this GUI")
    if version < 1:
        raise BackupCompatibilityError("backup format is not supported")
    mode = manifest.get("mode")
    if mode not in ("single", "clustered"):
        raise BackupCompatibilityError("backup mode is missing")
    if mode != current_mode:
        raise BackupCompatibilityError(
            f"backup mode {mode} does not match this install ({current_mode})"
        )
    rev = str(manifest.get("alembic_revision") or "none")
    if rev not in ("none", "unknown", ""):
        try:
            known = alembic_script_revisions()
        except Exception as exc:
            raise BackupError("could not read local alembic history") from exc
        if rev not in known:
            raise BackupCompatibilityError("backup schema is newer than this GUI")


def verify_members(manifest: Dict[str, Any], members: Dict[str, bytes]) -> None:
    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        raise BackupVerifyError("manifest entries are missing")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise BackupVerifyError("manifest entry is invalid")
        name = entry.get("path")
        validate_member_name(str(name))
        if name not in members:
            raise BackupVerifyError("manifest entry is missing from the archive")
        if sha256_hex(members[name]) != entry.get("sha256"):
            raise BackupVerifyError("archive checksum mismatch")
        if "mode" not in entry or "owner" not in entry:
            raise BackupVerifyError("manifest entry is missing mode or owner")
        seen.add(name)
    for name in members:
        if name == "manifest.json":
            continue
        if name not in seen:
            raise BackupVerifyError("archive has an unexpected member")


def parse_passphrase(text: str) -> str:
    """Read a passphrase from backup.conf contents. Never log the result."""
    chosen: Optional[str] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("passphrase="):
            value = line.split("=", 1)[1].strip()
        elif "=" in line:
            continue
        else:
            value = line
        if value in ("", "<placeholder>"):
            continue
        if chosen is not None:
            raise BackupError("config/backup.conf has more than one passphrase")
        chosen = value
    if not chosen:
        raise BackupError("config/backup.conf has no passphrase")
    if "\n" in chosen or "\x00" in chosen:
        raise BackupError("config/backup.conf passphrase is invalid")
    return chosen


class BackupService:
    def __init__(
        self,
        install_root: Optional[os.PathLike] = None,
        data_dir: Optional[os.PathLike] = None,
        database_url: Optional[str] = None,
    ):
        from ..config import settings

        self.data_dir = Path(data_dir or settings.data_dir)
        if install_root:
            self.install_root = Path(install_root)
        else:
            env_root = os.environ.get("OPENVOX_GUI_ROOT", "").strip()
            if env_root:
                self.install_root = Path(env_root)
            elif self.data_dir.name == "data":
                self.install_root = self.data_dir.parent
            else:
                self.install_root = self.data_dir
        self.database_url = settings.database_url if database_url is None else database_url
        self.system_dir = self.data_dir / "backups" / "system"
        self._protect_ids: set = set()
        self._maint_orig = None

    # ── passphrase and layout ──────────────────────────────────────────

    @property
    def passphrase_path(self) -> Path:
        return self.install_root / "config" / "backup.conf"

    def read_passphrase(self) -> str:
        path = self.passphrase_path
        if path.is_symlink():
            raise BackupError("config/backup.conf must not be a symlink")
        if not path.is_file():
            raise BackupError("config/backup.conf is missing")
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode != 0o600:
            raise BackupError("config/backup.conf must be mode 0600")
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise BackupError("config/backup.conf is unreadable") from exc
        return parse_passphrase(text)

    def current_mode(self) -> str:
        if uses_postgres(self.database_url):
            return "clustered"
        cfg = self.cluster_config()
        if cfg.get("deployment_mode") == "clustered" or cfg.get("database_backend") == "postgresql":
            return "clustered"
        return "single"

    def cluster_config(self) -> Dict[str, Any]:
        path = self.data_dir / "cluster_config.json"
        if not path.is_file():
            return {"deployment_mode": "single", "database_backend": "sqlite"}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"deployment_mode": "single", "database_backend": "sqlite"}
        return data if isinstance(data, dict) else {"deployment_mode": "single"}

    def _ensure_dir(self) -> None:
        self.system_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.system_dir, 0o700)
        except OSError:
            pass

    # ── policy, list, prune ────────────────────────────────────────────

    def policy_path(self) -> Path:
        return self.system_dir / "policy.json"

    def get_policy(self) -> Dict[str, Any]:
        self._ensure_dir()
        path = self.policy_path()
        if not path.is_file():
            return {"retention": DEFAULT_RETENTION, "schedule": "nightly"}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"retention": DEFAULT_RETENTION, "schedule": "nightly"}
        retention = int(data.get("retention") or DEFAULT_RETENTION)
        schedule = str(data.get("schedule") or "nightly")
        return {"retention": retention, "schedule": schedule}

    def set_policy(self, retention: int, schedule: str) -> Dict[str, Any]:
        if retention < 1 or retention > 100:
            raise BackupError("retention must be between 1 and 100")
        schedule = (schedule or "").strip()
        if not _SCHEDULE_RE.match(schedule):
            raise BackupError("schedule is invalid")
        self._ensure_dir()
        payload = {"retention": int(retention), "schedule": schedule}
        self._write_json(self.policy_path(), payload, mode=0o644)
        return payload

    def list_backups(self) -> List[Dict[str, Any]]:
        self._ensure_dir()
        rows = []
        for path in self.system_dir.glob("*.ovbk"):
            if not _ID_RE.match(path.stem) or ".." in path.stem:
                continue
            sidecar = self._sidecar(path.stem)
            meta: Dict[str, Any] = {}
            if sidecar.is_file():
                try:
                    meta = json.loads(sidecar.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    meta = {}
            rows.append(self._summary(path.stem, path, meta))
        rows.sort(key=lambda row: (row.get("created_at") or "", row["id"]))
        return rows

    def _summary(self, backup_id: str, path: Path, manifest: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": backup_id,
            "scope": manifest.get("scope") or _scope_from_id(backup_id),
            "mode": manifest.get("mode") or "",
            "label": manifest.get("label") or "",
            "created_at": manifest.get("created_at") or "",
            "created_by": manifest.get("created_by") or "",
            "hostname": manifest.get("hostname") or "",
            "gui_version": manifest.get("gui_version") or "",
            "alembic_revision": manifest.get("alembic_revision") or "",
            "size": path.stat().st_size if path.is_file() else 0,
            "format_version": manifest.get("format_version") or FORMAT_VERSION,
            "warnings": list(manifest.get("warnings") or []),
        }

    def prune(self, keep: Optional[int] = None) -> Dict[str, Any]:
        if keep is None:
            keep = int(self.get_policy()["retention"])
        if keep < 1:
            raise BackupError("keep must be at least 1")
        rows = self.list_backups()
        protected = set(self._protect_ids)
        # Newest last in list_backups (sorted ascending). Keep the tail.
        victims = [row for row in rows if row["id"] not in protected]
        removed = []
        extra = len(victims) - keep
        for row in victims[: max(extra, 0)]:
            self.delete(row["id"])
            removed.append(row["id"])
        return {"kept": keep, "removed": removed, "remaining": len(self.list_backups())}

    def delete(self, backup_id: str) -> None:
        path = self._path_for(backup_id)
        if not path.is_file():
            raise BackupError("backup not found")
        path.unlink()
        sidecar = self._sidecar(backup_id)
        if sidecar.is_file():
            sidecar.unlink()

    # ── create / verify ────────────────────────────────────────────────

    def create(
        self,
        scope: str = "gui",
        label: str = "",
        created_by: str = "unknown",
        created_at: Optional[datetime] = None,
        apply_retention: bool = True,
    ) -> Dict[str, Any]:
        if scope not in ("gui", "estate"):
            raise BackupError("scope must be gui or estate")
        passphrase = self.read_passphrase()
        when = created_at or datetime.now(timezone.utc)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        when = when.astimezone(timezone.utc)
        backup_id = self._new_id(scope, when)
        mode = self.current_mode()
        files, warnings = self._collect_files(scope)
        db_name, db_bytes, db_mode, db_owner = self._dump_database()
        files[db_name] = (db_bytes, db_mode, db_owner)
        if scope == "estate":
            files.update(self._estate_members())
        entries = []
        for name, (data, mode_s, owner) in sorted(files.items()):
            validate_member_name(name)
            entries.append({
                "path": name,
                "sha256": sha256_hex(data),
                "mode": mode_s,
                "owner": owner,
            })
        manifest = {
            "format_version": FORMAT_VERSION,
            "gui_version": __version__,
            "alembic_revision": read_alembic_revision(self.database_url),
            "scope": scope,
            "mode": mode,
            "hostname": socket.gethostname(),
            "created_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "created_by": created_by or "unknown",
            "label": _clean_label(label),
            "entries": entries,
            "warnings": warnings,
        }
        if scope == "estate":
            manifest["estate"] = {
                "status": "scaffolded",
                "note": _ESTATE_NOTE,
            }
        manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        members = [MemberBytes("manifest.json", manifest_bytes, "0644", "0:0")]
        for name, (data, mode_s, owner) in sorted(files.items()):
            members.append(MemberBytes(name, data, mode_s, owner))
        plaintext = pack_tar_zst(members)
        blob = age_encrypt(plaintext, passphrase, log_n=scrypt_log_n())
        # Verify before the archive is published, as scheduled creates must.
        self._verify_blob(blob, passphrase)
        self._ensure_dir()
        dest = self._path_for(backup_id)
        self._atomic_bytes(dest, blob, mode=0o600)
        self._write_json(self._sidecar(backup_id), manifest, mode=0o640)
        logger.info("backup created id=%s scope=%s mode=%s bytes=%s", backup_id, scope, mode, len(blob))
        if apply_retention:
            self.prune()
        return self._summary(backup_id, dest, manifest)

    def verify(self, backup_id: str) -> Dict[str, Any]:
        manifest = self._open_id(backup_id)
        check_compatible(manifest, self.current_mode())
        return {"ok": True, "id": backup_id, "manifest": _public_manifest(manifest)}

    def verify_file(self, path: Path) -> Dict[str, Any]:
        blob = self._read_archive_file(path)
        manifest = self._verify_blob(blob, self.read_passphrase())
        check_compatible(manifest, self.current_mode())
        return {"ok": True, "id": path.name, "manifest": _public_manifest(manifest)}

    def show(self, backup_id: str) -> Dict[str, Any]:
        manifest = self._open_id(backup_id)
        public = _public_manifest(manifest)
        public["id"] = backup_id
        return public

    def archive_path(self, backup_id: str) -> Path:
        path = self._path_for(backup_id)
        if not path.is_file():
            raise BackupError("backup not found")
        return path

    # ── restore ────────────────────────────────────────────────────────

    def restore(
        self,
        backup_id: Optional[str] = None,
        file_path: Optional[Path] = None,
        dry_run: bool = False,
        confirm_token: Optional[str] = None,
        created_by: str = "unknown",
    ) -> Dict[str, Any]:
        if file_path is not None:
            blob = self._read_archive_file(file_path)
            source_id = file_path.name
        else:
            if not backup_id:
                raise BackupError("backup id is required")
            path = self.archive_path(backup_id)
            blob = path.read_bytes()
            source_id = backup_id
        digest = sha256_hex(blob)
        try:
            manifest, members = self._decrypt_members(blob, self.read_passphrase())
        except BackupCryptoError:
            raise
        except (BackupVerifyError, BackupCompatibilityError):
            raise
        verify_members(manifest, members)
        check_compatible(manifest, self.current_mode())
        self._check_database_shape(manifest, members)
        plan = self._plan(source_id, manifest, members)
        if dry_run:
            token = self._issue_confirm(source_id, digest)
            return {"dry_run": True, "confirm_token": token, "plan": plan}
        if not confirm_token:
            raise BackupError("restore requires a confirm token from a dry run")
        self._consume_confirm(confirm_token, source_id, digest)
        return self._apply_restore(source_id, manifest, members, created_by, plan)

    def _apply_restore(self, source_id, manifest, members, created_by, plan) -> Dict[str, Any]:
        """Maintenance flag, pre-restore backup, then files, database, alembic.

        Decryption and checksums have already succeeded, so a wrong passphrase
        never reaches this method and never touches destination state.
        """
        mutated = False
        self._protect_ids.add(source_id if _ID_RE.match(source_id or "") else "")
        try:
            with self._restore_lock():
                self._enable_maintenance(created_by)
                try:
                    pre = self.create(
                        scope=manifest.get("scope") or "gui",
                        label="pre-restore",
                        created_by=created_by,
                        apply_retention=False,
                    )
                    mutated = True
                    self._apply_files(manifest, members)
                    self._restore_database(members)
                    run_alembic_upgrade()
                    mutated = False
                    self._disable_maintenance()
                    restarted = schedule_restart()
                except Exception:
                    if not mutated:
                        self._disable_maintenance()
                    raise
                finally:
                    # Put the process-wide maintenance paths back even when the
                    # flag itself stays raised after a partial restore.
                    self._release_maintenance_paths()
        finally:
            self._protect_ids.discard(source_id)
        logger.info("backup restored id=%s pre=%s", source_id, pre["id"])
        return {
            "ok": True,
            "id": source_id,
            "pre_restore_id": pre["id"],
            "restart_scheduled": restarted,
            "plan": plan,
        }

    def _apply_files(self, manifest: Dict[str, Any], members: Dict[str, bytes]) -> None:
        for entry in manifest["entries"]:
            name = entry["path"]
            dest = destination_for_member(name)
            if dest is None:
                continue
            assert_safe_destination(dest)
            target = Path(dest)
            mode = str(entry.get("mode") or "0644")
            owner = str(entry.get("owner") or "")
            try:
                self._write_restored_file(target, members[name], mode, owner)
            except OSError as exc:
                if not (_access_denied(exc) and path_is_allowlisted(target)):
                    raise
                if not self._restore_via_helper(target, members[name], mode, owner):
                    raise BackupError(
                        "cannot restore "
                        + dest
                        + ": permission denied and the backup helper is unavailable"
                    ) from exc

    def _write_restored_file(self, target: Path, data: bytes, mode: str, owner: str) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        assert_safe_destination(target.as_posix())
        if target.is_symlink():
            raise BackupVerifyError("archive destination is a symlink: " + target.as_posix())
        tmp_name = "." + target.name + ".ovbk-restore"
        tmp = target.with_name(tmp_name)
        if tmp.is_symlink():
            raise BackupVerifyError("archive destination is a symlink")
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, int(mode, 8))
        _chown(tmp, owner)
        os.replace(tmp, target)

    def _restore_via_helper(self, target: Path, data: bytes, mode: str, owner: str) -> bool:
        """Write an allowlisted path through ``sudo -n`` when the direct write is denied."""
        module = _load_helper_mod()
        if module is None or not path_is_allowlisted(target):
            return False
        try:
            module.validate_mode(mode)
            module.validate_owner(owner)
        except module.Denied:
            logger.warning("backup helper refused mode or owner for %s", target)
            return False
        proc = self._run_helper(["write", os.fspath(target), mode, owner], stdin=data)
        if proc is not None and proc.returncode == 0:
            logger.info("backup restored via helper path=%s bytes=%s", target, len(data))
            return True
        return False

    def _restore_database(self, members: Dict[str, bytes]) -> None:
        if "db/openvox_gui.sqlite" in members:
            dest = sqlite_path(self.database_url)
            if dest is None:
                raise BackupCompatibilityError("archive database does not match this install")
            assert_safe_destination(str(dest))
            with tempfile.TemporaryDirectory(prefix="openvox-restore-db-") as tmp:
                src = Path(tmp) / "openvox_gui.sqlite"
                src.write_bytes(members["db/openvox_gui.sqlite"])
                restore_sqlite(src, dest)
            return
        if "db/openvox_gui.pgdump" in members:
            if not uses_postgres(self.database_url):
                raise BackupCompatibilityError("archive database does not match this install")
            with tempfile.TemporaryDirectory(prefix="openvox-restore-db-") as tmp:
                src = Path(tmp) / "openvox_gui.pgdump"
                src.write_bytes(members["db/openvox_gui.pgdump"])
                restore_postgres(self.database_url, src)
            return
        raise BackupVerifyError("archive has no database dump")

    def _check_database_shape(self, manifest: Dict[str, Any], members: Dict[str, bytes]) -> None:
        mode = manifest.get("mode")
        if mode == "single" and "db/openvox_gui.sqlite" not in members:
            raise BackupVerifyError("archive has no SQLite dump")
        if mode == "clustered" and "db/openvox_gui.pgdump" not in members:
            raise BackupVerifyError("archive has no Postgres dump")

    def _plan(self, source_id: str, manifest: Dict[str, Any], members: Dict[str, bytes]) -> Dict[str, Any]:
        file_count = sum(1 for name in members if name.startswith("files/"))
        if "db/openvox_gui.sqlite" in members:
            database = "sqlite"
        elif "db/openvox_gui.pgdump" in members:
            database = "postgres"
        else:
            database = "absent"
        return {
            "id": source_id,
            "scope": manifest.get("scope"),
            "mode": manifest.get("mode"),
            "gui_version": manifest.get("gui_version"),
            "alembic_revision": manifest.get("alembic_revision"),
            "label": manifest.get("label") or "",
            "created_at": manifest.get("created_at"),
            "file_count": file_count,
            "database": database,
            "hostname": manifest.get("hostname"),
        }

    # ── maintenance and cluster lock ───────────────────────────────────

    def _enable_maintenance(self, user: str) -> None:
        from ..utils import maintenance as maint

        expected = Path(self.data_dir)
        if Path(maint.MAINTENANCE_STATE_PATH).parent != expected:
            self._maint_orig = (maint.MAINTENANCE_STATE_PATH, maint.MAINTENANCE_FLAG_PATH)
            maint.MAINTENANCE_STATE_PATH = expected / "maintenance.json"
            maint.MAINTENANCE_FLAG_PATH = expected / "maintenance.flag"
        maint.enable_maintenance(
            message="OpenVox GUI restore in progress",
            activated_by=user or "backup",
        )
        logger.info("backup restore raised maintenance flag")

    def _disable_maintenance(self) -> None:
        from ..utils import maintenance as maint

        maint.disable_maintenance()
        logger.info("backup restore cleared maintenance flag")

    def _release_maintenance_paths(self) -> None:
        from ..utils import maintenance as maint

        if self._maint_orig:
            maint.MAINTENANCE_STATE_PATH, maint.MAINTENANCE_FLAG_PATH = self._maint_orig
            self._maint_orig = None

    @contextmanager
    def _restore_lock(self) -> Iterator[None]:
        """One restore at a time. Clustered installs also take a Postgres advisory lock."""
        self._ensure_dir()
        if self.current_mode() == "clustered" and not uses_postgres(self.database_url):
            raise BackupError("clustered restore requires the shared Postgres database lock")
        lock_path = self.system_dir / "restore.lock"
        handle = open(lock_path, "a+")
        conn = None
        try:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise BackupError("another restore holds the maintenance lock") from exc
            handle.seek(0)
            handle.truncate()
            handle.write(json.dumps({
                "hostname": socket.gethostname(),
                "pid": os.getpid(),
                "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }))
            handle.flush()
            if self.current_mode() == "clustered":
                conn = self._postgres_advisory_lock()
            yield
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            handle.close()

    def _postgres_advisory_lock(self):
        """Return an open connection holding pg_try_advisory_lock, or raise."""
        import psycopg2

        url = make_url(self.database_url)
        kwargs = {
            "dbname": url.database or "openvox_gui",
            "user": url.username or None,
            "password": url.password or None,
            "host": url.host or None,
            "port": url.port or None,
        }
        kwargs = {key: value for key, value in kwargs.items() if value}
        try:
            conn = psycopg2.connect(**kwargs)
        except Exception as exc:
            raise BackupError("clustered restore could not lock the shared database") from exc
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SELECT pg_try_advisory_lock(%s)", (_ADVISORY_LOCK_KEY,))
        row = cur.fetchone()
        if not row or not row[0]:
            conn.close()
            raise BackupError("another console holds the clustered restore lock")
        return conn

    # ── confirm tokens ─────────────────────────────────────────────────

    def _token_path(self) -> Path:
        return self.system_dir / "confirm-tokens.json"

    def _load_tokens(self) -> Dict[str, Any]:
        path = self._token_path()
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _issue_confirm(self, backup_id: str, digest: str) -> str:
        import secrets

        self._ensure_dir()
        token = secrets.token_urlsafe(32)
        store = self._load_tokens()
        now = time.time()
        store = {
            key: value
            for key, value in store.items()
            if isinstance(value, dict) and float(value.get("exp") or 0) > now
        }
        store[token] = {"id": backup_id, "sha256": digest, "exp": now + CONFIRM_TTL_SECONDS}
        self._write_json(self._token_path(), store, mode=0o600)
        return token

    def _consume_confirm(self, token: str, backup_id: str, digest: str) -> None:
        store = self._load_tokens()
        row = store.pop(token, None)
        self._write_json(self._token_path(), store, mode=0o600)
        if not isinstance(row, dict):
            raise BackupError("restore confirm token is missing or expired")
        if row.get("id") != backup_id or row.get("sha256") != digest:
            raise BackupError("restore confirm token is missing or expired")
        if float(row.get("exp") or 0) < time.time():
            raise BackupError("restore confirm token is missing or expired")

    # ── collection ─────────────────────────────────────────────────────

    def _collect_files(self, scope: str) -> Tuple[Dict[str, Tuple[bytes, str, str]], List[str]]:
        found: Dict[str, Tuple[bytes, str, str]] = {}
        warnings: List[str] = []
        for path in self._gui_paths():
            self._add_path(path, found, warnings=warnings)
        if scope == "estate":
            for paths in _ESTATE_LOCAL.values():
                for path in paths:
                    walk_root = path if path.is_dir() else None
                    self._add_path(path, found, walk_root=walk_root, warnings=warnings)
            code = self._code_refs()
            payload = (json.dumps(code, indent=2, sort_keys=True) + "\n").encode("utf-8")
            found["estate/code-refs.json"] = (payload, "0644", "0:0")
        return found, warnings

    def _estate_members(self) -> Dict[str, Tuple[bytes, str, str]]:
        cfg = self.cluster_config()
        remote = []
        for role, key in (
            ("ca", "ca_nodes"),
            ("server", "compilers"),
            ("puppetdb", "puppetdb_nodes"),
            ("code", "code_deploy_targets"),
        ):
            hosts = cfg.get(key) or []
            if isinstance(hosts, str):
                hosts = [hosts]
            for host in hosts:
                remote.append({"role": role, "host": str(host), "status": "not_collected"})
        plan = {
            "status": "scaffolded",
            "note": _ESTATE_NOTE,
            "remote": remote,
            "local_roles": sorted(_ESTATE_LOCAL),
        }
        payload = (json.dumps(plan, indent=2, sort_keys=True) + "\n").encode("utf-8")
        return {"estate/plan.json": (payload, "0644", "0:0")}

    def _code_refs(self) -> Dict[str, Any]:
        from ..config import settings

        codedir = Path(settings.puppet_codedir) / "environments"
        refs: Dict[str, str] = {}
        if not codedir.is_dir():
            return {"environments": refs, "status": "codedir-absent"}
        for env in sorted(codedir.iterdir()):
            if not env.is_dir() or env.is_symlink():
                continue
            git_dir = env / ".git"
            if not git_dir.exists():
                continue
            try:
                proc = subprocess.run(
                    ["git", "-C", str(env), "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
            except FileNotFoundError:
                break
            if proc.returncode == 0:
                refs[env.name] = proc.stdout.strip()
        return {"environments": refs, "status": "refs-only"}

    def _gui_paths(self) -> List[Path]:
        from ..config import settings

        root = self.install_root
        data = self.data_dir
        paths: List[Path] = [
            root / "config" / ".env",
            data / "cluster_config.json",
            data / "reports",
            data / "host_metrics",
        ]
        for name in _SYSTEMD_UNITS:
            etc = Path("/etc/systemd/system") / name
            shipped = root / "config" / name
            paths.append(etc if etc.is_file() else shipped)
        pkg_etc = Path("/etc/puppetlabs/puppetserver/conf.d") / _PKG_CONF
        pkg_shipped = root / "config" / _PKG_CONF
        paths.append(pkg_etc if pkg_etc.is_file() else pkg_shipped)
        bolt = Path("/etc/puppetlabs/bolt")
        for name in _BOLT_FILES:
            paths.append(bolt / name)
        paths.append(bolt / "modules" / "openvox_enc")
        for attr in ("ssl_cert_path", "ssl_key_path", "puppet_ssl_cert", "puppet_ssl_key"):
            value = getattr(settings, attr, None)
            if value:
                paths.append(Path(str(value)))
        paths.append(Path("/etc/letsencrypt/live") / socket.gethostname())
        return paths

    def _excluded(self, path: Path) -> bool:
        try:
            resolved_name = path.name
        except OSError:
            return True
        if resolved_name in ("backup.conf", ".credentials"):
            return True
        parts = path.parts
        if "venv" in parts or "node_modules" in parts:
            return True
        if "frontend" in parts and "dist" in parts:
            return True
        if "logs" in parts and self._under(path, self.install_root):
            return True
        if resolved_name.startswith("maintenance.") and path.parent == self.data_dir:
            return True
        backups = self.data_dir / "backups"
        if self._under(path, backups) or path == backups:
            return True
        text = path.as_posix()
        if text == "/opt/openvox-pkgs" or text.startswith("/opt/openvox-pkgs/"):
            return True
        return False

    def _under(self, path: Path, parent: Path) -> bool:
        try:
            path.resolve().relative_to(parent.resolve())
            return True
        except (OSError, ValueError):
            return False

    def _add_path(
        self,
        path: Path,
        found: Dict[str, Tuple[bytes, str, str]],
        walk_root: Optional[Path] = None,
        warnings: Optional[List[str]] = None,
        helper_depth: int = 0,
    ) -> None:
        if warnings is None:
            warnings = []
        if self._excluded(path):
            return
        try:
            path.stat()
        except FileNotFoundError:
            return
        except OSError as exc:
            if _access_denied(exc):
                if self._collect_via_helper(path, found, warnings, helper_depth):
                    return
                _record_unreadable(path, warnings, exc)
                return
            raise
        try:
            if path.is_symlink():
                archived = self._archive_symlink(path)
                if archived is not None:
                    data, mode, owner, stored = archived
                    self._put_file(stored, data, mode, owner, found)
                    return
                target = path.resolve()
                anchor = walk_root or path.parent
                if anchor not in target.parents and target != anchor:
                    logger.info("backup skipped symlink that leaves %s", anchor)
                    return
                if not target.is_file():
                    return
                data = target.read_bytes()
                mode, owner = file_mode_owner(target)
                self._put_file(path, data, mode, owner, found)
                return
            if path.is_dir():
                def _on_walk_error(exc: OSError) -> None:
                    failed = _failed_path(exc, path)
                    if _access_denied(exc):
                        if self._collect_via_helper(failed, found, warnings, helper_depth):
                            return
                        _record_unreadable(failed, warnings, exc)
                        return
                    raise exc

                for dirpath, dirnames, filenames in os.walk(path, followlinks=False, onerror=_on_walk_error):
                    kept = []
                    for dirname in dirnames:
                        candidate = Path(dirpath) / dirname
                        if not self._excluded(candidate):
                            kept.append(dirname)
                    dirnames[:] = kept
                    for filename in filenames:
                        self._add_path(
                            Path(dirpath) / filename,
                            found,
                            walk_root=path,
                            warnings=warnings,
                            helper_depth=helper_depth,
                        )
                return
            if not path.is_file():
                return
            data = path.read_bytes()
            mode, owner = file_mode_owner(path)
        except FileNotFoundError:
            return
        except OSError as exc:
            if _access_denied(exc):
                if self._collect_via_helper(path, found, warnings, helper_depth):
                    return
                _record_unreadable(path, warnings, exc)
                return
            raise
        self._put_file(path, data, mode, owner, found)

    def _archive_symlink(self, path: Path) -> Optional[Tuple[bytes, str, str, Path]]:
        """Read a Let's Encrypt live symlink as the archive file it names.

        Returns None when the path is not that kind of link. Permission
        errors propagate so the caller can fall back to the root helper.
        """
        module = _load_helper_mod()
        if module is None:
            return None
        target = module.le_archive_target(os.fspath(path))
        if not target or not path_is_allowlisted(target):
            return None
        stored = Path(target)
        data = stored.read_bytes()
        mode, owner = file_mode_owner(stored)
        return data, mode, owner, stored

    def _collect_via_helper(
        self,
        path: Path,
        found: Dict[str, Tuple[bytes, str, str]],
        warnings: List[str],
        depth: int,
    ) -> bool:
        """Read an allowlisted path with ``sudo -n``. True when the path is handled.

        A missing helper or a failed ``sudo -n`` returns False so the caller
        keeps the existing warning. Directory listings are walked one level
        at a time. Let's Encrypt live symlinks are stored as the archive
        file the helper resolved.
        """
        if depth > 32 or not path_is_allowlisted(path):
            return False
        module = _load_helper_mod()
        if module is None:
            return False
        proc = self._run_helper(["read", os.fspath(path)])
        if proc is None:
            return False
        if proc.returncode == module.EXIT_IS_DIR:
            listed = self._run_helper(["list", os.fspath(path)])
            if listed is None or listed.returncode != 0:
                return False
            try:
                names = json.loads(listed.stdout.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError):
                logger.warning("backup helper list response is invalid for %s", path)
                return False
            if not isinstance(names, list):
                return False
            for name in names:
                if not isinstance(name, str) or name in ("", ".", "..") or "/" in name or "\x00" in name:
                    continue
                child = path / name
                if self._excluded(child):
                    continue
                self._add_path(child, found, walk_root=path, warnings=warnings, helper_depth=depth + 1)
            return True
        if proc.returncode != 0:
            return False
        try:
            mode, owner, canonical, data = module.parse_read_payload(proc.stdout)
        except module.Denied:
            logger.warning("backup helper read response is invalid for %s", path)
            return False
        stored = Path(canonical)
        if not path_is_allowlisted(stored):
            logger.warning("backup helper returned a path outside the allowlist for %s", path)
            return False
        if self._excluded(stored):
            return True
        self._put_file(stored, data, mode, owner, found)
        logger.info("backup read via helper path=%s bytes=%s", canonical, len(data))
        return True

    def _run_helper(
        self, args: List[str], stdin: Optional[bytes] = None
    ) -> Optional[subprocess.CompletedProcess]:
        """Run the root helper. None when it is not installed or sudo cannot start.

        ``stdin`` is the file body for ``write``. It is never placed on the
        command line and never logged.
        """
        helper = backup_helper_path(self.install_root)
        if helper.is_symlink() or not helper.is_file():
            logger.warning("backup helper is not installed at %s", helper)
            return None
        command = ["sudo", "-n", os.fspath(helper), *args]
        try:
            proc = subprocess.run(
                command,
                input=stdin,
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("backup helper unavailable (%s)", type(exc).__name__)
            return None
        module = _load_helper_mod()
        directory = module is not None and args[:1] == ["read"] and proc.returncode == module.EXIT_IS_DIR
        if proc.returncode != 0 and not directory:
            logger.warning(
                "backup helper status %s for %s: %s",
                proc.returncode,
                args[0] if args else "",
                _helper_stderr(proc.stderr),
            )
        return proc

    def _put_file(self, path: Path, data: bytes, mode: str, owner: str, found: Dict[str, Tuple[bytes, str, str]]) -> None:
        logical = path.as_posix()
        if not logical.startswith("/"):
            logical = "/" + logical
        name = "files" + logical
        # "files" + "/opt/..." == "files/opt/..."
        validate_member_name(name)
        found[name] = (data, mode, owner)

    def _dump_database(self) -> Tuple[str, bytes, str, str]:
        if uses_postgres(self.database_url):
            with tempfile.TemporaryDirectory(prefix="openvox-pgdump-") as tmp:
                dest = Path(tmp) / "openvox_gui.pgdump"
                dump_postgres(self.database_url, dest)
                return "db/openvox_gui.pgdump", dest.read_bytes(), "0600", "0:0"
        path = sqlite_path(self.database_url)
        if path is None:
            raise BackupError("database URL is not SQLite or Postgres")
        with tempfile.TemporaryDirectory(prefix="openvox-sqlite-") as tmp:
            dest = Path(tmp) / "openvox_gui.sqlite"
            dump_sqlite(path, dest)
            mode, owner = file_mode_owner(path)
            return "db/openvox_gui.sqlite", dest.read_bytes(), mode, owner

    # ── archive io ─────────────────────────────────────────────────────

    def _decrypt_members(self, blob: bytes, passphrase: str) -> Tuple[Dict[str, Any], Dict[str, bytes]]:
        try:
            raw = age_decrypt(blob, passphrase)
        except BackupCryptoError:
            raise
        except Exception as exc:
            raise BackupCryptoError("decryption failed") from exc
        try:
            members = unpack_tar_zst(raw)
        except BackupVerifyError:
            raise
        except Exception as exc:
            raise BackupVerifyError("archive payload is not a valid tar.zst") from exc
        raw_manifest = members.get("manifest.json")
        if raw_manifest is None:
            raise BackupVerifyError("manifest.json is missing")
        try:
            manifest = json.loads(raw_manifest.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BackupVerifyError("manifest.json is invalid") from exc
        if not isinstance(manifest, dict):
            raise BackupVerifyError("manifest.json is invalid")
        return manifest, members

    def _verify_blob(self, blob: bytes, passphrase: str) -> Dict[str, Any]:
        manifest, members = self._decrypt_members(blob, passphrase)
        verify_members(manifest, members)
        return manifest

    def _open_id(self, backup_id: str) -> Dict[str, Any]:
        path = self.archive_path(backup_id)
        return self._verify_blob(path.read_bytes(), self.read_passphrase())

    def _read_archive_file(self, path: Path) -> bytes:
        if path.is_symlink() or not path.is_file():
            raise BackupError("backup file is missing")
        return path.read_bytes()

    def _path_for(self, backup_id: str) -> Path:
        if not backup_id or not _ID_RE.match(backup_id) or ".." in backup_id or "/" in backup_id:
            raise BackupError("backup not found")
        path = self.system_dir / f"{backup_id}.ovbk"
        if path.parent != self.system_dir:
            raise BackupError("backup not found")
        return path

    def _sidecar(self, backup_id: str) -> Path:
        return self.system_dir / f"{backup_id}.manifest.json"

    def _new_id(self, scope: str, when: datetime) -> str:
        stamp = when.strftime("%Y%m%dT%H%M%SZ")
        host = hostname_token()
        base = f"{stamp}-{scope}-{host}"
        candidate = base
        suffix = 2
        while (self.system_dir / f"{candidate}.ovbk").exists():
            candidate = f"{base}-{suffix}"
            suffix += 1
        if not _ID_RE.match(candidate):
            raise BackupError("could not build a backup id")
        return candidate

    def _atomic_bytes(self, dest: Path, blob: bytes, mode: int) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".ovbk-", dir=str(dest.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(blob)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp_name, mode)
            os.replace(tmp_name, dest)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def _write_json(self, path: Path, payload: Dict[str, Any], mode: int) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=".json-", dir=str(path.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp_name, mode)
            os.replace(tmp_name, path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise


_ESTATE_NOTE = (
    "Tier 2 remote Bolt collection is scaffolded. Local role files are included "
    "when they exist on this host. Remote nodes are recorded and not contacted; "
    "collecting them needs a live cluster and a Bolt inventory."
)


def _scope_from_id(backup_id: str) -> str:
    parts = backup_id.split("-")
    if len(parts) >= 2 and parts[1] in ("gui", "estate"):
        return parts[1]
    return ""


def _access_denied(exc: BaseException) -> bool:
    if isinstance(exc, PermissionError):
        return True
    return isinstance(exc, OSError) and exc.errno in (errno.EACCES, errno.EPERM)


def _failed_path(exc: OSError, fallback: Path) -> Path:
    name = getattr(exc, "filename", None)
    if isinstance(name, bytes):
        name = os.fsdecode(name)
    if isinstance(name, str) and name:
        return Path(name)
    return fallback


def _record_unreadable(path: Path, warnings: List[str], exc: BaseException) -> None:
    text = f"skipped unreadable path {path}: {type(exc).__name__}"
    logger.warning("backup %s", text)
    if text not in warnings:
        warnings.append(text)


def _clean_label(label: str) -> str:
    return (label or "").replace("\n", " ").replace("\r", " ").strip()[:200]


def _public_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Manifest returned to clients. Entries stay; passphrase fields do not exist."""
    allowed = (
        "format_version",
        "gui_version",
        "alembic_revision",
        "scope",
        "mode",
        "hostname",
        "created_at",
        "created_by",
        "label",
        "entries",
        "estate",
        "warnings",
    )
    return {key: manifest.get(key) for key in allowed if key in manifest}


def _chown(path: Path, owner: str) -> None:
    if not owner or ":" not in owner:
        return
    user, _, group = owner.partition(":")
    try:
        import grp
        import pwd

        uid = pwd.getpwnam(user).pw_uid
        gid = grp.getgrnam(group).gr_gid
        os.chown(path, uid, gid)
    except (ImportError, KeyError, OSError, PermissionError):
        return


@functools.lru_cache(maxsize=1)
def _load_helper_mod():
    """Load the stdlib helper. None when this checkout has no script."""
    import importlib.util

    path = Path(__file__).resolve().parents[3] / "scripts" / "backup-root-helper.py"
    if not path.is_file() or path.is_symlink():
        return None
    spec = importlib.util.spec_from_file_location("openvox_backup_root_helper", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def path_is_allowlisted(path: os.PathLike) -> bool:
    """True for paths the root helper is allowed to read or write."""
    module = _load_helper_mod()
    if module is None:
        return False
    return bool(module.is_allowlisted(os.fspath(path)))


def backup_helper_path(install_root: Path) -> Path:
    """Helper invoked with ``sudo -n``. ``OPENVOX_GUI_BACKUP_HELPER`` overrides it."""
    override = os.environ.get("OPENVOX_GUI_BACKUP_HELPER", "").strip()
    if override:
        return Path(override)
    return Path(install_root) / "scripts" / "backup-root-helper.py"


def _helper_stderr(blob: bytes) -> str:
    """First stderr line, with credential-shaped text removed. Never the file body."""
    text = (blob or b"").decode("utf-8", "replace").splitlines()
    line = text[0] if text else ""
    line = _CRED_URL_RE.sub(r"\1<redacted>@", line)
    line = _PASSWORD_KV_RE.sub(r"\1<redacted>", line)
    return line[:200]
