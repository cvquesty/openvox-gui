#!/usr/bin/env bash
# scripts/ensure-pg-client.sh: SQLite no-op, version check, installer wiring.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "  FAIL  $*" >&2; exit 1; }
pass() { echo "  OK  $*"; }

SCRIPT="$REPO_ROOT/scripts/ensure-pg-client.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

printf 'OPENVOX_GUI_DATABASE_URL=sqlite+aiosqlite:////opt/openvox-gui/data/openvox_gui.db\n' > "$TMP/sqlite.env"
printf 'OPENVOX_GUI_DATABASE_URL="postgresql+asyncpg://openvox_gui@db.invalid:5432/openvox_gui"\n' > "$TMP/pg.env"

bash "$SCRIPT" --env "$TMP/sqlite.env" --python /nonexistent >/dev/null \
    || fail "SQLite backend should exit 0"
pass "SQLite backend is a no-op"

set +e
bash "$SCRIPT" --env "$TMP/pg.env" --major abc >/dev/null 2>&1
rc=$?
set -e
[[ "$rc" -eq 2 ]] || fail "non-numeric --major should exit 2 (got $rc)"
pass "--major must be numeric"

fake_pg_dump() {
    local dir="$1" major="$2"
    mkdir -p "$dir"
    printf '#!/bin/sh\necho "pg_dump (PostgreSQL) %s.1"\n' "$major" > "$dir/pg_dump"
    chmod +x "$dir/pg_dump"
}

fake_pg_dump "$TMP/new" 1000
PATH="$TMP/new:$PATH" bash "$SCRIPT" --env "$TMP/pg.env" --python /nonexistent --major 999 --check >/dev/null \
    || fail "client 1000 should satisfy server 999"
pass "newer client satisfies --check"

fake_pg_dump "$TMP/old" 998
set +e
PATH="$TMP/old:$PATH" bash "$SCRIPT" --env "$TMP/pg.env" --python /nonexistent --major 999 --check >/dev/null 2>&1
rc=$?
set -e
[[ "$rc" -eq 1 ]] || fail "client 998 should fail --check for server 999 (got $rc)"
pass "older client fails --check"

for script in install.sh scripts/deploy.sh scripts/update_local.sh; do
    copies=$(grep -c '^    ensure-pg-client.sh \\$' "$script" || true)
    [[ "$copies" -eq 1 ]] || fail "$script does not copy ensure-pg-client.sh"
    grep -q 'bash "${INSTALL_DIR}/scripts/ensure-pg-client.sh"' "$script" \
        || fail "$script does not run ensure-pg-client.sh"
    pass "$script copies and runs ensure-pg-client.sh"
done

echo "tests/shell/test_ensure_pg_client: OK"
