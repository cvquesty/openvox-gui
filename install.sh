#!/bin/bash
###############################################################################
# OpenVox GUI Installer
#
# Installs the OpenVox GUI web application for managing Puppet infrastructure.
# Supports interactive prompts, answer-file (install.conf), and silent mode.
#
# Usage:
#   ./install.sh                    # Interactive install
#   ./install.sh -c install.conf    # Unattended (answer file)
#   ./install.sh -y                 # Silent with defaults
#   ./install.sh --uninstall        # Remove installation
#   ./install.sh --help             # Show help
#
# Requirements:
#   - Python 3.11+ with venv module
#   - Node.js 18+ and npm (for frontend build, or use pre-built dist/)
#   - Access to PuppetServer SSL certs
#   - Root or sudo privileges
###############################################################################

set -euo pipefail

# Heredoc Safety Note:
# When using heredocs to write files, prefer quoted delimiters (<< 'EOF').
# Only leave them unquoted when variable expansion is required.
# Never embed backticks (`) or $() in heredoc content.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERSION="$(cat "$SCRIPT_DIR/VERSION" 2>/dev/null || echo 'unknown')"
TOTAL_STEPS=11

# ─── Terminal Colors ─────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# ─── Default Configuration ──────────────────────────────────
INSTALL_DIR="/opt/openvox-gui"
APP_PORT="4567"
APP_HOST="::"
UVICORN_WORKERS="2"
APP_DEBUG="false"

# Interpreter used to create the venv. Backend pins need Python >= 3.11
# (SQLAlchemy 2.1). EL8/EL9 default python3 is older; when PYTHON_BIN is
# unset and python3 is too old, step 4 auto-picks python3.13/3.12/3.11 if
# installed, and otherwise installs python3.12 with dnf/yum (EL AppStream)
# or apt (python3.12 + python3.12-venv, else 3.11) unless INSTALL_PYTHON=false.
# Override with PYTHON_BIN=/usr/bin/python3.12 (environment or install.conf).
PYTHON_BIN_EXPLICIT="${PYTHON_BIN:+yes}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

PUPPET_SERVER_HOST="$(hostname -f)"
PUPPET_SERVER_PORT="8140"
# Clustered / dedicated console: CA VIP (not the compiler LB). Empty = same as server host.
PUPPET_CA_HOST=""
PUPPET_CA_PORT="8140"
PUPPETDB_HOST="$(hostname -f)"
PUPPETDB_PORT="8081"

PUPPET_SSL_CERT="/etc/puppetlabs/puppet/ssl/certs/$(hostname -f).pem"
PUPPET_SSL_KEY="/etc/puppetlabs/puppet/ssl/private_keys/$(hostname -f).pem"
PUPPET_SSL_CA="/etc/puppetlabs/puppet/ssl/certs/ca.pem"

# ENC: wire external_nodes on this host when local puppetserver is present.
# auto | true | false — auto configures when puppetserver unit or conf.d exists.
CONFIGURE_ENC="auto"
# Comma-separated GUI API URLs for enc.py (OPENVOX_GUI_API_BASE). Empty = https://localhost:APP_PORT
ENC_API_BASE=""

# Application database: sqlite (default) or postgresql (remote HA / DR)
# When postgresql, bootstrap-openvox-gui-db.sh provisions role, DB, schema, optional Spock.
OPENVOX_GUI_DB_BACKEND="${OPENVOX_GUI_DB_BACKEND:-sqlite}"
# Superuser DSN used only at install to CREATE role/database (not stored as app URL):
#   postgresql://postgres:<superuser-password>@ovdb1.example.com:5432/postgres
OPENVOX_GUI_DB_ADMIN_DSN="${OPENVOX_GUI_DB_ADMIN_DSN:-}"
OPENVOX_GUI_DB_APP_PASSWORD="${OPENVOX_GUI_DB_APP_PASSWORD:-}"
# Comma-separated ovdb hosts for multi-node empty DB + optional Spock (primary first)
OPENVOX_GUI_DB_HOSTS="${OPENVOX_GUI_DB_HOSTS:-}"
OPENVOX_GUI_DB_SPOCK="${OPENVOX_GUI_DB_SPOCK:-false}"
OPENVOX_GUI_DB_REPL_USER="${OPENVOX_GUI_DB_REPL_USER:-}"
OPENVOX_GUI_DB_REPL_PASSWORD="${OPENVOX_GUI_DB_REPL_PASSWORD:-}"

# SSL for the GUI itself (incoming connections on port 4567)
SSL_ENABLED="false"
SSL_CERT_PATH="/etc/puppetlabs/puppet/ssl/certs/$(hostname -f).pem"
SSL_KEY_PATH="/etc/puppetlabs/puppet/ssl/private_keys/$(hostname -f).pem"

PUPPET_CONFDIR="/etc/puppetlabs/puppet"
PUPPET_CODEDIR="/etc/puppetlabs/code"

AUTH_BACKEND="local"
ADMIN_USERNAME="admin"
ADMIN_PASSWORD=""

SERVICE_USER="puppet"
SERVICE_GROUP="puppet"

CONFIGURE_FIREWALL="true"
CONFIGURE_SELINUX="false"
BUILD_FRONTEND="true"
INSTALL_NODEJS="true"
# Install python3.12 from the OS repos when no Python >= 3.11 is found
# (dnf/yum or apt). Set false on air-gapped hosts to get the command instead.
INSTALL_PYTHON="true"
CONFIGURE_BOLT="true"

# Package mirror / agent installer (3.3.5-1+)
PKG_REPO_DIR="/opt/openvox-pkgs"
CONFIGURE_PKG_REPO="true"
INSTALL_PUPPETSERVER_MOUNT="true"
ENABLE_REPO_SYNC_TIMER="true"
RUN_INITIAL_SYNC="false"

# Proxy settings (auto-detected from environment if not set in config)
# NOTE: We use ${VAR:-} form (not bare = "") so that uppercase proxy vars
# (HTTP_PROXY etc) inherited from the caller's environment are preserved.
# This makes the installer work for users who set proxies in /etc/environment,
# profiles, Docker, CI, etc. and for `sudo -E` usage. Lowercase fallbacks are
# also supported for maximum compatibility. Default operation = no proxy.
PROXY_HOST="${PROXY_HOST:-}"
PROXY_PORT="${PROXY_PORT:-}"
PROXY_USER="${PROXY_USER:-}"
PROXY_PASSWORD="${PROXY_PASSWORD:-}"
HTTP_PROXY="${HTTP_PROXY:-}"
HTTPS_PROXY="${HTTPS_PROXY:-}"
NO_PROXY="${NO_PROXY:-}"
PROXY_DISABLED="${PROXY_DISABLED:-false}"

SILENT="false"
CONF_FILE=""
UNINSTALL="false"

# ─── Helper Functions ────────────────────────────────────────

log_step() {
    local step="$1"
    local title="${2:-}"
    echo -e "\n${BLUE}[${step}/${TOTAL_STEPS}]${NC} ${BOLD}${title}${NC}"
}

log_ok() {
    echo -e "  ${GREEN}✔${NC} $1"
}

log_warn() {
    echo -e "  ${YELLOW}⚠${NC} $1"
}

log_err() {
    echo -e "  ${RED}✘${NC} $1"
}

log_info() {
    echo -e "  ${CYAN}→${NC} $1"
}

generate_secret() {
    python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || \
    openssl rand -hex 32 2>/dev/null || \
    head -c 32 /dev/urandom | xxd -p -c 64
}

generate_password() {
    python3 -c "import secrets,string; print(''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(16)))" 2>/dev/null || \
    openssl rand -base64 12 2>/dev/null || \
    head -c 12 /dev/urandom | base64 | tr -d '/+=' | head -c 16
}

prompt() {
    local var_name="$1"
    local prompt_text="$2"
    local default_val="$3"
    
    if [ "$SILENT" = "true" ]; then
        eval "$var_name=\"$default_val\""
        return
    fi
    
    local current_val="${!var_name:-$default_val}"
    read -rp "  ${prompt_text} [${current_val}]: " input
    if [ -n "$input" ]; then
        eval "$var_name=\"$input\""
    else
        eval "$var_name=\"$current_val\""
    fi
}

prompt_password() {
    local var_name="$1"
    local prompt_text="$2"
    
    if [ "$SILENT" = "true" ]; then
        if [ -z "${!var_name}" ]; then
            eval "$var_name=$(generate_password)"
        fi
        return
    fi
    
    while true; do
        read -srp "  ${prompt_text}: " pass1
        echo
        read -srp "  Confirm password: " pass2
        echo
        if [ "$pass1" = "$pass2" ] && [ -n "$pass1" ]; then
            eval "$var_name=\"$pass1\""
            return
        elif [ -z "$pass1" ]; then
            local gen_pass
            gen_pass=$(generate_password)
            eval "$var_name=\"$gen_pass\""
            echo -e "  ${CYAN}→${NC} Auto-generated password: ${BOLD}${gen_pass}${NC}"
            return
        else
            echo -e "  ${RED}Passwords do not match. Try again.${NC}"
        fi
    done
}

prompt_yesno() {
    local var_name="$1"
    local prompt_text="$2"
    local default_val="$3"
    
    if [ "$SILENT" = "true" ]; then
        eval "$var_name=\"$default_val\""
        return
    fi
    
    local yn_default="Y/n"
    [ "$default_val" = "false" ] && yn_default="y/N"
    
    read -rp "  ${prompt_text} [${yn_default}]: " input
    case "${input,,}" in
        y|yes) eval "$var_name=\"true\"" ;;
        n|no)  eval "$var_name=\"false\"" ;;
        *)     eval "$var_name=\"$default_val\"" ;;
    esac
}

detect_app_host() {
    # Respect an explicit "0.0.0.0" from install.conf (user is forcing IPv4-only).
    if [ "${APP_HOST:-}" = "0.0.0.0" ]; then
        return
    fi
    # If a concrete non-auto value was provided, keep it.
    if [ -n "${APP_HOST:-}" ] && [ "$APP_HOST" != "::" ]; then
        return
    fi

    # Test whether the system can create an IPv6 TCP socket and bind to ::1.
    # This reliably detects IPv6 stack availability regardless of configured addresses
    # or which address family "feels primary".
    if python3 -c '
import socket
try:
    s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("::1", 0))
    s.close()
    print("ipv6")
except Exception:
    print("ipv4")
' 2>/dev/null | grep -q ipv6; then
        APP_HOST="::"
    else
        APP_HOST="0.0.0.0"
    fi
}

# ─── Proxy Functions ────────────────────────────────────────

urlencode() {
    # URL-encode a string (for proxy credentials with special characters)
    local string="$1"
    # Use python3 with proper quoting, or fall back to pure bash
    if command -v python3 &>/dev/null; then
        python3 -c "import urllib.parse, sys; print(urllib.parse.quote(sys.argv[1], safe=''))" "$string" 2>/dev/null && return
    fi
    # Pure bash fallback - encode common special characters
    local encoded=""
    local i char
    for ((i=0; i<${#string}; i++)); do
        char="${string:i:1}"
        case "$char" in
            [a-zA-Z0-9.~_-]) encoded+="$char" ;;
            ' ') encoded+="%20" ;;
            '!') encoded+="%21" ;;
            '"') encoded+="%22" ;;
            '#') encoded+="%23" ;;
            '$') encoded+="%24" ;;
            '%') encoded+="%25" ;;
            '&') encoded+="%26" ;;
            "'") encoded+="%27" ;;
            '(') encoded+="%28" ;;
            ')') encoded+="%29" ;;
            '*') encoded+="%2A" ;;
            '+') encoded+="%2B" ;;
            ',') encoded+="%2C" ;;
            '/') encoded+="%2F" ;;
            ':') encoded+="%3A" ;;
            ';') encoded+="%3B" ;;
            '=') encoded+="%3D" ;;
            '?') encoded+="%3F" ;;
            '@') encoded+="%40" ;;
            '[') encoded+="%5B" ;;
            ']') encoded+="%5D" ;;
            *) encoded+="$char" ;;
        esac
    done
    printf '%s' "$encoded"
}

build_proxy_url() {
    # Build a proxy URL from components, optionally with authentication
    # Usage: build_proxy_url <scheme> <host> <port> [user] [password]
    local scheme="${1:-http}"
    local host="$2"
    local port="$3"
    local user="$4"
    local password="$5"

    if [ -z "$host" ]; then
        echo ""
        return
    fi

    local url="${scheme}://"
    
    if [ -n "$user" ]; then
        local encoded_user encoded_pass
        encoded_user=$(urlencode "$user")
        if [ -n "$password" ]; then
            encoded_pass=$(urlencode "$password")
            url="${url}${encoded_user}:${encoded_pass}@"
        else
            url="${url}${encoded_user}@"
        fi
    fi

    url="${url}${host}"
    [ -n "$port" ] && url="${url}:${port}"

    echo "$url"
}

