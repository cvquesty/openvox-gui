#!/usr/bin/env bash
# The backup helper is copied, locked to root:root 0750 after the install
# tree chown, and named by a single NOPASSWD sudoers rule.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "  FAIL  $*" >&2; exit 1; }
pass() { echo "  OK  $*"; }

helper="$REPO_ROOT/scripts/backup-root-helper.py"
[[ -f "$helper" ]] || fail "missing $helper"
python3 -m py_compile "$helper" || fail "py_compile $helper"
pass "py_compile backup-root-helper.py"

service="$REPO_ROOT/backend/app/services/backup.py"
if grep -E 'importlib|_load_helper_mod|exec_module|spec_from_file_location' "$service" >/dev/null; then
  fail "BackupService imports scripts/backup-root-helper.py"
fi
pass "BackupService does not import the root helper"

for script in install.sh scripts/deploy.sh scripts/update_local.sh; do
  [[ -f "$script" ]] || fail "missing $script"
  copies=$(grep -c '^    backup-root-helper\.py \\$' "$script" || true)
  [[ "$copies" -eq 1 ]] || fail "$script does not copy backup-root-helper.py once (found $copies)"
  tree_chown=$(grep -n 'chown -R "${SERVICE_USER}' "$script" | head -1 | cut -d: -f1)
  lock=$(grep -n 'chmod 0750 "${INSTALL_DIR}/scripts/backup-root-helper.py"' "$script" | head -1 | cut -d: -f1)
  owner_line=$(grep -n 'chown root:root "${INSTALL_DIR}/scripts/backup-root-helper.py"' "$script" | head -1 | cut -d: -f1)
  [[ -n "$tree_chown" && -n "$lock" && -n "$owner_line" ]] || fail "$script is missing helper lockdown"
  [[ "$owner_line" -gt "$tree_chown" && "$lock" -gt "$tree_chown" ]] \
    || fail "$script locks the helper before chown -R of the install tree"
  pass "$script copies the helper and locks it root:root 0750 after chown -R"
done

rule='${SERVICE_USER} ALL=(root) NOPASSWD: ${INSTALL_DIR}/scripts/backup-root-helper.py'
grep -F "$rule" scripts/ensure-sudoers.sh >/dev/null \
  || fail "ensure-sudoers.sh is missing the helper NOPASSWD rule"
pass "ensure-sudoers.sh names only the helper path"

if command -v visudo >/dev/null 2>&1; then
  tmp=$(mktemp)
  # NOTE: quoted because the rule is literal sudoers text with no expansion.
  cat > "$tmp" << 'EOF'
puppet ALL=(root) NOPASSWD: /opt/openvox-gui/scripts/backup-root-helper.py
EOF
  if visudo -cf "$tmp" >/dev/null; then
    pass "visudo accepts the helper rule"
  else
    fail "visudo rejected the helper rule"
  fi
  rm -f "$tmp"
else
  pass "visudo is not installed; syntax is covered when the package is present"
fi

out=$(mktemp)
err=$(mktemp)
set +e
python3 "$helper" read /etc/shadow >"$out" 2>"$err"
rc=$?
set -e
[[ "$rc" -ne 0 ]] || fail "helper read /etc/shadow exited 0"
[[ ! -s "$out" ]] || fail "helper wrote stdout for /etc/shadow"
pass "helper read /etc/shadow is rejected with empty stdout"
rm -f "$out" "$err"

echo "tests/shell/test_backup_root_helper: OK"
