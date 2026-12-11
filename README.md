<div align="center">

# 🦊 OpenVox GUI

**A web-based management interface for OpenVox**

[![Version](https://img.shields.io/badge/version-3.15.1--dev.5-orange?style=for-the-badge)](https://github.com/cvquesty/openvox-gui/releases)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue?style=for-the-badge)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![React](https://img.shields.io/badge/react-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![SQLite](https://img.shields.io/badge/SQLite-AIO%20default-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](INSTALL.md)
[![Postgres](https://img.shields.io/badge/Postgres-clustered%20GUI-336791?style=for-the-badge&logo=postgresql&logoColor=white)](docs/CLUSTERED_SHARED_DB.txt)

[![CI](https://github.com/cvquesty/openvox-gui/actions/workflows/ci.yml/badge.svg)](https://github.com/cvquesty/openvox-gui/actions/workflows/ci.yml)
[![npm audit](https://img.shields.io/badge/npm%20audit-0%20vulns-brightgreen?style=flat-square)](CHANGELOG.md)
[![Security audits](https://github.com/cvquesty/openvox-gui/actions/workflows/security.yml/badge.svg)](https://github.com/cvquesty/openvox-gui/actions/workflows/security.yml)
[![Status](https://img.shields.io/badge/docs-STATUS-blue?style=flat-square)](docs/STATUS.md)
[![GitHub Stars](https://img.shields.io/github/stars/cvquesty/openvox-gui?style=flat-square)](https://github.com/cvquesty/openvox-gui/stargazers)
[![GitHub Issues](https://img.shields.io/github/issues/cvquesty/openvox-gui?style=flat-square)](https://github.com/cvquesty/openvox-gui/issues)
[![Last Commit](https://img.shields.io/github/last-commit/cvquesty/openvox-gui?style=flat-square)](https://github.com/cvquesty/openvox-gui/commits/main)

[Installation](INSTALL.md) · [**Docs index**](docs/README.md) · [Status](docs/STATUS.md) · [Features](docs/FEATURES.md) · [ovox CLI](docs/CLI.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Changelog](CHANGELOG.md)

</div>

---

A user-friendly web interface for managing your OpenVox infrastructure. Think of it as a control center for all your servers — you can see what's happening, fix problems, and make changes from one place.

## 🎯 What is OpenVox GUI?

OpenVox GUI is like a dashboard for your car, but for your servers. If you use OpenVox to manage your servers (and if you don't know what OpenVox is, think of it as software that keeps all your servers configured correctly), then OpenVox GUI gives you a visual way to:

- **See what's happening** - Which servers are healthy, which ones have problems
- **Find and fix issues** - Click through to see exactly what went wrong
- **Make changes** - Update configurations without typing commands
- **Run commands** - Execute tasks on multiple servers at once

**Plus a first-class CLI** (`ovox`):

`ovox` is a full-featured, noun-verb style command-line client (think `gh`, `kubectl`, or `git`). It is a **core subsystem** of OpenVox GUI — not an afterthought:

- `ovox nodes list --status failed`, `ovox certs sign web01.example.com`, `ovox pql '...'`, `ovox infra health`, `ovox token generate`
- Ships with the GUI and is linked at `/usr/local/bin/ovox`
- Thin client: talks to the same FastAPI backend as the web UI
- Ideal for operators, scripts, CI/CD, and anyone who lives in the terminal
- Full support for long-lived service tokens, dynamic Bolt inventory via `openvox_enc`, and infrastructure tuning

See the **[ovox command reference](docs/CLI.md)** for every command that ships today.

## 📸 Screenshots

| Dashboard           | Node Details         | Orchestration          |
|---------------------|----------------------|------------------------|
| ![Dashboard](docs/images/dashboard.png) | ![Node Details](docs/images/node-details.png) | ![Orchestration](docs/images/orchestration.png) |
| Performance Metrics | Server Health        | DB Health              |
|---------------------|----------------------|------------------------|
| ![Performance Metrics](docs/images/performance.png) | ![OpenVox Server Health](docs/images/server.png) | ![OpenVox DB Health](docs/images/db.png) |

## 🚀 Quick Start

> **Most common path = all-in-one:** install OpenVox GUI **on your OpenVox Server** (same host as the compiler, the CA, and the agent).
> A **dedicated console** and a **clustered** estate are supported too. Pick one in [INSTALL.md](INSTALL.md).

Production installs use the latest stable tag, **v3.15.0**. `main` is the development line.

```bash
git clone --branch v3.15.0 --depth 1 https://github.com/cvquesty/openvox-gui.git
cd openvox-gui
sudo ./install.sh
```

Then open `https://openvox.example.com:4567` (or `http://` if TLS is still off). The walkthrough is [docs/install/all-in-one.md](docs/install/all-in-one.md). The same guides are published at <https://openvoxgui.org/docs/>.

## 📚 Documentation

The full map, with every guide and reference page, is **[docs/README.md](docs/README.md)**.

| Doc | Contents |
|-----|----------|
| **[docs/README.md](docs/README.md)** | Getting started |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | What the host needs |
| [INSTALL.md](INSTALL.md) | Choose all-in-one, dedicated console, or clustered |
| [docs/install/](docs/install/all-in-one.md) | Walkthroughs, firewall, TLS, unattended, verify, uninstall |
| [UPDATE.md](UPDATE.md) | Upgrade. Production checks out the stable tag |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | `/opt/openvox-gui/config/.env` |
| [docs/CLI.md](docs/CLI.md) | `ovox` |
| [docs/SCRIPTS.md](docs/SCRIPTS.md) | Every script |
| [docs/BOLT.md](docs/BOLT.md) | OpenBolt |
| [docs/AUTHENTICATION.md](docs/AUTHENTICATION.md) | Roles, local accounts, LDAP |
| [docs/BACKUP.md](docs/BACKUP.md) | Backup and restore |
| [docs/FEATURES.md](docs/FEATURES.md) | What each page does |
| [docs/PROVISIONING.md](docs/PROVISIONING.md) | VMware provisioning |
| [docs/INSTALLER.md](docs/INSTALLER.md) | Agent package mirror |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | When it is already broken |
| [SECURITY.md](SECURITY.md) | Supported versions and reporting |
| [CHANGELOG.md](CHANGELOG.md) | Version history |

## ✨ Main Features

> Full detail: **[docs/FEATURES.md](docs/FEATURES.md)**. Nav groups: **Overview** → **Infrastructure** → **Classification & Code** → **Data** → **Explore** → **Insights** → **Settings**.

### Overview — Dashboard, Nodes, Reports
- **Live fleet** = active OpenVoxDB `/nodes` (catalogs). DNS RR names hidden; `ovcompilers.*` HAProxy VMs stay visible.
- Dashboard trends, sessions, optional auto-refresh (SWR — no blank flash)
- Nodes OpsTable / filters / export; node detail **Run OpenVox**, purge, classify
- Reports list + detail (hash prefix / peer-aware); exit code **2** = successful apply with changes

### Infrastructure — CA, Orchestration, Agent Install, Provisioning, Cert Audit
- CA: sign/revoke/clean, trusted facts; **remote CA HTTP API** on dedicated consoles (`OPENVOX_GUI_PUPPET_CA_HOST` = CA VIP)
- OpenBolt command/task/plan; ENC groups as targets; **one run per click** for result tabs ([docs/BOLT.md](docs/BOLT.md))
- Agent package mirror + one-liners on **8140** and on the GUI port ([INSTALLER.md](docs/INSTALLER.md))
- **Provisioning** (VMware): clone a template, bootstrap the agent, sign the CSR ([docs/PROVISIONING.md](docs/PROVISIONING.md))
- Certificate Audit for CA versus OpenVoxDB orphans

### Classification & Code — ENC + r10k
- ENC deep merge Common → Environment → Group → Node; HTTP classify for agents
- Compilers use `enc.py` + `OPENVOX_GUI_API_BASE` (console VIP)
- r10k deploy; clustered **stage/activate** to compilers; HMAC deploy webhook

### Data & Explore
- Hiera files + lookup explain; OpenVox conf editor under Settings
- PQL console, Fact / Resource explorers, Package Inventory + export actions

### Insights — Monitoring, catalog, Inventory, Logs
- NOC **Monitoring** wallboard + 13-page metrics catalog (compliance, performance, Server/DB health, **Host Health**, …)
- Only **Host Health** time series persist on server disk (`data/host_metrics/`); other series are RAM/browser/OpenVoxDB — see FEATURES.md
- Log Viewer: journal/file; clustered **CA vs compiler** tabs

### Settings, auth, multi-console
- Application config: users, LDAP, **cluster topology**, console **VIP hosts**, shared DB URL / SECRET_KEY, encrypted secrets
- SSL wizard (org / Let’s Encrypt / Puppet certs)
- Roles: **admin / operator / certops / viewer**; httpOnly JWT + denylist; dual-console VIP session safety ([VIP_SESSIONS.md](docs/VIP_SESSIONS.md))
- Themes: **light**, **dark**, and **robots** (header control). Command palette ⌘/Ctrl+K
- **Backup** under Settings, plus `ovox backup` / `ovox restore` ([docs/BACKUP.md](docs/BACKUP.md))

### ovox CLI
Same API as the UI — nodes, certs, pql, infra, token, maintenance, backup, and `ovox vm`. See [docs/CLI.md](docs/CLI.md).

## 🖥️ ovox CLI — First-Class Command Line Experience

`ovox` is not a sidecar — it is a **core, first-class subsystem** of OpenVox GUI with equal standing to the web interface.

It is a thin, fast, noun-verb CLI that reuses the exact same backend API as the web UI:

```bash
ovox login
ovox status
ovox nodes list --status failed
ovox certs sign web01.example.com
ovox pql 'nodes[certname] { facts.os.family = "RedHat" }'
ovox infra health
ovox infra recommend
ovox infra tune --server --dry-run
ovox token generate --user bolt --name "Bolt service account" --expires 0
```

**Key characteristics:**

- **Unified versioning** with the main GUI (root `VERSION` + `scripts/bump-version.sh` keeps ovox files in sync) as of 3.7.3
- Installed automatically with the GUI and available at `/usr/local/bin/ovox`
- Works locally on the server **or remotely** against any OpenVox GUI instance
- Excellent for operators who prefer the terminal, scripting, and CI
- Powers advanced workflows: long-lived service tokens for the dedicated `bolt` user, authenticated dynamic Bolt inventory (`openvox_enc` plugin), and safe infrastructure tuning

Full documentation lives in the **[ovox command reference](docs/CLI.md)**.

## 🛠️ System Requirements

### Minimum Requirements

You need a Linux server with:
- **Operating System**: Red Hat 8+, CentOS 8+, Ubuntu 20.04+, or similar
- **Memory**: At least 2GB RAM (4GB recommended)
- **Disk Space**: 1GB free space
- **Python**: Version 3.11 or newer (3.12 recommended on EL8/EL9)
- **Host**: the OpenVox Server (all-in-one), or a dedicated console with an agent certificate signed by your CA. A machine with no Puppet SSL is not a supported console. Requirements: [INSTALL.md](INSTALL.md#what-a-separate-console-needs).
- **Network**: Access to your OpenVox Server (or compiler VIP), the CA, and OpenVoxDB

### What Gets Installed

The installer will set up:
- A web server running on port 4567 (configurable)
- A systemd service that starts automatically
- All necessary Python packages in a virtual environment
- A local database for storing settings
- Log files in `/opt/openvox-gui/logs`
- **The `ovox` CLI** (installed into the venv and symlinked at `/usr/local/bin/ovox`) — a first-class subsystem with unified versioning (since 3.7.3) and full feature parity for scripting and operators

## 🚪 Default Access

After installation:
- **URL**: `https://your-server:4567`
- **Username**: `admin`
- **Password**: Check the file `/opt/openvox-gui/config/.credentials`

**Important**: Change the default password immediately after your first login!

## 🔧 Basic Administration

### Starting and Stopping

```bash
# Check if it's running
sudo systemctl status openvox-gui

# Stop the service
sudo systemctl stop openvox-gui

# Start the service
sudo systemctl start openvox-gui

# Restart (after making changes)
sudo systemctl restart openvox-gui
```

### Viewing Logs

```bash
# See recent log entries
sudo journalctl -u openvox-gui -n 50

# Watch logs in real-time (press Ctrl+C to stop)
sudo journalctl -u openvox-gui -f
```

### Managing Users

```bash
# Add a new user
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py add newuser --role operator

# Change a password
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py passwd username

# Delete a user
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py remove username

# List all users
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py list
```

## Current release

**Latest stable tag:** **3.15.0** (`v3.15.0`). Previous stable: **3.14.2**.
**`main` today:** **3.15.1-dev.5** (the badge above). That train adds the Bolt key picker and the health wait before backup and fleet-health jobs.
Full map: [docs/STATUS.md](docs/STATUS.md) · features: [docs/FEATURES.md](docs/FEATURES.md) · history: [CHANGELOG.md](CHANGELOG.md).

### 3.15.0 headlines
- **Backup and restore** — Settings → Backup, `ovox backup` / `ovox restore`, nightly timer, including Postgres consoles
- **Provisioning** — Infrastructure → Provisioning builds VMware guests and enrolls them as agents
- **HA status** — Settings → Services explains Pacemaker, Corosync, and DRBD
- **Secret key required** — the service refuses an unset `OPENVOX_GUI_SECRET_KEY` unless debug is on

### Still in the product from 3.14
- **AIO still first** — install on the OpenVox Server; SQLite is fine there
- **Clustered ops** — `OPENVOX_GUI_PUPPET_CA_HOST` is the CA VIP, not a compiler
- **Package mirror** — OpenVox 8 and 9; unselected trees are pruned
- **Run OpenVox** — agent exit 2 is success
- **Python 3.11+** — the installer supplies 3.12 when the system Python is older

### How we version
- **Stable:** `MAJOR.MINOR.PATCH` (for example **3.15.0**)
- **Pre-release:** `3.15.1-dev.N` / `3.16.0-rc.N` (PEP 440 only — not `gamma`) · ovox lockstep with the GUI
- **Branch:** `main` only · GitHub Releases only for intentional stables

> **Metrics:** [docs/METRICS.md](docs/METRICS.md) · Host Health: [docs/HOST_HEALTH.md](docs/HOST_HEALTH.md)

## 📞 Getting Help

### If Something Goes Wrong

1. **Check the Troubleshooting Guide**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md) has solutions to common problems
2. **Look at the Logs**: Run `sudo journalctl -u openvox-gui -n 100` to see recent errors
3. **Check Your Network**: Make sure you can reach OpenVox Server and OpenVoxDB from this server
4. **File an Issue**: Visit [GitHub Issues](https://github.com/cvquesty/openvox-gui/issues) to report bugs

### Community

- **GitHub**: [https://github.com/cvquesty/openvox-gui](https://github.com/cvquesty/openvox-gui)
- **Discussions**: Use GitHub Discussions for questions and ideas
- **Contributing**: Pull requests welcome! See [CONTRIBUTING.md](CONTRIBUTING.md)

## 📄 License

This project is licensed under the Apache 2.0 License. This means you can:
- Use it for free (even commercially)
- Modify it to suit your needs  
- Distribute it to others
- Just keep the license notice intact

See the [LICENSE](LICENSE) file for the legal details.

## 🙏 Acknowledgments

Built with love for the OpenVox community. Special thanks to:
- The Vox Pupuli community for maintaining OpenVox modules
- All contributors who have submitted bugs, suggestions, and code
- You, for using OpenVox GUI!

---

<div align="center">

**Ready to get started?** Head over to the [Installation Guide](INSTALL.md) for step-by-step instructions!

<sub>This document was created with the assistance of AI (Grok, xAI). All technical content has been reviewed and verified by human contributors.</sub>

</div>