mask_proxy_url() {
    # Mask credentials in proxy URL for logging (show user but hide password)
    local url="$1"
    echo "$url" | sed -E 's|(://[^:]+:)[^@]+(@)|\1****\2|'
}

detect_proxy() {
    # Auto-detect proxy settings from environment if not explicitly configured
    if [ "$PROXY_DISABLED" = "true" ]; then
        HTTP_PROXY=""
        HTTPS_PROXY=""
        NO_PROXY=""
        return
    fi

    # Build proxy URLs from PROXY_HOST/PORT/USER/PASSWORD if provided
    if [ -n "$PROXY_HOST" ]; then
        local built_http_proxy built_https_proxy
        built_http_proxy=$(build_proxy_url "http" "$PROXY_HOST" "$PROXY_PORT" "$PROXY_USER" "$PROXY_PASSWORD")
        built_https_proxy=$(build_proxy_url "http" "$PROXY_HOST" "$PROXY_PORT" "$PROXY_USER" "$PROXY_PASSWORD")
        
        # Only use built URLs if HTTP_PROXY/HTTPS_PROXY aren't already set explicitly
        [ -z "$HTTP_PROXY" ] && HTTP_PROXY="$built_http_proxy"
        [ -z "$HTTPS_PROXY" ] && HTTPS_PROXY="$built_https_proxy"
    fi

    # Fall back to environment variables if still not set.
    # Check both uppercase (common in many environments) and lowercase.
    # This must be generic — do not assume the caller's shell or sudo behavior.
    if [ -z "$HTTP_PROXY" ]; then
        HTTP_PROXY="${HTTP_PROXY:-${http_proxy:-}}"
    fi
    if [ -z "$HTTPS_PROXY" ]; then
        HTTPS_PROXY="${HTTPS_PROXY:-${https_proxy:-}}"
    fi
    if [ -z "$NO_PROXY" ]; then
        NO_PROXY="${NO_PROXY:-${no_proxy:-localhost,127.0.0.1}}"
    fi
}

configure_proxy_env() {
    # Export proxy environment variables for subprocesses (npm, pip, etc.)
    if [ -n "$HTTP_PROXY" ]; then
        export http_proxy="$HTTP_PROXY"
        export HTTP_PROXY="$HTTP_PROXY"
    fi
    if [ -n "$HTTPS_PROXY" ]; then
        export https_proxy="$HTTPS_PROXY"
        export HTTPS_PROXY="$HTTPS_PROXY"
    fi
    if [ -n "$NO_PROXY" ]; then
        export no_proxy="$NO_PROXY"
        export NO_PROXY="$NO_PROXY"
    fi
}

configure_npm_proxy() {
    # Configure npm proxy - set global variable for use in npm commands
    # Pass proxy directly on command line for reliability with authenticated proxies
    NPM_PROXY_ARGS=""
    
    if [ -z "$HTTP_PROXY" ] && [ -z "$HTTPS_PROXY" ]; then
        # No proxy is the normal/default case for most users. Stay silent.
        return 0
    fi

    log_info "Configuring npm proxy settings..."
    
    # Build command line arguments for npm
    local proxy_args=""
    if [ -n "$HTTP_PROXY" ]; then
        proxy_args="--proxy=${HTTP_PROXY}"
    fi
    if [ -n "$HTTPS_PROXY" ]; then
        proxy_args="${proxy_args} --https-proxy=${HTTPS_PROXY}"
    fi
    if [ -n "$NO_PROXY" ]; then
        proxy_args="${proxy_args} --noproxy=${NO_PROXY}"
    fi
    
    # Add concurrency limits to avoid overwhelming proxy
    proxy_args="${proxy_args} --maxsockets=5 --fetch-retries=3 --fetch-retry-mintimeout=10000"
    
    NPM_PROXY_ARGS="$proxy_args"
    
    # Also set in npm config as backup
    npm config set proxy "$HTTP_PROXY" 2>/dev/null || true
    npm config set https-proxy "${HTTPS_PROXY:-$HTTP_PROXY}" 2>/dev/null || true
    
    log_info "npm proxy URL: $(mask_proxy_url "${HTTPS_PROXY:-$HTTP_PROXY}")"
    log_ok "npm proxy configured"
}

configure_pip_proxy() {
    # Configure pip proxy - set global variable for use in pip commands
    # pip needs explicit --proxy for authenticated proxies (env vars often fail for HTTPS)
    PIP_PROXY_ARG=""
    
    if [ -z "$HTTP_PROXY" ] && [ -z "$HTTPS_PROXY" ]; then
        # No proxy is the normal/default case for most users. Stay silent.
        return 0
    fi
    
    # Use HTTPS_PROXY for pip (it tunnels through the proxy for PyPI)
    # Fall back to HTTP_PROXY if HTTPS_PROXY isn't set
    local proxy_url="${HTTPS_PROXY:-$HTTP_PROXY}"
    
    if [ -n "$proxy_url" ]; then
        # Build pip proxy arguments:
        # --proxy: explicit proxy URL with credentials
        # --trusted-host: helps with corporate proxies doing SSL inspection
        PIP_PROXY_ARG="--proxy ${proxy_url} --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org"
        log_info "pip proxy URL: $(mask_proxy_url "$proxy_url")"
        log_info "pip proxy args configured"
    else
        log_warn "Proxy variables set but URL is empty - check PROXY_HOST/PORT settings"
    fi
}

log_proxy_status() {
    if [ "$PROXY_DISABLED" = "true" ]; then
        log_info "Proxy: disabled (PROXY_DISABLED=true)"
    elif [ -n "$HTTP_PROXY" ] || [ -n "$HTTPS_PROXY" ]; then
        log_ok "Proxy detected and configured"
        # Show config source
        if [ -n "$PROXY_HOST" ]; then
            log_info "  Source: PROXY_HOST=${PROXY_HOST}:${PROXY_PORT}"
            [ -n "$PROXY_USER" ] && log_info "  Auth: PROXY_USER=${PROXY_USER} (password set: $([ -n "$PROXY_PASSWORD" ] && echo yes || echo no))"
        fi
        # Mask credentials in log output for security
        [ -n "$HTTP_PROXY" ] && log_info "  HTTP_PROXY: $(mask_proxy_url "$HTTP_PROXY")"
        [ -n "$HTTPS_PROXY" ] && log_info "  HTTPS_PROXY: $(mask_proxy_url "$HTTPS_PROXY")"
        [ -n "$NO_PROXY" ] && log_info "  NO_PROXY: $NO_PROXY"
    else
        # Normal case for the majority of users: direct connections, no proxy.
        # Do not print anything here so that clean installs are quiet by default.
        # Only emit the warning if the user explicitly tried to configure via PROXY_HOST.
        if [ -n "$PROXY_HOST" ]; then
            log_warn "PROXY_HOST was set but no effective proxy URL was built (check PROXY_PORT etc.)"
        fi
    fi
}

# ─── Parse Arguments ─────────────────────────────────────────

show_help() {
    cat << EOF
OpenVox GUI Installer v${VERSION}

Usage:
  ./install.sh                    Interactive install
  ./install.sh -c install.conf    Unattended install (answer file)
  ./install.sh -y                 Silent install with defaults
  ./install.sh --uninstall        Remove OpenVox GUI
  ./install.sh --help             Show this help

Options:
  -c, --config FILE    Load configuration from answer file
  -y, --yes            Accept all defaults (silent mode)
  --uninstall          Remove the installation
  -h, --help           Show this help message

Answer File:
  Copy install.conf.example to install.conf and edit it.
  All variables are optional; defaults are used for any not specified.
  Python >= 3.11 is required. When PYTHON_BIN is unset and python3 is older,
  an installed python3.13/3.12/3.11 is used; failing that, python3.12 is
  installed from the OS repos (set INSTALL_PYTHON=false to skip that).

EOF
    exit 0
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -c|--config)
            CONF_FILE="$2"
            shift 2
            ;;
        -y|--yes)
            SILENT="true"
            shift
            ;;
        --uninstall)
            UNINSTALL="true"
            shift
            ;;
        -h|--help)
            show_help
            ;;
        *)
            echo "Unknown option: $1"
            show_help
            ;;
    esac
done

# ─── Uninstall ────────────────────────────────────────────────

if [ "$UNINSTALL" = "true" ]; then
    echo -e "${BOLD}OpenVox GUI Uninstaller${NC}"
    echo
    read -rp "Remove OpenVox GUI from ${INSTALL_DIR}? This cannot be undone. [y/N]: " confirm
    if [[ "${confirm,,}" != "y" ]]; then
        echo "Cancelled."
        exit 0
    fi
    echo -e "${CYAN}→${NC} Stopping and disabling service..."
    systemctl stop openvox-gui openvox-gui-provisioner 2>/dev/null || true
    systemctl disable openvox-gui openvox-gui-provisioner 2>/dev/null || true
    rm -f /etc/systemd/system/openvox-gui.service /etc/systemd/system/openvox-gui-provisioner.service
    systemctl daemon-reload
    echo -e "${CYAN}→${NC} Removing sudoers rules..."
    # Per Option 1 / issue #36 policy we only remove the file(s) that
    # belong to this product. We deliberately do NOT touch arbitrary
    # other files in /etc/sudoers.d/. The historical variant names below
    # are the ones this installer itself used to create in older versions.
    rm -f /etc/sudoers.d/openvox-gui-users
    rm -f /etc/sudoers.d/openvox-gui-users-r10k
    rm -f /etc/sudoers.d/openvox-gui-users-puppetdb
    echo -e "${CYAN}→${NC} Removing /usr/local/bin/ovox symlink..."
    rm -f /usr/local/bin/ovox
    echo -e "${CYAN}→${NC} Removing installation directory..."
    rm -rf "${INSTALL_DIR}"
    echo -e "${GREEN}✔${NC} OpenVox GUI has been removed."
    exit 0
fi

# ─── Preflight Checks ────────────────────────────────────────

if [ "$(id -u)" -ne 0 ]; then
    echo -e "${RED}Error: This installer must be run as root (or with sudo).${NC}"
    exit 1
fi

# ─── Load Config File ────────────────────────────────────────

if [ -n "$CONF_FILE" ]; then
    if [ ! -f "$CONF_FILE" ]; then
        echo -e "${RED}Error: Config file not found: ${CONF_FILE}${NC}"
        exit 1
    fi
    echo -e "${CYAN}→${NC} Loading configuration from ${CONF_FILE}"
    # shellcheck source=/dev/null
    source "$CONF_FILE"
    SILENT="true"
fi

# ─── Proxy Detection (initial, from env + install.conf) ─────
# Full interactive proxy questions (if any) come later. We run an
# initial pass so that pip can use proxy settings for early venv steps
# if the user pre-set values via config file or environment.
detect_proxy
configure_proxy_env
# Logging of proxy status is deferred until after interactive prompts
# so we don't announce "none detected" and then have the user configure one.

# ─── App Host Detection (IPv4 / IPv6 / dual-stack) ────────────
# Chooses a sensible default for uvicorn --host based on actual stack availability.
# Respects values already set in install.conf or environment.
detect_app_host
log_info "Application bind address: ${APP_HOST} (use APP_HOST=... in install.conf to override)"

# ─── Banner ──────────────────────────────────────────────────

echo
echo -e "${BOLD}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║            OpenVox GUI Installer v${VERSION}              ║${NC}"
echo -e "${BOLD}║     Puppet Infrastructure Management Web Interface    ║${NC}"
echo -e "${BOLD}╚═══════════════════════════════════════════════════════╝${NC}"
echo

# ─── Interactive Prompts ──────────────────────────────────────

