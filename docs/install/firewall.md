# Firewall and ports

Which ports to open, in which direction, and what the installer itself needs to download.

`install.sh` opens the GUI port (default **4567/tcp**) when `CONFIGURE_FIREWALL=true`. That default is on. It uses firewalld or ufw, whichever this host has. It does not open 8140, 8081, or 5432 for you. Those belong to other services, and on an all-in-one host several of them should stay private.

![Who talks to which port](../images/ports.svg)

## Ports

| Port | Who listens | Open it to |
| --- | --- | --- |
| **4567** | OpenVox GUI | Operators. Compilers, so `enc.py` can classify. Agents, if they download the install script from the console |
| **443** | Your reverse proxy, if you add one | Operators, instead of exposing 4567. `install.sh` does not open this |
| **8140** | OpenVox Server and the CA | Agents, and the console. The package mirror can be mounted here |
| **8081** | OpenVoxDB | The console, and agents that submit reports. Not the whole internet |
| **5432** | PostgreSQL | Consoles that use database `openvox_gui`. Skip this on SQLite |
| **22** | SSH | The console's `bolt` user, toward compilers and agents you orchestrate |
| **443** | vCenter | Only from a console that uses Infrastructure → Provisioning |

The GUI's own port is whatever `APP_PORT` was at install time. The systemd unit's `--port` is the port you can actually connect to. `OPENVOX_GUI_APP_PORT` in `.env` is the port the application tells people about. If you change one, change the other, reload systemd, restart, and open the new port. See [where the process listens](../CONFIGURATION.md#where-the-process-listens).

## Direction, by topology

**All-in-one.** Operators to 4567. Agents to 8140. 8081 can stay on localhost. Bolt mostly uses the local transport.

**Dedicated console.** The console originates connections to the CA VIP and compiler VIP on 8140, to OpenVoxDB on 8081, to Postgres on 5432 if the database is elsewhere, and SSH to targets. Compilers originate connections back to the console on 4567 for classification.

**Clustered.** Same as a dedicated console, plus each console must reach the other console's GUI port when backup lists are merged, and both must reach Postgres. The VIP in front of the consoles is your load balancer's problem. Prefer sticky sessions, and keep both consoles on the same version.

## What the installer downloads

If this host is behind a corporate proxy, allow these before you install. Most networks are not, and you can skip the list.

| Endpoint | Port | Why |
| --- | --- | --- |
| `pypi.org`, `files.pythonhosted.org` | 443 | Python packages |
| `registry.npmjs.org` | 443 | Frontend build |
| `github.com`, `raw.githubusercontent.com`, `objects.githubusercontent.com` | 443 | The git clone and release files |
| `yum.voxpupuli.org`, `apt.voxpupuli.org`, `downloads.voxpupuli.org` | 443 | Package mirror, when you sync |
| `rsync.voxpupuli.org` | rsync | Only if you set the mirror transport to rsync |

Set the proxy before `install.sh`, and include the scheme:

```bash
export https_proxy="http://proxy.example.com:3128"
export http_proxy="http://proxy.example.com:3128"
export no_proxy="localhost,127.0.0.1,.example.com"
sudo -E ./install.sh -c install.conf
```

`sudo` drops variables unless you pass `-E` or put the proxy in `install.conf`. A URL without `http://` fails with a malformed-proxy error. After install, the running service reads `OPENVOX_GUI_HTTP_PROXY`, `OPENVOX_GUI_HTTPS_PROXY`, and `OPENVOX_GUI_NO_PROXY`. Put your LDAP servers and your CA VIP in `no_proxy`. A directory lookup sent through an HTTP proxy looks like a timeout.

Air-gapped hosts: set `INSTALL_PYTHON=false` and `INSTALL_NODEJS=false`, install those from your mirror, and do not expect the first package sync to work until the console can see a mirror you control. The agent packages can be served locally after one online sync elsewhere. The project does not vendor PyPI and npm inside the installer.
