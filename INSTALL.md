# Installation Guide

**OpenVox GUI Version 3.15.1-dev.5**

This guide will walk you through installing OpenVox GUI on your server. Don't worry if you're new to this - we'll explain everything step by step!

**After install, read:** [docs/README.md](docs/README.md) (the index) · [docs/FEATURES.md](docs/FEATURES.md) (what every page does) · [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Table of Contents

1. [Choose a topology](#choose-a-topology)
2. [Before You Start](#before-you-start)
3. [Quick Installation (Recommended)](#quick-installation-recommended)
4. [Step-by-Step Installation](#step-by-step-installation)
5. [After Installation](#after-installation)
6. [Troubleshooting Installation](#troubleshooting-installation)
7. [Advanced Installation Options](#advanced-installation-options)
8. [Advanced Installations (Extra Large / Clustered Estates)](#advanced-installations-extra-large--clustered-estates)

---

## Choose a topology

Pick one before you edit `install.conf`. The installer is the same script. The answer file is what changes.

![All-in-one](docs/images/topology-aio.svg)

![Dedicated console](docs/images/topology-dedicated.svg)

![Clustered](docs/images/topology-cluster.svg)

```mermaid
flowchart LR
  subgraph aio [1. All-in-one]
    gui1[GUI :4567]
    ca1[Server and CA :8140]
    db1[OpenVoxDB :8081]
    gui1 --- ca1 --- db1
  end
  subgraph dedicated [2. Dedicated console]
    gui2[Console :4567]
    ca2[CA VIP :8140]
    comp2[Compiler VIP :8140]
    db2[OpenVoxDB :8081]
    gui2 --> ca2
    gui2 --> comp2
    gui2 --> db2
  end
  subgraph cluster [3. Clustered]
    vip[Operator VIP]
    cA[Console A]
    cB[Console B]
    pg[(Postgres openvox_gui)]
    vip --> cA
    vip --> cB
    cA --> pg
    cB --> pg
  end
```

### 1. All-in-one (start here)

The GUI, the CA, the compiler, and usually OpenVoxDB share one host. This is what `sudo ./install.sh` is built for.

| | |
| --- | --- |
| Where | The OpenVox Server |
| Database | SQLite at `/opt/openvox-gui/data/openvox_gui.db`, unless you set Postgres |
| CA | Leave `PUPPET_CA_HOST` empty. The GUI uses `PUPPET_SERVER_HOST` and local `puppetserver ca` |
| Bolt | Local transport plus the ENC plugin |
| Agents | `--server` is this host |

**Sizing.** A small estate (up to the low thousands of agents) fits this shape. Give the host at least 2 GB of RAM for the GUI on top of OpenVox Server, and 1 GB of free disk before you mirror packages. The mirror can be much larger. Leave `RUN_INITIAL_SYNC=false` until you know you want it.

**Firewall.** The installer opens `APP_PORT` (4567/tcp) when `CONFIGURE_FIREWALL=true`. Agents already need 8140 to this host. OpenVoxDB on the same host does not need 8081 open to the world.

**TLS.** Out of the box the GUI speaks HTTP on 4567, often with a browser warning if you put a certificate on it later. Put Apache or nginx on 443 and proxy to `http://127.0.0.1:4567`, or set `SSL_ENABLED=true` and point `SSL_CERT_PATH` / `SSL_KEY_PATH` at a certificate. The sample `nginx.conf` listens on **8080** and is an example, not something `install.sh` enables.

### 2. Dedicated console

The GUI moves to its own node inside the environment. That node is an **agent**. It is not a compiler and it does not run the CA.

Do this before `install.sh`:

1. Install the OpenVox agent on the console. Sign its certificate on the CA.
2. Make sure the service user (`puppet` by default) can read the private key.
3. In `install.conf`, set:
   - `PUPPET_SERVER_HOST` to the **compiler VIP**
   - `PUPPET_CA_HOST` to the **CA VIP** (not a compiler, not this console)
   - `PUPPETDB_HOST` to the OpenVoxDB read VIP
   - `CONFIGURE_ENC=false` on the console. Compilers get `enc.py` from `scripts/bootstrap-compiler-enc.sh`
   - `OPENVOX_GUI_DB_BACKEND=postgresql` plus a superuser DSN and an app password, if this console should outlive a single disk
4. Allow the console's certname in the CA and OpenVoxDB `auth.conf` rules you care about (certificate status, and Jolokia if you want Insights charts). [docs/METRICS.md](docs/METRICS.md).

The long checklist, including what still lives only on the console, is [What a separate console needs](#what-a-separate-console-needs).

**Firewall, from the console.**

| To | Port | Why |
| --- | --- | --- |
| CA VIP | 8140/tcp | Sign, revoke, clean |
| Compiler VIP and each compiler | 8140/tcp | Classes, environments, status |
| OpenVoxDB | 8081/tcp | Nodes, reports, facts |
| Compilers and agents | 22/tcp | OpenBolt |
| Postgres | 5432/tcp | Application database, if it is not local |

**Firewall, toward the console.** Operators need 4567/tcp, or 443/tcp if you terminate TLS in a proxy. Compilers need to reach the console on 4567/tcp so `enc.py` can classify. Agents that install from this console's mirror need 4567/tcp (or 8140/tcp if you also publish `/packages` there).

**TLS.** The console's calls to the CA, compilers, and OpenVoxDB use the agent certificate (`PUPPET_SSL_CERT`, `PUPPET_SSL_KEY`, `PUPPET_SSL_CA`). Browsers are a separate certificate: the proxy certificate, or `SSL_ENABLED` on uvicorn.

### 3. Clustered / multi-datacenter

Two or more consoles, compilers behind a VIP, a CA VIP, OpenVoxDB behind its own VIP, and **one** PostgreSQL database named `openvox_gui` that every console shares. That database is not `puppetdb`. Each can have its own Spock mesh. The runbook is [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt).

On top of topology 2:

- The same `OPENVOX_GUI_SECRET_KEY` on every console. Generate it with `openssl rand -hex 32`. If they differ, LDAP passwords and other encrypted settings decrypt on one site and fail on the other.
- The same `OPENVOX_GUI_DATABASE_URL`.
- `OPENVOX_GUI_VIP_HOSTS` set to the name operators type in the browser, so sessions survive a console failover. [docs/VIP_SESSIONS.md](docs/VIP_SESSIONS.md).
- After the first login: **Settings → Application Configuration → Cluster**, deployment mode **Clustered**, then the compiler FQDNs, OpenVoxDB FQDNs, and CA members.
- Code moves with **Stage**, then **Activate**, so compilers flip together.

**Sizing.** Treat this as an estate design, not a GUI checkbox. A rough ladder is in [Expected sizing](#expected-sizing-guidance-not-a-quote). The GUI process is the small part. Compilers and OpenVoxDB dominate.

**Unattended.** All three topologies use the same answer file:

```bash
cp install.conf.example install.conf
# set hosts, ports, and AUTH_BACKEND. Keep passwords in the environment
# or in install.conf on the host only — never in git.
sudo ./install.sh -c install.conf
```

**Database.** SQLite is the right database for one console on one server. Use PostgreSQL database `openvox_gui` when more than one console must share users, classification, and secrets. `install.sh` uses SQLite when `OPENVOX_GUI_DB_BACKEND` is unset. `install.conf.example` sets that key to `postgresql` and leaves the admin DSN and app password empty, so copying the example unchanged does not create a database until you fill those in. A single server can set `OPENVOX_GUI_DB_BACKEND=sqlite` or delete the line.

**Check the install.**

```bash
sudo systemctl status openvox-gui
curl -fsS "http://127.0.0.1:4567/health"
ovox --version
```

`/health` returns `{"status":"ok","version":"..."}`. `/ready` also checks the database. `ovox --version` matches that version and the footer once you can log in. The first admin password is in `/opt/openvox-gui/config/.credentials` when you left `ADMIN_PASSWORD` empty. Change it, then delete that file.

On a clustered console, also run:

```bash
sudo /opt/openvox-gui/scripts/estate-health-check.sh
```

**Uninstall.**

```bash
sudo ./install.sh --uninstall
```

That asks you to confirm, then removes `/opt/openvox-gui`, the `ovox` symlink, the GUI and provisioner units, and the product sudoers drop-in. It does not remove the `bolt` user, `/opt/openvox-pkgs`, Postgres, firewall rules, or the puppetserver package mount. There is no `--keep-data` switch. Copy `/opt/openvox-gui/data` first if you need it. Script details: [docs/SCRIPTS.md](docs/SCRIPTS.md).

---

## Before You Start

### What You Need

> **Default = all-in-one:** install on your **OpenVox Server**. SQLite is fine for that single console. Interactive `./install.sh` and `./install.sh -y` use SQLite unless you set Postgres.
> **Shared consoles** need PostgreSQL database `openvox_gui` (not `puppetdb`). `install.conf.example` already sets `OPENVOX_GUI_DB_BACKEND=postgresql`; you still have to supply the admin DSN and app password. See [Choose a topology](#choose-a-topology), [docs/STATUS.md](docs/STATUS.md), and [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt). A host with no agent certificate is not a supported console.

Think of these as the ingredients before you start cooking:

1. **Target host** — **OpenVox Server (all-in-one)** for almost everyone; or a dedicated console if you are building a multi-server estate
   - Red Hat 8 or newer, CentOS 8 or newer, Ubuntu 20.04 or newer
   - At least 2GB of memory (RAM); more for large fleets / package mirror
   - About 1GB free for the app; **many GB** if you enable the agent package mirror
   - Working OpenVox estate (Server/compilers, CA, OpenVoxDB) reachable as designed for your mode

2. **Administrator Access**
   - You need to be able to run commands with `sudo` (administrator privileges)
   - You'll need to know the root password or have sudo access

### Checking Your Prerequisites

Let's make sure your server is ready. Run these commands:

```bash
# Check your operating system version
cat /etc/os-release

# Check Python is installed (need version 3.11 or newer)
python3 --version
# EL8/EL9: default python3 is 3.6/3.9. install.sh installs python3.12
# from AppStream for you (INSTALL_PYTHON=true, the default). To do it
# yourself first: sudo dnf install -y python3.12 python3.12-pip

# Check you have sudo access
sudo echo "I have sudo access!"

# Check you can reach your OpenVox Server (replace openvox.example.com with your server)
ping -c 2 openvox.example.com
```

If all these commands work without errors, you're ready to install!

### Network Requirements (Firewalls and Proxies)

The installer needs to download packages from the internet. If your server is behind a **corporate firewall or HTTP proxy**, you'll need to ensure the following endpoints are accessible.

#### Required Endpoints

| Endpoint | Port | Purpose |
|----------|------|---------|
| `pypi.org` | 443 | Python package index |
| `files.pythonhosted.org` | 443 | Python package downloads |
| `registry.npmjs.org` | 443 | Node.js package registry |
| `github.com` | 443 | Repository clone (if using git) |
| `raw.githubusercontent.com` | 443 | GitHub raw file access |
| `objects.githubusercontent.com` | 443 | GitHub release assets |

> **For enterprise environments:** Request these endpoints be allowlisted in your proxy or firewall before running the installer.

#### Proxy Configuration

**Most users do not use an HTTP proxy** and can skip this section entirely.
The installer defaults to direct connections (no proxy).

Only follow these steps if your server is behind a corporate proxy that
intercepts or requires outbound HTTP/HTTPS traffic.

If you do need a proxy, configure it **before** running the installer:

```bash
# Set proxy environment variables (adjust URL to your proxy)
export HTTP_PROXY="http://<user>:<password>@proxy.example.com:3128"
export HTTPS_PROXY="http://<user>:<password>@proxy.example.com:3128"
export http_proxy="$HTTP_PROXY"
export https_proxy="$HTTPS_PROXY"

# Optional: Skip proxy for local addresses
export NO_PROXY="localhost,127.0.0.1,.example.com"
export no_proxy="$NO_PROXY"
```

> **Important:** The proxy URL must include the scheme (`http://`). A URL like `proxy:3128` will fail — it must be `http://proxy:3128`.

**Common proxy error:**
```
ERROR: Could not install packages due to an OSError: Please check proxy URL.
It is malformed and could be missing the host.
```

This means your `HTTP_PROXY` or `HTTPS_PROXY` variable is missing the `http://` prefix. Fix it with:

```bash
# Wrong (missing scheme):
export HTTPS_PROXY="proxy.example.com:3128"

# Correct (with scheme):
export HTTPS_PROXY="http://proxy.example.com:3128"
```

#### Verifying Connectivity

Test that you can reach the required endpoints:

```bash
# Test PyPI access (Python packages)
curl -I https://pypi.org/simple/

# Test npm registry (Node.js packages)
curl -I https://registry.npmjs.org/

# Test GitHub access
curl -I https://github.com
```

If any of these fail with connection errors, work with your network team to allowlist the endpoints listed above.

---

## Quick Installation (Recommended)

This is the easiest way to install. The installer will ask you questions and use sensible defaults.

### Step 1: Download the Code

```bash
# Go to your home directory
cd ~

# Download OpenVox GUI from GitHub
git clone https://github.com/cvquesty/openvox-gui.git

# Go into the directory
cd openvox-gui
```

### Step 2: Run the Installer

```bash
# Run the installation script
sudo ./install.sh
```

### Step 3: Answer the Questions

The installer will ask you some questions. Here's what each one means:

1. **Install directory [/opt/openvox-gui]:** Where to install the software
   - Just press Enter to accept the default (recommended)

2. **Service user [puppet]:** Which Linux user will run the service
   - Just press Enter to use "puppet" (recommended)

3. **Application port [4567]:** Which network port to use
   - Just press Enter for 4567 (recommended)

4. **Enable SSL on port 4567? [false]:** Whether the GUI serves HTTPS directly
   - Type `y` to enable SSL using Puppet certs (or custom certs)
   - Just press Enter to keep HTTP (default)

5. **OpenVox Server hostname:** The name of your OpenVox server
   - Type the full name like `openvox.yourcompany.com`

6. **Admin password:** Password for the web interface
   - Type a secure password (or let it generate one for you)

7. **Configure local agent package mirror? [Y/n]:** *(3.6.0+)*
   - Sets up the OpenVox Agent Installer feature so you can bootstrap
     fresh agents with `curl -k --noproxy <server> https://<server>:8140/packages/install.bash | sudo bash`
   - Drops a static-content mount into puppetserver's `conf.d/` so the
     install scripts are served on port 8140
   - Installs a systemd timer for nightly mirror sync
   - Sets up automatic puppet-CA trust on agent hosts at install time
     so subsequent `apt-get update` / `dnf upgrade` work without
     `--insecure` / `Verify-Peer=false` flags
   - See [docs/INSTALLER.md](docs/INSTALLER.md) for the full feature guide

8. **Run initial sync now? [y/N]:** *(only if you said yes to #7)*
   - Downloads several GB (EL9+EL10 yum-only is ~9 GB) from voxpupuli.org
     and can take well over an hour; select only the distros you run
   - Default is **no** -- the systemd timer will populate the mirror
     overnight, or you can click "Sync now" later from the Installer page

### Step 4: Wait for Installation

The installer will show progress like this:

```
▸ Installing OpenVox GUI
  [1/11] Creating service user...           ✔
  [2/11] Creating directories...            ✔
  [3/11] Copying files...                   ✔
  ...
  [10/11] Agent Package Mirror...           ✔
  [11/11] Initial Setup & Launch...         ✔
```

This usually takes 2-5 minutes (longer if you opted to run the initial
agent-package sync).

### Step 5: Access the Web Interface

Once installation completes, you'll see:

```
═══════════════════════════════════════════════════════
  Installation Complete!
═══════════════════════════════════════════════════════
  
  Access URL:  https://your-server:4567
  Username:    admin
  Password:    (check /opt/openvox-gui/config/.credentials)
```

Open your web browser and go to the URL shown. You're done!

---

## Step-by-Step Installation

If you want more control or the quick installation didn't work, follow these detailed steps.

### Step 1: Prepare Your System

```bash
# Update your system packages
sudo yum update -y        # For Red Hat/CentOS
# OR
sudo apt update && sudo apt upgrade -y   # For Ubuntu/Debian

# Install required packages (Python >= 3.11)
# EL8/EL9: default python3 is too old. install.sh installs python3.12
# itself when no 3.11+ is found; pre-installing it is optional:
sudo dnf install -y python3.12 python3.12-pip git   # EL8/EL9
# EL10 / Fedora: default python3 is already 3.12+
# sudo dnf install -y python3 python3-pip git
# Ubuntu/Debian 22.04+:
# python3-venv is required — without it `python3 -m venv` leaves a
# broken tree and a later install.sh used to reuse it (#64).
sudo apt install -y python3 python3-venv python3-pip git
```

### Step 2: Create a Service User

It's good practice to run services as a dedicated user:

```bash
# Create a user called 'openvox' (skip if using existing 'puppet' user)
sudo useradd -r -s /bin/false openvox
```

### Step 3: Download OpenVox GUI

```bash
# Create the installation directory
sudo mkdir -p /opt/openvox-gui

# Download the code
cd /opt
sudo git clone https://github.com/cvquesty/openvox-gui.git openvox-gui
```

### Step 4: Create a Configuration File

Instead of answering questions interactively, create a configuration file:

```bash
# Copy the example configuration
cd /opt/openvox-gui
sudo cp install.conf.example install.conf

# Edit the configuration
sudo nano install.conf   # or use vi, vim, or your favorite editor
```

Here's what to put in the file:

```bash
# Basic configuration for OpenVox GUI
INSTALL_DIR="/opt/openvox-gui"
SERVICE_USER="puppet"
APP_PORT="4567"

# Your OpenVox infrastructure
# Single-server: FQDN of this host. Clustered: *compiler VIP* (not console).
PUPPET_SERVER_HOST="openvox.yourcompany.com"    # Change this!
PUPPETDB_HOST="openvox.yourcompany.com"         # Usually same as OpenVox Server
# Dedicated console (GUI not on the CA): set the CA VIP. Do NOT install
# openvox-server / puppetserver on the console — the GUI uses the CA HTTP API.
# PUPPET_CA_HOST="ovca.example.com"
# ENC: auto-wires external_nodes when local puppetserver is present.
# CONFIGURE_ENC="auto"
# Multi-console failover for enc.py on compilers (shared ENC DB required):
# ENC_API_BASE="https://openvox.site1.example.com:4567,https://openvox.site2.example.com:4567"

# Authentication
AUTH_BACKEND="local"
ADMIN_USERNAME="admin"
ADMIN_PASSWORD=""                # Set your own, or leave empty to auto-generate

# System settings
CONFIGURE_FIREWALL="true"    # Open the port in the firewall
CONFIGURE_SELINUX="true"      # Configure SELinux (Red Hat/CentOS)
```

### Step 5: Run the Installer with Your Configuration

```bash
# Run the installer using your configuration file
sudo ./install.sh --config install.conf
```

The installer will use your settings and won't ask any questions.

### Step 6: Verify the Installation

```bash
# Check the service is running
sudo systemctl status openvox-gui

# Check you can reach the web interface
curl -k https://localhost:4567/health
```

You should see `{"status":"ok","version":"3.15.1-dev.5"}` if everything is working.

---

## After Installation

### First Login

1. Open your web browser
2. Go to `https://your-server-name:4567` (replace with your actual server name)
3. You might see a certificate warning - this is normal, click "Advanced" and "Proceed"
4. Log in with:
   - Username: `admin`
   - Password: The one you set, or check `/opt/openvox-gui/config/.credentials`

### The `ovox` CLI (Installed Automatically)

`ovox` is a **first-class subsystem** of OpenVox GUI (not an add-on). It is installed automatically:

- Real binary: `/opt/openvox-gui/venv/bin/ovox`
- Symlinked for convenience (Puppet/OpenVox convention): `/usr/local/bin/ovox`

It is available for both local server use and remote administration against any OpenVox GUI instance.

```bash
ovox --help
ovox login
ovox status
ovox infra health
ovox token generate --user bolt --name "Bolt service token" --expires 0
```

Full documentation: [ovox/README.md](ovox/README.md)

### Important First Steps

1. **Change the default password immediately:**
   - Click your username in the top-right corner
   - Go to Settings → Users
   - Change the admin password

2. **Add more users if needed:**
   - Go to **Settings** → **User Manager** to create users via the web interface
   - Choose **LDAP** or **Local** as the authentication source for each user
   - Or use the CLI:
     ```bash
     sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py add john --role operator
     ```

3. **Set up LDAP authentication** (optional):
   - Go to **Settings** → **Auth Settings** to connect to your LDAP/Active Directory server
   - See the [LDAP / Active Directory Guide](docs/LDAP.md) for detailed setup instructions

4. **Configure your firewall** (if not done automatically):
   ```bash
   # For Red Hat/CentOS:
   sudo firewall-cmd --permanent --add-port=4567/tcp
   sudo firewall-cmd --reload
   
   # For Ubuntu (if using UFW):
   sudo ufw allow 4567/tcp
   ```

5. **Configure SSL Certificates** (if using HTTPS):
   - Go to **Settings** → **Application Configuration** → **SSL Configuration**
   - The **SSL Certificate Wizard** guides you through the entire process:
     - **Organization Certificate**: upload cert files from your IT/security team
       with drag-and-drop. The wizard validates files, checks key-cert match,
       and installs them automatically.
     - **Let's Encrypt**: renew certs via built-in certbot integration.
     - **Puppet Certificates**: one-click reuse of OpenVox Server's own certs.
   - The page shows real-time certificate health (expiry, key type, chain status)
   - For enterprise environments, use **Configure Puppet CA** to set up an
     intermediate CA that chains to your corporate PKI.

6. **Enable full Metrics data (highly recommended)**:
   - By default many Metrics pages (Run Performance, PuppetDB Health,
     OpenVox Server Health) will be empty or very limited.
   - You must configure Puppet Server authorization and metrics reporting.
   - **See the dedicated guide**: [docs/METRICS.md](docs/METRICS.md)
   - This involves three files:
     - `puppetserver.conf` (http-client metrics)
     - `metrics.conf` (JMX)
     - `auth.conf` (allow the GUI's mTLS client to reach `/metrics` and `/status`)
   - After changes: `sudo systemctl restart puppetserver puppetdb openvox-gui`
   - You can edit these files from **Settings → Application Configuration** in the GUI.

### Starting and Stopping the Service

```bash
# Stop the service
sudo systemctl stop openvox-gui

# Start the service
sudo systemctl start openvox-gui

# Restart the service
sudo systemctl restart openvox-gui

# Check the status
sudo systemctl status openvox-gui

# View the logs
sudo journalctl -u openvox-gui -f
```

---

## Troubleshooting Installation

### Common Problems and Solutions

#### Problem: "Permission denied" when running install.sh

**Solution:** Make sure you're using sudo:
```bash
sudo ./install.sh   # Correct
./install.sh        # Wrong - needs sudo
```

#### Problem: "Python >= 3.11 is required"

The backend pins (SQLAlchemy 2.1 / FastAPI / pydantic) need Python 3.11
or newer. EL8 default `python3` is 3.6; EL9 is 3.9. The installer now
picks `python3.13`/`python3.12`/`python3.11` automatically when one is installed and `PYTHON_BIN` is unset. If none is installed it installs one from the OS repos: `dnf`/`yum install -y python3.12 python3.12-pip` on EL, or `apt-get install -y python3.12 python3.12-venv` (falling back to `python3.11 python3.11-venv` on Ubuntu 22.04). You only see this error when that install fails, `INSTALL_PYTHON=false` is set, or `PYTHON_BIN` points at an old interpreter.

**Solution:** Let the installer reach the OS repos, or install a parallel interpreter yourself and re-run:

```bash
# EL8 / EL9 (Alma, Rocky, RHEL):
sudo dnf install -y python3.12 python3.12-pip
# optional, in install.conf:
# PYTHON_BIN="/usr/bin/python3.12"

# Ubuntu 22.04: sudo apt-get install -y python3.11 python3.11-venv
#   (or python3.12 from the deadsnakes PPA). Ubuntu 20.04: deadsnakes or 24.04+.

# Air-gapped hosts: set INSTALL_PYTHON=false and the installer stops with
# the exact package command instead of reaching for the network.
```

#### Problem: "Cannot connect to OpenVoxDB"

**Solution:** Check your network and certificates:
```bash
# Can you reach OpenVoxDB?
ping openvoxdb.yourcompany.com

# Is OpenVoxDB port open?
telnet openvoxdb.yourcompany.com 8081

# Do you have the right SSL certificates?
ls -la /etc/puppetlabs/puppet/ssl/certs/
```

#### Problem: "Port 4567 is already in use"

**Solution:** Either stop the other service or use a different port:
```bash
# See what's using port 4567
sudo ss -tlnp | grep 4567

# Use a different port in your configuration
APP_PORT="8567"   # Or any free port
```

#### Problem: "Could not install packages due to an OSError: Please check proxy URL"

**Solution:** Your proxy environment variable is malformed. It must include `http://`:

```bash
# Check current proxy settings
env | grep -i proxy

# Fix: Add http:// prefix if missing
export HTTP_PROXY="http://your-proxy:3128"
export HTTPS_PROXY="http://your-proxy:3128"
export http_proxy="$HTTP_PROXY"
export https_proxy="$HTTPS_PROXY"

# Then re-run the installer
sudo -E ./install.sh   # -E preserves environment variables
```

**Note on "Proxy: none detected"**

During installation you may see messages like "No proxy configured" or
nothing at all about proxies. This is **normal** when you are not behind
a proxy. The installer deliberately stays quiet in the no-proxy case.
"Proxy: none detected" is an old message that has been removed in favor
of silence for direct-connection installs.
```

See [Network Requirements](#network-requirements-firewalls-and-proxies) for full proxy configuration details.

#### Problem: Web interface shows "This site can't be reached"

**Solution:** Check if the service is running and the firewall is open:
```bash
# Is the service running?
sudo systemctl status openvox-gui

# Is the firewall blocking it?
sudo firewall-cmd --list-ports    # Red Hat/CentOS
sudo ufw status                    # Ubuntu

# Check the logs for errors
sudo journalctl -u openvox-gui -n 50
```

### Getting More Help

If you're still stuck:

1. Check the detailed logs:
   ```bash
   sudo journalctl -u openvox-gui -n 100 --no-pager
   ```

2. Look for error messages during installation:
   ```bash
   sudo ./install.sh 2>&1 | tee install.log
   # Then examine install.log for errors
   ```

3. Visit our [Troubleshooting Guide](TROUBLESHOOTING.md)

4. Ask for help on [GitHub Issues](https://github.com/cvquesty/openvox-gui/issues)

---

## Advanced Installation Options

### Unattended Installation

`install.sh` accepts `-c` / `--config`, `-y` / `--yes`, `--uninstall`, and `-h` / `--help`. Anything else prints that help and exits 0. There is no `--unattended` flag on this script. `scripts/update_remote.sh` is the command that has `--unattended`.

Silent install, built-in defaults (SQLite, port 4567, this host as the OpenVox Server):

```bash
sudo ./install.sh -y
```

Answer file (the usual unattended path):

```bash
sudo ./install.sh -c install.conf
```

`-y` and `-c` skip the questions. The admin password is generated and written to `/opt/openvox-gui/config/.credentials` when `ADMIN_PASSWORD` is empty.

### Custom Installation Directory

Set `INSTALL_DIR` in `install.conf`. There is no `--install-dir` flag.

```bash
# in install.conf
INSTALL_DIR="/srv/openvox-gui"
```

```bash
sudo ./install.sh -c install.conf
```

### Behind a Reverse Proxy (nginx/Apache)

If you want to run OpenVox GUI behind nginx or Apache:

**Maintenance pages (automatic during install)**: The installer copies the static "Under Maintenance" pages into `/opt/openvox-gui/maintenance/`. The files are named `maintenance-formal.html` and `maintenance-casual.html`. Those names are filenames from an older theme split. The application themes are **light**, **dark**, and **robots**. The installer publishes `maintenance-formal.html` as `maintenance.html`. If Apache is configured with the `RewriteCond` on `/opt/openvox-gui/data/maintenance.flag` and an `Alias` to that HTML (see `maintenance/apache-maintenance.conf` and `maintenance/README.md`), browsers see the static page instead of an error while files are copied and the service starts. The flag is raised early and removed by a trap on exit. Use `ovox maintenance status`, `enable`, and `disable` when you want to turn it on yourself.

If you want to run OpenVox GUI behind nginx or Apache:

1. Configure OpenVox GUI to listen only on localhost (example for IPv4):
   ```bash
   APP_HOST="127.0.0.1"    # Only accessible locally (use ::1 for IPv6 localhost)
   APP_PORT="4567"
   ```

   For dual-stack on the backend (recommended in most cases):
   ```bash
   APP_HOST="::"
   ```

2. Configure nginx to proxy requests (dual-stack listener example):
   ```nginx
   server {
       listen 443 ssl;
       listen [::]:443 ssl;
       server_name openvox.yourcompany.com;
       
       ssl_certificate /path/to/cert.pem;
       ssl_certificate_key /path/to/key.pem;
       
       location / {
           proxy_pass http://localhost:4567;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```

### High-Performance Installation

For large deployments (100+ nodes), use more workers:

```bash
# In your install.conf:
UVICORN_WORKERS="8"    # For a 4-CPU server
```

### Development Installation

For development/testing without authentication:

```bash
# WARNING: No password required - anyone can access!
AUTH_BACKEND="none"
APP_DEBUG="true"
UVICORN_WORKERS="1"
```

**⚠️ Never use AUTH_BACKEND="none" in production!**

### Uninstalling

To remove the GUI install tree:

```bash
sudo ./install.sh --uninstall
```

Confirm with `y` when asked. This deletes `/opt/openvox-gui` (including `data/`), the `ovox` symlink, the `openvox-gui` and provisioner units, and `/etc/sudoers.d/openvox-gui-users*`. It does not remove the `bolt` user, `/opt/openvox-pkgs`, a Postgres database, firewall rules, or a puppetserver `/packages` mount. Copy `data/` aside first if you still need the ENC. There is no `--keep-data` flag.

---

## Next Steps

Now that you have OpenVox GUI installed:

1. **Read the [documentation index](docs/README.md)** so you know which page matches the job
2. **Configure Your Settings** in the web interface under Settings
3. **Set up backups** — Settings → Backup, or `ovox backup`. See [docs/BACKUP.md](docs/BACKUP.md)
4. **Check for Updates** regularly - see the [Update Guide](UPDATE.md)

---

## Advanced Installations (Extra Large / Clustered Estates)

> **Most sites stop here.** The standard install places OpenVox GUI on a single OpenVox Server host. That model is intentional, well-supported, and sufficient for the large majority of environments (roughly **90%+** of deployments).
>
> This section is for **extra large** estates—many catalog compilers, multi-node OpenVoxDB, site-loss resilience, or multi–data-center designs—where OpenVox GUI’s **clustered** features become useful. It describes **capabilities, design philosophy, and console workflow**. The GUI database, the two Spock meshes, and the mistakes that hide nodes live in [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt). Pacemaker/DRBD and VIP/SAN design stay out of this product.

### Philosophy of operation

| Principle | What it means |
|-----------|----------------|
| **Singleton first** | Ship and operate a single-server GUI by default. Operators should not see multi-host knobs until they choose them. |
| **Opt-in clustered mode** | A explicit **Settings → Cluster** switch turns on multi-server awareness. Until then, the product behaves as a classic one-box console. |
| **GUI is not the control plane fabric** | Compilers, OpenVoxDB mesh, and CA HA are **infrastructure** concerns. OpenVox GUI observes, configures, deploys, and classifies—it does not replace Pacemaker, Spock, or your load balancers. |
| **FQDN over VIP for member health** | When checking individual machines, probe **each host’s FQDN** (compiler :8140, OpenVoxDB :8081, CA members :8140). VIPs answer “is the service reachable?”; FQDNs answer “is **this** member healthy?” |
| **HAProxy frontends are nodes** | `ovcompilers.<site>-it.…` is a real VM (HAProxy + agent). DNS RR names (`ovca.example.com`, `ovdb.example.com`) are not. Details under **Compiler VIP names** below and in [docs/FEATURES.md](docs/FEATURES.md) (Live fleet). |
| **Same moment, same code** | In multi-compiler estates, code must not go live on one compiler minutes before another. Clustered **stage → activate** is about aligning that cutover. |
| **Classification segments roles** | Compilers and OpenVoxDB hosts are fleet members too. ENC groups such as **Puppet Compiler** and **PuppetDB** keep roles visible and manageable without inventing a second inventory system. |

### Basic design (conceptual)

```mermaid
flowchart TB
  agents[Agents and operators]
  cvip[Compiler VIP]
  dvip[OpenVoxDB VIP]
  compilers[compiler1 through compilerN]
  ovdb[ovdb1 through ovdbN]
  gui[OpenVox GUI consoles]
  agents --> cvip
  agents --> dvip
  cvip --> compilers
  dvip --> ovdb
  gui --> cvip
  gui --> dvip
  gui --> compilers
```

```text
                         Agents / operators
                                |
              +-----------------+------------------+
              |                                    |
     Compiler VIP (HAProxy)              OpenVoxDB VIP (HAProxy)
              |                                    |
     +--------+--------+                  +--------+--------+
     |                 |                  |                 |
  compiler1 …     compilerN           ovdb1 …           ovdbN
     |                 |                  |                 |
     +-------- OpenVox GUI (operator console) --------+
                       |
              Settings → Cluster (opt-in)
                       |
         health by FQDN · stage/activate · ENC groups
```

**Typical extra-large building blocks** (you already design these outside the GUI installer):

- **Multiple catalog compilers** behind a TCP load balancer (pass-through TLS).
- **Multiple OpenVoxDB / PostgreSQL hosts** with multi-master or multi-site data strategy, fronted by a VIP for clients.
- **CA high availability** (shared CA data, fencing, floating VIP)—GUI may report Pacemaker/DRBD **primary** and VIP placement when `pcs` (or Bolt to a CA node) is available.
- **One or more OpenVox GUI consoles**, each its own host, with **Settings → Cluster** set to **clustered** so operators can see and drive the multi-node estate. A separate console is a supported install (all-in-one on the OpenVox Server remains the default for a single-server estate). What that host needs, and what still uses only files on the console, is [What a separate console needs](#what-a-separate-console-needs).

OpenVox GUI does **not** currently replace a dedicated multi-site architecture engagement. Use this product surface to **operate** a design you already own.

### What a separate console needs

A dedicated console is a normal `install.sh` target. Leave `openvox-server` / `puppetserver` off that machine. The GUI reaches the estate over HTTPS (the console’s Puppet agent certificate) and over Bolt. Installer defaults set the compiler and OpenVoxDB hostnames to this machine (`hostname -f`); on a console, override both. All-in-one installs skip the rest of this list: leave `PUPPET_CA_HOST` empty and the GUI uses `PUPPET_SERVER_HOST`, including local `puppetserver ca` when that binary is on the host.

1. **Agent certificate signed by the estate CA.** Install the agent on the console and sign its cert. `install.sh` records `OPENVOX_GUI_PUPPET_SSL_CERT`, `OPENVOX_GUI_PUPPET_SSL_KEY`, and `OPENVOX_GUI_PUPPET_SSL_CA` from `PUPPET_SSL_*` (default `certs/$(hostname -f).pem`, the matching private key, and `certs/ca.pem`). The service user (`puppet`) has to be able to read the key. A host with no Puppet SSL material is not a supported console.

2. **CA API on port 8140.** Set `OPENVOX_GUI_PUPPET_CA_HOST` to the **CA VIP** (for example `ovca.example.com`). Compilers have the CA turned off, so this must not be the compiler VIP. Certificate list, sign, revoke, and clean use `/puppet-ca/v1/…` with the console agent cert. Put the real CA members in Settings → Cluster **ca_nodes** so a write can find the Promoted node (HTTP first, Bolt to that host if the VIP answers as standby). Allow the console certname in the CA `auth.conf`. There is no local cadir on the console.

3. **Compiler API on port 8140.** Set `OPENVOX_GUI_PUPPET_SERVER_HOST` to the **compiler VIP**, not the console’s own name. Environment and class discovery call `/puppet/v3/environments` and `/puppet/v3/environment_classes` on that VIP and on each compiler FQDN, then Bolt (`list-environments-remote.py`, `list-classes-remote.py`) on a code-deploy target. The console codedir is only a last resort and is empty here. PuppetDB is not an environment list (it keeps pruned branch names).

4. **OpenVoxDB API on port 8081.** Set `OPENVOX_GUI_PUPPETDB_HOST` to the OpenVoxDB read VIP, same mTLS certificate. Dual consoles that should agree on Overview use that same VIP (and `OPENVOX_GUI_PUPPETDB_PEERS` when each site has its own read VIP).

5. **Bolt SSH from the console.** Bolt/OpenBolt is installed on the console (`install.sh`, or `scripts/enable-console-orchestration.sh`: `bolt` user, `/etc/puppetlabs/bolt`, `id_bolt`). Compilers and agents you orchestrate authorize that key (`profiles::base::bolt_user`). **Deploy Now** in clustered mode runs `r10k deploy environment -pv` on each code-deploy target over Bolt. **Stage / Activate** uploads `r10k-stage-activate.sh` and runs it on those compilers. r10k on the console is optional and is not the clustered deploy path. `CONFIGURE_ENC=auto` writes `external_nodes` only when puppetserver is on this host; from a console, run `bootstrap-compiler-enc.sh` over Bolt. Compilers then call the console on port **4567** (`OPENVOX_GUI_API_BASE`).

6. **PostgreSQL `openvox_gui`.** Saving deployment mode **clustered** requires `OPENVOX_GUI_DATABASE_URL` to be that database (ENC, users, sessions). It is not the `puppetdb` database, and it is not a shared SQLite file. Two consoles also share one `OPENVOX_GUI_SECRET_KEY`. See [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt) and [docs/VIP_SESSIONS.md](docs/VIP_SESSIONS.md).

**Files that stay on the console**

- Agent SSL, the Bolt project, `/opt/openvox-gui/data/`, and the optional package mirror (`/opt/openvox-pkgs`, served from the GUI port). Agent one-liners on a clustered estate download packages from the console, and `--server` is the compiler VIP. See [docs/INSTALLER.md](docs/INSTALLER.md).
- Host Health always samples `/proc` on the console. Compilers, OpenVoxDB, and CA members are sampled over Bolt. `sysstat` improves the console’s own charts; remote hosts do not need it for the basic sample. See [docs/HOST_HEALTH.md](docs/HOST_HEALTH.md).
- **Settings → OpenVox Configuration** edits files on this host. A console has the agent `puppet.conf`. Compiler and OpenVoxDB conf are on those machines. Jolokia `/metrics` and `/status` rules live there too; allow the console certname. See [docs/METRICS.md](docs/METRICS.md).
- A CA HA snapshot uses local `pcs` when this host is a Pacemaker node, and Bolt to a configured CA host otherwise.

**Work that runs on the compilers, not in a console codedir**

- **`ovox infra tune` and `ovox infra settings set` are refused** while deployment mode is clustered. A local write would change only the GUI host. `ovox infra settings show` reads remote conf over Bolt when the local files are missing. Apply JRuby, heap, and pool changes on each compiler and OpenVoxDB node. See [docs/TUNING.md](docs/TUNING.md).
- **Data | Hiera Data Files** is a read-only Bolt view of the live codedir on the first code-deploy target. Leave the control repo on the compilers. The stock `/etc/puppetlabs/puppet/hiera.yaml` on the console is unused. **Hiera Lookup** runs `puppet lookup --explain` on that compiler via Bolt. When a node is selected, the facts in that lookup come from this console’s OpenVoxDB.

### Bolt SSH key

The GUI regenerates its Bolt inventory on every run, and picks the SSH private key from the Bolt directory (`/etc/puppetlabs/bolt` by default):

1. `id_bolt_ed25519` when that file exists (preferred), otherwise
2. `id_bolt` (the key `install.sh` has always created).

So moving a console to an ED25519 key is: generate `id_bolt_ed25519` (owner `root:bolt`, mode `0640`), authorize its public half for the `bolt` user on your hosts, and the next Bolt run uses it. Keep `id_bolt` in place as the fallback until every host trusts the new key. Backups include both keys.

Override any of this in `config/.env` (defaults are defined once, in `backend/app/bolt_key.py` and the `Settings` class):

| Variable | Default | Meaning |
|----------|---------|---------|
| `OPENVOX_GUI_BOLT_DIR` | `/etc/puppetlabs/bolt` | Directory with the keys, inventory and token |
| `OPENVOX_GUI_BOLT_PRIVATE_KEY` | (empty = auto) | Explicit key path; wins over auto-selection |
| `OPENVOX_GUI_BOLT_PRIVATE_KEY_PREFERRED` | `id_bolt_ed25519` | Key file name used when it exists |
| `OPENVOX_GUI_BOLT_PRIVATE_KEY_FALLBACK` | `id_bolt` | Key file name used otherwise |

### Expected sizing (guidance, not a quote)

These ranges are **planning heuristics**. Real capacity depends on agent count, catalog complexity, report retention, compile concurrency, and geography.

| Scale band | Rough agent order | Compilers (typical) | OpenVoxDB / PG | Notes |
|------------|-------------------|---------------------|----------------|-------|
| Small / standard | up to low thousands | 1 (all-in-one) | 1 | Default OpenVox GUI install |
| Medium | thousands–tens of thousands | 2+ behind LB | 1–2 | Cluster mode optional |
| **Extra large** | tens–hundreds of thousands | N behind VIP(s), often multi-site | Multi-node mesh / multi-site | Cluster mode recommended in GUI; architecture review strongly advised |
| Multi-DC / site-loss | as above + geo | Compilers per site + global DNS policy | Multi-site DB + promote story | Beyond “turn on a switch”—design before tooling |

For OpenVox GUI itself on the console host: more **UVICORN_WORKERS** (see High-Performance Installation above) helps the web tier; it does not replace compiler or database capacity.

### Capabilities of a clustered environment (what the GUI can do)

When **Settings → Cluster** is set to **clustered**, OpenVox GUI can:

1. **Record estate topology**  
   Compiler FQDNs, OpenVoxDB application host FQDNs, optional CA members and CA VIPs, and code-deploy targets.

2. **Health by member, not only VIP**  
   - Compilers: Puppet Server status APIs on each FQDN (`:8140`).  
   - OpenVoxDB: status, services, version meta, and a lightweight query probe on each FQDN (`:8081`).  
   - CA: status/services (and certificate endpoint) on CA members and optional VIPs.  
   - **CA HA snapshot** (when available): Pacemaker online/offline, resource map, **which node is Promoted (primary)**, VIP placement, optional DRBD text—via local `pcs` or Bolt to a configured CA host.

3. **Code deployment for many servers**  
   - Configure multiple deploy targets (usually compilers).  
   - **Stage** code into a staging codedir on all targets (OpenBolt uploads `r10k-stage-activate.sh` into `/home/bolt/.bolt/tmp` — not `/tmp`, which CIS mounts `noexec` — and runs it as root on each FQDN). `install.sh` and `enable-console-orchestration.sh` create that directory on the console; compilers need the same path via `profiles::base::bolt_user` (or the one-shot `install -d` in TROUBLESHOOTING).  
   - **Activate** staged code to the live codedir so cutover is coordinated across the set.  
   - Compilers need r10k + `r10k.yaml` and SSH as `bolt@` (`profiles::base::bolt_user`). The console is not a compiler — Stage runs on the deploy targets, not on the GUI host.  
   - **First install (manual, until Puppet owns it):** on each compiler run `scripts/bootstrap-compiler.sh` (AIO `gem install r10k`, git, Bolt tmpdir). Copy `/etc/puppetlabs/r10k/r10k.yaml` from a working compiler — the script will not invent a control-repo URL. From a console after `bolt@` works: `bolt script run /opt/openvox-gui/scripts/bootstrap-compiler.sh --targets <compilers> --run-as root --no-tty`. Optional ENC: `--enc-api-base` or `bootstrap-compiler-enc.sh`. `install.sh` installs r10k on the console when AIO Ruby is present, and auto-wires ENC when local puppetserver is detected (`CONFIGURE_ENC=auto`). A dedicated console pushes ENC with the Bolt script instead.
   - **Deploy Now** on a single host runs local r10k. In clustered mode the same button runs `r10k deploy environment -pv` on each code-deploy target over Bolt.
   - **Data | Hiera Data Files** on a dedicated console is a read-only Bolt view of the live codedir on the first code-deploy target. Leave the control repo on the compilers. The stock `/etc/puppetlabs/puppet/hiera.yaml` on the console is unused.

4. **Classification segmentation**  
   Seeded ENC groups such as **Puppet Compiler** and **PuppetDB**, with configured FQDNs attached, so infrastructure roles are first-class in **Classification and Code → Classification**.

5. **What stays out of scope for this document**  
   DRBD/Pacemaker recipes and VIP/SAN design are infrastructure projects. **GUI Postgres (`openvox_gui`) and both Spock meshes** (PuppetDB vs GUI) are the runbook: [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt). The installer can provision the GUI database when `OPENVOX_GUI_DB_BACKEND=postgresql` (see `install.conf.example`).

### Basic operator workflow (clustered GUI)

This is the **console workflow**, not a green-field build checklist.

1. **Install OpenVox GUI** on the console host. A separate console uses the same installer; meet [What a separate console needs](#what-a-separate-console-needs) (agent cert, CA / compiler / OpenVoxDB HTTPS, Bolt SSH, Postgres `openvox_gui`). All-in-one on the OpenVox Server is the same installer when the GUI and the compiler are one machine.  
2. **Operate single-server** until compilers, DB, and CA topology are real and healthy.  
3. Open **Settings → Cluster**, switch **Deployment mode** to **Clustered**, and enter:
   - Compiler FQDNs  
   - OpenVoxDB node FQDNs  
   - CA member FQDNs (and optional CA VIPs)  
   - Optional explicit code-deploy targets  
4. Save—optionally seeding **Puppet Compiler** / **PuppetDB** ENC groups.  
5. Use **Settings → Services** to review this host’s units (GUI, agent) **and** per-FQDN member health / HA primary.  
6. Use **Code Deployment**. **Deploy Now** runs r10k on each compiler over Bolt (local r10k only while mode is still single-server). **Stage** then **Activate** when those compilers must cut over together.  
7. Use **Classification** to manage group membership and classes for infrastructure roles.

If Cluster mode is left at **Single server**, multi-host panels and stage/activate stay out of the way.

### Compiler VIP names (HAProxy VM vs DNS RR)

Two things get called “VIPs.” The GUI treats them differently.
OpenVoxDB `certnames` is the Nodes list (the CMDB).

**DNS round-robin** (`ovca.example.com`, `ovdb.example.com`) is
not a computer — only A records. Put those names in **CA VIP FQDNs**,
**DNS RR VIPs**, or **Extra fleet exclude**. They must not appear on
Nodes.

**HAProxy compiler frontend** (`ovcompilers.<site>-it.example.com`)
**is** a VM: OS, HAProxy, and a Puppet agent. Agents in that site use
it as `server`. Classify it as HAProxy / base, not as a catalog
compiler. Do **not** put `ovcompilers.*` in the hide fields. The GUI
will not hide a name whose first label is `ovcompilers`.

`ovcompiler1.*` (one “r”) is a backend compiler — also a real node.

When you add another site:

1. Name the LB `ovcompilers.<site>-it.…` (plural, with an “s”).
2. Point that name’s A record at **this** VM, not at compiler1/2.
3. Sign its cert; run `puppet agent -t` on the box.
4. Add compiler backends to **Compiler FQDNs** / code-deploy targets.
5. Optional: `infra_vips` for a health probe only (does not hide Nodes).

Rule: if you can SSH and run `puppet agent`, it is a node. If you
cannot, hide the DNS name. Full tables live in
[docs/FEATURES.md](docs/FEATURES.md#live-fleet-membership-cross-cutting-rule).

After install, on **each console**:

```bash
sudo /opt/openvox-gui/scripts/estate-health-check.sh
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
```

See [docs/ESTATE_HEALTH.md](docs/ESTATE_HEALTH.md).

The installer runs `scripts/cluster-preflight.sh` after writing `.env`.
On every ovdb **member**, run `scripts/ensure-puppetdb-spock.sh` once so
Spock apply on database **puppetdb** does not crash-loop on PG17 origin
functions. That script is not the GUI-database mesh — `openvox_gui` is
a separate database (bootstrap `--spock` or WAN to n1). Re-run preflight
any time the GUI node count disagrees with `/pdb/query/v4/nodes`. Full
order of operations: [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt).

### When to call for design help

Extra large and multi-site OpenVox estates mix capacity planning, HA fencing, certificate SANs/VIPs, database multi-master policy, and change management. The GUI features above make day-2 operation safer **after** that design is solid.

For architecture review, multi-site OpenVox, or a formal “extra large installation” engagement—beyond what community docs and this product alone provide—contact:

**S & S Consulting Group (SSCG)**  
Specialists in Puppet and OpenVox platform engineering  

| | |
|--|--|
| **Web** | [ssconsultinggroup.net](https://ssconsultinggroup.net) |
| **Email** | [info@ssconsultinggroup.net](mailto:info@ssconsultinggroup.net) |
| **Phone** | [912-549-0272](tel:+19125490272) |

A more detailed advanced installation example may be published in a later OpenVox GUI release; until then, treat multi-DC build procedures as a separate engagement, not as something the installer automates.

### Migration stance (extra large / new cluster)

Typical path for an existing singleton (or smaller) production estate:

1. **Stand up** the new multi-server OpenVox + GUI (**3.14.0** clustered) environment separately.  
2. **Migrate agents and roles** onto that estate (compilers, OpenVoxDB, CA policy as designed).  
3. **Do not** require a big-bang “upgrade the old production box to clustered 3.12 in place.”  
4. After migration, **repurpose the former production OpenVox host(s)** as a **development / lab instance** (lower risk experiments, GUI rc trains, training).

That keeps production stable on a known 3.10.x line until agents are moved, then gives you a permanent internal machine for ongoing OpenVox GUI and platform development. Use [docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt) when the new estate’s consoles share ENC.

---

**Need help with a standard install?** Check the [Troubleshooting Guide](TROUBLESHOOTING.md) or visit our [GitHub page](https://github.com/cvquesty/openvox-gui).

**Need help with an extra large or multi-site design?** Contact **SSCG** using the details above.

---

<div align="center">

<sub>This document was created with the assistance of AI (Grok, xAI). All technical content has been reviewed and verified by human contributors.</sub>

</div>
