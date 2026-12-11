# Configuration reference

One file holds the running configuration. These are the defaults, the ports, and the four roles.

OpenVox GUI has **one production config file**:

```
/opt/openvox-gui/config/.env
```

`install.sh` writes it. After that, change it in **Settings → Application Configuration**, or edit the file and restart `openvox-gui`.

Environment variables **win** over the file. Both win over the built-in defaults. The prefix is `OPENVOX_GUI_`. A setting named `app_port` is the variable `OPENVOX_GUI_APP_PORT`. Unknown `OPENVOX_GUI_*` keys are ignored so an older build can still start.

There is a second file for estate shape, not for these settings:

```
/opt/openvox-gui/data/cluster_config.json
```

You edit that one from **Settings → Application Configuration → Cluster**.

The `ovox` CLI has its own small files in the home directory of whoever runs it. Those are in [CLI.md](CLI.md). They do not replace `.env`.

## Where the process listens

`install.sh` writes `openvox-gui.service` with:

```
uvicorn ... --host <APP_HOST> --port <APP_PORT> --workers <UVICORN_WORKERS>
```

`OPENVOX_GUI_APP_PORT` in `.env` is the port the application *knows about* (health checks, ENC URLs, the installer page). The port you can actually connect to is the `--port` on `ExecStart`. If you change one, change the other, then:

```bash
sudo systemctl daemon-reload
sudo systemctl restart openvox-gui
```

Also open the new port in the firewall. `install.sh` opens `APP_PORT/tcp` when `CONFIGURE_FIREWALL=true` (firewalld or ufw).

## Ports

| Port | Who listens | Notes |
| --- | --- | --- |
| **4567** | OpenVox GUI (uvicorn) | Default `APP_PORT`. HTTP unless `SSL_ENABLED=true`. |
| **8140** | OpenVox Server and the CA | Catalogs, environment classes, CA API. The package mirror can also be mounted here. |
| **8081** | OpenVoxDB | HTTPS when `puppetdb_ssl` is true (the default). |
| **443** | Your reverse proxy | Typical production front door. Not opened by `install.sh`. |
| **8080** | Nobody, unless you copy `nginx.conf` | The sample in the repo is an example, not an install step. |
| **5432** | PostgreSQL | Only when the app database is Postgres. |
| **22** | SSH | OpenBolt from a dedicated console to compilers and agents. |
| **443** | vCenter | Only if you use Infrastructure → Provisioning. |

## Application settings

Defaults below are what the process uses when `.env` and the environment are silent. `install.sh` writes many of these explicitly, so a fresh install may not match a blank default. The installer answer file is [install.conf.example](install/unattended.md). Its keys are the install-time names (`APP_PORT`). The running service uses the `OPENVOX_GUI_` names.