if [ "$SILENT" != "true" ]; then
    echo -e "${BOLD}General Settings${NC}"
    prompt INSTALL_DIR "Install directory" "$INSTALL_DIR"
    prompt APP_PORT "Application port" "$APP_PORT"
    prompt APP_HOST "Application host (0.0.0.0=IPv4, ::=IPv6/dual)" "$APP_HOST"
    prompt UVICORN_WORKERS "Number of workers" "$UVICORN_WORKERS"
    echo
    
    echo -e "${BOLD}Puppet Settings${NC}"
    echo "  Clustered estates: set PuppetServer hostname to the *compiler VIP*"
    echo "  (agents compile there). Set CA host to the *global CA VIP*"
    echo "  (never a compiler). Blank uses Cluster ca_vips, then PuppetServer."
    prompt PUPPET_SERVER_HOST "PuppetServer hostname (compiler VIP if clustered)" "$PUPPET_SERVER_HOST"
    if [ -z "$PUPPET_CA_HOST" ] && [ -f "${INSTALL_DIR}/data/cluster_config.json" ]; then
        _pick="${SCRIPT_DIR}/scripts/pick_ca_server.py"
        if [ -f "$_pick" ]; then
            PUPPET_CA_HOST=$(python3 "$_pick" \
                --compile "${PUPPET_SERVER_HOST}" \
                --cluster-config "${INSTALL_DIR}/data/cluster_config.json" \
                --env-file "${INSTALL_DIR}/config/.env" \
                2>/dev/null || true)
        fi
        unset _pick
    fi
    prompt PUPPET_CA_HOST "CA VIP (blank = Cluster ca_vips or same as PuppetServer)" "$PUPPET_CA_HOST"
    prompt PUPPETDB_HOST "PuppetDB hostname" "$PUPPETDB_HOST"
    prompt PUPPET_SSL_CERT "SSL client certificate" "$PUPPET_SSL_CERT"
    prompt PUPPET_SSL_KEY "SSL client private key" "$PUPPET_SSL_KEY"
    prompt PUPPET_SSL_CA "SSL CA certificate" "$PUPPET_SSL_CA"
    echo
    echo -e "${BOLD}ENC (classification at compile time)${NC}"
    echo "  When this host runs puppetserver (single-server or co-located compiler),"
    echo "  install wires node_terminus=exec + enc.py. Compilers in a multi-DC"
    echo "  estate use scripts/bootstrap-compiler-enc.sh from the console."
    prompt CONFIGURE_ENC "Configure local ENC (auto|true|false)" "$CONFIGURE_ENC"
    prompt ENC_API_BASE "ENC API base URL(s), comma-sep (blank=localhost:port)" "$ENC_API_BASE"
    echo
    
    echo -e "${BOLD}GUI SSL (incoming connections)${NC}"
    prompt_yesno SSL_ENABLED "Enable SSL on port ${APP_PORT}?" "$SSL_ENABLED"
    if [ "$SSL_ENABLED" = "true" ]; then
        prompt SSL_CERT_PATH "SSL certificate path" "$SSL_CERT_PATH"
        prompt SSL_KEY_PATH "SSL private key path" "$SSL_KEY_PATH"
    fi
    echo
    
    echo -e "${BOLD}Authentication${NC}"
    echo "  Auth backends: none (no login), local (username/password)"
    prompt AUTH_BACKEND "Auth backend" "$AUTH_BACKEND"
    if [ "$AUTH_BACKEND" = "local" ]; then
        prompt ADMIN_USERNAME "Admin username" "$ADMIN_USERNAME"
        prompt_password ADMIN_PASSWORD "Admin password (enter for auto-generate)"
    fi
    echo
    
    echo -e "${BOLD}System Integration${NC}"
    prompt_yesno CONFIGURE_FIREWALL "Configure firewall?" "$CONFIGURE_FIREWALL"
    prompt_yesno BUILD_FRONTEND "Build frontend from source? (requires Node.js 18+)" "$BUILD_FRONTEND"
    prompt_yesno CONFIGURE_BOLT "Install/configure OpenBolt for orchestration?" "$CONFIGURE_BOLT"
    echo

    echo -e "${BOLD}Network / Proxy (optional)${NC}"
    echo "  Most users can leave this blank (direct connections = default)."
    echo "  Only fill in if this server must reach the internet through a proxy."
    prompt PROXY_HOST "Proxy hostname (blank for no proxy)" "$PROXY_HOST"
    if [ -n "$PROXY_HOST" ]; then
        prompt PROXY_PORT "Proxy port" "${PROXY_PORT:-8080}"
        prompt PROXY_USER "Proxy username (leave blank if not required)" "$PROXY_USER"
        if [ -n "$PROXY_USER" ]; then
            echo "  Note: for a password, set PROXY_PASSWORD in install.conf or the environment"
            echo "        and re-run with -c install.conf (passwords are not prompted here)."
        fi
        prompt NO_PROXY "Bypass hosts (comma-separated, no proxy for these)" "${NO_PROXY:-localhost,127.0.0.1,10.*,172.16.*}"
    fi
    echo

    echo -e "${BOLD}Agent Package Mirror (3.3.5-1+)${NC}"
    echo "  Sets up a local OpenVox package mirror under ${PKG_REPO_DIR} so"
    echo "  agents can be installed via 'curl ... | sudo bash' without internet"
    echo "  access. Mirror is populated from yum/apt.voxpupuli.org."
    prompt_yesno CONFIGURE_PKG_REPO "Configure local agent package mirror?" "$CONFIGURE_PKG_REPO"
    if [ "$CONFIGURE_PKG_REPO" = "true" ]; then
        prompt PKG_REPO_DIR "Package mirror directory" "$PKG_REPO_DIR"
        prompt_yesno INSTALL_PUPPETSERVER_MOUNT \
            "Install puppetserver static-content mount on port 8140? (recommended)" \
            "$INSTALL_PUPPETSERVER_MOUNT"
        prompt_yesno ENABLE_REPO_SYNC_TIMER \
            "Enable nightly repo sync (systemd timer)?" \
            "$ENABLE_REPO_SYNC_TIMER"
        prompt_yesno RUN_INITIAL_SYNC \
            "Run initial sync now? (downloads ~1-2 GB; takes 15-45 min; can be done later)" \
            "$RUN_INITIAL_SYNC"
    fi
    echo
fi

# Re-process proxy settings after interactive prompts (if the user entered
# PROXY_HOST etc. above). detect_proxy will build URLs from PROXY_* and
# fall back to env. This keeps "no proxy" as the silent default.
detect_proxy
configure_proxy_env
log_proxy_status

# ─── Step 1: Service User ────────────────────────────────────

log_step 1 "Service User"

# useradd --gid requires the group to exist already, and only the
# openvox-server / openvoxdb packages create 'puppet'. A dedicated console
# (agent package only) or a non-default SERVICE_GROUP has no such group,
# so create it here. Errors are not discarded: under set -e a failed
# useradd aborts now with its real message instead of surfacing four
# steps later as "chown: invalid user". (Issue #45 / PR #47, @miharp)
if getent group "$SERVICE_GROUP" >/dev/null; then
    log_ok "Group '${SERVICE_GROUP}' already exists"
else
    groupadd --system "$SERVICE_GROUP"
    log_ok "Created system group '${SERVICE_GROUP}'"
fi

if id "$SERVICE_USER" &>/dev/null; then
    log_ok "User '${SERVICE_USER}' already exists"
else
    useradd --system --gid "$SERVICE_GROUP" --shell /sbin/nologin --home-dir "$INSTALL_DIR" "$SERVICE_USER"
    log_ok "Created system user '${SERVICE_USER}'"
fi

# Belt-and-suspenders: ensure the service user can read Puppet SSL certs
# (which are typically owned by the 'puppet' group with 640 perms on keys).
# This allows the GUI process to present the correct client cert for mTLS
# to PuppetDB, PuppetServer, etc. when fetching node data, reports, etc.
usermod -aG puppet "${SERVICE_USER}" 2>/dev/null || true
log_ok "Ensured ${SERVICE_USER} is in the 'puppet' group for cert access"

# ─── Step 2: Directory Structure ─────────────────────────────

log_step 2 "Directory Structure"

mkdir -p "${INSTALL_DIR}"/{config,data,logs,scripts}
log_ok "Created ${INSTALL_DIR}/{config,data,logs,scripts}"

# ─── Step 3: Copy Application Files ─────────────────────────

log_step 3 "Copy Application Files"

# Copy backend — remove any previous copy to avoid cp nesting issues,
# then copy the directory as a whole into INSTALL_DIR.
if [ -d "${SCRIPT_DIR}/backend" ]; then
    rm -rf "${INSTALL_DIR}/backend"
    cp -a "${SCRIPT_DIR}/backend" "${INSTALL_DIR}/"
    log_ok "Copied backend application"
else
    log_warn "No backend/ directory found in source — skipping"
fi

# Copy VERSION file (required by backend __init__.py and frontend vite build)
if [ -f "${SCRIPT_DIR}/VERSION" ]; then
    cp "${SCRIPT_DIR}/VERSION" "${INSTALL_DIR}/VERSION"
    log_ok "Copied VERSION file"
else
    log_warn "No VERSION file found — backend may fail to start"
fi

# Write an initial build version for fresh installs
BASE_VERSION=$(cat "${SCRIPT_DIR}/VERSION" 2>/dev/null || echo "unknown")
BUILD_ID="${BASE_VERSION}+install-$(date +%Y%m%d%H%M%S)"
echo "$BUILD_ID" > "${INSTALL_DIR}/VERSION.build"
log_ok "Wrote initial build version: ${BUILD_ID}"

# Copy scripts — canonical runtime set (keep in sync with update_local.sh + deploy.sh).
# Missed scripts become "ad-hoc bugfixes" after install; never omit shipped helpers.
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
    if [ -f "${SCRIPT_DIR}/scripts/${script}" ]; then
        cp "${SCRIPT_DIR}/scripts/${script}" "${INSTALL_DIR}/scripts/${script}"
        chmod +x "${INSTALL_DIR}/scripts/${script}"
    fi
done
log_ok "Copied scripts"

# Operator docs (METRICS, PERFORMANCE, …) under INSTALL_DIR/docs
if [ -d "${SCRIPT_DIR}/docs" ]; then
    rm -rf "${INSTALL_DIR}/docs"
    cp -a "${SCRIPT_DIR}/docs" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/docs" 2>/dev/null || true
    log_ok "Copied docs/"
fi

# etc/ examples — never overwrite operator live files
mkdir -p "${INSTALL_DIR}/etc"
for etcf in allowed-environments.txt.example installer-ip-allowlist.txt.example README.md; do
    if [ -f "${SCRIPT_DIR}/etc/${etcf}" ]; then
        cp -f "${SCRIPT_DIR}/etc/${etcf}" "${INSTALL_DIR}/etc/${etcf}"
    fi
done
log_ok "Staged etc/ examples"

# Copy the ovox CLI source tree (pip-installable package).
# This will be installed into the venv so that /opt/openvox-gui/venv/bin/ovox exists.
# A symlink is later created in /usr/local/bin (Puppet convention) for easy PATH access.
if [ -d "${SCRIPT_DIR}/ovox" ]; then
    rm -rf "${INSTALL_DIR}/ovox"
    cp -a "${SCRIPT_DIR}/ovox" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/ovox" 2>/dev/null || true
    log_ok "Copied ovox CLI package source"
else
    log_warn "No ovox/ directory found in source tree — CLI will not be installed"
fi

# Copy install.bash / install.ps1 templates so the backend can render
# them via the /api/installer/script/* endpoint and so install.sh has
# them ready to drop into the package mirror in Step 10.
mkdir -p "${INSTALL_DIR}/packages"
for tmpl in install.bash install.ps1; do
    if [ -f "${SCRIPT_DIR}/packages/${tmpl}" ]; then
        cp "${SCRIPT_DIR}/packages/${tmpl}" "${INSTALL_DIR}/packages/${tmpl}"
        chmod 644 "${INSTALL_DIR}/packages/${tmpl}"
    fi
done
log_ok "Staged agent installer templates"

# Copy frontend source (for building) or pre-built dist — same rm-then-copy
# pattern to avoid nested directory issues with cp -a.
if [ -d "${SCRIPT_DIR}/frontend" ]; then
    rm -rf "${INSTALL_DIR}/frontend"
    cp -a "${SCRIPT_DIR}/frontend" "${INSTALL_DIR}/"
    log_ok "Copied frontend source"
fi

# Copy maintenance pages (formal + casual themed "Under Maintenance" HTML,
# Apache config snippet, and README). These are used by the holistic
# maintenance program so that update/install operations can automatically
# display a branded page instead of errors or JSON while the GUI is being
# replaced.
if [ -d "${SCRIPT_DIR}/maintenance" ]; then
    rm -rf "${INSTALL_DIR}/maintenance"
    cp -a "${SCRIPT_DIR}/maintenance" "${INSTALL_DIR}/"
    chmod -R a+rX "${INSTALL_DIR}/maintenance" 2>/dev/null || true
    log_ok "Copied maintenance pages (for automatic use during updates/installs)"
fi

# Copy bolt-plugin so Step 9 can install openvox_enc (GitHub #102, @miharp).
# The plugin-install step reads ${INSTALL_DIR}/bolt-plugin/openvox_enc.
# update_local.sh already copied this tree; a fresh install and
# install.sh -c must too, or that -d test is false and the step is skipped.
if [ -d "${SCRIPT_DIR}/bolt-plugin" ]; then
    rm -rf "${INSTALL_DIR}/bolt-plugin"
    cp -a "${SCRIPT_DIR}/bolt-plugin" "${INSTALL_DIR}/"
    log_ok "Copied bolt-plugin"
