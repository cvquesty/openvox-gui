# Unattended install

install.conf is read once, by install.sh -c. These are the keys, the defaults, and where not to put passwords.

`install.conf` is an answer file. `install.sh -c install.conf` reads it once. The running service does not read it again. After install, settings live in `/opt/openvox-gui/config/.env`, which is the [configuration reference](../CONFIGURATION.md).

```bash
cp install.conf.example install.conf
sudo ./install.sh -c install.conf
```

Edit `install.conf` on the host. Do not commit it. Every key can also be an environment variable. `sudo` drops your environment unless you use `sudo -E` or you put the value in the file.

## Flags the script actually accepts

| Flag | Meaning |
| --- | --- |
| `-c`, `--config FILE` | Read this answer file |
| `-y`, `--yes` | Accept defaults. No questions. A random admin password is written to `config/.credentials` |
| `--uninstall` | Remove the install. Still asks you to type `y`, even after `-y` |
| `-h`, `--help` | Help, then exit 0 |

An unknown flag prints an error and the help text. That includes `--unattended` and `--install-dir`, which older notes still mention. Silent mode is `-y`. A custom directory is `INSTALL_DIR` in the answer file.

## Keys

If you omit a key, the installer uses the fallback in the last column. The example file sets some keys that the fallback would not, especially the database.

| Key | Example file | If you omit it |
| --- | --- | --- |
| `INSTALL_DIR` | `/opt/openvox-gui` | `/opt/openvox-gui` |
| `APP_PORT` | `4567` | `4567` |
| `APP_HOST` | `::` | `::` (dual-stack) |
| `UVICORN_WORKERS` | `2` | `2` |
| `APP_DEBUG` | `false` | `false` |
| `PYTHON_BIN` | commented | first of Python 3.13, 3.12, 3.11 |
| `PUPPET_SERVER_HOST` | commented | `hostname -f` |
| `PUPPET_SERVER_PORT` | `8140` | `8140` |
| `PUPPET_CA_HOST` | commented | empty (use the server host) |
| `PUPPET_CA_PORT` | `8140` | `8140` |
| `CONFIGURE_ENC` | commented `auto` | `auto` |
| `ENC_API_BASE` | commented | this host and `APP_PORT` |
| `OPENVOX_GUI_DB_BACKEND` | `postgresql` | **`sqlite`** |
| `OPENVOX_GUI_DB_ADMIN_DSN` | empty | required when the backend is postgresql |
| `OPENVOX_GUI_DB_APP_PASSWORD` | empty | required when the backend is postgresql |
| `OPENVOX_GUI_DB_HOSTS` | commented | empty |
| `OPENVOX_GUI_DB_SPOCK` | commented | `false` |
| `PUPPETDB_HOST` | commented | `hostname -f` |
| `PUPPETDB_PORT` | `8081` | `8081` |
| `SSL_ENABLED` | commented | `false` |
| `AUTH_BACKEND` | `local` | `local` |
| `ADMIN_USERNAME` | `admin` | `admin` |
| `ADMIN_PASSWORD` | empty | generated, written to `config/.credentials` |
| `SERVICE_USER` / `SERVICE_GROUP` | `puppet` | `puppet` |
| `CONFIGURE_FIREWALL` | `true` | `true` |
| `CONFIGURE_SELINUX` | `false` | `false` |
| `BUILD_FRONTEND` | `true` | `true` |
| `INSTALL_NODEJS` / `INSTALL_PYTHON` | `true` | `true` |
| `CONFIGURE_PKG_REPO` | `true` | `true` |
| `PKG_REPO_DIR` | `/opt/openvox-pkgs` | `/opt/openvox-pkgs` |
| `INSTALL_PUPPETSERVER_MOUNT` | `true` | mount `/packages` on port 8140 |
| `ENABLE_REPO_SYNC_TIMER` | `true` | nightly `openvox-repo-sync.timer` |
| `RUN_INITIAL_SYNC` | `false` | do not download the mirror during install |
| `CONFIGURE_BOLT` | not in the example | **`true`** |

Proxy keys (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `PROXY_HOST`, `PROXY_PORT`, `PROXY_DISABLED`) are optional. Leave them unset unless this host must use a proxy. The scheme is required: `http://proxy.example.com:3128`.

## Secrets

Leave `ADMIN_PASSWORD`, database passwords, and proxy passwords empty in any copy of the file that could leave the host. Export them for the install:

```bash
export OPENVOX_GUI_DB_APP_PASSWORD='<placeholder>'
export ADMIN_PASSWORD='<placeholder>'
sudo -E ./install.sh -c install.conf
```

`AUTH_BACKEND=none` starts only when debug is on and the bind address is not a wildcard. It is a development foot-gun. Use `local`, then turn on LDAP in the UI if you need it. See [roles and sign-in](../AUTHENTICATION.md).

## Three short files

All-in-one, SQLite, this host:

```bash
OPENVOX_GUI_DB_BACKEND="sqlite"
AUTH_BACKEND="local"
RUN_INITIAL_SYNC="false"
```

Dedicated console, still SQLite, but the hostnames are the estate, not this box:

```bash
PUPPET_SERVER_HOST="compilers.example.com"
PUPPET_CA_HOST="ca.example.com"
PUPPETDB_HOST="openvoxdb.example.com"
CONFIGURE_ENC="false"
OPENVOX_GUI_DB_BACKEND="sqlite"
```

Clustered, Postgres, secrets in the environment:

```bash
PUPPET_SERVER_HOST="compilers.example.com"
PUPPET_CA_HOST="ca.example.com"
PUPPETDB_HOST="openvoxdb.example.com"
CONFIGURE_ENC="false"
OPENVOX_GUI_DB_BACKEND="postgresql"
OPENVOX_GUI_DB_ADMIN_DSN="postgresql://postgres:<placeholder>@db.example.com:5432/postgres"
```

The walkthroughs have the surrounding steps: [all-in-one](all-in-one.md), [dedicated](dedicated-console.md), [clustered](clustered.md).
