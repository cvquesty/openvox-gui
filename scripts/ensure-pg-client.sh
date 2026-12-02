#!/usr/bin/env bash
# Ensure this console has PostgreSQL client tools (pg_dump, pg_restore, psql)
# at least as new as the openvox_gui database server.
#
# Backups of a PostgreSQL-backed GUI run pg_dump on the console that serves
# the request. pg_dump refuses to dump a newer server major, and on Debian
# and Ubuntu /usr/bin/pg_dump is only a wrapper until a
# postgresql-client-<N> package is installed.
#
# SQLite installs: nothing to do (exit 0).
#
# Usage:
#   sudo scripts/ensure-pg-client.sh [--env /opt/openvox-gui/config/.env]
#        [--python /opt/openvox-gui/venv/bin/python] [--major N] [--check]
#
# Exit: 0 client present and new enough (or SQLite), 1 not satisfied,
#       2 usage error.
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/openvox-gui}"
ENV_FILE="${INSTALL_DIR}/config/.env"
PYTHON_BIN="${INSTALL_DIR}/venv/bin/python"
WANT_MAJOR=""
CHECK_ONLY="false"

usage() {
    sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

log()  { echo "[ensure-pg-client] $*"; }
warn() { echo "[ensure-pg-client] WARN: $*" >&2; }

while [ $# -gt 0 ]; do
    case "$1" in
        --env) ENV_FILE="${2:-}"; shift 2 ;;
        --env=*) ENV_FILE="${1#--env=}"; shift ;;
        --python) PYTHON_BIN="${2:-}"; shift 2 ;;
        --python=*) PYTHON_BIN="${1#--python=}"; shift ;;
        --major) WANT_MAJOR="${2:-}"; shift 2 ;;
        --major=*) WANT_MAJOR="${1#--major=}"; shift ;;
        --check) CHECK_ONLY="true"; shift ;;
        -h|--help) usage 0 ;;
        *) echo "unknown argument: $1" >&2; usage 2 ;;
    esac
done

if [ -n "$WANT_MAJOR" ] && ! [[ "$WANT_MAJOR" =~ ^[0-9]+$ ]]; then
    echo "--major must be a number" >&2
    exit 2
fi

# Read the URL without sourcing .env (it is not a shell script).
database_url() {
    [ -f "$ENV_FILE" ] || return 0
    grep -E '^[[:space:]]*OPENVOX_GUI_DATABASE_URL=' "$ENV_FILE" | tail -n 1 \
        | sed -E 's/^[[:space:]]*OPENVOX_GUI_DATABASE_URL=//; s/^"(.*)"$/\1/; s/^'"'"'(.*)'"'"'$/\1/' || true
}