elif [ "$CONFIGURE_BOLT" = "true" ]; then
    log_err "No bolt-plugin/ directory in the source tree."
    log_err "Bolt is being configured. Refusing to continue (Unknown plugin: 'openvox_enc')."
    exit 1
else
    log_warn "No bolt-plugin/ directory found in source — OpenBolt ENC inventory will be unavailable"
fi

# Copy the puppet_agent_disabled external fact script (for Metrics | Node Health)
# Deploys as executable bash with exact name "puppet_agent_disabled".
# We stage a reference copy here. The actual deployment to agents is via
# your control repo's module facts.d/ (autopluginsync) or a file{} resource.
mkdir -p "${INSTALL_DIR}/share/facts.d"
if [ -f "${SCRIPT_DIR}/share/facts.d/puppet_agent_disabled" ]; then
    cp "${SCRIPT_DIR}/share/facts.d/puppet_agent_disabled" "${INSTALL_DIR}/share/facts.d/"
    chmod +x "${INSTALL_DIR}/share/facts.d/puppet_agent_disabled"
    log_ok "Installed puppet_agent_disabled external fact (bash, named exactly)"
else
    log_warn "puppet_agent_disabled fact not found in source — Node Health feature will require manual setup (see docs)"
fi

# Check common control-repo locations so we don't nag the user if they
# already have the fact in their module (e.g. site/profiles/facts.d/) for
# automatic pluginsync to classified nodes.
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
    log_info "  Assuming pluginsync (or equivalent) will deliver it to agents. No manual copy needed."
fi

# ─── Maintenance Mode (Holistic Program) ─────────────────────────
# On install or re-install, automatically surface the branded maintenance page
# via Apache (if configured) so users don't see errors/JSON while files are
# being laid down and the service is (re)started.

MAINT_DATA_DIR="${INSTALL_DIR}/data"
MAINT_FLAG="${MAINT_DATA_DIR}/maintenance.flag"
MAINT_JSON="${MAINT_DATA_DIR}/maintenance.json"
MAINT_DIR="${INSTALL_DIR}/maintenance"
MAINT_HTML="${MAINT_DIR}/maintenance.html"
MAINT_DEFAULT_HTML="${MAINT_DIR}/maintenance-formal.html"

enable_maintenance_page() {
    local msg="${1:-Installing or upgrading OpenVox GUI}"
    local eta="${2:-15 minutes}"
    echo -e "${CYAN}→${NC} Enabling maintenance mode (branded page will be shown to web users)..."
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
  "activated_by": "install.sh"
}
EOF
    chmod 644 "${MAINT_JSON}" 2>/dev/null || true
    touch "${MAINT_FLAG}"
    chmod 644 "${MAINT_FLAG}" 2>/dev/null || true
    chmod 755 "${MAINT_DATA_DIR}" 2>/dev/null || true
    chmod -R a+rX "${MAINT_DIR}" 2>/dev/null || true
    systemctl reload httpd 2>/dev/null || systemctl reload apache2 2>/dev/null || true
    echo -e "${GREEN}✔${NC} Maintenance page active"
}

disable_maintenance_page() {
    echo -e "${CYAN}→${NC} Disabling maintenance mode..."
    rm -f "${MAINT_FLAG}" "${MAINT_JSON}" 2>/dev/null || true
    systemctl reload httpd 2>/dev/null || systemctl reload apache2 2>/dev/null || true
}

# Guarantee cleanup even if the script is interrupted or fails partway through.
trap 'disable_maintenance_page' EXIT ERR INT TERM

# Enable maintenance as soon as the pages and data dir exist (Step 2/3).
# This protects any existing web proxy during an upgrade/re-install.
if [ -d "${MAINT_DIR}" ] || [ -f "${MAINT_DEFAULT_HTML}" ]; then
    enable_maintenance_page "Running install.sh (version ${VERSION})" "20 minutes"
fi

# ─── Step 4: Python Virtual Environment ──────────────────────

log_step 4 "Python Virtual Environment"

