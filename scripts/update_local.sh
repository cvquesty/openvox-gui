#!/bin/bash
###############################################################################
# OpenVox GUI Local Update Script
#
# Updates an existing OpenVox GUI installation on the local server.
#
# Architecture:
#   - A git repository is cloned somewhere on the server (the "source repo"),
#     typically ~/openvox-gui or wherever you originally ran 'git clone'.
#   - The running installation lives at /opt/openvox-gui (the "install dir").
#     This directory is NOT a git repo — it is a deployment target.
#   - This script pulls the latest code in the source repo, then deploys
#     the updated files to the install dir, preserving data and config.
#
# Usage:
#   cd ~/openvox-gui                               # your git clone
#   git pull origin main                           # get latest code
#   sudo ./scripts/update_local.sh                 # deploy to /opt
#   sudo ./scripts/update_local.sh --skip-backup   # skip backup step
#   sudo ./scripts/update_local.sh --force         # update even if up-to-date
#
#   # Recommended: use the holistic maintenance program around the update
#   ovox maintenance enable -m "Applying GUI update" -e "25 minutes" -y
#   sudo ./scripts/update_local.sh
#   ovox maintenance disable
#
# Requirements:
#   - Root or sudo privileges
#   - Python 3.10+, Node.js 18+ (for frontend build)
#
# Maintenance Program:
#   The project includes a full maintenance system (static themed pages,
#   backend 503 middleware, and `ovox maintenance` commands). See
#   maintenance/README.md for the complete operator workflow.
###############################################################################

set -euo pipefail

# Heredoc Safety Note (see install.sh for full policy):
# Prefer quoted heredocs. Only use unquoted when ${VAR} expansion is needed.
# Never put backticks or command substitution inside heredocs.

# ─── Configuration ─────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${SCRIPT_DIR%/scripts}"
INSTALL_DIR="/opt/openvox-gui"
BACKUP_BASE="/backup/openvox-gui"
SERVICE_NAME="openvox-gui"

# Detect app port from installed .env or default to 4567
APP_PORT="4567"
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    PORT_LINE=$(grep "^OPENVOX_GUI_APP_PORT=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    if [ -n "$PORT_LINE" ]; then
        APP_PORT="${PORT_LINE#*=}"
    fi
fi

# Detect current APP_HOST (bind address) so we preserve IPv4/IPv6/dual choice across updates.
# Default :: enables dual-stack on systems that support it.
APP_HOST="::"
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    HOST_LINE=$(grep "^OPENVOX_GUI_APP_HOST=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    if [ -n "$HOST_LINE" ]; then
        APP_HOST="${HOST_LINE#*=}"
    fi
fi

# ─── Colors ────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# ─── Parse Arguments ──────────────────────────────────────────
SKIP_BACKUP="false"
FORCE_UPDATE="false"

for arg in "$@"; do
    case "$arg" in
        --skip-backup) SKIP_BACKUP="true" ;;
        --force)       FORCE_UPDATE="true" ;;
        --auto)        SKIP_BACKUP="false"; FORCE_UPDATE="true" ;;
        --security)    FORCE_UPDATE="true" ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Run this script from your local git clone of openvox-gui."
            echo "It deploys updated files to ${INSTALL_DIR}."
            echo ""
            echo "Options:"
            echo "  --skip-backup   Skip the backup step (not recommended)"
            echo "  --force         Update even if already up-to-date"
            echo "  --auto          For cron: force update, keep backups"
            echo "  --security      Alias for --force (apply security patches)"
            echo "  -h, --help      Show this help"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg"
            exit 1
            ;;
    esac
done

