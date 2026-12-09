# Script reference

Every executable the repository ships, and when a person should run it. Paths below are the **installed** copies under `/opt/openvox-gui` unless the script is only useful from a git checkout (the CI scripts).

If a script has `--help`, that text wins over this page when they disagree. Many operational scripts must run as **root**.

Conventions in the examples: `console.example.com` is the GUI host, `<placeholder>` stands in for a secret you type yourself, and nothing here belongs in git.

## Which script, in one screen

| You are about to… | Run |
| --- | --- |
| Install the product | [install.sh](#installsh) |
| Upgrade on the console, from a git clone | [scripts/update_local.sh](#scriptsupdate_localsh) |
| Upgrade from your laptop over SSH | [scripts/update_remote.sh](#scriptsupdate_remotesh) |
| The thing those two call | [scripts/deploy.sh](#scriptsdeploysh) |
| Create the Postgres app database | [scripts/bootstrap-openvox-gui-db.sh](#scriptsbootstrap-openvox-gui-dbsh) |
| Fix "pg_dump not found" | [scripts/ensure-pg-client.sh](#scriptsensure-pg-clientsh) |
| Check a clustered console | [scripts/cluster-preflight.sh](#scriptscluster-preflightsh) and [scripts/estate-health-check.sh](#scriptsestate-health-checksh) |
| Teach a compiler to use the ENC | [scripts/bootstrap-compiler-enc.sh](#scriptsbootstrap-compiler-encsh) |
| Prepare a compiler for r10k | [scripts/bootstrap-compiler.sh](#scriptsbootstrap-compilersh) |
| Deploy code (the GUI calls these) | [scripts/r10k-deploy.sh](#scriptsr10k-deploysh), [scripts/r10k-stage-activate.sh](#scriptsr10k-stage-activatesh) |
| Refresh the agent package mirror | [scripts/sync-openvox-repo.sh](#scriptssync-openvox-reposh) |
| Add or remove a local user | [scripts/manage_users.py](#scriptsmanage_userspy) |

Helpers the GUI runs over Bolt (`hiera-list-remote.py` and friends) are at the bottom. You rarely type them yourself.

---

## install.sh

**Purpose.** First-time install of OpenVox GUI, the `ovox` CLI, systemd units, optional OpenBolt, optional Postgres, and the agent package mirror.

**When.** A new host. Not an upgrade — use `update_local.sh` after the first install.

**Synopsis.** `sudo ./install.sh [-c install.conf] [-y]`

| Option | Meaning |
| --- | --- |
| `-c`, `--config FILE` | Answer file. See [CONFIGURATION.md](CONFIGURATION.md). |
| `-y`, `--yes` | Accept defaults. No questions. |
| `--uninstall` | Remove the install. Always asks you to type `y`, even after `-y`. |
| `-h`, `--help` | Help, then exit 0. |

**Environment.** Every `install.conf` key can also be exported in the environment. `sudo` drops them unless you use `sudo -E` or `-c`.

**Exit.** 1 if not root, if the answer file is missing, or if a step fails. Uninstall exits 0 when you decline the prompt.

**Safety.** Root. Creates users, writes systemd units, can open a firewall port, can create a Postgres role, can download packages. `--uninstall` deletes `INSTALL_DIR` (default `/opt/openvox-gui`), the `ovox` symlink, the two GUI unit files, and `openvox-gui-users*` sudoers. It does **not** remove the `bolt` user, `/opt/openvox-pkgs`, Postgres data, firewall rules, the puppetserver `/packages` mount, or the backup and repo-sync timers.

There is no `--keep-data` flag. Copy `/opt/openvox-gui/data` aside yourself if you need it.

```bash
cp install.conf.example install.conf
# edit install.conf — leave secrets empty and export them, or fill them only on the host
sudo ./install.sh -c install.conf
```

Full walkthrough: [INSTALL.md](../INSTALL.md).

---

## scripts/update_local.sh

**Purpose.** Upgrade an existing install from a git checkout on the console.

**When.** You already ran `install.sh`, you `git pull` in the clone, and you want that tree in `/opt/openvox-gui`.

**Synopsis.** `sudo ./scripts/update_local.sh [--skip-backup] [--force | --auto | --security]`

| Option | Meaning |
| --- | --- |
| `--skip-backup` | Do not copy the old tree under `/backup` first. |
| `--force` | Continue even when the version check would stop you. |
| `--auto` | Same as `--force`, and keep backups. |
| `--security` | Same as `--force`. |
| `-h`, `--help` | Help. |

An unknown flag exits 1.

**Environment.** Reads `/opt/openvox-gui/config/.env` for `OPENVOX_GUI_APP_PORT` and `OPENVOX_GUI_APP_HOST` so the health check hits the right URL.

**Exit.** 1 if not root. Otherwise the exit code of `deploy.sh` and the post-steps.

**Safety.** Root. Stops and starts `openvox-gui`. Turns maintenance on and off. Overwrites the install tree except data you configured it to keep.

```bash
cd /opt/src/openvox-gui
git fetch origin --tags
git checkout v3.15.0          # production. Use main only to test a dev build.
sudo ./scripts/update_local.sh
```

---

## scripts/update_remote.sh

**Purpose.** From your workstation, rsync this repo to a console and run `deploy.sh` there.

**When.** You have SSH to the console and you do not want to pull git on the server.

**Synopsis.** `./scripts/update_remote.sh [--yes] [--host HOST] [--user USER] [--name NAME]`

| Option | Meaning |
| --- | --- |
| `--yes`, `-y`, `--unattended` | No prompts. |
| `--host HOST` | Console. A leftover positional argument is also treated as the host. |
| `--user USER` | SSH user. |
| `--name NAME` | Label in the log output. |
| `-h`, `--help` | Help. |

**Environment.** `OPENVOX_DEPLOY_HOST`, `OPENVOX_DEPLOY_USER`. With `--yes` and no host, exit 1.

**Exit.** Non-zero if SSH or the remote deploy fails (`set -e`).

**Safety.** Does not change the workstation except the rsync. The remote side is a root deploy. This script does **not** call `ovox maintenance` itself. `deploy.sh` raises the maintenance flag on the console. If you want a message on the page first: `ovox maintenance enable` before this, and `disable` after.

```bash
OPENVOX_DEPLOY_HOST=console.example.com OPENVOX_DEPLOY_USER=admin \
  ./scripts/update_remote.sh --yes
```

---

## scripts/deploy.sh

**Purpose.** Copy a checkout into `/opt/openvox-gui`, rebuild the venv and frontend, refresh units, sudoers, and the Bolt plugin, restart the service.

**When.** Called by `update_local.sh` and `update_remote.sh`. Run it yourself only when you already know those wrappers are the wrong shape.

**Synopsis.** `sudo ./scripts/deploy.sh [REPO_DIR]`

`REPO_DIR` defaults to the parent of `scripts/`.

**Flags.** None. There is no `--help`.

**Exit.** 1 if not root or paths are wrong. **78** when the data filesystem or `/opt` has under 2048 MB free.

**Safety.** Root. Enables maintenance, can snapshot data under `/backup/`, restarts `openvox-gui`. The trap clears maintenance when the script exits, including on failure — check the page if a shell was killed with `kill -9`.

```bash
sudo ./scripts/deploy.sh /opt/src/openvox-gui
```

---

## scripts/bootstrap-openvox-gui-db.sh

**Purpose.** Create the Postgres role `openvox_gui`, the database `openvox_gui`, the schema, and optionally a Spock mesh.

**When.** `OPENVOX_GUI_DB_BACKEND=postgresql` during install, or you are rebuilding the app database by hand. This is **not** the `puppetdb` database.

**Synopsis.**

```text
sudo ./scripts/bootstrap-openvox-gui-db.sh \
  --admin-dsn 'postgresql://postgres@db.example.com:5432/postgres' \
  --app-password "$OPENVOX_GUI_DB_APP_PASSWORD" \
  --write-env /opt/openvox-gui/config/.env
```

Pass the superuser password in the environment or a prompt, not on a shared shell history if you can avoid it. The DSN form the installer already documents is `postgresql://postgres:<placeholder>@db.example.com:5432/postgres`.

| Option | Meaning |
| --- | --- |
| `--admin-dsn` | Required. Superuser connection. |
| `--app-password` | Required. Password for the `openvox_gui` role. |
| `--app-user` | Role name. Default `openvox_gui`. |
| `--app-db` | Database name. Default `openvox_gui`. |
| `--hosts` | Extra Postgres hosts. |
| `--spock` | Build a Spock subscription mesh. |
| `--repl-user`, `--repl-password` | Replication role for Spock. |
| `--write-env FILE` | Write `OPENVOX_GUI_DATABASE_URL` into this `.env`. |
| `--install-dir` | Where the venv lives, for schema setup. |
| `--skip-schema` | Create the database and stop before SQLAlchemy. |
| `-h`, `--help` | Prints the header. Exit **64**. |

**Exit.** 64 on bad arguments. 1 on failure (`die`).

**Safety.** Superuser. Creates roles and databases. Do not point it at the `puppetdb` database.

---

## scripts/ensure-pg-client.sh

**Purpose.** Make sure `pg_dump` and `psql` exist and are at least as new as the server. Backups fail without this on a Postgres console.

**When.** Install and update run it. Run it yourself when Settings → Backup says `pg_dump not found`.

**Synopsis.** `sudo ./scripts/ensure-pg-client.sh [--env FILE] [--python PATH] [--major N] [--check]`

| Option | Meaning |
| --- | --- |
| `--env` | `.env` to read the database URL from. |
| `--python` | Interpreter used to parse the URL. |
| `--major` | Require this client major instead of detecting the server. |
| `--check` | Report only. Do not install packages. |
| `-h`, `--help` | Help. |

**Exit.** 0 when the client is fine, or when the GUI is on SQLite (nothing to do). 1 when the client is missing or too old. 2 on usage errors.

**Safety.** Without `--check`, it may install a `postgresql-client` package.

---

## scripts/ensure-puppetdb-spock.sh

**Purpose.** Grant `pg_replication_origin_*` to the replication role on the **puppetdb** database so Spock can apply on PostgreSQL 17.

**When.** Once per OpenVoxDB member, not on the GUI database. [CLUSTERED_SHARED_DB.txt](CLUSTERED_SHARED_DB.txt) has the order.

**Synopsis.** `sudo ./scripts/ensure-puppetdb-spock.sh [--role ROLE] [--db DB]`

| Option | Default |
| --- | --- |
| `--role` | `SPOCK_REPL_USER` |
| `--db` | `PUPPETDB_DB` |

**Exit.** 64 on an unknown argument. Otherwise the `psql` exit code (`sudo -u postgres`).

**Safety.** Root on the database host. Changes grants inside the named database.

---

## scripts/cluster-preflight.sh

**Purpose.** Read-only checks for a clustered console: no `/etc/hosts` pin on the OpenVoxDB VIP, node counts per A record, compiler serial sanity.

**When.** After install, and whenever the GUI node count disagrees with OpenVoxDB.

**Synopsis.** `sudo ./scripts/cluster-preflight.sh [--env FILE]`

| Option | Meaning |
| --- | --- |
| `--env` | `.env` path. `OPENVOX_GUI_ENV` overrides it. |
| `-h`, `--help` | Help. |

**Exit.** 0 pass, 1 if any check failed, 64 bad argument.

**Safety.** Read-only.

---

## scripts/estate-health-check.sh

**Purpose.** Wider clustered checklist. Runs `cluster-preflight.sh` and looks at the Bolt user, the ENC plugin, and related files.

**When.** After a new console joins the estate. See [ESTATE_HEALTH.md](ESTATE_HEALTH.md).

**Synopsis.** `sudo ./scripts/estate-health-check.sh`

**Flags.** None.

**Environment.** Sources `OPENVOX_GUI_ENV` or `/opt/openvox-gui/config/.env`.

**Exit.** 0 or 1.

**Safety.** Mostly reads. It may call `bolt inventory show`.

---

## scripts/bootstrap-compiler.sh

**Purpose.** One-time compiler prep: git, the r10k gem, an r10k config directory, and the Bolt tmpdir. Optionally chains to the ENC script.

**When.** A new compiler, before the first stage/activate. The script will not invent a control-repo URL. Copy a working `r10k.yaml` yourself.

**Synopsis.** `sudo ./scripts/bootstrap-compiler.sh [--yaml FILE] [--enc-api-base URL] [--enc-src PATH]`

**Exit.** 64 on an unknown argument. 1 if the AIO Ruby gem command is missing.

**Safety.** Root on the compiler. Installs a gem and creates directories.

From a console, once `bolt@` works:

```bash
sudo -u bolt bolt script run /opt/openvox-gui/scripts/bootstrap-compiler.sh \
  --targets compiler1.example.com --run-as root --no-tty \
  --project /etc/puppetlabs/bolt
```

---

## scripts/bootstrap-compiler-enc.sh

**Purpose.** Install `enc.py` on a compiler, write `/etc/sysconfig/openvox-enc`, drop in a puppetserver unit snippet, and set `external_nodes` in `puppet.conf`.

**When.** `CONFIGURE_ENC=auto` does this locally if puppetserver is on the same box. A dedicated console must push it to each compiler.

**Synopsis.**

```text
sudo ./scripts/bootstrap-compiler-enc.sh \
  --api-base https://console.example.com:4567 \
  [--enc-src PATH] [--enc-dest PATH] [--sysconfig PATH] \
  [--puppet-conf PATH] [--no-puppet-conf] [--restart] [--force]
```

| Option | Meaning |
| --- | --- |
| `--api-base` | GUI URL, or several separated by commas. Required in practice. |
| `--enc-src` | `enc.py` to copy. Default is the one next to this script. |
| `--enc-dest` | Default `/usr/local/bin/enc.py`. |
| `--sysconfig` | Default `/etc/sysconfig/openvox-enc`. |
| `--puppet-conf` | Default the usual `puppet.conf`. |
| `--no-puppet-conf` | Do not edit `puppet.conf`. |
| `--restart` | Restart puppetserver. |
| `--force` | Overwrite an existing script. |
| `-h`, `--help` | Help. |

**Safety.** Root. `--restart` interrupts compiles for a moment.

---

## scripts/enable-console-orchestration.sh

**Purpose.** Idempotent OpenBolt + `openvox_enc` + inventory on a dedicated console.

**When.** Bolt was skipped at install, or the console was rebuilt without it.

**Synopsis.** `sudo ./scripts/enable-console-orchestration.sh`

**Flags.** None.

**Exit.** 1 if not root or `bolt` is not on `PATH`.

**Safety.** Root. Creates the `bolt` user and SSH keys and rewrites Bolt project files via the helpers below.

---

## scripts/install-openvox-enc-plugin.sh

**Purpose.** Copy `bolt-plugin/` into the install dir and install the module at `/etc/puppetlabs/bolt/modules/openvox_enc`.

**When.** Install and deploy call it. Use `--check` when you only want a yes/no.

**Synopsis.** `sudo ./scripts/install-openvox-enc-plugin.sh [options]`

| Option | Meaning |
| --- | --- |
| `--repo-dir` | Checkout that contains `bolt-plugin/`. |
| `--install-dir` | GUI install directory. |
| `--bolt-dir` | Bolt project. Default `/etc/puppetlabs/bolt`. |
| `--require` | Exit 1 if the module cannot be installed. |
| `--stage-only` | Copy into the install dir and stop. |
| `--check` | Look, do not write. Exit 1 if it would fail. |
| `--skip-bolt-cli` | Do not care whether the `bolt` binary exists. |
| `-h`, `--help` | Help. |

**Safety.** Root for the module install. The module ends up `root:bolt`.

---

## scripts/fix-console-bolt-inventory.sh

**Purpose.** Replace `/etc/puppetlabs/bolt/inventory.yaml` with the dedicated-console ENC stanza.

**When.** Inventory was hand-edited into a corner. A timestamped backup is written first.

**Synopsis.** `sudo ./scripts/fix-console-bolt-inventory.sh`

**Flags.** None.

**Safety.** Root. Overwrites the inventory file.

---

## scripts/apply-singleton-bolt-layout.sh

**Purpose.** All-in-one inventory: local transport for this host, ENC plugin for the rest, plus `bolt-project.yaml`.

**When.** An all-in-one host whose Bolt project drifted.

**Synopsis.** `sudo ./scripts/apply-singleton-bolt-layout.sh`

**Flags.** None.

**Safety.** Root. Overwrites Bolt project files.

---

## scripts/seed-bolt-known-hosts.sh

**Purpose.** `ssh-keyscan` the fleet into `/home/bolt/.ssh/known_hosts`.

**When.** Orchestration fails on host-key verification after new nodes join.

**Synopsis.** `sudo ./scripts/seed-bolt-known-hosts.sh`

**Flags.** None.

**Environment.** Sources the GUI `.env` so it can query OpenVoxDB with the agent certificate.

**Exit.** 1 if the `bolt` user does not exist.

**Safety.** Root. Appends to `known_hosts`. Review the file if a node was rebuilt and the key changed; an old line will still be there.

---

## scripts/ensure-sudoers.sh

**Purpose.** Write `/etc/sudoers.d/openvox-gui-users` and check it with `visudo -cf`. The previous file is backed up.

**When.** Install and deploy. Run it after you intentionally changed the policy in git.

**Synopsis.** `sudo ./scripts/ensure-sudoers.sh`

**Flags.** None.

**Environment.** Required: `SERVICE_USER`, `INSTALL_DIR`, `PUPPET_SERVER_HOST`.

**Exit.** 1 if those are missing or `visudo` rejects the file. A rejected file is not installed.

**Safety.** Root. One sudoers drop-in, not the whole sudoers file. Policy: [SUDOERS.md](SUDOERS.md).

---

## scripts/r10k-deploy.sh

**Purpose.** Run r10k with a root login environment and a short argument allow-list, so the service user can deploy through sudo.

**When.** The GUI calls this for **Deploy now** on an all-in-one host. On a clustered console the deploy runs on the compilers instead.

**Synopsis.** `sudo /opt/openvox-gui/scripts/r10k-deploy.sh [environment] [-pv]`

**Exit.** 64 on arguments it will not pass through. Otherwise r10k's exit code.

**Safety.** Root. This really deploys code into the live codedir.

---

## scripts/r10k-stage-activate.sh

**Purpose.** `stage` runs r10k into a staging codedir. `activate` promotes that tree to the live codedir so compilers flip together.

**When.** **Code Deployment → Stage**, then **Activate**, on a clustered estate. The GUI uploads this script over Bolt.

**Synopsis.**

```text
sudo ./scripts/r10k-stage-activate.sh stage [environment] [-pv]
sudo ./scripts/r10k-stage-activate.sh activate [environment]
```

**Environment.**

| Variable | Meaning |
| --- | --- |
| `OPENVOX_STAGING_CODEDIR` | Where stage writes. |
| `OPENVOX_LIVE_CODEDIR` | Where activate promotes to. |
| `OPENVOX_R10K_YAML` | r10k config. |
| `OPENVOX_R10K_BIN` | r10k binary. |
| `OPENVOX_STAGE_LOG` | Log file. |

**Exit.** 127 if r10k is missing. 64 on bad arguments.

**Safety.** Root on the **compiler**. Moves code directories.

---

## scripts/sync-openvox-repo.sh

**Purpose.** Mirror Vox Pupuli yum, apt, and download trees into `PKG_REPO_DIR`, and render `install.bash` / `install.ps1`.

**When.** Nightly via `openvox-repo-sync.timer` (02:30, up to 30 minutes of jitter). Also **Infrastructure → Agent Install → Sync**.

**Synopsis.** `sudo ./scripts/sync-openvox-repo.sh [options]`

| Option | Meaning |
| --- | --- |
| `--platforms` | For example `yum,apt`. |
| `--versions` | OpenVox major versions to mirror. |
| `--el-releases`, `--debian-releases`, `--ubuntu-releases` | Distro releases. |
| `--arches` | Architectures. |
| `--yum-families` | yum family filter. |
| `--amazon-releases`, `--fedora-releases`, `--sles-releases`, `--fips-releases` | More families. |
| `--from-config` | Use the selections file the GUI wrote. |
| `--dry-run` | Print the plan. |
| `--quiet` | Less log noise. The timer uses this. |
| `--status` | Print mirror status and exit. |
| `-h`, `--help` | Help. |

**Environment.** `PKG_REPO_DIR` (default `/opt/openvox-pkgs`), `PKG_REPO_OWNER`, `PKG_REPO_LOG`, `YUM_BASE`, `APT_BASE`, `DOWNLOADS_BASE`, `RSYNC_*`. Proxy values are loaded from `/opt/openvox-gui/config/.env`.

**Exit.** 0 success, including a partial mirror that kept going. 1 failure. 2 the lock is already held. 3 bad arguments.

**Safety.** Root. Can download many gigabytes and **delete** distro trees you unchecked. That prune is intentional so a mirror cannot fill the disk. Read [INSTALLER.md](INSTALLER.md) before changing selections.

```bash
sudo ./scripts/sync-openvox-repo.sh --from-config --quiet
```

---

## scripts/ca-reject-csr.sh

**Purpose.** Delete one pending CSR, or fall through to `puppetserver ca clean`.

**When.** The certificate API calls this. You can run it for a single stuck request.

**Synopsis.** `sudo ./scripts/ca-reject-csr.sh CERTNAME`

**Exit.** 2 if the certname is not a safe name. 3 if the path is refused. 4 if there is no CSR and no CA CLI. 0 if the PEM was removed. Otherwise the exit code of `puppetserver ca clean`.

**Safety.** Destructive for that one pending request. It will not accept `..` or a path.

---

## scripts/manage_users.py

**Purpose.** Create, list, and delete local GUI users in the application database, without the website.

**When.** You are locked out, or you are seeding accounts from a shell. The docstring mentions SQLite; the script imports the backend, so it uses whatever `OPENVOX_GUI_DATABASE_URL` points at.

**Synopsis.**

```text
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py \
  add USER [--role admin|operator|certops|viewer]
sudo .../manage_users.py list
sudo .../manage_users.py passwd USER
sudo .../manage_users.py remove USER
```

`add` defaults the role to `viewer`. Passwords are prompted, not taken as flags.

**Exit.** 1 if the passwords do not match, the user is missing, or creation fails.

**Safety.** Root (it needs the database and the secret key). `remove` deletes the account.

---

## scripts/enc.py

**Purpose.** External node classifier. OpenVox Server runs it once per catalog and expects YAML on stdout.

**When.** Installed on **compilers** at `/usr/local/bin/enc.py` by `bootstrap-compiler-enc.sh`. The copy under `/opt/openvox-gui/scripts/` is the source. Do not point a compiler at the console's path over NFS and hope; install it locally.

**Synopsis.** `enc.py CERTNAME`

**Environment.**

| Variable | Meaning |
| --- | --- |
| `OPENVOX_GUI_API_BASE` | One URL, or several separated by commas. First HTTP 200 wins. Default `https://localhost:4567`. Set it in `/etc/sysconfig/openvox-enc` so puppetserver sees it. |
| `OPENVOX_GUI_ENC_CA` | CA file used to verify the GUI. |
| `OPENVOX_GUI_ENC_TLS_VERIFY` | Default on. `0`, `false`, or `off` skips verification. |

**Exit.** 1 if you forget the certname. If every GUI URL fails, the script still prints an empty `production` classification and exits 0, so compiles continue. Check puppetserver logs when nodes land in the wrong environment.

**Safety.** Read-only against the GUI. A wrong `OPENVOX_GUI_API_BASE` classifies every node as empty production.

---

## scripts/wait_for_gui.py

**Purpose.** Poll the GUI health URL until it answers, or until the timeout.

**When.** `ExecStartPre` of `openvox-gui-backup.service` and `openvox-gui-fleet-health.service`. The GUI unit is `Type=simple`, so systemd marks it started before port 4567 is open. Without this wait, a reboot makes those jobs fail immediately.

**Synopsis.** `python3 /opt/openvox-gui/scripts/wait_for_gui.py`

**Environment.** `OPENVOX_GUI_HEALTH_PROBE_URL` (full URL, wins), otherwise scheme, host, `OPENVOX_GUI_APP_PORT`, and path. Scheme is `https` when `OPENVOX_GUI_SSL_ENABLED=true` unless `OPENVOX_GUI_HEALTH_PROBE_SCHEME` says otherwise. Loopback TLS is not verified. Timeout default 300 seconds, interval 3 seconds. See [CONFIGURATION.md](CONFIGURATION.md).

**Exit.** 0 when `/health` returns success. Non-zero with a message when the wait runs out.

**Safety.** Read-only. Installed by `install.sh`, `deploy.sh`, and `update_local.sh`. A console upgraded without those copies will fail the units at `ExecStartPre`.

## scripts/backup-root-helper.py

**Purpose.** Read and write a fixed allowlist of root-owned paths (Let's Encrypt, Bolt, puppet, systemd unit drop-ins) during backup and restore.

**When.** The backup service runs `sudo -n` this file. You should not call it to browse the disk.

**Synopsis.**

```text
backup-root-helper.py read PATH
backup-root-helper.py list PATH
backup-root-helper.py write PATH MODE OWNER
```

File bytes travel on stdout (`read`) or stdin (`write`). Do not pass a passphrase or a file body as an argument.

**Exit.** 0 ok. 2 denied. 3 not found. 4 the path is a directory (`read` should have been `list`). 64 usage.

**Safety.** Refuses to run as root unless the script itself is root-owned, not a symlink, and not writable by others. `backup.conf` and `.credentials` are denied. The service user cannot read this file; that is intentional.

---

## scripts/generate_fleet_health_report.py

**Purpose.** One-page fleet health PDF. The Monday 08:00 timer (`America/New_York`) runs it with `--live`.

**When.** The timer, or you want a PDF now.

**Synopsis.** `sudo -u puppet /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/generate_fleet_health_report.py --live`

| Option | Meaning |
| --- | --- |
| `--output`, `-o` | PDF path. |
| `--live` | Fetch from this host's GUI. Fails if the fetch fails. It will not invent numbers. |
| `--data-file` | JSON snapshot the GUI already wrote. Prefer this over `--live` when you have one. |
| `--base-url` | URL for `--live`. Default `http://127.0.0.1:<port>`. |
| `--source-label` | Label on the PDF. Default this host's name. |
| `--email` | Recipients. Falls back to `OPENVOX_GUI_FLEET_HEALTH_REPORT_EMAILS`. |
| `--from-email` | `From:` address. |

**Safety.** Read-only against the API. `--email` sends mail if the host can.

---

## scripts/generate_bolt_token.py

**Purpose.** Prints a random token and tells you where a token file would go.

**When.** Almost never. It does **not** insert the token into the GUI, so OpenBolt will reject it. The note at the end of the script says so. Use `ovox token generate` ([CLI.md](CLI.md)).

**Synopsis.** `python3 scripts/generate_bolt_token.py --username USER --name NAME [--expires never|30d|90d|1y]`

**Safety.** Harmless to the database, misleading if you trust the banner. Do not treat the printed value as a working credential.

---

## scripts/pick_ca_server.py

**Purpose.** Print the CA hostname that should be baked into `install.bash`. Refuses to print a name that looks like a compiler.

**When.** `install.sh`, `update_local.sh`, and `deploy.sh` call it. You can run it to see what they would pick.

**Synopsis.** `python3 scripts/pick_ca_server.py [--explicit HOST] [--compile HOST] [--cluster-config FILE] [--env-file FILE]`

**Exit.** 0. Prints nothing if it cannot pick a safe name.

**Safety.** Read-only.

---

## Remote helpers (Bolt runs these on other hosts)

The GUI ships these and runs them with `bolt script run`. They print JSON on stdout. Run one by hand only when you are debugging a compiler.

| Script | Arguments | What it prints |
| --- | --- | --- |
| `list-environments-remote.py` | none | Environment directory names under `/etc/puppetlabs/code/environments` |
| `list-classes-remote.py` | `[environment]` default `production` | Class names found in that environment |
| `hiera-list-remote.py` | none | `hiera.yaml` and data files, 512 KiB max per file |
| `read-logs-remote.py` | `SOURCE [--lines N] [--since SPEC] [--grep TEXT]` | Log lines. `SOURCE` is `openvox-ca`, `openvox-compiler`, `puppetserver`, `puppetdb`, `openvox-gui`, `puppet`, or `syslog`. `--lines` is clamped to 1–5000, default 200. |

**Safety.** Read-only. They do not deploy code.

---

## Release and CI scripts

These belong on a developer checkout, not on a production console. They do not take a hostname.

### scripts/bump-version.sh

Propagates the root `VERSION` file to the frontend, ovox, and doc headers.

```text
./scripts/bump-version.sh next | --next | --promote <pre-release> | <new-version>
```

**Exit.** 1 if the version is not strictly newer than `origin/main` or the tag already exists.

**Safety.** Rewrites tracked files. Pull requests do not bump `VERSION`. Maintainers do that on `main`.

### scripts/dev_version.py

The arithmetic behind the bump script and the CI guard.

```text
python3 scripts/dev_version.py guard [--repo PATH] [--remote NAME]
python3 scripts/dev_version.py next [--repo PATH] [--remote NAME]
python3 scripts/dev_version.py assert-writable --version VER [--repo PATH] [--remote NAME]
python3 scripts/dev_version.py compare LEFT RIGHT
```

`compare` prints `-1`, `0`, or `1`.

### scripts/ci-quality.sh

Checks VERSION lockstep, the README badge, the word `gamma`, the version guard, and a scan for internal URLs.

**Flags.** None. Exit 1 on any failure.

### scripts/ci-version-guard.sh

Runs `python3 scripts/dev_version.py guard`. Optional `OPENVOX_REPO_ROOT`.

### scripts/ci-pip-audit.sh

| Option | Meaning |
| --- | --- |
| `--keep-venv` | Leave the temporary virtualenv. |
| `-h`, `--help` | Help. |

**Environment.** `PYTHON`. Exit 2 on an unknown option.

### scripts/ci-install-test.sh

Container install smoke test.

**Synopsis.** `./scripts/ci-install-test.sh IMAGE SSL` where `SSL` is `true` or `false`. No `--help`.

**Environment.** `CONTAINER_ENGINE` (`docker` or `podman`).

**Safety.** Pulls an image and runs `install.sh` inside it. Do not point it at a production host; it has no host argument because it is a container test.

### scripts/secret-scan.sh

| Option | Meaning |
| --- | --- |
| `--install` | Download the pinned gitleaks. |
| `--since REF` | Scan commits since that ref. |
| `-h`, `--help` | Help. |

**Exit.** gitleaks' code. 1 when the scan fails or finds a secret.

```bash
./scripts/secret-scan.sh --since origin/main
```

### scripts/run-ci-local.sh

Runs quality, secret scan, ruff, pytest, frontend tests, `tests/shell/run.sh`, and the Bolt plugin tests.

**Flags.** None. **Environment.** `PYTHON`.

This is the closest thing to "what GitHub will say." Map: [TESTING.md](TESTING.md).

---

## Agent bootstrap scripts

### packages/install.bash

**Purpose.** Install `openvox-agent` from the local mirror and write `puppet.conf`.

**When.** Piped from the console, usually from the one-liner on **Infrastructure → Agent Install**. The server fills in `__OPENVOX_*` placeholders when it serves the file.

**Synopsis.** `sudo bash install.bash [options] [section:setting=value …]`

| Option | Environment | Meaning |
| --- | --- | --- |
| `--server` | `PUPPET_SERVER` | Compiler the agent should use. |
| `--ca-server` | `CA_SERVER` | CA. On a clustered estate this is the CA VIP, not the compiler. |
| `--pkg-repo-url` | `PKG_REPO_URL` | Mirror base URL. |
| `--version` | `OPENVOX_VERSION` | `8` or `9`. |
| `--puppet-service-ensure` | | `running` or `stopped`. |
| `--puppet-service-enable` | | Whether the service is enabled. |

Trailing `main:`, `server:`, `custom_attributes:`, and `extension_requests:` arguments are written into the agent config the same way the classic Puppet installer did.

**Safety.** Root on the **agent**. Installs packages and points the node at your CA.

```bash
curl -fsS "https://console.example.com:4567/packages/install.bash" | sudo bash -s -- \
  --server compilers.example.com \
  --ca-server ca.example.com \
  --pkg-repo-url "https://console.example.com:4567/packages"
```

### packages/install.ps1

Windows agent. Parameters: `-Server`, `-CaServer`, `-PkgRepoUrl`, `-OpenVoxVersion`, `-InstallDir`, account parameters, `-EnableLongPaths`, `-PuppetServiceEnsure`, `-PuppetServiceEnable`, plus the same `section:setting=value` leftovers.

**Safety.** Run from an elevated PowerShell. Installs an MSI and imports the CA into the machine store.

---

## tests/shell and the plugin test runner

Not for production.

| Script | What it does |
| --- | --- |
| `tests/shell/run.sh` | `bash -n` on shell scripts, `--help` smoke, a few version checks. |
| `tests/shell/test_*.sh` | Focused regressions (installer health URL, service user, Bolt plugin, CA host rendering, pg client, backup helper, version guard). |
| `bolt-plugin/bin/run-tests` | Ruby tests for `openvox_enc`. `--ruby PATH`, `-h`. |

`./scripts/run-ci-local.sh` runs the suite that matters.

---

## maintenance/ (no shell scripts)

| File | Role |
| --- | --- |
| `maintenance/README.md` | How the flag and the Apache snippet work |
| `maintenance/maintenance-formal.html` | Static 503 page, light look |
| `maintenance/maintenance-casual.html` | Static 503 page, the other look |
| `maintenance/apache-maintenance.conf` | Sample virtual host |

The flag the snippet checks is `/opt/openvox-gui/data/maintenance.flag`. Prefer `ovox maintenance enable` so the JSON message is written too.