_py_ok() { "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; }
# PYTHON_BIN may have been set by install.conf after the default above.
if [[ "$PYTHON_BIN_EXPLICIT" != "yes" && "$PYTHON_BIN" == "python3" ]] && ! _py_ok python3; then
    for _cand in python3.13 python3.12 python3.11; do
        if command -v "$_cand" &>/dev/null && _py_ok "$_cand"; then
            log_info "Default python3 is older than 3.11; using $(command -v "$_cand")"
            PYTHON_BIN="$(command -v "$_cand")"
            break
        fi
    done
fi

# No usable interpreter yet: install python3.12 from the OS repos.
install_python312() {
    local pkgs
    if command -v dnf &>/dev/null || command -v yum &>/dev/null; then
        local pm
        pm="$(command -v dnf 2>/dev/null || command -v yum)"
        # EL8/EL9 AppStream. -pip supplies the ensurepip wheels the venv needs.
        pkgs="python3.12 python3.12-pip"
        if [ "$INSTALL_PYTHON" != "true" ]; then
            log_err "No Python >= 3.11 found and INSTALL_PYTHON=false."
            log_err "Install it manually:  ${pm##*/} install -y ${pkgs}"
            return 1
        fi
        log_info "No Python >= 3.11 found; installing ${pkgs} with ${pm##*/}..."
        # shellcheck disable=SC2086
        "$pm" install -y $pkgs || return 1
    elif command -v apt-get &>/dev/null; then
        pkgs="python3.12 python3.12-venv"
        if [ "$INSTALL_PYTHON" != "true" ]; then
            log_err "No Python >= 3.11 found and INSTALL_PYTHON=false."
            log_err "Install it manually:  apt-get install -y ${pkgs}"
            return 1
        fi
        log_info "No Python >= 3.11 found; installing ${pkgs} with apt-get..."
        apt-get update -qq || true
        if ! apt-cache show python3.12 &>/dev/null; then
            # Ubuntu 22.04 universe ships python3.11 but not 3.12.
            if apt-cache show python3.11 &>/dev/null && apt-cache show python3.11-venv &>/dev/null; then
                pkgs="python3.11 python3.11-venv"
                log_info "python3.12 is not in this host's apt sources; using ${pkgs} instead."
            else
                log_err "python3.12 is not available from this host's apt sources."
                log_err "Ubuntu 22.04: add the deadsnakes PPA (add-apt-repository ppa:deadsnakes/ppa),"
                log_err "then apt-get install python3.12 python3.12-venv, or upgrade to Ubuntu 24.04+ / Debian 13+."
                return 1
            fi
        fi
        # shellcheck disable=SC2086
        DEBIAN_FRONTEND=noninteractive apt-get install -y $pkgs || return 1
    else
        log_err "No Python >= 3.11 found and no dnf/yum/apt-get to install one."
        return 1
    fi
}

if [[ "$PYTHON_BIN_EXPLICIT" != "yes" && "$PYTHON_BIN" == "python3" ]] && ! _py_ok python3; then
    if ! install_python312; then
        log_err "Install Python 3.11+ and re-run, or set PYTHON_BIN (e.g. PYTHON_BIN=/usr/bin/python3.12 in install.conf)."
        exit 1
    fi
    # Re-run detection now that python3.12 should be on PATH.
    hash -r
    for _cand in python3.13 python3.12 python3.11; do
        if command -v "$_cand" &>/dev/null && _py_ok "$_cand"; then
            PYTHON_BIN="$(command -v "$_cand")"
            log_ok "Installed and using ${PYTHON_BIN}"
            break
        fi
    done
fi

if ! command -v "$PYTHON_BIN" &>/dev/null; then
    log_err "Python interpreter '${PYTHON_BIN}' not found. Install it (plus its venv module), or set PYTHON_BIN (e.g. PYTHON_BIN=/usr/bin/python3.12 in install.conf)."
    exit 1
fi

# Fail here, not inside pip's Requires-Python wall (EL8/EL9 default python3).
if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY_VER=$("$PYTHON_BIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "unknown")
    log_err "Python >= 3.11 is required; '${PYTHON_BIN}' is ${PY_VER}. Set PYTHON_BIN to a newer interpreter (e.g. PYTHON_BIN=/usr/bin/python3.12 in install.conf)."
    exit 1
fi

# Debian/Ubuntu split python3-venv: `python3 -m venv` creates the directory
# then dies at ensurepip, leaving a tree with no bin/pip. A later run used
# to treat that directory as a good venv and fail at venv/bin/pip (#64, @miharp).
if ! "$PYTHON_BIN" -c 'import ensurepip, venv' 2>/dev/null; then
    log_err "Python '${PYTHON_BIN}' is missing the venv/ensurepip modules."
    log_err "On Debian/Ubuntu: apt install python3-venv"
    log_err "On RHEL family:   dnf install python3-pip (or the matching python3.X-pip)"
    exit 1
fi

if [ ! -x "${INSTALL_DIR}/venv/bin/pip" ]; then
    if [ -d "${INSTALL_DIR}/venv" ]; then
        log_warn "Existing venv at ${INSTALL_DIR}/venv is incomplete (no bin/pip). Recreating."
        rm -rf "${INSTALL_DIR}/venv"
    fi
    "$PYTHON_BIN" -m venv "${INSTALL_DIR}/venv"
    log_ok "Created Python virtual environment"
else
    log_ok "Virtual environment already exists"
fi

configure_pip_proxy
# shellcheck disable=SC2086
"${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade pip $PIP_PROXY_ARG
# shellcheck disable=SC2086
"${INSTALL_DIR}/venv/bin/pip" install --quiet -r "${INSTALL_DIR}/backend/requirements.txt" $PIP_PROXY_ARG
# NOTE (enterprise P1.9): For production supply-chain hardening, use pinned hashes:
#   "${INSTALL_DIR}/venv/bin/pip" install --require-hashes -r "${INSTALL_DIR}/backend/requirements.txt" ...
# Generate hashes with pip-tools or similar. SBOM should be generated at release time.
log_ok "Installed Python dependencies (core)"

# Install (or upgrade) the ovox CLI package from the copied source.
# The pyproject.toml defines the 'ovox' console_script entry point.
if [ -d "${INSTALL_DIR}/ovox" ]; then
    # shellcheck disable=SC2086
    "${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade --force-reinstall "${INSTALL_DIR}/ovox" $PIP_PROXY_ARG
    log_ok "Installed ovox CLI into venv"

    # Make sure the running version matches the deployed ovox/VERSION file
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
else
    log_warn "ovox source not present — skipping CLI installation"
fi

# ─── Step 5: Frontend ────────────────────────────────────────

log_step 5 "Frontend"

install_nodejs() {
    # Install Node.js 18 from system repos
    log_info "Attempting to install Node.js 18..."
    
    # Detect package manager and OS
    if command -v dnf &>/dev/null; then
        # RHEL 8+, Rocky, AlmaLinux, Fedora - use dnf modules
        log_info "Enabling nodejs:18 module..."
        if dnf module enable nodejs:18 -y 2>/dev/null; then
            dnf install nodejs npm -y 2>/dev/null && return 0
        fi
        # Fallback: try NodeSource repo
        log_info "Module not available, trying NodeSource repo..."
        curl -fsSL https://rpm.nodesource.com/setup_18.x | bash - 2>/dev/null
        dnf install nodejs -y 2>/dev/null && return 0
    elif command -v yum &>/dev/null; then
        # RHEL 7, CentOS 7 - use NodeSource
        log_info "Installing from NodeSource repo..."
        curl -fsSL https://rpm.nodesource.com/setup_18.x | bash - 2>/dev/null
        yum install nodejs -y 2>/dev/null && return 0
    elif command -v apt-get &>/dev/null; then
        # Debian/Ubuntu - use NodeSource
        log_info "Installing from NodeSource repo..."
        curl -fsSL https://deb.nodesource.com/setup_18.x | bash - 2>/dev/null
        apt-get install nodejs -y 2>/dev/null && return 0
    fi
    
    return 1
}

if [ "$BUILD_FRONTEND" = "true" ]; then
    NODE_OK="false"

    # Check if Node.js 18+ is available
    if command -v node &>/dev/null; then
        NODE_VERSION=$(node -v | sed 's/v//' | cut -d. -f1)
        if [ "$NODE_VERSION" -ge 18 ]; then
            NODE_OK="true"
            log_ok "Node.js $(node -v) found"
        else
            log_warn "Node.js v${NODE_VERSION} found but v18+ required"
        fi
    else
        log_warn "Node.js not found"
    fi
    
    # Install Node.js if needed
    if [ "$NODE_OK" = "false" ]; then
        if [ "$INSTALL_NODEJS" = "true" ]; then
            if install_nodejs; then
                # Verify installation
                if command -v node &>/dev/null; then
                    NODE_VERSION=$(node -v | sed 's/v//' | cut -d. -f1)
                    if [ "$NODE_VERSION" -ge 18 ]; then
                        NODE_OK="true"
                        log_ok "Node.js $(node -v) installed successfully"
                    fi
                fi
            fi
        else
            log_info "INSTALL_NODEJS=false — skipping automatic Node.js installation"
        fi
        
        if [ "$NODE_OK" = "false" ]; then
            log_err "Node.js 18+ is required but not available"
            log_info "Please install Node.js 18+ manually:"
            log_info "  RHEL/Rocky/Alma 8+: dnf module enable nodejs:18 && dnf install nodejs"
            log_info "  RHEL/CentOS 7:      curl -fsSL https://rpm.nodesource.com/setup_18.x | bash - && yum install nodejs"
            log_info "  Ubuntu/Debian:      curl -fsSL https://deb.nodesource.com/setup_18.x | bash - && apt install nodejs"
            log_info "Or set INSTALL_NODEJS=true in install.conf to install automatically"
            exit 1
        fi
    fi
    
    # Build frontend
    log_info "Building frontend with Node.js $(node -v)..."
    cd "${INSTALL_DIR}/frontend"
    configure_npm_proxy
    
    # Suppress MaxListenersExceededWarning when using proxy (harmless but noisy)
    export NODE_OPTIONS="--no-warnings ${NODE_OPTIONS:-}"
    
    # shellcheck disable=SC2086
    if npm install $NPM_PROXY_ARGS; then
        log_ok "npm install completed"
    else
        log_err "npm install failed — check network connectivity and proxy settings"
        exit 1
    fi
    
    if npm run build; then
        log_ok "Frontend built successfully"
    else
        log_err "npm run build failed — check the error output above"
        exit 1
    fi
fi

if [ -d "${INSTALL_DIR}/frontend/dist" ]; then
    log_ok "Frontend dist/ directory present"
else
    log_err "No frontend/dist/ found. Set BUILD_FRONTEND=true to build it."
    exit 1
fi

# Ensure logo is in dist
if [ -f "${INSTALL_DIR}/frontend/public/openvox-logo.svg" ] && [ ! -f "${INSTALL_DIR}/frontend/dist/openvox-logo.svg" ]; then
    cp "${INSTALL_DIR}/frontend/public/openvox-logo.svg" "${INSTALL_DIR}/frontend/dist/openvox-logo.svg"
    log_ok "Copied OpenVox logo to dist/"
fi

# ─── Step 6: Configuration ───────────────────────────────────

log_step 6 "Configuration"

SECRET_KEY=$(generate_secret)

# NOTE: This heredoc is intentionally unquoted for variable expansion.
# Do not add backticks or command substitution syntax inside it.
cat > "${INSTALL_DIR}/config/.env" << ENVEOF
# OpenVox GUI Configuration — generated by installer v${VERSION}
# All values can be overridden with OPENVOX_GUI_ prefix environment variables

# Application
OPENVOX_GUI_APP_NAME="OpenVox GUI"
OPENVOX_GUI_APP_HOST=${APP_HOST}
OPENVOX_GUI_APP_PORT=${APP_PORT}
OPENVOX_GUI_DEBUG=${APP_DEBUG}
OPENVOX_GUI_SECRET_KEY=${SECRET_KEY}

# PuppetServer — catalog compile endpoint (compiler VIP in clustered estates)
OPENVOX_GUI_PUPPET_SERVER_HOST=${PUPPET_SERVER_HOST}
OPENVOX_GUI_PUPPET_SERVER_PORT=${PUPPET_SERVER_PORT}
# CA VIP when different from compiler VIP (clustered / dedicated console). Leave empty if co-located.
OPENVOX_GUI_PUPPET_CA_HOST=${PUPPET_CA_HOST}
OPENVOX_GUI_PUPPET_CA_PORT=${PUPPET_CA_PORT}
OPENVOX_GUI_PUPPET_SSL_CERT=${PUPPET_SSL_CERT}
OPENVOX_GUI_PUPPET_SSL_KEY=${PUPPET_SSL_KEY}
OPENVOX_GUI_PUPPET_SSL_CA=${PUPPET_SSL_CA}
OPENVOX_GUI_PUPPET_CONFDIR=${PUPPET_CONFDIR}

# GUI SSL (incoming)
OPENVOX_GUI_SSL_ENABLED=${SSL_ENABLED}
OPENVOX_GUI_SSL_CERT_PATH=${SSL_CERT_PATH}
OPENVOX_GUI_SSL_KEY_PATH=${SSL_KEY_PATH}
OPENVOX_GUI_PUPPET_CODEDIR=${PUPPET_CODEDIR}

# PuppetDB
OPENVOX_GUI_PUPPETDB_HOST=${PUPPETDB_HOST}
OPENVOX_GUI_PUPPETDB_PORT=${PUPPETDB_PORT}

# Authentication (none | local)
OPENVOX_GUI_AUTH_BACKEND=${AUTH_BACKEND}

# Database (sqlite default; postgresql set by bootstrap-openvox-gui-db.sh when configured)
OPENVOX_GUI_DATABASE_URL=sqlite+aiosqlite:///${INSTALL_DIR}/data/openvox_gui.db

# Proxy Settings (auto-detected during installation)
OPENVOX_GUI_HTTP_PROXY=${HTTP_PROXY}
OPENVOX_GUI_HTTPS_PROXY=${HTTPS_PROXY}
OPENVOX_GUI_NO_PROXY=${NO_PROXY}

# Fleet Health Report (weekly Monday 08:00 America/New_York)
# Generated by scripts/generate_fleet_health_report.py via
# openvox-gui-fleet-health.timer. Set OPENVOX_GUI_FLEET_HEALTH_REPORT_EMAILS (and _ENABLED / _OUTPUT_DIR)
# (comma or space separated) to receive the PDF by email.
OPENVOX_GUI_FLEET_HEALTH_REPORT_ENABLED=true
OPENVOX_GUI_FLEET_HEALTH_REPORT_EMAILS=
OPENVOX_GUI_FLEET_HEALTH_REPORT_OUTPUT_DIR=${INSTALL_DIR}/data/reports
ENVEOF
log_ok "Generated ${INSTALL_DIR}/config/.env"

# Clustered: never pin the PDB VIP in /etc/hosts (files beats DNS).
if [ -n "${PUPPETDB_HOST}" ] && grep -E "^[^#]*[[:space:]]${PUPPETDB_HOST}([[:space:]]|\$)" /etc/hosts >/dev/null 2>&1; then
    log_warn "/etc/hosts contains ${PUPPETDB_HOST} — that replaces a DNS RR with one IP."
    log_warn "Remove that line. Members (ovdb1/ovdb2) may stay in hosts; VIP FQDNs must not."
fi
if [ -x "${INSTALL_DIR}/scripts/cluster-preflight.sh" ]; then
    log_info "Running cluster-preflight (warnings only)…"
    bash "${INSTALL_DIR}/scripts/cluster-preflight.sh" --env "${INSTALL_DIR}/config/.env" \
        || log_warn "cluster-preflight reported problems — see scripts/cluster-preflight.sh"
fi

# ─── PostgreSQL application DB (optional; preferred for production DR) ──
# Provisions role, database, full schema, alembic stamp, optional Spock mesh.
# Operator only supplies install.conf credentials — no hand SQL.
if [ "${OPENVOX_GUI_DB_BACKEND}" = "postgresql" ]; then
    if [ -z "${OPENVOX_GUI_DB_ADMIN_DSN}" ] || [ -z "${OPENVOX_GUI_DB_APP_PASSWORD}" ]; then
        log_warn "OPENVOX_GUI_DB_BACKEND=postgresql requires OPENVOX_GUI_DB_ADMIN_DSN and OPENVOX_GUI_DB_APP_PASSWORD"
        log_warn "Leaving SQLite URL in .env — re-run scripts/bootstrap-openvox-gui-db.sh later"
    elif [ ! -x "${INSTALL_DIR}/scripts/bootstrap-openvox-gui-db.sh" ]; then
        log_warn "bootstrap-openvox-gui-db.sh missing — cannot provision Postgres"
    else
        log_info "Provisioning OpenVox GUI Postgres database (bootstrap-openvox-gui-db.sh)…"
        _db_args=(
            --admin-dsn "${OPENVOX_GUI_DB_ADMIN_DSN}"
            --app-password "${OPENVOX_GUI_DB_APP_PASSWORD}"
            --write-env "${INSTALL_DIR}/config/.env"
            --install-dir "${INSTALL_DIR}"
        )
        if [ -n "${OPENVOX_GUI_DB_HOSTS}" ]; then
            _db_args+=(--hosts "${OPENVOX_GUI_DB_HOSTS}")
        fi
        if [ "${OPENVOX_GUI_DB_SPOCK}" = "true" ]; then
            _db_args+=(--spock)
            [ -n "${OPENVOX_GUI_DB_REPL_USER}" ] && _db_args+=(--repl-user "${OPENVOX_GUI_DB_REPL_USER}")
            [ -n "${OPENVOX_GUI_DB_REPL_PASSWORD}" ] && _db_args+=(--repl-password "${OPENVOX_GUI_DB_REPL_PASSWORD}")
        fi
        if bash "${INSTALL_DIR}/scripts/bootstrap-openvox-gui-db.sh" "${_db_args[@]}"; then
            log_ok "Postgres application database provisioned"
        else
            log_warn "Postgres bootstrap failed — check admin DSN / network; SQLite may still be in .env"
        fi
    fi
fi

# Backups of a PostgreSQL app DB run pg_dump on this console. Reads the URL
# from .env, so it also covers a URL written by hand. SQLite: no-op.
if [ -x "${INSTALL_DIR}/scripts/ensure-pg-client.sh" ]; then
    if bash "${INSTALL_DIR}/scripts/ensure-pg-client.sh" \
        --env "${INSTALL_DIR}/config/.env" \
        --python "${INSTALL_DIR}/venv/bin/python"; then
        log_ok "PostgreSQL client check passed (or SQLite backend)"
    else
        log_warn "PostgreSQL client tools missing or too old; GUI backups will fail until scripts/ensure-pg-client.sh succeeds"
    fi
fi

# ENC for compilers uses OPENVOX_GUI_API_BASE via EnvironmentFile (see
# scripts/bootstrap-compiler-enc.sh). Do NOT sed-edit enc.py — it reads env.
# enc.py verifies the GUI cert against the Puppet CA unless
# OPENVOX_GUI_ENC_TLS_VERIFY=0. Use a URL whose name is on the GUI hostcert.
# Local co-located / single-server: configure ENC when puppetserver is here.
_do_enc="false"
case "${CONFIGURE_ENC}" in
    true|yes|1) _do_enc="true" ;;
    false|no|0) _do_enc="false" ;;
    auto|*)
        if systemctl list-unit-files puppetserver.service &>/dev/null \
            || [ -d /etc/puppetlabs/puppetserver/conf.d ]; then
            _do_enc="true"
        fi
        ;;
esac
if [ "$_do_enc" = "true" ]; then
    _enc_base="${ENC_API_BASE}"
    if [ -z "$_enc_base" ]; then
        _scheme="http"
        [ "$SSL_ENABLED" = "true" ] && _scheme="https"
        _enc_base="${_scheme}://localhost:${APP_PORT}"
    fi
    if [ -x "${INSTALL_DIR}/scripts/bootstrap-compiler-enc.sh" ]; then
        log_info "Configuring local ENC (external_nodes) via bootstrap-compiler-enc.sh"
        # Runtime path is always /usr/local/bin/enc.py (compilers + co-located).
        # Package copy stays under ${INSTALL_DIR}/scripts/ for Bolt upload source.
        if bash "${INSTALL_DIR}/scripts/bootstrap-compiler-enc.sh" \
            --api-base "${_enc_base}" \
            --enc-src "${INSTALL_DIR}/scripts/enc.py" \
            --enc-dest /usr/local/bin/enc.py \
            --force
        then
            log_ok "Local ENC wired (external_nodes=/usr/local/bin/enc.py, OPENVOX_GUI_API_BASE=${_enc_base})"
            log_info "  Restart puppetserver when ready so the unit loads /etc/sysconfig/openvox-enc"
        else
            log_warn "ENC bootstrap failed — set node_terminus/external_nodes and OPENVOX_GUI_API_BASE manually"
        fi
    else
        log_warn "bootstrap-compiler-enc.sh missing — ENC not configured automatically"
    fi
else
    log_info "Local ENC skipped (CONFIGURE_ENC=${CONFIGURE_ENC}; dedicated console?)"
    log_info "  Compilers: bolt script run ${INSTALL_DIR}/scripts/bootstrap-compiler-enc.sh --api-base 'https://gui:4567,...'"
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

# ─── Step 7: Systemd Service ─────────────────────────────────

log_step 7 "Systemd Service"