# Server major via the GUI venv (psycopg2). The URL travels in the
# environment, never on a command line.
server_major() {
    local url="$1"
    [ -x "$PYTHON_BIN" ] || return 0
    OPENVOX_GUI_DATABASE_URL="$url" "$PYTHON_BIN" - 2>/dev/null <<'PYEOF' || true
import os
import sys

import psycopg2
from sqlalchemy.engine.url import make_url

url = make_url(os.environ["OPENVOX_GUI_DATABASE_URL"])
query = {key.lower(): value for key, value in url.query.items()}
ssl = query.get("sslmode") or query.get("ssl")
kwargs = {
    "host": url.host,
    "port": url.port,
    "user": url.username,
    "password": url.password,
    "dbname": url.database or "openvox_gui",
    "connect_timeout": 10,
}
if ssl:
    mode = str(ssl).lower()
    kwargs["sslmode"] = {"true": "require", "1": "require", "false": "disable", "0": "disable"}.get(mode, mode)
try:
    conn = psycopg2.connect(**{key: value for key, value in kwargs.items() if value})
except Exception as exc:
    sys.stderr.write("connect failed: %s\n" % type(exc).__name__)
    sys.exit(1)
print(conn.server_version // 10000)
conn.close()
PYEOF
}

# Highest working pg_dump major on this host (empty when none runs).
client_major() {
    local best="" bin major
    for bin in /usr/lib/postgresql/*/bin/pg_dump /usr/pgsql-*/bin/pg_dump "$(command -v pg_dump 2>/dev/null || true)"; do
        [ -n "$bin" ] && [ -x "$bin" ] || continue
        major=$("$bin" --version 2>/dev/null | sed -nE 's/.*\(PostgreSQL\)[[:space:]]+([0-9]+).*/\1/p' | head -n 1)
        [ -n "$major" ] || continue
        if [ -z "$best" ] || [ "$major" -gt "$best" ]; then
            best="$major"
        fi
    done
    echo "$best"
}

install_apt() {
    local major="$1"
    export DEBIAN_FRONTEND=noninteractive
    if [ -n "$major" ]; then
        apt-get install -y "postgresql-client-${major}" && return 0
        apt-get update -qq || true
        apt-get install -y "postgresql-client-${major}" && return 0
        warn "postgresql-client-${major} is not in the configured apt repositories."
        warn "Add the PGDG repository (https://apt.postgresql.org) and re-run this script."
        return 1
    fi
    apt-get install -y postgresql-client
}

install_dnf() {
    local major="$1" mgr
    mgr="$(command -v dnf 2>/dev/null || command -v yum)"
    if [ -n "$major" ]; then
        # PGDG names the client package postgresqlN; AppStream ships module streams.
        "$mgr" install -y "postgresql${major}" && return 0
        if "$mgr" -y module enable "postgresql:${major}" >/dev/null 2>&1; then
            "$mgr" install -y postgresql && return 0
        fi
        warn "No PostgreSQL ${major} client package in the configured repositories."
        warn "Add the PGDG repository (https://yum.postgresql.org) and re-run this script."
        return 1
    fi
    "$mgr" install -y postgresql
}

URL="$(database_url)"
case "$URL" in
    postgres*) ;;
    *)
        log "OPENVOX_GUI_DATABASE_URL is not PostgreSQL; no client tools needed."
        exit 0
        ;;
esac

if [ -z "$WANT_MAJOR" ]; then
    WANT_MAJOR="$(server_major "$URL")"
fi
HAVE_MAJOR="$(client_major)"

if [ -n "$WANT_MAJOR" ]; then
    log "openvox_gui database server is PostgreSQL ${WANT_MAJOR}"
else
    warn "Could not read the database server version (server unreachable or venv missing)."
fi

if [ -n "$HAVE_MAJOR" ] && { [ -z "$WANT_MAJOR" ] || [ "$HAVE_MAJOR" -ge "$WANT_MAJOR" ]; }; then
    log "pg_dump ${HAVE_MAJOR} is installed; nothing to do."
    exit 0
fi

if [ -n "$HAVE_MAJOR" ]; then
    warn "pg_dump ${HAVE_MAJOR} is older than the server (PostgreSQL ${WANT_MAJOR})."
else
    warn "pg_dump is not installed on $(hostname -f 2>/dev/null || hostname)."
fi

if [ "$CHECK_ONLY" = "true" ]; then
    exit 1
fi
if [ "$(id -u)" -ne 0 ]; then
    warn "Run as root to install the PostgreSQL client package."
    exit 1
fi

if command -v apt-get >/dev/null 2>&1; then
    install_apt "$WANT_MAJOR" || true
elif command -v dnf >/dev/null 2>&1 || command -v yum >/dev/null 2>&1; then
    install_dnf "$WANT_MAJOR" || true
else
    warn "No apt-get, dnf, or yum. Install the PostgreSQL client tools by hand."
    exit 1
fi

HAVE_MAJOR="$(client_major)"
if [ -n "$HAVE_MAJOR" ] && { [ -z "$WANT_MAJOR" ] || [ "$HAVE_MAJOR" -ge "$WANT_MAJOR" ]; }; then
    log "pg_dump ${HAVE_MAJOR} is installed."
    exit 0
fi
warn "PostgreSQL client tools are still missing or too old. GUI backups will fail until they are installed."
exit 1
