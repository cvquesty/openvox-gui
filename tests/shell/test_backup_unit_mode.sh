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

echo "tests/shell/test_backup_unit_mode: OK"