# Build uvicorn command with optional SSL flags
UVICORN_CMD="${INSTALL_DIR}/venv/bin/uvicorn app.main:app --host ${APP_HOST} --port ${APP_PORT} --workers ${UVICORN_WORKERS}"
if [ "$SSL_ENABLED" = "true" ]; then
    UVICORN_CMD="${UVICORN_CMD} --ssl-certfile ${SSL_CERT_PATH} --ssl-keyfile ${SSL_KEY_PATH}"
fi

# NOTE: This heredoc is intentionally unquoted for variable expansion.
# Do not add backticks or command substitution syntax inside it.
cat > /etc/systemd/system/openvox-gui.service << SVCEOF
[Unit]
Description=OpenVox GUI - Puppet Management Web Interface
After=network.target puppetserver.service puppetdb.service
Wants=puppetdb.service

[Service]
Type=simple
User=${SERVICE_USER}
Group=${SERVICE_GROUP}
WorkingDirectory=${INSTALL_DIR}/backend
EnvironmentFile=${INSTALL_DIR}/config/.env

# The bind address (--host) below is controlled by OPENVOX_GUI_APP_HOST.
# "::" (default) gives you IPv6 + dual-stack on modern kernels.
# "0.0.0.0" forces IPv4 only.
ExecStart=${UVICORN_CMD}
ExecReload=/bin/kill -HUP \$MAINPID
Restart=always
RestartSec=5

# Security hardening — NoNewPrivileges must be false for sudo r10k
NoNewPrivileges=false
ProtectSystem=true
PrivateTmp=false

[Install]
WantedBy=multi-user.target
SVCEOF
log_ok "Installed systemd service unit"

# Provisioning worker (runs queued builds outside the uvicorn workers).
if [ -f "${SCRIPT_DIR}/config/openvox-gui-provisioner.service" ]; then
    sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${SCRIPT_DIR}/config/openvox-gui-provisioner.service" \
        | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
        | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
        > /etc/systemd/system/openvox-gui-provisioner.service
    log_ok "Installed openvox-gui-provisioner.service"
fi

chmod_openvox_units

# Belt-and-suspenders: ensure PUPPET_SERVER_HOST is defined before invoking the
# sudoers manager (the Let's Encrypt rule references it). This mirrors the
# early detection added to update_local.sh and deploy.sh.
[ -z "${PUPPET_SERVER_HOST:-}" ] && PUPPET_SERVER_HOST=$(hostname -f)
if [ -f "${INSTALL_DIR}/config/.env" ]; then
    PSH_LINE=$(grep "^OPENVOX_GUI_PUPPET_SERVER_HOST=" "${INSTALL_DIR}/config/.env" 2>/dev/null || true)
    [ -n "$PSH_LINE" ] && PUPPET_SERVER_HOST="${PSH_LINE#*=}"
fi

# ─────────────────────────────────────────────────────────────────────────────
# Sudoers management (Option 1 remediation for issue #36)
#
# We call the centralized ensure-sudoers.sh script. This script:
#   1. Backs up any existing /etc/sudoers.d/openvox-gui-users to a
#      timestamped .bak.YYYYMMDD-HHMMSS file (if present).
#   2. Writes the complete current canonical rules (single source of truth
#      inside ensure-sudoers.sh).
#   3. chmod 440 + visudo -cf validation.
#   4. Prints clear warnings so sysadmins know exactly what happened.
#
# Policy (strictly followed):
#   - We ONLY ever write or remove /etc/sudoers.d/openvox-gui-users.
#   - We NEVER rm -f any other file in /etc/sudoers.d/ (bolt, groupsudo,
#     old openvox-gui-*, etc.). Even if we created them historically, we
#     do not delete entries that may now be co-managed or contain admin
#     custom content.
#   - The file is always fully replaced on install/update/deploy. This is
#     deliberate: it guarantees the GUI has exactly the rules it needs
#     after a version that adds new required commands (new sync script,
#     new cert paths, new log units, etc.).
#   - Because we clobber, we always make a backup first.
#
# For sysadmins who need additional rules for the ${SERVICE_USER} user:
#   Create a separate file, e.g. /etc/sudoers.d/openvox-gui-users-local .
#   sudo automatically includes every file in /etc/sudoers.d/.
#
# See docs/SUDOERS.md for the full rationale of every rule + the new
# management behavior.
# ─────────────────────────────────────────────────────────────────────────────
SERVICE_USER="${SERVICE_USER}" \
INSTALL_DIR="${INSTALL_DIR}" \
PUPPET_SERVER_HOST="${PUPPET_SERVER_HOST}" \
bash "${SCRIPT_DIR}/scripts/ensure-sudoers.sh"

systemctl daemon-reload
log_ok "Reloaded systemd"

# ─── Step 8: Permissions & System ────────────────────────────

log_step 8 "Permissions & System"

chown -R "${SERVICE_USER}:${SERVICE_GROUP}" "${INSTALL_DIR}"
chmod 600 "${INSTALL_DIR}/config/.env"
chmod +x "${INSTALL_DIR}/scripts/"*.py 2>/dev/null || true
chmod +x "${INSTALL_DIR}/scripts/"*.sh 2>/dev/null || true

# Root-only backup/restore helper. The chown -R above hands the install
# tree to the service user, and chmod +x would leave this file executable
# by that owner. sudo -n is the only supported way to run it.
if [ -f "${INSTALL_DIR}/scripts/backup-root-helper.py" ]; then
    chown root:root "${INSTALL_DIR}/scripts/backup-root-helper.py"
    chmod 0750 "${INSTALL_DIR}/scripts/backup-root-helper.py"
fi

# Ensure dist/ is readable by the service
chmod 755 "${INSTALL_DIR}/frontend/dist/" 2>/dev/null || true
find "${INSTALL_DIR}/frontend/dist/" -type d -exec chmod 755 {} \; 2>/dev/null || true
find "${INSTALL_DIR}/frontend/dist/" -type f -exec chmod 644 {} \; 2>/dev/null || true

log_ok "Set file ownership to ${SERVICE_USER}:${SERVICE_GROUP}"
log_ok "Secured config/.env (mode 600)"

if [ "$CONFIGURE_FIREWALL" = "true" ]; then
    if command -v firewall-cmd &>/dev/null; then
        firewall-cmd --permanent --add-port="${APP_PORT}/tcp" 2>/dev/null && \
        firewall-cmd --reload 2>/dev/null && \
        log_ok "Opened firewall port ${APP_PORT}/tcp" || \
        log_warn "Could not configure firewall (firewalld may not be running)"
    elif command -v ufw &>/dev/null; then
        ufw allow "${APP_PORT}/tcp" 2>/dev/null && \
        log_ok "Opened firewall port ${APP_PORT}/tcp (ufw)" || \
        log_warn "Could not configure firewall (ufw)"
    else
        log_warn "No firewall manager found — manually open port ${APP_PORT}/tcp if needed"
    fi
fi

if [ "$CONFIGURE_SELINUX" = "true" ]; then
    if command -v setsebool &>/dev/null; then
        setsebool -P httpd_can_network_connect 1 2>/dev/null || true
        semanage port -a -t http_port_t -p tcp "${APP_PORT}" 2>/dev/null || true
        log_ok "Configured SELinux for port ${APP_PORT}"
    else
        log_warn "SELinux tools not found — skipping"
    fi
fi

# ─── Step 9: OpenBolt (Optional) ───────────────────────────
# GUI runtime uses /etc/puppetlabs/bolt (not ${INSTALL_DIR}/bolt-project).
# Dedicated consoles are first-class: no local puppetserver transport.

log_step 9 "OpenBolt"

if [ "$CONFIGURE_BOLT" = "true" ]; then
    BOLT_BIN=""
    if [ -x /opt/puppetlabs/bolt/bin/bolt ]; then
        BOLT_BIN="/opt/puppetlabs/bolt/bin/bolt"
    elif command -v bolt &>/dev/null; then
        BOLT_BIN="$(command -v bolt)"
    fi

    if [ -n "$BOLT_BIN" ]; then
        BOLT_VERSION=$($BOLT_BIN --version 2>/dev/null || echo "unknown")
        log_ok "OpenBolt already installed: ${BOLT_VERSION} (${BOLT_BIN})"
    else
        log_info "OpenBolt not found — attempting to install..."
        BOLT_INSTALLED="false"
        if command -v dnf &>/dev/null || command -v yum &>/dev/null; then
            PKG_MGR="$(command -v dnf 2>/dev/null || command -v yum)"
            $PKG_MGR install -y openbolt 2>/dev/null && BOLT_INSTALLED="true"
            if [ "$BOLT_INSTALLED" != "true" ]; then
                $PKG_MGR install -y puppet-bolt 2>/dev/null && BOLT_INSTALLED="true"
            fi
        elif command -v apt-get &>/dev/null; then
            apt-get update -qq 2>/dev/null
            apt-get install -y openbolt 2>/dev/null && BOLT_INSTALLED="true"
            if [ "$BOLT_INSTALLED" != "true" ]; then
                apt-get install -y puppet-bolt 2>/dev/null && BOLT_INSTALLED="true"
            fi
        fi

        if [ "$BOLT_INSTALLED" = "true" ]; then
            if [ -x /opt/puppetlabs/bolt/bin/bolt ]; then
                BOLT_BIN="/opt/puppetlabs/bolt/bin/bolt"
            elif command -v bolt &>/dev/null; then
                BOLT_BIN="$(command -v bolt)"
            fi
            if [ -n "$BOLT_BIN" ]; then
                BOLT_VERSION=$($BOLT_BIN --version 2>/dev/null || echo "unknown")
                log_ok "OpenBolt installed: ${BOLT_VERSION}"
            else
                log_warn "OpenBolt package installed but binary not found"
            fi
        else
            log_warn "Could not auto-install OpenBolt"
            log_info "  RHEL: sudo yum install openbolt   # or puppet-bolt"
            log_info "  Debian: sudo apt-get install openbolt"
            log_info "The Orchestration page will show install instructions until OpenBolt is available."
        fi
    fi

    if ! id bolt &>/dev/null; then
        useradd -r -m -s /bin/bash bolt
        log_ok "Created bolt service user"
    fi
    # OpenBolt script/task upload does `mkdir -m 700 $tmpdir/<uuid>` (no -p).
    # CIS mounts /tmp noexec, so inventory tmpdir cannot be /tmp. Create the
    # executable home tmpdir at install time so Stage/Orchestration do not
    # fail with TMPDIR_ERROR on first use.
    install -d -o bolt -g bolt -m 0700 /home/bolt /home/bolt/.bolt /home/bolt/.bolt/tmp
    log_ok "Created /home/bolt/.bolt/tmp (OpenBolt ssh.tmpdir)"

    # Console / single-server Deploy Now also needs r10k. Compilers use
    # scripts/bootstrap-compiler.sh (same gem) until Puppet owns it.
    if [ -x /opt/puppetlabs/puppet/bin/gem ]; then
        if [ ! -x /opt/puppetlabs/puppet/bin/r10k ]; then
            log_info "Installing r10k via AIO gem..."
            if /opt/puppetlabs/puppet/bin/gem install r10k --no-document; then
                log_ok "Installed /opt/puppetlabs/puppet/bin/r10k"
            else
                log_warn "gem install r10k failed — install later or run scripts/bootstrap-compiler.sh"
            fi
        else
            log_ok "r10k already present (/opt/puppetlabs/puppet/bin/r10k)"
        fi
        install -d -m 0755 /etc/puppetlabs/r10k
    fi

    BOLT_DIR="/etc/puppetlabs/bolt"
    install -d -o root -g bolt -m 0750 "$BOLT_DIR"
    install -d -o root -g bolt -m 0750 "$BOLT_DIR/modules"

    if [ ! -f "${BOLT_DIR}/bolt-project.yaml" ]; then
        # NOTE: quoted delimiter — no shell expansion in this block.
        # NOTE: quoted delimiter — no shell expansion. OpenVoxDB (puppetdb:)
        # connection is filled in by enable-console-orchestration.sh.
        cat > "${BOLT_DIR}/bolt-project.yaml" << 'BOLTEOF'
---
name: openvox
modulepath:
  - /etc/puppetlabs/bolt/modules
