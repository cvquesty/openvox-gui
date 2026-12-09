# All-in-one on the OpenVox Server

Install OpenVox GUI on the same host as the compiler, the CA, and the agent. This is the usual path.

Put the console on your OpenVox Server. One host runs the GUI, the CA, the compiler, and usually OpenVoxDB. Interactive `install.sh` assumes this shape. If the GUI should live on a different machine, stop here and use the [dedicated console](dedicated-console.md) guide instead.

![All-in-one](../images/topology-aio.svg)

## Before you run anything

You need the [requirements](../REQUIREMENTS.md): a current Linux, sudo, and Python 3.11 or newer (the installer can add 3.12 on EL8 and EL9). This host should already be a working OpenVox Server, with an agent certificate in the usual SSL directory.

Disk: 1 GB free for the app. Leave the package mirror empty during install (`RUN_INITIAL_SYNC` stays false). A full sync can take an hour and several gigabytes.

Firewall, for this shape:

- Operators need **4567/tcp** to this host, or **443/tcp** if you terminate TLS on a proxy.
- Agents already need **8140/tcp** for catalogs and the CA.
- OpenVoxDB on the same host does not need **8081** open to the world.
- The installer opens `APP_PORT` (4567/tcp) when `CONFIGURE_FIREWALL=true`, which is the default. It speaks firewalld or ufw.

Outbound, the installer reaches PyPI, the npm registry, and GitHub unless those tools are already installed. The full list is on the [firewall page](firewall.md).

TLS, for this shape: the GUI speaks HTTP on 4567 out of the box. Browsers will warn if you later bolt a self-signed certificate onto that port. The cleaner production front door is Apache or nginx on 443, proxying to `http://127.0.0.1:4567`. You can also set `SSL_ENABLED=true` and point it at a certificate. Both are on the [TLS page](ssl.md). The sample `nginx.conf` in the git repo listens on **8080** and is an example. `install.sh` does not enable it.

## Install, interactively

On the OpenVox Server:

```bash
git clone --branch v3.15.0 --depth 1 https://github.com/cvquesty/openvox-gui.git
cd openvox-gui
sudo ./install.sh
```

The questions, and the answers that are usually right:

1. **Install directory** — press Enter for `/opt/openvox-gui`.
2. **Service user** — press Enter for `puppet`.
3. **Application port** — press Enter for `4567`.
4. **Enable SSL on port 4567** — press Enter to keep HTTP. Turn this on only when you want uvicorn itself to serve HTTPS.
5. **OpenVox Server hostname** — the name of this host, such as `openvox.example.com`. Agents already use that name.
6. **Admin password** — type one, or leave it blank and read the generated password from `/opt/openvox-gui/config/.credentials` afterward.
7. **Local agent package mirror** — Yes is reasonable. It prepares the one-line agent install. It does not download the packages yet.
8. **Run initial sync now** — No, unless you have the time and the disk. The nightly timer, or **Sync** on the Agent Install page, can fill the mirror later.

You should see steps complete, ending in a launch. A few minutes is normal. A sync you opted into can take much longer.

## The same install, without questions

For a repeatable all-in-one host, a short answer file is safer than clicking through. Do **not** copy `install.conf.example` unchanged: that file sets the database backend to PostgreSQL and then demands a superuser DSN.

```bash
cat > install.conf <<'EOF'
INSTALL_DIR="/opt/openvox-gui"
APP_PORT="4567"
APP_HOST="::"
OPENVOX_GUI_DB_BACKEND="sqlite"
AUTH_BACKEND="local"
ADMIN_USERNAME="admin"
PUPPET_SERVER_PORT="8140"
PUPPETDB_PORT="8081"
CONFIGURE_FIREWALL="true"
CONFIGURE_PKG_REPO="true"
RUN_INITIAL_SYNC="false"
EOF
# Optional: export ADMIN_PASSWORD in the environment instead of writing it here.
sudo ./install.sh -c install.conf
```

`PUPPET_SERVER_HOST` and `PUPPETDB_HOST` default to this machine's hostname when you omit them. Leave `PUPPET_CA_HOST` unset. More keys live on the [unattended page](unattended.md).

`sudo ./install.sh -y` accepts defaults with no questions and writes a random admin password to `config/.credentials`. The product's older install notes mention `--unattended` and `--install-dir`. The current `install.sh` does not accept those flags. It prints "Unknown option" and the help text. Use `-y` or `-c`.

## Sign in

Open `https://openvox.example.com:4567` (or `http://` if you left SSL off). Username `admin`. Change the password immediately, then delete `/opt/openvox-gui/config/.credentials` so the first password is not sitting on disk.

Then:

```bash
sudo systemctl status openvox-gui
curl -fsS http://127.0.0.1:4567/health
ovox --version
```

`/health` returns `{"status":"ok","version":"..."}`. The version should be **3.15.0** if you cloned that tag. `/ready` also checks the database. The longer checklist is [verify](verify.md).

## What to do next

- Name the console whatever you like under **Settings → Application Configuration**. The header and the login page use that name.
- Skim [using the console](../FEATURES.md) so the sidebar makes sense.
- Take a [backup](../BACKUP.md) once sign-in works.
- When you outgrow one box, you do not reinstall from zero on a whim. Read the [dedicated console](dedicated-console.md) requirements first. Moving an estate is a design change, not a flag.

To remove this install later, use [uninstall](uninstall.md). Copy `/opt/openvox-gui/data` first if you care about classification and local users.
