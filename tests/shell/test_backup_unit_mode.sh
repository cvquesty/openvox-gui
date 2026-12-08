#!/usr/bin/env bash
# OpenVox systemd units are installed mode 0644, and the GUI user joins bolt.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "  FAIL  $*" >&2; exit 1; }
pass() { echo "  OK  $*"; }

units=(
  openvox-gui.service
  openvox-gui-provisioner.service
  openvox-gui-fleet-health.service
  openvox-gui-fleet-health.timer
  openvox-gui-backup.service
  openvox-gui-backup.timer
  openvox-repo-sync.service
  openvox-repo-sync.timer
)

for script in install.sh scripts/deploy.sh scripts/update_local.sh; do
  [[ -f "$script" ]] || fail "missing $script"
  def=$(grep -n '^chmod_openvox_units()' "$script" | head -1 | cut -d: -f1)
  [[ -n "$def" ]] || fail "$script does not define chmod_openvox_units"
  calls=$(grep -c 'chmod_openvox_units' "$script")
  [[ "$calls" -ge 2 ]] || fail "$script defines chmod_openvox_units but never calls it"
  grep -q 'chmod 0644 "/etc/systemd/system/${unit}"' "$script" \
    || fail "$script does not chmod units to 0644"
  for unit in "${units[@]}"; do
    grep -q "$unit" "$script" || fail "$script unit list is missing $unit"
  done
  grep -q 'getent group bolt' "$script" || fail "$script does not check for the bolt group"
  grep -q 'usermod -aG bolt' "$script" || fail "$script does not add the service user to bolt"
  pass "$script sets unit mode 0644 and joins bolt when the group exists"
done

bolt_user=$(grep -n 'useradd -r -m -s /bin/bash bolt' install.sh | head -1 | cut -d: -f1)
bolt_group=$(grep -n 'usermod -aG bolt' install.sh | head -1 | cut -d: -f1)
[[ -n "$bolt_user" && -n "$bolt_group" && "$bolt_group" -gt "$bolt_user" ]] \
  || fail "install.sh joins bolt before the bolt user/group can exist"
pass "install.sh joins bolt after the bolt user is created"

# Backup and fleet-health must order after, pull in, and wait for the GUI.
for unit in config/openvox-gui-backup.service config/openvox-gui-fleet-health.service; do
  grep -Eq '^After=.*openvox-gui\.service' "$unit" || fail "$unit is not After=openvox-gui.service"
  grep -Eq '^Wants=.*openvox-gui\.service' "$unit" || fail "$unit does not Want openvox-gui.service"
  grep -Eq '^ExecStartPre=.*scripts/wait_for_gui\.py' "$unit" || fail "$unit does not wait for the GUI health endpoint"
  grep -Eq '^Requires=.*openvox-gui\.service' "$unit" && fail "$unit must not Require openvox-gui.service"
  grep -Eq '^EnvironmentFile=.*config/\.env' "$unit" || fail "$unit does not load config/.env for the wait settings"
  pass "$unit orders after, wants, and waits for the GUI"
done
for script in install.sh scripts/deploy.sh scripts/update_local.sh; do
  grep -q 'wait_for_gui\.py' "$script" || fail "$script does not install scripts/wait_for_gui.py"
  pass "$script installs wait_for_gui.py"
done
[[ -f scripts/wait_for_gui.py ]] || fail "missing scripts/wait_for_gui.py"
python3 -m py_compile scripts/wait_for_gui.py || fail "wait_for_gui.py does not compile"
pass "scripts/wait_for_gui.py present and compiles"

echo "tests/shell/test_backup_unit_mode: OK"