save-rerun: false
BOLTEOF
        chown root:bolt "${BOLT_DIR}/bolt-project.yaml"
        chmod 640 "${BOLT_DIR}/bolt-project.yaml"
        log_ok "Created ${BOLT_DIR}/bolt-project.yaml"
    else
        log_ok "Bolt project already exists at ${BOLT_DIR}"
    fi

    # Source was copied in Step 3. A missing tree used to skip this
    # silently (GitHub #102); Bolt runs then fail with Unknown plugin.
    if [ -d "${INSTALL_DIR}/bolt-plugin/openvox_enc" ]; then
        rm -rf "${BOLT_DIR}/modules/openvox_enc"
        cp -a "${INSTALL_DIR}/bolt-plugin/openvox_enc" "${BOLT_DIR}/modules/openvox_enc"
        chown -R root:bolt "${BOLT_DIR}/modules/openvox_enc"
        # Group bolt must be able to read the task. cp -a keeps the
        # checkout mode; pin it so a restrictive umask cannot hide it.
        find "${BOLT_DIR}/modules/openvox_enc" -type d -exec chmod 0750 {} +
        find "${BOLT_DIR}/modules/openvox_enc" -type f -exec chmod 0640 {} +
        log_ok "Installed openvox_enc inventory plugin"
    else
        log_err "openvox_enc plugin source missing at ${INSTALL_DIR}/bolt-plugin/openvox_enc"
        log_err "Refusing to configure Bolt (every run would fail with Unknown plugin: 'openvox_enc')."
        exit 1
    fi

    if [ ! -f "${BOLT_DIR}/id_bolt" ]; then
        ssh-keygen -t ed25519 -N "" -f "${BOLT_DIR}/id_bolt" -C "openvox-gui-bolt" >/dev/null
        chown root:bolt "${BOLT_DIR}/id_bolt" "${BOLT_DIR}/id_bolt.pub"
        chmod 640 "${BOLT_DIR}/id_bolt"
        chmod 644 "${BOLT_DIR}/id_bolt.pub"
        log_ok "Generated ${BOLT_DIR}/id_bolt — install id_bolt.pub on estate hosts"
    fi
else
    log_info "Skipping OpenBolt (CONFIGURE_BOLT=false)"
    log_info "The Orchestration page will show install instructions until OpenBolt is available."
fi

# Backups read /etc/puppetlabs/bolt (root:bolt, mode 0640/0660/0770).
# The new group is picked up when the service starts at the end of install.
if getent group bolt >/dev/null 2>&1; then
    usermod -aG bolt "${SERVICE_USER}" 2>/dev/null || true
    log_ok "Ensured ${SERVICE_USER} is in the 'bolt' group for backup reads"
fi

# ─── Step 10: Agent Package Mirror (3.3.5-1+) ───────────────────────────
#
# Sets up a local OpenVox package mirror under ${PKG_REPO_DIR} so
# agents can be bootstrapped via `curl ... | sudo bash` without internet
# access. Optionally drops a static-content mount into puppetserver's
# conf.d/ so agents can reach the mirror on port 8140 (matching the PE
# "install agents" workflow).

log_step 10 "Agent Package Mirror"