| Setting (`OPENVOX_GUI_…`) | Default | What it does |
| --- | --- | --- |
| `APP_NAME` | `OpenVox GUI` | Title in the header and on the login page. |
| `APP_HOST` | `::` | Bind address. `::` is dual-stack. `0.0.0.0` is IPv4 only. `127.0.0.1` or `::1` is local only. |
| `APP_PORT` | `4567` | See [Where the process listens](#where-the-process-listens). |
| `DEBUG` | `false` | Verbose logs. Also required before `auth_backend=none` will start, and before an unset secret key is allowed. Do not enable this on a shared console. |
| `SKIP_ADHOC_CONFIRM_DIALOGS` | `false` | Skip the extra confirm on Bolt, r10k, and Run OpenVox. Purge, certificate, and ENC deletes still ask. |
| `SECRET_KEY` | unset sentinel | Signs session cookies and encrypts secrets at rest. The process **refuses to start** when this is the unset sentinel, unless `DEBUG=true`. Generate one with `openssl rand -hex 32` and put the same value on every console that shares the database. |
| `PUPPET_SERVER_HOST` | `localhost` | Compiler API. All-in-one: this host. Dedicated console: the **compiler VIP**. |
| `PUPPET_SERVER_PORT` | `8140` | Compiler HTTPS port. |
| `PUPPET_CA_HOST` | empty | CA VIP. Empty means "use `PUPPET_SERVER_HOST`". Set this whenever the console is not the CA. Never set it to a compiler. |
| `PUPPET_CA_PORT` | `8140` | CA HTTPS port. |
| `PUPPET_SSL_CERT` | `/etc/puppetlabs/puppet/ssl/certs/localhost.pem` | Client certificate for the CA, compiler, and OpenVoxDB. Installer default is `certs/$(hostname -f).pem`. |
| `PUPPET_SSL_KEY` | `.../private_keys/localhost.pem` | Matching private key. The service user must be able to read it. |
| `PUPPET_SSL_CA` | `.../certs/ca.pem` | CA bundle for those TLS calls. |
| `PUPPET_CONFDIR` | `/etc/puppetlabs/puppet` | Agent config directory on this host. |
| `PUPPET_CODEDIR` | `/etc/puppetlabs/code` | Live code directory. On a dedicated console this stays empty; r10k runs on the compilers. |
| `PUPPETDB_HOST` | `localhost` | OpenVoxDB. Dedicated console: the read VIP. |
| `PUPPETDB_PORT` | `8081` | OpenVoxDB HTTPS port. |
| `PUPPETDB_SSL` | `true` | Use HTTPS to OpenVoxDB. |
| `PUPPETDB_PEERS` | empty | Extra OpenVoxDB FQDNs, comma or space separated, for report merge across sites. |
| `DATABASE_URL` | `sqlite+aiosqlite:////opt/openvox-gui/data/openvox_gui.db` | Application database. Clustered consoles must use `postgresql+asyncpg://…/openvox_gui`. That database is not `puppetdb`. |
| `AUTH_BACKEND` | `none` in code, `local` from the installer | `local`, `ldap`, or `none`. `none` only starts when `DEBUG=true` **and** the bind address is not a wildcard. Prefer `local`, then turn LDAP on in the UI. |
| `AUTH_SESSION_TIMEOUT` | `14400` | Session floor in seconds. Values under 4 hours are raised to 4 hours. |
| `AUTH_TOKEN_HOURS` | `24` | JWT lifetime in hours. Values under 4 are raised to 4. |
| `VIP_HOSTS` | empty | Console load-balancer names. A request whose `Host` matches is `access_mode=vip` (slower polls, no hard reload on 401). Merged with `vip_hosts` in `cluster_config.json`. |
| `VIP_POLL_FLOOR_MS` | `45000` | Shortest automatic refresh while `access_mode=vip`. |
| `CONSOLE_NAME` | empty | Optional label for this console in cluster config. |
| `FAILED_ALERT_HOURS` | `8` | After this many hours a Failed report is called stale. `0` turns the annotation off. |
| `NODE_FRESH_HOURS` | `24` | After this many hours any report is called stale. `0` turns it off. |
| `FLEET_EXCLUDE` | empty | Certnames hidden from the live fleet, merged with the cluster JSON list. |
| `DATA_DIR` | `/opt/openvox-gui/data` | SQLite file, backups, cluster JSON, maintenance flag. |
| `LOG_DIR` | `/opt/openvox-gui/logs` | Application logs (journald is still the first place to look). |
| `BOOTSTRAP_TOKEN` | empty | If set, agent install-script routes require this token. |
| `INSTALLER_IP_ALLOWLIST` | empty | CIDRs allowed to fetch install scripts. See [etc/README.md](INSTALLER.md#limit-who-can-fetch-the-script). |
| `HTTP_PROXY` / `HTTPS_PROXY` | empty | Outbound proxy for the GUI process. |
| `NO_PROXY` | localhost, RFC1918, `*.local` | Hosts that skip the proxy. |
| `DEPLOY_WEBHOOK_SECRET` | empty | HMAC secret for `POST /api/deploy/webhook`. Empty means the webhook returns 503. |
| `DEPLOY_WEBHOOK_REF_PATTERN` | a short branch-name regex | Git ref the webhook is willing to deploy. |
| `FLEET_HEALTH_REPORT_ENABLED` | `true` | Weekly PDF from `openvox-gui-fleet-health.timer`. |
| `FLEET_HEALTH_REPORT_EMAILS` | empty | Recipients, comma or space separated. |
| `FLEET_HEALTH_REPORT_OUTPUT_DIR` | `/opt/openvox-gui/data/reports` | Where the PDF is copied on the server. |
| `SSL_ENABLED` | `false` | uvicorn terminates TLS itself. Leave false when Apache or nginx terminates TLS. |
| `SSL_CERT_PATH` / `SSL_KEY_PATH` | empty | Certificate and key for that listener. |
| `SSL_CA_CERTS` | empty | Optional client CA if you want mTLS on the GUI port. |
| `VCENTER_HOST` | empty | Seed only. Saved connections live in the database, encrypted. |
| `VCENTER_PORT` | `443` | vCenter HTTPS port. |
| `VCENTER_USER` / `VCENTER_PASSWORD` | empty | Seed only. Do not commit these. |
| `VCENTER_VERIFY_SSL` | `true` | Check the vCenter certificate. |
| `VCENTER_CA_BUNDLE` | empty | Extra CA file for vCenter. |
| `PROVISIONING_FAKE` | `false` | In-memory VMware provider for tests. Do not enable on a real console. |
| `PROVISIONING_RUNNER` | `worker` | `worker` uses `openvox-gui-provisioner.service`. `inline` builds inside the web process. |
| `PROVISIONING_MAX_PARALLEL` | `2` | Builds the worker will run at once. |
| `PROVISIONING_MAX_ACTIVE_PER_USER` | `3` | Cap per user. |
| `PROVISIONING_MAX_ACTIVE_TOTAL` | `10` | Cap for the whole console. |
| `PROVISIONING_POLL_S` | `10` | Seconds between build polls. |
| `BOLT_DIR` | `/etc/puppetlabs/bolt` | Keys, inventory, and the token file. |
| `BOLT_PRIVATE_KEY` | empty | Explicit private key path. Wins over the automatic choice. |
| `BOLT_PRIVATE_KEY_PREFERRED` | `id_bolt_ed25519` | File name used when that file exists in `BOLT_DIR`. |
| `BOLT_PRIVATE_KEY_FALLBACK` | `id_bolt` | File name used otherwise. `install.sh` still creates this one. |
| `HEALTH_PROBE_URL` | empty | Full URL for the unit start-up wait. Wins over the pieces below. |
| `HEALTH_PROBE_SCHEME` | empty | Empty means `https` when `SSL_ENABLED=true`, otherwise `http`. |
| `HEALTH_PROBE_HOST` | `127.0.0.1` | Host the wait connects to. Not `APP_HOST` (`::` is not a place you dial). |
| `HEALTH_PROBE_PATH` | `/health` | Path the wait requests. |
| `HEALTH_WAIT_TIMEOUT_S` | `300` | How long backup and fleet-health units wait for the GUI. |
| `HEALTH_WAIT_INTERVAL_S` | `3` | Seconds between those probes. |

### Settings that are not in that table

| Variable | Default | Who reads it |
| --- | --- | --- |
| `OPENVOX_GUI_PKG_REPO_DIR` | `/opt/openvox-pkgs` | Package mirror root. Also `PKG_REPO_DIR` at install time. |
| `OPENVOX_GUI_SYNC_SCRIPT` | `/opt/openvox-gui/scripts/sync-openvox-repo.sh` | Installer "sync now". |
| `OPENVOX_GUI_PKG_REPO_URL` | empty | Public URL advertised to agents. |
| `OPENVOX_GUI_MIRROR_ARCHES` | empty | Arch filter for the mirror. |
| `OPENVOX_GUI_PG_BINDIR` | empty | Directory of `pg_dump` / `psql` when the newest client is not on `PATH`. |
| `OPENVOX_GUI_DB_BACKEND` | `sqlite` if unset | **Installer only.** `install.conf.example` sets `postgresql`. Copying that file without a DSN does not create a database; see [INSTALL.md](../INSTALL.md). |
| `OPENVOX_GUI_UVICORN_WORKERS` | `2` | Install and update scripts. Not a runtime setting by itself. |
| `OPENVOX_GUI_API_BASE` | `https://localhost:4567` | On **compilers**, for `enc.py`. Comma-separated URLs are tried in order. |

## Installer answer file

`install.conf` is read once, by `install.sh -c`. It is not re-read at service start. Keys and the installer's fallback when a key is missing:

| Key | Example file | If you omit it |
| --- | --- | --- |
| `INSTALL_DIR` | `/opt/openvox-gui` | `/opt/openvox-gui` |
| `APP_PORT` | `4567` | `4567` |
| `APP_HOST` | `::` | `::` |
| `UVICORN_WORKERS` | `2` | `2` |
| `APP_DEBUG` | `false` | `false` |
| `PYTHON_BIN` | commented | first of python 3.13, 3.12, 3.11 |
| `PUPPET_SERVER_HOST` | commented | `hostname -f` |
| `PUPPET_SERVER_PORT` | `8140` | `8140` |
| `PUPPET_CA_HOST` | commented | empty |
| `PUPPET_CA_PORT` | `8140` | `8140` |
| `CONFIGURE_ENC` | commented `auto` | `auto` |
| `ENC_API_BASE` | commented | `http(s)://localhost:<APP_PORT>` |
| `OPENVOX_GUI_DB_BACKEND` | `postgresql` | **`sqlite`** |
| `OPENVOX_GUI_DB_ADMIN_DSN` | empty | required when backend is postgresql |
| `OPENVOX_GUI_DB_APP_PASSWORD` | empty | required when backend is postgresql |
| `OPENVOX_GUI_DB_HOSTS` | commented | empty (no multi-host bootstrap) |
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

Proxy keys (`PROXY_HOST`, `PROXY_PORT`, `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `PROXY_DISABLED`) are optional. Leave them unset unless this host must use a proxy to reach package repositories.

## Roles

GUI users have one of four roles. Set them in **Settings → User Manager** or with `scripts/manage_users.py`.

| Role | Can do |
| --- | --- |
| **admin** | Everything, including users, cluster settings, backups, and the secret key. |
| **operator** | Deploy, orchestrate, sign certificates, install agents, provision VMs. Not user admin. |
| **certops** | Read the console, plus revoke and clean agent certificates. Cannot sign. |
| **viewer** | Read dashboards, reports, and explorers. The sidebar hides Orchestration, Code Deployment, Agent Install, Provisioning, Hiera files, and both Settings pages. |

LDAP checks the password. It does **not** assign these roles. A new LDAP user gets the default role (`viewer`, or `certops` if you set that). Promote people in User Manager. Details: [LDAP.md](AUTHENTICATION.md).

Service tokens (for OpenBolt and scripts) are a separate list: `admin`, `operator`, `viewer`, `bolt`, `bolt-inventory-readonly`, `service`. Create them with `ovox token generate`. The raw token is shown once.

## Files you will meet

| Path | What it is |
| --- | --- |
| `/opt/openvox-gui/config/.env` | This reference. Mode `0600`. |
| `/opt/openvox-gui/config/.credentials` | Initial admin password when you left `ADMIN_PASSWORD` empty. Remove it after you change the password. |
| `/opt/openvox-gui/config/backup.conf` | Backup passphrase file used by the timer. Not a password you put in git. |
| `/opt/openvox-gui/data/openvox_gui.db` | SQLite application database. |
| `/opt/openvox-gui/data/cluster_config.json` | Estate topology. |
| `/opt/openvox-gui/data/maintenance.flag` | Present means the maintenance page is up. |
| `/opt/openvox-gui/data/maintenance.json` | Message, ETA, who turned maintenance on. |
| `/opt/openvox-gui/etc/installer-ip-allowlist.txt` | Optional CIDR list for the agent install URL. |
| `/opt/openvox-gui/etc/allowed-environments.txt` | Optional r10k environment allow-list. |
| `/etc/sudoers.d/openvox-gui-users` | Commands the service user may run. See [SUDOERS.md](../SECURITY.md#service-user). |

## Related pages

- [INSTALL.md](../INSTALL.md) — how these values get chosen the first time
- [CLI.md](CLI.md) — `ovox` config, which is per user, not per console
- [SCRIPTS.md](SCRIPTS.md) — scripts that read `.env`