# ─── Preflight ─────────────────────────────────────────────────
if [ "$(id -u)" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run as root (or with sudo).${NC}"
    exit 1
fi

if [ ! -d "${REPO_DIR}/backend" ]; then
    echo -e "${RED}Error: ${REPO_DIR} does not look like an OpenVox GUI source repo.${NC}"
    exit 1
fi

if [ ! -d "${INSTALL_DIR}" ]; then
    echo -e "${RED}Error: ${INSTALL_DIR} does not exist. Run install.sh for first-time setup.${NC}"
    exit 1
fi

# Read current (installed) and new (repo) versions
OLD_VERSION="$(cat "${INSTALL_DIR}/VERSION" 2>/dev/null || echo 'unknown')"
NEW_VERSION="$(cat "${REPO_DIR}/VERSION" 2>/dev/null || echo 'unknown')"

# Detect git branch for display (helps when switching between stable/beta)
REPO_BRANCH="unknown"
if [ -d "${REPO_DIR}/.git" ]; then
    REPO_BRANCH="$(cd "${REPO_DIR}" && git rev-parse --abbrev-ref HEAD 2>/dev/null || echo 'unknown')"
fi
OLD_BRANCH="$(cat "${INSTALL_DIR}/.deployed-branch" 2>/dev/null || echo 'unknown')"

echo ""
echo -e "${BOLD}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║          OpenVox GUI Local Update                     ║${NC}"
echo -e "${BOLD}╚═══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  ${BOLD}Source repo:${NC}      ${REPO_DIR}"
echo -e "  ${BOLD}Install directory:${NC} ${INSTALL_DIR}"
echo -e "  ${BOLD}Installed version:${NC} ${OLD_VERSION}"
echo -e "  ${BOLD}Repo version:${NC}     ${NEW_VERSION}"
echo -e "  ${BOLD}Repo branch:${NC}      ${REPO_BRANCH}"
if [ "$OLD_BRANCH" != "unknown" ] && [ "$OLD_BRANCH" != "$REPO_BRANCH" ]; then
    echo -e "  ${YELLOW}⚠ Branch switch:${NC}  ${OLD_BRANCH} → ${REPO_BRANCH}"
fi
echo ""

if [ "$OLD_VERSION" = "$NEW_VERSION" ] && [ "$OLD_BRANCH" = "$REPO_BRANCH" ] && [ "$FORCE_UPDATE" = "false" ]; then
    echo -e "${GREEN}Already up-to-date (${OLD_VERSION} on ${REPO_BRANCH}).${NC} Use --force to re-apply anyway."
    exit 0
fi

TOTAL_STEPS=7

log_step() { echo -e "\n${BLUE}[$1/${TOTAL_STEPS}]${NC} ${BOLD}${2:-}${NC}"; }
log_ok()   { echo -e "  ${GREEN}✔${NC} $1"; }
log_warn() { echo -e "  ${YELLOW}⚠${NC} $1"; }
log_err()  { echo -e "  ${RED}✘${NC} $1"; }
log_info() { echo -e "  ${CYAN}→${NC} $1"; }

# ─── Step 1: Backup ───────────────────────────────────────────
log_step 1 "Backup"

if [ "$SKIP_BACKUP" = "true" ]; then
    log_warn "Skipping backup (--skip-backup)"
else
    TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
    BACKUP_DIR="${BACKUP_BASE}/${TIMESTAMP}"
    mkdir -p "${BACKUP_DIR}"
    cp -a "${INSTALL_DIR}/data" "${BACKUP_DIR}/data" 2>/dev/null || true
    cp -a "${INSTALL_DIR}/config" "${BACKUP_DIR}/config" 2>/dev/null || true
    cp "${INSTALL_DIR}/VERSION" "${BACKUP_DIR}/VERSION" 2>/dev/null || true
    log_ok "Backup created at ${BACKUP_DIR}"

    # Prune backups older than 30 days
    find "${BACKUP_BASE}" -maxdepth 1 -type d -mtime +30 -exec rm -rf {} \; 2>/dev/null || true
fi

# ─── Step 2: Deploy Updated Files ────────────────────────────
log_step 2 "Deploy Files from Repo"

# Copy backend (rm-then-copy to avoid stale files)
rm -rf "${INSTALL_DIR}/backend"
cp -a "${REPO_DIR}/backend" "${INSTALL_DIR}/"
log_ok "Deployed backend"

# Copy VERSION file
cp "${REPO_DIR}/VERSION" "${INSTALL_DIR}/VERSION"
log_ok "Deployed VERSION"

# Write a build-specific version for this deploy (git sha based when possible)
BASE_VERSION=$(cat "${REPO_DIR}/VERSION" 2>/dev/null || echo "unknown")
if [ -d "${REPO_DIR}/.git" ]; then
    GIT_SHA=$(cd "${REPO_DIR}" && git rev-parse --short HEAD 2>/dev/null || echo "nogit")
    BUILD_ID="${BASE_VERSION}+${GIT_SHA}"
else
    BUILD_ID="${BASE_VERSION}+$(date +%Y%m%d%H%M%S)"
fi
echo "$BUILD_ID" > "${INSTALL_DIR}/VERSION.build"
log_ok "Wrote build version: ${BUILD_ID}"

# Copy scripts — canonical runtime set (keep in sync with install.sh + deploy.sh).
for script in \
    enc.py \
    manage_users.py \
    deploy.sh \
    update_local.sh \
    update_remote.sh \
    sync-openvox-repo.sh \
    r10k-deploy.sh \
    r10k-stage-activate.sh \
    ensure-sudoers.sh \
    generate_fleet_health_report.py \
    wait_for_gui.py \
    ca-reject-csr.sh \
    enable-console-orchestration.sh \
    install-openvox-enc-plugin.sh \
    fix-console-bolt-inventory.sh \
    apply-singleton-bolt-layout.sh \
    bootstrap-compiler.sh \
    bootstrap-compiler-enc.sh \
    bootstrap-openvox-gui-db.sh \
    ensure-pg-client.sh \
    backup-root-helper.py \
    hiera-list-remote.py \
    list-classes-remote.py \
    list-environments-remote.py \
    read-logs-remote.py \
    generate_bolt_token.py \
    cluster-preflight.sh \
    estate-health-check.sh \
    ensure-puppetdb-spock.sh \
    seed-bolt-known-hosts.sh \
    pick_ca_server.py
do
    if [ -f "${REPO_DIR}/scripts/${script}" ]; then
        cp "${REPO_DIR}/scripts/${script}" "${INSTALL_DIR}/scripts/${script}"
        chmod +x "${INSTALL_DIR}/scripts/${script}"
    fi
done
log_ok "Deployed scripts"

# Operator docs
if [ -d "${REPO_DIR}/docs" ]; then
    rm -rf "${INSTALL_DIR}/docs"
    cp -a "${REPO_DIR}/docs" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/docs" 2>/dev/null || true
    log_ok "Deployed docs/"
fi

# etc/ examples (do not overwrite operator live files)
mkdir -p "${INSTALL_DIR}/etc"
for etcf in allowed-environments.txt.example installer-ip-allowlist.txt.example README.md; do
    if [ -f "${REPO_DIR}/etc/${etcf}" ]; then
        cp -f "${REPO_DIR}/etc/${etcf}" "${INSTALL_DIR}/etc/${etcf}"
    fi
done

# Deploy ovox CLI source (pip package) so the venv can be refreshed with latest CLI
if [ -d "${REPO_DIR}/ovox" ]; then
    rm -rf "${INSTALL_DIR}/ovox"
    cp -a "${REPO_DIR}/ovox" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/ovox" 2>/dev/null || true
    log_ok "Deployed ovox CLI package source"
fi

# Stage agent installer templates (3.3.5-1+). The actual rendered
# install.bash / install.ps1 in /opt/openvox-pkgs/ are produced
# in Step 6b; these copies in INSTALL_DIR/packages/ are what the
# backend router serves via /api/installer/script/* if the
# puppetserver mount isn't reachable.
if [ -d "${REPO_DIR}/packages" ]; then
    mkdir -p "${INSTALL_DIR}/packages"
    for tmpl in install.bash install.ps1; do
        if [ -f "${REPO_DIR}/packages/${tmpl}" ]; then
            cp "${REPO_DIR}/packages/${tmpl}" "${INSTALL_DIR}/packages/${tmpl}"
            chmod 0644 "${INSTALL_DIR}/packages/${tmpl}"
        fi
    done
    log_ok "Deployed agent installer templates"
fi

# Copy frontend source (rm-then-copy to avoid stale files)
rm -rf "${INSTALL_DIR}/frontend"
cp -a "${REPO_DIR}/frontend" "${INSTALL_DIR}/"
log_ok "Deployed frontend source"

# Deploy bolt-plugin and, when the bolt user exists, refresh the live
# module at /etc/puppetlabs/bolt/modules/openvox_enc (GitHub #102).
# A tree without bolt-plugin/ (historical 2.x) warns and removes the
# staged copy instead of failing the update.
bash "${REPO_DIR}/scripts/install-openvox-enc-plugin.sh" \
    --repo-dir "${REPO_DIR}" \
    --install-dir "${INSTALL_DIR}"
if [ -d "${INSTALL_DIR}/bolt-plugin/openvox_enc" ]; then
    log_ok "Deployed bolt-plugin"
fi

# Ensure the maintenance pages directory is deployed/updated. These provide the
# branded static "Under Maintenance" HTML that Apache serves when the flag is
# present. The update process will automatically raise/lower the flag around
# the risky parts of the deploy.
if [ -d "${REPO_DIR}/maintenance" ]; then
    rm -rf "${INSTALL_DIR}/maintenance"
    cp -a "${REPO_DIR}/maintenance" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/maintenance" 2>/dev/null || true
    log_ok "Deployed maintenance pages (formal + casual)"
fi

# Check common control-repo locations first. If the fact is already present
# (and executable) in e.g. site/profiles/facts.d/, it should be automatically
# pluginsynced to classified nodes — no need to nag.
PUPPET_CODEDIR="${PUPPET_CODEDIR:-/etc/puppetlabs/code}"
FACT_CANDIDATES=(
    "${PUPPET_CODEDIR}/environments/production/site/profiles/facts.d/puppet_agent_disabled"
    "${PUPPET_CODEDIR}/environments/production/site/profile/facts.d/puppet_agent_disabled"
    "${PUPPET_CODEDIR}/environments/production/modules/profile/facts.d/puppet_agent_disabled"
    "${PUPPET_CODEDIR}/environments/production/modules/profiles/facts.d/puppet_agent_disabled"
)
DETECTED_PUPPET_AGENT_DISABLED_FACT=""
for cand in "${FACT_CANDIDATES[@]}"; do
    if [ -f "$cand" ] && [ -x "$cand" ]; then
        DETECTED_PUPPET_AGENT_DISABLED_FACT="$cand"
        break
    fi
done
if [ -n "$DETECTED_PUPPET_AGENT_DISABLED_FACT" ]; then
    log_ok "puppet_agent_disabled fact detected in control repo at ${DETECTED_PUPPET_AGENT_DISABLED_FACT}"
    log_info "  Pluginsync (or equivalent) assumed for classified nodes."
fi

# Deploy/update the puppet_agent_disabled external fact (for Node Health)
# This is a convenience copy on the GUI server only (for reference / copy-paste).
# The actual fact is expected to live in your control repo so it gets
# automatically pluginsynced.
mkdir -p "${INSTALL_DIR}/share/facts.d"
FACT_SRC="${REPO_DIR}/share/facts.d/puppet_agent_disabled"
FACT_DST="${INSTALL_DIR}/share/facts.d/puppet_agent_disabled"
WAS_PRESENT=false
[ -f "$FACT_DST" ] && WAS_PRESENT=true

if [ -f "$FACT_SRC" ]; then
    cp "$FACT_SRC" "$FACT_DST"
    chmod +x "$FACT_DST"
    if [ "$WAS_PRESENT" = "false" ]; then
        log_ok "Installed puppet_agent_disabled external fact for the first time (bash, exact name)"
        if [ -z "$DETECTED_PUPPET_AGENT_DISABLED_FACT" ]; then
            log_info "  IMPORTANT: Copy ${FACT_DST} into your Puppet module (e.g. site/profile/facts.d/puppet_agent_disabled)"
            log_info "  and ensure it is executable in your module so agents receive it via pluginsync."
            log_info "  See docs/puppet-agent-disabled-fact.md and the Metrics | Node Health page."
        fi
    else
        log_ok "Updated puppet_agent_disabled fact (executable bash, exact name)"
    fi
else
    log_warn "puppet_agent_disabled fact missing from repo — Node Health may need manual fact setup"
fi

# Record which branch was deployed (used for branch-switch detection)
echo "${REPO_BRANCH}" > "${INSTALL_DIR}/.deployed-branch"

# ─── Maintenance Mode (Holistic Program) ─────────────────────────
# Automatically show the branded maintenance page while this update runs.
MAINT_DATA_DIR="${INSTALL_DIR}/data"
MAINT_FLAG="${MAINT_DATA_DIR}/maintenance.flag"
MAINT_JSON="${MAINT_DATA_DIR}/maintenance.json"
MAINT_DIR="${INSTALL_DIR}/maintenance"
MAINT_HTML="${MAINT_DIR}/maintenance.html"
MAINT_DEFAULT_HTML="${MAINT_DIR}/maintenance-formal.html"

enable_maintenance_page() {
    local msg="${1:-Applying OpenVox GUI update}"
    local eta="${2:-20 minutes}"
    log_info "Enabling maintenance mode..."
    if [ ! -f "${MAINT_DEFAULT_HTML}" ] && [ -d "${REPO_DIR}/maintenance" ]; then
        rm -rf "${MAINT_DIR}"
        cp -a "${REPO_DIR}/maintenance" "${MAINT_DIR}/"
        chmod -R a+rX "${MAINT_DIR}" 2>/dev/null || true
    fi
    if [ -f "${MAINT_DEFAULT_HTML}" ]; then
        cp -f "${MAINT_DEFAULT_HTML}" "${MAINT_HTML}" 2>/dev/null || true
        chmod 644 "${MAINT_HTML}" 2>/dev/null || true
    fi
    mkdir -p "${MAINT_DATA_DIR}"
    cat > "${MAINT_JSON}" << EOF
{
  "enabled": true,
  "started_at": "$(date -Iseconds)",
  "message": "${msg}",
  "eta": "${eta}",
  "activated_by": "administrator"
}
EOF
    chmod 644 "${MAINT_JSON}" 2>/dev/null || true
    touch "${MAINT_FLAG}"
    chmod 644 "${MAINT_FLAG}" 2>/dev/null || true
    chmod 755 "${MAINT_DATA_DIR}" 2>/dev/null || true
    systemctl reload httpd 2>/dev/null || systemctl reload apache2 2>/dev/null || true
    log_ok "Maintenance page is active"
}

disable_maintenance_page() {
    log_info "Disabling maintenance mode..."
    rm -f "${MAINT_FLAG}" "${MAINT_JSON}" 2>/dev/null || true
    systemctl reload httpd 2>/dev/null || systemctl reload apache2 2>/dev/null || true
}

trap 'disable_maintenance_page' EXIT ERR INT TERM

# Raise maintenance page as early as possible (before we touch the running service or files)
enable_maintenance_page "The OpenVox GUI is being updated. Please try again in a few minutes." "25 minutes"

# Always backup the data directory (local ENC, users, history, reports, etc.)
# before code changes. This is our automatic failback if the GUI DB goes empty.
BACKUP_TS=$(date +%Y%m%d-%H%M%S)
BACKUP_DIR="/backup/openvox-gui-data-${BACKUP_TS}"
mkdir -p "$BACKUP_DIR"
if [ -d "${INSTALL_DIR}/data" ]; then
    cp -a "${INSTALL_DIR}/data" "$BACKUP_DIR/" 2>/dev/null || true
    log_ok "Backed up data dir to $BACKUP_DIR (failback for lost classification/users/etc.)"
    # Rotate — keep last 14
    ls -1dt /backup/openvox-gui-data-* 2>/dev/null | tail -n +15 | xargs rm -rf -- 2>/dev/null || true
fi

# Update systemd service file (substitute INSTALL_DIR, preserve existing user/port)
SERVICE_USER="puppet"
SERVICE_GROUP="puppet"
APP_HOST="0.0.0.0"
APP_PORT_CFG="${APP_PORT}"
# Worker count: prefer OPENVOX_GUI_UVICORN_WORKERS from .env, then UVICORN_WORKERS
# env, then a small auto-scale from nproc (cap 8). See docs/PERFORMANCE.md.
UVICORN_WORKERS="2"
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    _UW_LINE=$(grep -E '^OPENVOX_GUI_UVICORN_WORKERS=' "${INSTALL_DIR}/config/.env" 2>/dev/null | tail -1 || true)
    if [ -n "$_UW_LINE" ]; then
        UVICORN_WORKERS="${_UW_LINE#*=}"
    fi
fi
if [ -n "${UVICORN_WORKERS_OVERRIDE:-}" ]; then
    UVICORN_WORKERS="${UVICORN_WORKERS_OVERRIDE}"
fi
# Sanitize: positive integer only
if ! [[ "${UVICORN_WORKERS}" =~ ^[1-9][0-9]*$ ]]; then
    UVICORN_WORKERS=2
fi
# Soft auto-scale when still at default 2 and host has more cores (lab/prod).
if [ "${UVICORN_WORKERS}" = "2" ] && command -v nproc >/dev/null 2>&1; then
    _NCPU=$(nproc 2>/dev/null || echo 2)
    if [ "${_NCPU}" -ge 4 ]; then
        # leave 1–2 cores for Puppet Server / PDB on co-located hosts
        UVICORN_WORKERS=$(( _NCPU > 6 ? 4 : 2 ))
        [ "${_NCPU}" -ge 8 ] && UVICORN_WORKERS=4
    fi
fi
if [ -f /etc/systemd/system/openvox-gui.service ]; then
    UNIT_USER=$(grep "^User=" /etc/systemd/system/openvox-gui.service 2>/dev/null | cut -d= -f2)
    [ -n "$UNIT_USER" ] && SERVICE_USER="$UNIT_USER"
    UNIT_GROUP=$(grep "^Group=" /etc/systemd/system/openvox-gui.service 2>/dev/null | cut -d= -f2)
    [ -n "$UNIT_GROUP" ] && SERVICE_GROUP="$UNIT_GROUP"
fi

# Detect PUPPET_SERVER_HOST early (needed for the sudoers letsencrypt rule below)
PUPPET_SERVER_HOST=""
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    PSH_LINE=$(grep "^OPENVOX_GUI_PUPPET_SERVER_HOST=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    [ -n "$PSH_LINE" ] && PUPPET_SERVER_HOST="${PSH_LINE#*=}"
fi
[ -z "$PUPPET_SERVER_HOST" ] && PUPPET_SERVER_HOST=$(hostname -f)

# Ensure /etc/puppetlabs/bolt exists so the GUI can manage bolt-project.yaml
# and inventory.yaml via the Orchestration > Configuration tab.
# We deliberately do NOT chown it here. Ownership is a site policy decision:
# many environments (including production fleets using a dedicated `bolt`
# user + GUI-driven dynamic inventory) want `bolt:bolt` or a `bolt` group.
# The GUI service (puppet user) accesses the directory via scoped sudo rules
# (cat for reads, bolt subcommands for execution and writes).
mkdir -p /etc/puppetlabs/bolt
# CIS /tmp is noexec. OpenBolt script run needs an executable tmpdir that
# already exists (`mkdir -m 700 $tmpdir/<uuid>` has no -p).
if id bolt &>/dev/null; then
    install -d -o bolt -g bolt -m 0700 /home/bolt /home/bolt/.bolt /home/bolt/.bolt/tmp
    log_ok "Ensured /home/bolt/.bolt/tmp (OpenBolt ssh.tmpdir)"
fi

# OpenVox units must be mode 0644. A root umask of 027 otherwise
# creates them 0640 root:root, and the GUI service user cannot read
# them while building a backup.
chmod_openvox_units() {
    local unit
    for unit in \
        openvox-gui.service \
        openvox-gui-provisioner.service \
        openvox-gui-fleet-health.service \
        openvox-gui-fleet-health.timer \
        openvox-gui-backup.service \
        openvox-gui-backup.timer \
        openvox-repo-sync.service \
        openvox-repo-sync.timer
    do
        if [ -f "/etc/systemd/system/${unit}" ]; then
            chmod 0644 "/etc/systemd/system/${unit}"
        fi
    done
}

sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${REPO_DIR}/config/openvox-gui.service" \
    | sed "s|User=puppet|User=${SERVICE_USER}|" \
    | sed "s|Group=puppet|Group=${SERVICE_GROUP}|" \
    > /etc/systemd/system/openvox-gui.service

# Inject/override the bind host (preserves user's IPv4/IPv6/dual choice from previous install)
sed -i "s/--host [^ ]*/--host ${APP_HOST}/g" /etc/systemd/system/openvox-gui.service

# Inject worker count (template ships with --workers 2)
if grep -q -- '--workers ' /etc/systemd/system/openvox-gui.service 2>/dev/null; then
    sed -i "s/--workers [0-9][0-9]*/--workers ${UVICORN_WORKERS}/g" /etc/systemd/system/openvox-gui.service
else
    sed -i "s|^ExecStart=\(.*\)$|ExecStart=\1 --workers ${UVICORN_WORKERS}|" /etc/systemd/system/openvox-gui.service
fi
log_info "uvicorn workers: ${UVICORN_WORKERS}"

# If SSL is enabled in .env, add SSL flags to ExecStart
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    SSL_LINE=$(grep "^OPENVOX_GUI_SSL_ENABLED=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    if [ "$SSL_LINE" = "OPENVOX_GUI_SSL_ENABLED=true" ]; then
        SSL_CERT_LINE=$(grep "^OPENVOX_GUI_SSL_CERT_PATH=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
        SSL_KEY_LINE=$(grep "^OPENVOX_GUI_SSL_KEY_PATH=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
        SSL_CERT="${SSL_CERT_LINE#*=}"
        SSL_KEY="${SSL_KEY_LINE#*=}"
        if [ -n "$SSL_CERT" ] && [ -n "$SSL_KEY" ]; then
            # Append SSL flags to ExecStart if not already present
            CURRENT_EXEC=$(grep "^ExecStart=" /etc/systemd/system/openvox-gui.service 2>/dev/null || true)
            if [[ "$CURRENT_EXEC" != *"--ssl-certfile"* ]]; then
                sed -i "s|^ExecStart=\(.*\)$|ExecStart=\1 --ssl-certfile ${SSL_CERT} --ssl-keyfile ${SSL_KEY}|" /etc/systemd/system/openvox-gui.service
            fi
        fi
    fi
fi

systemctl daemon-reload
chmod_openvox_units
log_ok "Updated systemd service file (workers=${UVICORN_WORKERS})"

# Update sudoers rules via the centralized manager (Option 1 / issue #36).
#
# See scripts/ensure-sudoers.sh for the full policy explanation:
#   - Only our file is ever touched.
#   - Automatic .bak backup is made before any overwrite.
#   - No rm of any other sudoers.d entries.
#   - Full canonical rules are written so the GUI stays working.
#
# The early PUPPET_SERVER_HOST detection (above) is still required.
ENSURE_SCRIPT="${INSTALL_DIR}/scripts/ensure-sudoers.sh"
SERVICE_USER="${SERVICE_USER}" \
INSTALL_DIR="${INSTALL_DIR}" \
PUPPET_SERVER_HOST="${PUPPET_SERVER_HOST}" \
bash "${ENSURE_SCRIPT}"

log_ok "Updated sudoers rules (via ensure-sudoers.sh)"

log_info "Deployed: ${OLD_VERSION} → ${NEW_VERSION}"

# ─── Step 3: Update Python Dependencies ───────────────────────
log_step 3 "Python Dependencies"

"${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install --quiet -r "${INSTALL_DIR}/backend/requirements.txt"
log_ok "Python dependencies updated"

# Refresh ovox CLI (re-install from the freshly copied source)
if [ -d "${INSTALL_DIR}/ovox" ]; then
    "${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade --force-reinstall "${INSTALL_DIR}/ovox"
    log_ok "ovox CLI refreshed in venv"
    # Ensure /usr/local/bin/ovox symlink exists (idempotent)
    if [ -x "${INSTALL_DIR}/venv/bin/ovox" ]; then
        mkdir -p /usr/local/bin
        ln -sf "${INSTALL_DIR}/venv/bin/ovox" /usr/local/bin/ovox
    fi

    # Guarantee the reported version matches the deployed ovox/VERSION
    if [ -f "${INSTALL_DIR}/ovox/VERSION" ]; then
        VER=$(cat "${INSTALL_DIR}/ovox/VERSION")
        SITE_PKG=""
        for f in "${INSTALL_DIR}"/venv/lib/python3.*/site-packages/ovox/__init__.py; do
            if [ -f "$f" ]; then
                SITE_PKG="$f"
                break
            fi
        done
        if [ -n "$SITE_PKG" ]; then
            sed -i "s/^__version__ = .*/__version__ = \"${VER}\"/" "$SITE_PKG" 2>/dev/null || true
        fi
    fi
fi

# ─── Step 3b: Database Migrations ────────────────────────────
# Run Alembic migrations to apply any schema changes introduced by
# the new version. For existing installations that predate Alembic,
# 'stamp head' marks the database as current without running any DDL.
# For new installations, create_all() already created the tables and
# the baseline migration is a no-op.
if [ -f "${INSTALL_DIR}/backend/alembic.ini" ]; then
    cd "${INSTALL_DIR}/backend"
    # Check if alembic_version table exists (has Alembic been initialized?)
    HAS_ALEMBIC=$("${INSTALL_DIR}/venv/bin/python" -c "
import sqlite3, sys
try:
    conn = sqlite3.connect('${INSTALL_DIR}/data/openvox_gui.db')
    conn.execute('SELECT 1 FROM alembic_version LIMIT 1')
    print('yes')
except:
    print('no')
" 2>/dev/null)

    if [ "$HAS_ALEMBIC" = "yes" ]; then
        # Database already has Alembic — run any pending migrations
        "${INSTALL_DIR}/venv/bin/alembic" upgrade head 2>/dev/null
        log_ok "Database migrations applied"
    else
        # First time with Alembic — stamp the baseline without running DDL
        "${INSTALL_DIR}/venv/bin/alembic" stamp head 2>/dev/null
        log_ok "Database migration baseline stamped"
    fi
else
    log_info "No alembic.ini found — skipping migrations"
fi

# ─── Step 3c: PostgreSQL client for backups ──────────────────
# Backups of a PostgreSQL app DB run pg_dump on this console.
if [ -x "${INSTALL_DIR}/scripts/ensure-pg-client.sh" ]; then
    if bash "${INSTALL_DIR}/scripts/ensure-pg-client.sh" \
        --env "${INSTALL_DIR}/config/.env" \
        --python "${INSTALL_DIR}/venv/bin/python"; then
        log_ok "PostgreSQL client check passed (or SQLite backend)"
    else
        log_warn "PostgreSQL client tools missing or too old; GUI backups will fail until scripts/ensure-pg-client.sh succeeds"
    fi
fi

# ─── Step 4: Rebuild Frontend ─────────────────────────────────
log_step 4 "Frontend"

if command -v node &>/dev/null; then
    NODE_VERSION=$(node -v | sed 's/v//' | cut -d. -f1)
    if [ "$NODE_VERSION" -ge 18 ]; then
        log_info "Building frontend with Node.js $(node -v)..."
        cd "${INSTALL_DIR}/frontend"
        npm install
        npm run build
        # Ensure logos are in dist
        for logo in openvox-logo.svg openvox-logo-orange.svg; do
            if [ -f "${INSTALL_DIR}/frontend/public/${logo}" ]; then
                cp "${INSTALL_DIR}/frontend/public/${logo}" "${INSTALL_DIR}/frontend/dist/" 2>/dev/null || true
            fi
        done
        log_ok "Frontend built successfully"
    else
        log_warn "Node.js ${NODE_VERSION} found but v18+ required — skipping frontend build"
    fi
else
    log_warn "Node.js not found — skipping frontend build"
fi

if [ ! -d "${INSTALL_DIR}/frontend/dist" ]; then
    log_err "No frontend/dist/ directory. The frontend must be built before the service can run."
    exit 1
fi

# ─── Step 5: Fix Permissions ──────────────────────────────────
log_step 5 "Permissions"

# Detect service user from systemd unit or default to puppet
SERVICE_USER="puppet"
if [ -f /etc/systemd/system/openvox-gui.service ]; then
    UNIT_USER=$(grep "^User=" /etc/systemd/system/openvox-gui.service 2>/dev/null | cut -d= -f2)
    [ -n "$UNIT_USER" ] && SERVICE_USER="$UNIT_USER"
fi

chown -R "${SERVICE_USER}:${SERVICE_USER}" "${INSTALL_DIR}"
chmod 600 "${INSTALL_DIR}/config/.env" 2>/dev/null || true
chmod 755 "${INSTALL_DIR}/scripts/enc.py" 2>/dev/null || true
chmod 755 "${INSTALL_DIR}/frontend/dist/" 2>/dev/null || true
find "${INSTALL_DIR}/frontend/dist/" -type d -exec chmod 755 {} \; 2>/dev/null || true
find "${INSTALL_DIR}/frontend/dist/" -type f -exec chmod 644 {} \; 2>/dev/null || true
# Root-only backup/restore helper. The chown -R above hands the install
# tree to the service user. sudo -n is the only supported way to run it.
if [ -f "${INSTALL_DIR}/scripts/backup-root-helper.py" ]; then
    chown root:root "${INSTALL_DIR}/scripts/backup-root-helper.py"
    chmod 0750 "${INSTALL_DIR}/scripts/backup-root-helper.py"
fi
log_ok "Permissions fixed (owner: ${SERVICE_USER})"

# Belt-and-suspenders: ensure the service user can read Puppet SSL certs
# (owned by 'puppet' group). This is needed for mTLS client cert when
# the GUI fetches node status, trends, lists, etc. from PuppetDB.
usermod -aG puppet "${SERVICE_USER}" 2>/dev/null || true
log_ok "Ensured ${SERVICE_USER} is in the 'puppet' group for Puppet cert access"
# Backups read /etc/puppetlabs/bolt (root:bolt, mode 0640/0660/0770).
# Membership applies when openvox-gui is restarted at the end of the update.
if getent group bolt >/dev/null 2>&1; then
    usermod -aG bolt "${SERVICE_USER}" 2>/dev/null || true
    log_ok "Ensured ${SERVICE_USER} is in the 'bolt' group for backup reads"
fi

# ─── Step 5b: SSL Configuration ──────────────────────────────
# Check if SSL is enabled in .env; if not, offer to enable it
SSL_ENABLED="false"
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    SSL_LINE=$(grep "^OPENVOX_GUI_SSL_ENABLED=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    if [ -n "$SSL_LINE" ]; then
        SSL_ENABLED="${SSL_LINE#*=}"
    fi
fi

if [ "$SSL_ENABLED" != "true" ]; then
    echo ""
    echo -e "${CYAN}SSL is not enabled on port ${APP_PORT}.${NC}"
    read -rp "  Enable SSL using Puppet certs? [y/N]: " SSL_ANSWER
    case "$SSL_ANSWER" in
        [Yy]*)
            SSL_ENABLED="true"
            SSL_CERT_PATH="/etc/puppetlabs/puppet/ssl/certs/$(hostname -f).pem"
            SSL_KEY_PATH="/etc/puppetlabs/puppet/ssl/private_keys/$(hostname -f).pem"
            
            # Update .env with SSL settings
            if [ -f "${INSTALL_DIR}/config/.env" ]; then
                # Remove any existing SSL lines
                sed -i '/^OPENVOX_GUI_SSL_ENABLED=/d' "${INSTALL_DIR}/config/.env"
                sed -i '/^OPENVOX_GUI_SSL_CERT_PATH=/d' "${INSTALL_DIR}/config/.env"
                sed -i '/^OPENVOX_GUI_SSL_KEY_PATH=/d' "${INSTALL_DIR}/config/.env"
                
                # Append SSL settings
                echo "OPENVOX_GUI_SSL_ENABLED=true" >> "${INSTALL_DIR}/config/.env"
                echo "OPENVOX_GUI_SSL_CERT_PATH=${SSL_CERT_PATH}" >> "${INSTALL_DIR}/config/.env"
                echo "OPENVOX_GUI_SSL_KEY_PATH=${SSL_KEY_PATH}" >> "${INSTALL_DIR}/config/.env"
                log_ok "SSL enabled in .env"
            fi
            
            # Regenerate systemd service with SSL flags
            if [ -f /etc/systemd/system/openvox-gui.service ]; then
                # Read current ExecStart, append SSL flags if not present
                CURRENT_EXEC=$(grep "^ExecStart=" /etc/systemd/system/openvox-gui.service 2>/dev/null || true)
                if [[ "$CURRENT_EXEC" != *"--ssl-certfile"* ]]; then
                    sed -i "s|^ExecStart=\(.*\)$|ExecStart=\1 --ssl-certfile ${SSL_CERT_PATH} --ssl-keyfile ${SSL_KEY_PATH}|" /etc/systemd/system/openvox-gui.service
                    systemctl daemon-reload
                    log_ok "Systemd service updated with SSL flags"
                fi
            fi
            ;;
        *)
            log_info "SSL not enabled — keeping HTTP on port ${APP_PORT}"
            ;;
    esac
fi

# ─── Step 6: Agent Installer Feature (3.3.5-1+) ───────────────
# Idempotent setup of /opt/openvox-pkgs/ and the support pieces
# (puppetserver mount, systemd timer, rendered install scripts).
log_step 6 "Agent Installer Feature"

PKG_REPO_DIR="${PKG_REPO_DIR:-/opt/openvox-pkgs}"

# 6a. Pull puppetserver host/port from the deployed .env so the
# rendered install.bash / install.ps1 know where to point agents.
# OPENVOX_GUI_PUPPET_CA_HOST must be read here too: the sed below
# only sees shell variables, so a .env-only CA VIP used to fall
# through to the compiler (#103, @miharp).
PUPPET_SERVER_HOST=""
PUPPET_SERVER_PORT="8140"
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    PSH_LINE=$(grep "^OPENVOX_GUI_PUPPET_SERVER_HOST=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    PSP_LINE=$(grep "^OPENVOX_GUI_PUPPET_SERVER_PORT=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    PCH_LINE=$(grep "^OPENVOX_GUI_PUPPET_CA_HOST=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    [ -n "$PSH_LINE" ] && PUPPET_SERVER_HOST="${PSH_LINE#*=}"
    [ -n "$PSP_LINE" ] && PUPPET_SERVER_PORT="${PSP_LINE#*=}"
    [ -n "$PCH_LINE" ] && OPENVOX_GUI_PUPPET_CA_HOST="${PCH_LINE#*=}"
fi
[ -z "$PUPPET_SERVER_HOST" ] && PUPPET_SERVER_HOST=$(hostname -f)

# Resolve CA VIP. Never bake a compiler hostname as CA_SERVER.
# Prefer .env OPENVOX_GUI_PUPPET_CA_HOST, then cluster_config.json
# ca_vips (fewest-label / master VIP).
_PICK_CA=""
for _cand in \
    "${REPO_DIR}/scripts/pick_ca_server.py" \
    "${INSTALL_DIR}/scripts/pick_ca_server.py" \
    "${SCRIPT_DIR}/pick_ca_server.py"
do
    if [ -f "$_cand" ]; then
        _PICK_CA="$_cand"
        break
    fi
done
CA_RENDER=""
if [ -n "$_PICK_CA" ]; then
    CA_RENDER=$(python3 "$_PICK_CA" \
        --explicit "${PUPPET_CA_HOST:-${OPENVOX_GUI_PUPPET_CA_HOST:-}}" \
        --compile "${PUPPET_SERVER_HOST}" \
        --env-file "${INSTALL_DIR}/config/.env" \
        --cluster-config "${INSTALL_DIR}/data/cluster_config.json" \
        2>/dev/null || true)
fi
unset _PICK_CA _cand
if [ -z "$CA_RENDER" ]; then
    case "${PUPPET_SERVER_HOST}" in
        *compiler*)
            log_warn "CA_SERVER not set; Cluster ca_vips / OPENVOX_GUI_PUPPET_CA_HOST empty. Not baking compiler VIP ${PUPPET_SERVER_HOST}."
            CA_RENDER="__OPENVOX_CA_SERVER__"
            ;;
        *)
            CA_RENDER="${PUPPET_CA_HOST:-${OPENVOX_GUI_PUPPET_CA_HOST:-$PUPPET_SERVER_HOST}}"
            ;;
    esac
fi

# 6b. Create the mirror directory tree (one subdir per upstream source).
# 3.3.5-2 layout: yum/, apt/, windows/, mac/. Old per-platform dirs
# (redhat/, debian/, ubuntu/) are removed if empty.
mkdir -p "${PKG_REPO_DIR}"/{yum,apt,windows,mac}
for old_dir in redhat debian ubuntu; do
    if [ -d "${PKG_REPO_DIR}/${old_dir}" ] && [ -z "$(ls -A "${PKG_REPO_DIR}/${old_dir}" 2>/dev/null)" ]; then
        rmdir "${PKG_REPO_DIR}/${old_dir}"
    fi
done
chmod 0755 "${PKG_REPO_DIR}"
log_info "Mirror dir : ${PKG_REPO_DIR}"

# 6c. Render install.bash / install.ps1. 3.3.5-5+: only the puppetserver
# FQDN is baked in (and a default OpenVox major version); the package
# mirror URL is derived from the server FQDN at agent runtime, so the
# scripts stay self-configuring even if this render step somehow no-ops.
for script in install.bash install.ps1; do
    if [ -f "${INSTALL_DIR}/packages/${script}" ]; then
        sed \
            -e "s|__OPENVOX_PUPPET_SERVER__|${PUPPET_SERVER_HOST}|g" \
            -e "s|__OPENVOX_CA_SERVER__|${CA_RENDER}|g" \
            -e "s|__OPENVOX_DEFAULT_VERSION__|8|g" \
            "${INSTALL_DIR}/packages/${script}" > "${PKG_REPO_DIR}/${script}"
        if [ "$script" = "install.bash" ]; then
            chmod 0755 "${PKG_REPO_DIR}/${script}"
        else
            chmod 0644 "${PKG_REPO_DIR}/${script}"
        fi
    fi
done
log_ok "Rendered install.bash and install.ps1 into ${PKG_REPO_DIR}"

# 6d. Install / refresh the systemd timer + service for nightly sync
INSTALLED_TIMER="false"
for unit in openvox-repo-sync.service openvox-repo-sync.timer; do
    if [ -f "${REPO_DIR}/config/${unit}" ]; then
        cp "${REPO_DIR}/config/${unit}" "/etc/systemd/system/${unit}"
        INSTALLED_TIMER="true"
    fi
done
if [ "$INSTALLED_TIMER" = "true" ]; then
    systemctl daemon-reload 2>/dev/null || true
    log_ok "Installed openvox-repo-sync.{service,timer}"
    # Enable on first install only -- preserves operator's choice
    # to disable the timer on subsequent updates.
    if ! systemctl is-enabled --quiet openvox-repo-sync.timer 2>/dev/null; then
        systemctl enable --now openvox-repo-sync.timer >/dev/null 2>&1 || true
        log_ok "Enabled nightly repo sync (02:30 + random delay)"
    fi
fi

# 6d2. Install / refresh the systemd timer + service for weekly Fleet Health Report.
# Substitute INSTALL_DIR and SERVICE_USER/GROUP (support non-default installs).
FLEET_INSTALLED="false"
SERVICE_GROUP="${SERVICE_GROUP:-puppet}"
# Provisioning worker unit (runs queued builds outside uvicorn).
if [ -f "${REPO_DIR}/config/openvox-gui-provisioner.service" ]; then
    sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${REPO_DIR}/config/openvox-gui-provisioner.service" \
        | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
        | sed "s|SERVICE_GROUP|${SERVICE_GROUP:-puppet}|g" \
        > /etc/systemd/system/openvox-gui-provisioner.service
fi

for unit in openvox-gui-fleet-health.service openvox-gui-fleet-health.timer; do
    if [ -f "${REPO_DIR}/config/${unit}" ]; then
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${REPO_DIR}/config/${unit}" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > "/etc/systemd/system/${unit}"
        FLEET_INSTALLED="true"
    fi
done
if [ "$FLEET_INSTALLED" = "true" ]; then
    systemctl daemon-reload 2>/dev/null || true
    log_ok "Installed openvox-gui-fleet-health.{service,timer}"
    # Enable on first update only (like the sync timer) so operators can disable later.
    if ! systemctl is-enabled --quiet openvox-gui-fleet-health.timer 2>/dev/null; then
        systemctl enable --now openvox-gui-fleet-health.timer >/dev/null 2>&1 || true
        log_ok "Enabled weekly Fleet Health Report timer (Mondays 08:00 America/New_York)"
    fi
fi

# 6d3. Nightly encrypted GUI backup. Enable on first install only.
BACKUP_INSTALLED="false"
for unit in openvox-gui-backup.service openvox-gui-backup.timer; do
    if [ -f "${REPO_DIR}/config/${unit}" ]; then
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${REPO_DIR}/config/${unit}" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > "/etc/systemd/system/${unit}"
        BACKUP_INSTALLED="true"
    fi
done
if [ "$BACKUP_INSTALLED" = "true" ]; then
    systemctl daemon-reload 2>/dev/null || true
    log_ok "Installed openvox-gui-backup.{service,timer}"
    if ! systemctl is-enabled --quiet openvox-gui-backup.timer 2>/dev/null; then
        systemctl enable --now openvox-gui-backup.timer >/dev/null 2>&1 || true
        log_ok "Enabled nightly GUI backup timer (02:15)"
    fi
fi

chmod_openvox_units

# 6e. Drop the puppetserver static-content mount config (only if
# puppetserver is installed locally). Mirror is also reachable via
# the openvox-gui port as a fallback.
PS_CONF_D="/etc/puppetlabs/puppetserver/conf.d"
RESTART_PUPPETSERVER_HINT="false"
if [ -d "$PS_CONF_D" ] && [ -f "${REPO_DIR}/config/openvox-pkgs-webserver.conf" ]; then
    NEW_MOUNT_HASH=$(sed "s|/opt/openvox-pkgs|${PKG_REPO_DIR}|g" \
        "${REPO_DIR}/config/openvox-pkgs-webserver.conf" | shasum | awk '{print $1}')
    OLD_MOUNT_HASH="(none)"
    [ -f "${PS_CONF_D}/openvox-pkgs-webserver.conf" ] && \
        OLD_MOUNT_HASH=$(shasum "${PS_CONF_D}/openvox-pkgs-webserver.conf" | awk '{print $1}')
    if [ "$NEW_MOUNT_HASH" != "$OLD_MOUNT_HASH" ]; then
        sed "s|/opt/openvox-pkgs|${PKG_REPO_DIR}|g" \
            "${REPO_DIR}/config/openvox-pkgs-webserver.conf" \
            > "${PS_CONF_D}/openvox-pkgs-webserver.conf"
        chmod 0644 "${PS_CONF_D}/openvox-pkgs-webserver.conf"
        log_ok "Installed/updated puppetserver static-content mount"
        RESTART_PUPPETSERVER_HINT="true"
    fi
fi

# 6f. Permissions
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${PKG_REPO_DIR}" 2>/dev/null || true
chmod -R a+rX "${PKG_REPO_DIR}" 2>/dev/null || true

if [ "$RESTART_PUPPETSERVER_HINT" = "true" ]; then
    log_warn "Restart puppetserver to activate /packages on port 8140:"
    log_info "  sudo systemctl restart puppetserver"
fi

# 6g. First-sync prompt for interactive upgrades (3.3.5-4+)
#
# When an existing installation gets upgraded to a release that
# introduced the agent installer, the local mirror under
# ${PKG_REPO_DIR} starts out empty.  Without packages mirrored,
# `curl ... | sudo bash` on a fresh agent host will succeed in
# fetching install.bash but fail during the actual package install
# step.  The systemd timer will populate it overnight at 02:30, but
# operators who want it ready *now* should be offered the choice
# during the upgrade -- not be forced to discover the empty-mirror
# state from a failed agent install later.
#
# Skipped in --auto / --force mode (cron / unattended security
# updates) so nightly auto-updates don't surprise operators with
# multi-GB downloads.
MIRROR_HAS_CONTENT="false"
for marker in \
    "${PKG_REPO_DIR}/yum/openvox8" \
    "${PKG_REPO_DIR}/yum/openvox9" \
    "${PKG_REPO_DIR}/apt/dists" \
    "${PKG_REPO_DIR}/windows/openvox8" \
    "${PKG_REPO_DIR}/windows/openvox9" \
    "${PKG_REPO_DIR}/mac/openvox8" \
    "${PKG_REPO_DIR}/mac/openvox9"; do
    if [ -d "$marker" ] && [ -n "$(ls -A "$marker" 2>/dev/null)" ]; then
        MIRROR_HAS_CONTENT="true"
        break
    fi
done

if [ "$MIRROR_HAS_CONTENT" = "false" ] && \
   [ "$FORCE_UPDATE" != "true" ] && \
   [ -t 0 ]; then
    echo ""
    echo -e "${CYAN}The local OpenVox package mirror at ${PKG_REPO_DIR} is empty.${NC}"
    echo "  Without it, agents installed via 'curl ... | sudo bash' will"
    echo "  fail at the package-install step. The first sync downloads"
    echo "  roughly 1-2 GB and can take 15-45 minutes; subsequent syncs"
    echo "  are incremental."
    echo ""
    echo "  The systemd timer will populate the mirror at 02:30 in any"
    echo "  case, so this is a 'do you want it ready now?' choice."
    read -rp "  Run initial sync now? [y/N]: " SYNC_ANSWER
    case "$SYNC_ANSWER" in
        [Yy]*)
            log_info "Running initial OpenVox repo sync (this may take a while)..."
            if "${INSTALL_DIR}/scripts/sync-openvox-repo.sh" --quiet; then
                log_ok "Initial sync complete"
            else
                log_warn "Initial sync reported errors -- check /opt/openvox-gui/logs/repo-sync.log"
            fi
            ;;
        *)
            log_info "Skipping initial sync (timer will populate at 02:30)"
            log_info "  Trigger from the GUI:  Infrastructure -> Agent Install -> Sync now"
            log_info "  Or from CLI:           sudo systemctl start openvox-repo-sync.service"
            ;;
    esac
fi

# ─── Step 7: Restart & Verify ─────────────────────────────────
log_step 7 "Restart & Verify"

systemctl restart "${SERVICE_NAME}"
if [ -f /etc/systemd/system/openvox-gui-provisioner.service ]; then
    systemctl daemon-reload 2>/dev/null || true
    systemctl enable openvox-gui-provisioner >/dev/null 2>&1 || true
    systemctl restart openvox-gui-provisioner >/dev/null 2>&1 \
        || log_warn "openvox-gui-provisioner did not restart (Provisioning builds will stay queued)"
fi
log_info "Service restarting..."
sleep 2

# Use HTTPS when SSL is enabled (uvicorn won't respond to plain HTTP)
# Use "localhost" (not a literal IP) so the check works whether the service
# is bound to 0.0.0.0, :: (dual-stack), or localhost-only.
# Never send the loopback health check through http_proxy/https_proxy
# (corp Squid will 407 CONNECT 127.0.0.1 and the updater falsely fails).
if [ "$SSL_ENABLED" = "true" ]; then
    HEALTH_URL="https://127.0.0.1:${APP_PORT}/health"
    health_curl() { curl -ksf --noproxy '*' "$@"; }
else
    HEALTH_URL="http://127.0.0.1:${APP_PORT}/health"
    health_curl() { curl -sf --noproxy '*' "$@"; }
fi

HEALTH_OK="false"
for i in $(seq 1 15); do
    if health_curl "${HEALTH_URL}" >/dev/null 2>&1; then
        HEALTH_OK="true"
        break
    fi
    sleep 1
done

if [ "$HEALTH_OK" = "true" ]; then
    HEALTH_RESPONSE=$(health_curl "${HEALTH_URL}" 2>/dev/null)
    log_ok "Service is healthy — ${HEALTH_RESPONSE}"
else
    log_err "Service did not become healthy. Check: journalctl -u ${SERVICE_NAME} -n 50"
    exit 1
fi

# ─── Summary ──────────────────────────────────────────────────
echo ""
echo -e "${GREEN}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║          Update Complete! 🎉                          ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  ${BOLD}Previous version:${NC} ${OLD_VERSION}"
echo -e "  ${BOLD}Current version:${NC}  ${NEW_VERSION}"
echo -e "  ${BOLD}Branch:${NC}           ${REPO_BRANCH}"
if [ "$SKIP_BACKUP" != "true" ]; then
    echo -e "  ${BOLD}Backup:${NC}           ${BACKUP_DIR}"
fi
echo ""
echo -e "  ${BOLD}To switch branches:${NC}"
echo -e "    cd ${REPO_DIR} && git checkout <branch>"
echo -e "    sudo ./scripts/update_local.sh --force"
echo ""
echo -e "  ${BOLD}Service Commands:${NC}"
echo -e "    sudo systemctl status ${SERVICE_NAME}"
echo -e "    sudo journalctl -u ${SERVICE_NAME} -f"
echo ""

echo -e "  ${BOLD}Node Health fact reminder:${NC}"
if [ -n "$DETECTED_PUPPET_AGENT_DISABLED_FACT" ]; then
    echo -e "    Detected in control repo at ${DETECTED_PUPPET_AGENT_DISABLED_FACT}"
    echo -e "    (pluginsync assumed — no further action needed for classified nodes)."
else
    echo -e "    If you haven't deployed it yet to agents:"
    echo -e "      cp ${INSTALL_DIR}/share/facts.d/puppet_agent_disabled \\"
    echo -e "         /path/to/your/module/files/facts.d/puppet_agent_disabled"
    echo -e "      chmod +x that file in your module"
    echo -e "    Then use a file resource in your base profile so agents get it via pluginsync."
    echo -e "    Full instructions: docs/puppet-agent-disabled-fact.md"
fi
echo ""