if [ "$CONFIGURE_PKG_REPO" = "true" ]; then
    # 1. Create the mirror directory tree -- one subdir per platform.
    # Layout matches what sync-openvox-repo.sh produces (3.3.5-2+):
    # one tree per upstream source rather than per logical platform,
    # which avoids duplicating the apt pool across debian/ubuntu trees.
    mkdir -p "$PKG_REPO_DIR"/{yum,apt,windows,mac}
    chown -R "${SERVICE_USER}:${SERVICE_GROUP}" "$PKG_REPO_DIR"
    chmod 0755 "$PKG_REPO_DIR"
    log_ok "Created ${PKG_REPO_DIR} (with yum/, apt/, windows/, mac/)"

    # 2. Drop the rendered install.bash and install.ps1 into the mirror
    # root, substituting the placeholder strings with the values this
    # operator chose. After this, agents that hit
    # https://${PUPPET_SERVER_HOST}:8140/packages/install.bash get a
    # script that already knows how to talk to *this* server.
    # 3.3.5-5+: install.bash/install.ps1 only need __OPENVOX_PUPPET_SERVER__
    # baked in -- the package mirror URL is derived from the server FQDN
    # at agent runtime, so PKG_REPO_URL is no longer rendered server-side.
    _PICK_CA=""
    for _cand in \
        "${SCRIPT_DIR}/scripts/pick_ca_server.py" \
        "${INSTALL_DIR}/scripts/pick_ca_server.py"
    do
        if [ -f "$_cand" ]; then
            _PICK_CA="$_cand"
            break
        fi
    done
    CA_RENDER=""
    if [ -n "$_PICK_CA" ]; then
        CA_RENDER=$(python3 "$_PICK_CA" \
            --explicit "${PUPPET_CA_HOST:-}" \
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
                CA_RENDER="${PUPPET_CA_HOST:-$PUPPET_SERVER_HOST}"
                ;;
        esac
    fi

    if [ -f "${INSTALL_DIR}/packages/install.bash" ]; then
        sed \
            -e "s|__OPENVOX_PUPPET_SERVER__|${PUPPET_SERVER_HOST}|g" \
            -e "s|__OPENVOX_CA_SERVER__|${CA_RENDER}|g" \
            -e "s|__OPENVOX_DEFAULT_VERSION__|8|g" \
            "${INSTALL_DIR}/packages/install.bash" > "${PKG_REPO_DIR}/install.bash"
        chmod 0755 "${PKG_REPO_DIR}/install.bash"
        log_ok "Installed Linux agent installer at ${PKG_REPO_DIR}/install.bash (CA_SERVER=${CA_RENDER})"
    else
        log_warn "Source install.bash not found -- skipping"
    fi

    if [ -f "${INSTALL_DIR}/packages/install.ps1" ]; then
        sed \
            -e "s|__OPENVOX_PUPPET_SERVER__|${PUPPET_SERVER_HOST}|g" \
            -e "s|__OPENVOX_CA_SERVER__|${CA_RENDER}|g" \
            -e "s|__OPENVOX_DEFAULT_VERSION__|8|g" \
            "${INSTALL_DIR}/packages/install.ps1" > "${PKG_REPO_DIR}/install.ps1"
        chmod 0644 "${PKG_REPO_DIR}/install.ps1"
        log_ok "Installed Windows agent installer at ${PKG_REPO_DIR}/install.ps1"
    else
        log_warn "Source install.ps1 not found -- skipping"
    fi

    # 3. Install systemd timer + service for nightly sync. We always
    # install the units; whether they are enabled depends on
    # ENABLE_REPO_SYNC_TIMER below.
    if [ -f "${SCRIPT_DIR}/config/openvox-repo-sync.service" ] && \
       [ -f "${SCRIPT_DIR}/config/openvox-repo-sync.timer" ]; then
        cp "${SCRIPT_DIR}/config/openvox-repo-sync.service" /etc/systemd/system/
        cp "${SCRIPT_DIR}/config/openvox-repo-sync.timer"   /etc/systemd/system/
        systemctl daemon-reload
        log_ok "Installed openvox-repo-sync.{service,timer}"

        if [ "$ENABLE_REPO_SYNC_TIMER" = "true" ]; then
            systemctl enable openvox-repo-sync.timer >/dev/null 2>&1 || true
            systemctl start  openvox-repo-sync.timer >/dev/null 2>&1 || true
            log_ok "Enabled nightly repo sync (02:30 + random delay)"
        else
            log_info "Nightly sync timer NOT enabled (ENABLE_REPO_SYNC_TIMER=false)"
            log_info "  Enable later with: sudo systemctl enable --now openvox-repo-sync.timer"
        fi
    else
        log_warn "openvox-repo-sync systemd units not found in source tree"
    fi

    # 3b. Install systemd timer + service for weekly Fleet Health Report.
    # Always install the units. Whether enabled depends on FLEET_HEALTH_REPORT_ENABLED
    # in the .env (read by the generator script).
    if [ -f "${SCRIPT_DIR}/config/openvox-gui-fleet-health.service" ] && \
       [ -f "${SCRIPT_DIR}/config/openvox-gui-fleet-health.timer" ]; then
        # Substitute INSTALL_DIR and SERVICE_USER/SERVICE_GROUP for custom installs
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${SCRIPT_DIR}/config/openvox-gui-fleet-health.service" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > /etc/systemd/system/openvox-gui-fleet-health.service
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${SCRIPT_DIR}/config/openvox-gui-fleet-health.timer" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > /etc/systemd/system/openvox-gui-fleet-health.timer
        systemctl daemon-reload
        log_ok "Installed openvox-gui-fleet-health.{service,timer}"

        # Enable the timer by default (the *script* still respects FLEET_HEALTH_REPORT_ENABLED).
        # Admins can disable with: systemctl disable --now openvox-gui-fleet-health.timer
        systemctl enable openvox-gui-fleet-health.timer >/dev/null 2>&1 || true
        systemctl start  openvox-gui-fleet-health.timer >/dev/null 2>&1 || true
        log_ok "Enabled weekly Fleet Health Report timer (Mondays 08:00 America/New_York)"
        log_info "  Emails (if configured) go to OPENVOX_GUI_FLEET_HEALTH_REPORT_EMAILS in .env"
        log_info "  Manage with: systemctl status openvox-gui-fleet-health.timer"
        log_info "  Disable with: sudo systemctl disable --now openvox-gui-fleet-health.timer"
    else
        log_warn "openvox-gui-fleet-health systemd units not found in source tree"
    fi

    # 3c. Nightly encrypted backup. The timer is enabled on install; the
    # service user still needs config/backup.conf (mode 0600) and an admin token.
    if [ -f "${SCRIPT_DIR}/config/openvox-gui-backup.service" ] && \
       [ -f "${SCRIPT_DIR}/config/openvox-gui-backup.timer" ]; then
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${SCRIPT_DIR}/config/openvox-gui-backup.service" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > /etc/systemd/system/openvox-gui-backup.service
        sed "s|INSTALL_DIR|${INSTALL_DIR}|g" "${SCRIPT_DIR}/config/openvox-gui-backup.timer" \
            | sed "s|SERVICE_USER|${SERVICE_USER}|g" \
            | sed "s|SERVICE_GROUP|${SERVICE_GROUP}|g" \
            > /etc/systemd/system/openvox-gui-backup.timer
        systemctl daemon-reload
        log_ok "Installed openvox-gui-backup.{service,timer}"
        systemctl enable openvox-gui-backup.timer >/dev/null 2>&1 || true
        systemctl start openvox-gui-backup.timer >/dev/null 2>&1 || true
        log_ok "Enabled nightly GUI backup timer (02:15)"
        log_info "  Write ${INSTALL_DIR}/config/backup.conf (mode 0600) and escrow it off the host"
        log_info "  Disable with: sudo systemctl disable --now openvox-gui-backup.timer"
    else
        log_warn "openvox-gui-backup systemd units not found in source tree"
    fi

    chmod_openvox_units

    # 4. Install the puppetserver static-content mount config so that
    # /packages/* on port 8140 serves directly from ${PKG_REPO_DIR}.
    # Skip cleanly if puppetserver isn't installed locally -- in that
    # case the mirror is still reachable via the openvox-gui port.
    if [ "$INSTALL_PUPPETSERVER_MOUNT" = "true" ]; then
        PS_CONF_D="/etc/puppetlabs/puppetserver/conf.d"
        if [ -d "$PS_CONF_D" ]; then
            if [ -f "${SCRIPT_DIR}/config/openvox-pkgs-webserver.conf" ]; then
                # If the operator chose a non-default PKG_REPO_DIR, rewrite
                # the resource path inside the dropped HOCON config.
                sed "s|/opt/openvox-pkgs|${PKG_REPO_DIR}|g" \
                    "${SCRIPT_DIR}/config/openvox-pkgs-webserver.conf" \
                    > "${PS_CONF_D}/openvox-pkgs-webserver.conf"
                chmod 0644 "${PS_CONF_D}/openvox-pkgs-webserver.conf"
                log_ok "Installed puppetserver mount: ${PS_CONF_D}/openvox-pkgs-webserver.conf"
                log_info "  Restart puppetserver to activate: sudo systemctl restart puppetserver"
            else
                log_warn "openvox-pkgs-webserver.conf not found in source tree"
            fi
        else
            log_info "puppetserver not installed locally (${PS_CONF_D} missing)"
            log_info "  Mirror is still reachable via openvox-gui at port ${APP_PORT}"
        fi
    fi

    # 5. Make sure the puppet user can read everything
    chmod -R a+rX "$PKG_REPO_DIR" 2>/dev/null || true

    # 6. Optional initial sync. This can take a long time and download
    # several GB so default to OFF; operator can run later from the GUI
    # or systemctl start openvox-repo-sync.service.
    if [ "$RUN_INITIAL_SYNC" = "true" ]; then
        log_info "Running initial OpenVox repo sync (this may take a while)..."
        if "${INSTALL_DIR}/scripts/sync-openvox-repo.sh" --quiet; then
            log_ok "Initial sync complete"
        else
            log_warn "Initial sync reported errors -- check ${PKG_REPO_LOG:-/opt/openvox-gui/logs/repo-sync.log}"
        fi
    else
        log_info "Initial sync skipped (RUN_INITIAL_SYNC=false)"
        log_info "  Trigger from the GUI: Infrastructure -> Agent Install -> Sync now"
        log_info "  Or from CLI:          sudo systemctl start openvox-repo-sync.service"
    fi
else
    log_info "Skipping agent package mirror (CONFIGURE_PKG_REPO=false)"
fi

# ─── Step 11: Initial Setup & Launch ──────────────────────────

# uvicorn serves HTTPS on APP_PORT when SSL_ENABLED=true, so the health
# probes below must use the matching scheme (a plaintext probe gets an
# empty reply, curl exit 52, and never succeeds). -k: the certificate is
# issued for the host's FQDN, not localhost. (Issue #44 / PR #46, @miharp)
if [ "$SSL_ENABLED" = "true" ]; then
    APP_SCHEME="https"
else
    APP_SCHEME="http"
fi
HEALTH_URL="${APP_SCHEME}://localhost:${APP_PORT}/health"

log_step 11 "Initial Setup & Launch"

# Create admin user if using local auth
if [ "$AUTH_BACKEND" = "local" ]; then
    if [ -z "$ADMIN_PASSWORD" ]; then
        ADMIN_PASSWORD=$(generate_password)
    fi
    
    # Start the service briefly to create database tables, then create the admin user
    systemctl enable openvox-gui
    systemctl start openvox-gui
    
    # Wait for service to be ready
    log_info "Waiting for service to start..."
    for i in $(seq 1 30); do
        if curl -skf "${HEALTH_URL}" >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done
    
    # Create admin user via API (the service creates tables on startup)
    # Use the manage_users script with the venv python
    cd "${INSTALL_DIR}"
    "${INSTALL_DIR}/venv/bin/python3" -c "
import sys, asyncio
sys.path.insert(0, '${INSTALL_DIR}/backend')
from app.middleware.auth_local import add_user
try:
    asyncio.run(add_user('${ADMIN_USERNAME}', '${ADMIN_PASSWORD}', 'admin'))
    print('Admin user created.')
except Exception as e:
    if 'already exists' in str(e).lower() or 'unique' in str(e).lower():
        print('Admin user already exists — skipping.')
    else:
        print(f'Warning: {e}')
" 2>/dev/null || log_warn "Could not create admin user (may already exist)"
    
    # Save credentials
    # NOTE: This heredoc is intentionally unquoted for variable expansion.
    # Do not add backticks or command substitution syntax inside it.
    cat > "${INSTALL_DIR}/config/.credentials" << CREDEOF
# OpenVox GUI Admin Credentials
# DELETE THIS FILE after noting the password!
Username: ${ADMIN_USERNAME}
Password: ${ADMIN_PASSWORD}
CREDEOF
    chmod 600 "${INSTALL_DIR}/config/.credentials"
    chown "${SERVICE_USER}:${SERVICE_GROUP}" "${INSTALL_DIR}/config/.credentials"
    log_ok "Admin user '${ADMIN_USERNAME}' created"
    log_ok "Credentials saved to ${INSTALL_DIR}/config/.credentials"
else
    systemctl enable openvox-gui
    systemctl start openvox-gui
fi

if [ -f /etc/systemd/system/openvox-gui-provisioner.service ]; then
    systemctl enable openvox-gui-provisioner >/dev/null 2>&1 || true
    systemctl restart openvox-gui-provisioner >/dev/null 2>&1 \
        || log_warn "openvox-gui-provisioner did not start (Provisioning builds will stay queued)"
fi

# Verify service is running
log_info "Verifying service health..."
sleep 2
HEALTH_OK="false"
for i in $(seq 1 15); do
    if curl -skf "${HEALTH_URL}" >/dev/null 2>&1; then
        HEALTH_OK="true"
        break
    fi
    sleep 1
done

if [ "$HEALTH_OK" = "true" ]; then
    HEALTH_RESPONSE=$(curl -skf "${HEALTH_URL}" 2>/dev/null)
    log_ok "Service is running — ${HEALTH_RESPONSE}"
else
    log_err "Service did not start. Check: journalctl -u openvox-gui -n 50"
    exit 1
fi

# ─── ovox CLI: create /usr/local/bin symlink (Puppet-style) ────
# The real binary lives inside the venv so it has the correct Python + deps.
# A stable pointer in /usr/local/bin makes `ovox` available in $PATH for all users
# exactly like the `puppet` and `bolt` binaries from Puppet/OpenVox.
OVOX_BIN="${INSTALL_DIR}/venv/bin/ovox"
if [ -x "$OVOX_BIN" ]; then
    mkdir -p /usr/local/bin
    ln -sf "$OVOX_BIN" /usr/local/bin/ovox
    log_ok "ovox CLI installed: /usr/local/bin/ovox → ${OVOX_BIN}"
    # Quick smoke test so the operator knows it works immediately
    if /usr/local/bin/ovox --version >/dev/null 2>&1; then
        OVOX_VER=$(/usr/local/bin/ovox --version 2>/dev/null | head -1)
        log_ok "ovox ready: ${OVOX_VER}"
    fi
else
    log_warn "ovox binary not found in venv — CLI will not be in PATH (check pip install step)"
fi

# ─── Summary ─────────────────────────────────────────────────

echo
echo -e "${GREEN}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           Installation Complete! 🎉                   ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════════════════════╝${NC}"
echo
echo -e "  ${BOLD}Application:${NC}    ${APP_SCHEME}://$(hostname -f):${APP_PORT}"
echo -e "  ${BOLD}API Docs:${NC}       ${APP_SCHEME}://$(hostname -f):${APP_PORT}/api/docs"
echo -e "  ${BOLD}Health Check:${NC}   ${APP_SCHEME}://$(hostname -f):${APP_PORT}/health"
echo -e "  ${BOLD}Install Dir:${NC}    ${INSTALL_DIR}"
echo -e "  ${BOLD}Auth Backend:${NC}   ${AUTH_BACKEND}"

if [ "$AUTH_BACKEND" = "local" ]; then
    echo -e "  ${BOLD}Admin User:${NC}     ${ADMIN_USERNAME}"
    echo -e "  ${BOLD}Credentials:${NC}    ${INSTALL_DIR}/config/.credentials"
    echo
    echo -e "  ${YELLOW}⚠  Delete ${INSTALL_DIR}/config/.credentials after noting the password!${NC}"
fi

echo
echo -e "  ${BOLD}Service Commands:${NC}"
echo -e "    sudo systemctl status openvox-gui"
echo -e "    sudo systemctl restart openvox-gui"
echo -e "    sudo journalctl -u openvox-gui -f"
echo

echo -e "  ${BOLD}Sudoers (Critical — read carefully):${NC}"
echo -e "    The installer has written (or replaced) the managed sudoers file:"
echo -e "      /etc/sudoers.d/openvox-gui-users"
echo -e ""
echo -e "    MANAGEMENT POLICY (GitHub issue #36 + Option 1):"
echo -e "      • This file is *fully owned and managed* by OpenVox GUI."
echo -e "      • On *every* install, 'update_local.sh', or 'deploy.sh', the"
echo -e "        installer makes a timestamped backup (.bak.YYYYMMDD-HHMMSS)"
echo -e "        then completely rewrites the file with the current canonical"
echo -e "        rules required by this version of the software."
echo -e "      • We *never* delete or modify any other file in /etc/sudoers.d/."
echo -e "        (Even legacy files we created in the past are left alone.)"
echo -e "      • If you need extra rules for the '${SERVICE_USER}' user, create"
echo -e "        a *separate* file such as:"
echo -e "          /etc/sudoers.d/openvox-gui-users-local"
echo -e "        sudo automatically loads every file in /etc/sudoers.d/."
echo -e ""
echo -e "    ALWAYS VALIDATE after any manual change (to any sudoers file):"
echo -e "      sudo visudo -cf /etc/sudoers.d/openvox-gui-users"
echo -e "      sudo visudo -cf /etc/sudoers.d/openvox-gui-users-local   # if you added one"
if [ -d "/etc/letsencrypt/live" ]; then
    echo -e ""
    echo -e "    ${YELLOW}Let's Encrypt note:${NC}"
    echo -e "      The rule for reading the certificate uses the server's FQDN:"
    echo -e "        /etc/letsencrypt/live/$(hostname -f)/fullchain.pem"
    echo -e "      If your certificate directory has a different name, the GUI"
    echo -e "      may not be able to read the cert for the SSL wizard / status."
    echo -e "      In that case, add an extra rule in a local override file (see"
    echo -e "      policy above) rather than editing the managed file."
fi
echo
echo -e "  ${BOLD}ENC Integration:${NC}"
echo -e "    Compilers need enc.py at compile time (not dedicated consoles)."
echo -e "    Single-server / co-located: CONFIGURE_ENC=auto wires external_nodes when puppetserver is local."
echo -e "    Dedicated console — push ENC to compilers:"
echo -e "      sudo -u bolt bolt script run ${INSTALL_DIR}/scripts/bootstrap-compiler-enc.sh \\"
echo -e "        --targets <compilers> --run-as root --no-tty --project /etc/puppetlabs/bolt -- \\"
echo -e "        --api-base 'https://$(hostname -f):${APP_PORT}' --enc-src ${INSTALL_DIR}/scripts/enc.py"
echo -e "    puppet.conf [server]: node_terminus = exec ; external_nodes = /usr/local/bin/enc.py"
echo

if [ "$CONFIGURE_PKG_REPO" = "true" ]; then
    echo -e "  ${BOLD}OpenVox Agent Installer:${NC}"
    echo -e "    Mirror dir : ${PKG_REPO_DIR}"
    echo -e "    Linux:      ${BOLD}curl -k https://${PUPPET_SERVER_HOST}:${PUPPET_SERVER_PORT}/packages/install.bash | sudo bash${NC}"
    echo -e "    Windows:    Use the one-liner shown on the Installer page"
    echo -e "    GUI page:   ${APP_SCHEME}://$(hostname -f):${APP_PORT}/installer"
    if [ "$ENABLE_REPO_SYNC_TIMER" = "true" ] && [ "$RUN_INITIAL_SYNC" != "true" ]; then
        echo -e "    ${YELLOW}Note: nightly sync timer is enabled but no packages are mirrored yet."
        echo -e "    Run 'sudo systemctl start openvox-repo-sync.service' to populate the mirror now,"
        echo -e "    or wait for the nightly sync at 02:30.${NC}"
    fi
    if [ "$INSTALL_PUPPETSERVER_MOUNT" = "true" ] && [ -d "/etc/puppetlabs/puppetserver/conf.d" ]; then
        echo -e "    ${YELLOW}Restart puppetserver to activate the /packages mount on port 8140:"
        echo -e "      sudo systemctl restart puppetserver${NC}"
    fi
    echo
fi

echo -e "  ${BOLD}Node Health (puppet_agent_disabled fact):${NC}"
if [ -n "$DETECTED_PUPPET_AGENT_DISABLED_FACT" ]; then
    echo -e "    Detected already in control repo (pluginsync assumed):"
    echo -e "      ${DETECTED_PUPPET_AGENT_DISABLED_FACT}"
    echo -e "    Metrics | Node Health disabled-agent detection should work for classified nodes."
else
    echo -e "    Fact script (executable bash, exact name) staged at:"
    echo -e "      ${INSTALL_DIR}/share/facts.d/puppet_agent_disabled"
    echo -e "    To enable disabled-agent detection in Metrics | Node Health:"
    echo -e "      1. Copy the script into your Puppet module (e.g. site/profiles/facts.d/puppet_agent_disabled)"
    echo -e "      2. Ensure +x in the module source (chmod +x) so pluginsync delivers it executable"
    echo -e "      3. Use a file{} resource or module autoload in your base profile for agents"
    echo -e "    See docs/puppet-agent-disabled-fact.md and the Node Health page for details."
fi
echo

echo -e "  ${BOLD}Server Metrics (Puppet Server + PuppetDB Health / Performance):${NC}"
echo -e "    Full Metrics pages require extra configuration on the OpenVox Server."
echo -e "    Without it you will get limited or empty server-side charts."
echo -e ""
echo -e "    Required changes:"
echo -e "      - puppetserver.conf: enable http-client metrics"
echo -e "      - metrics.conf: enable JMX reporters (correct Puppet 8 structure)"
echo -e "      - auth.conf (or conf.d/auth.conf): allow access to /metrics and /status"
echo -e ""
echo -e "    ${YELLOW}See the complete reference:${NC}"
echo -e "      ${INSTALL_DIR}/docs/METRICS.md"
echo -e "      or https://github.com/cvquesty/openvox-gui/blob/main/docs/METRICS.md"
echo -e ""
echo -e "    After editing, restart:"
echo -e "      sudo systemctl restart puppetserver puppetdb openvox-gui"
echo
