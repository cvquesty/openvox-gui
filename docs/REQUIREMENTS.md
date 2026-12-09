# Requirements and sizing

The operating system, Python, memory, disk, and a honest scale ladder before you install.

OpenVox GUI is a Linux service. The installer builds a Python virtual environment, a small web frontend, a systemd unit, and the `ovox` command. You do not need a separate database server for the usual all-in-one install.

## The host

| Need | What "enough" means |
| --- | --- |
| Operating system | Red Hat 8 or newer, CentOS 8 or newer, Ubuntu 20.04 or newer, or a close relative |
| Memory | 2 GB for the GUI, on top of whatever OpenVox Server already uses. 4 GB is the comfortable number |
| Disk | About 1 GB for the application. The agent package mirror is extra, often many GB |
| Python | 3.11 or newer. 3.12 is what the installer adds on EL8 and EL9 when the system Python is older |
| Privilege | `sudo` to root. The installer creates users, units, and files under `/opt` |
| Identity | An OpenVox agent certificate on this host, signed by your CA. A machine with an empty SSL directory is not a supported console |

Check the obvious things before you start:

```bash
cat /etc/os-release
python3 --version
sudo -n true && echo "sudo works"
```

On EL8 and EL9, `python3 --version` often prints 3.6 or 3.9. That is expected. With `INSTALL_PYTHON=true` (the default) `install.sh` installs `python3.12` from the OS repositories. On an air-gapped host, set `INSTALL_PYTHON=false` and install that package from your own mirror first. The installer then stops and prints the package command instead of reaching the network.

Ubuntu needs the `venv` package (`python3-venv`, or `python3.11-venv` / `python3.12-venv`). Without it, the first install can leave a half-built virtual environment. If a re-run says `venv/bin/pip: No such file or directory`, remove `/opt/openvox-gui/venv` and run the installer again. Details are in [troubleshooting](../TROUBLESHOOTING.md#the-installer-stops).

## What the installer adds

- A systemd service named `openvox-gui`, listening on port **4567** unless you change it
- Files under `/opt/openvox-gui` (code, virtualenv, `config/.env`, `data/`)
- `ovox` at `/usr/local/bin/ovox`
- A local application database. SQLite is the fallback. PostgreSQL is required when more than one console shares state
- Optional OpenBolt, a package mirror under `/opt/openvox-pkgs`, and a nightly sync timer
- On 3.15, a provisioner unit (`openvox-gui-provisioner.service`) used when you build VMware guests

The running install is not a git checkout. You keep the clone somewhere else, such as a home directory, and the [upgrade guide](../UPDATE.md) copies a chosen version into `/opt/openvox-gui`.

## Sizing, as planning numbers

These are heuristics, not a quote. Catalog size, report retention, and how often agents run matter more than the GUI process. The GUI is the small part. Compilers and OpenVoxDB dominate.

| Band | Agents, roughly | Compilers | OpenVoxDB | GUI notes |
| --- | --- | --- | --- | --- |
| Small | Up to the low thousands | 1, on the same host | 1, often the same host | All-in-one. SQLite is fine |
| Medium | Thousands to tens of thousands | 2 or more behind a load balancer | 1 or 2 | A dedicated console is optional. Postgres is the safer application database |
| Extra large | Tens to hundreds of thousands | Many, often per site, behind a VIP | A multi-node mesh | Cluster mode in the GUI. Design the estate before you tick the box |
| Multi-site | As above, plus geography | Compilers per site | A promote story you already trust | Two consoles, one shared `openvox_gui` database, one secret key |

For the GUI process itself, more `UVICORN_WORKERS` helps the website. The default is **2**. A 4-CPU console can use 8. That does not add compiler capacity.

The package mirror is the disk surprise. EL9 and EL10 with OpenVox 8 and 9, yum only, is on the order of 9 GB. A full apt pool is larger. Leave `RUN_INITIAL_SYNC=false` until you have chosen the distros you actually run. Unselected trees are deleted on purpose.

## Network, in one breath

The installer downloads from PyPI, the npm registry, and GitHub unless you have already provided Node and Python. After install, the console must reach your CA and compilers on **8140**, OpenVoxDB on **8081**, and (for OpenBolt) SSH on **22**. Operators reach the GUI on **4567**, or on **443** if you put a proxy in front. The [firewall page](install/firewall.md) is the full table.

If the host must use an HTTP proxy, the proxy URL needs a scheme (`http://proxy.example.com:3128`). `proxy.example.com:3128` alone fails in a confusing way.

## What this is not

OpenVox GUI is not Puppet Enterprise, and it is not a copy of the PE console. It does not replace Pacemaker, a load balancer, or your database design. It observes those things and drives classification, certificates, code, and orchestration on top of a design you already operate.
