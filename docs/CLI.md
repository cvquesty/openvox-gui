# ovox command reference

ovox is the command-line client. It calls the same API as the website. This page lists the commands that exist.

`ovox` is the command-line client for OpenVox GUI. It calls the same API as the website. If the website can do it and `ovox` has no command for it yet, use the website. This page lists the commands that exist in 3.15.0.

The short copy that ships next to the Python package is [ovox/README.md](https://github.com/cvquesty/openvox-gui/blob/v3.15.0/ovox/README.md). If the two ever disagree, trust this page and `ovox <command> --help`.

## Install

`install.sh` puts the program here:

```
/opt/openvox-gui/venv/bin/ovox
/usr/local/bin/ovox          # symlink
```

On a workstation, point it at a console:

```bash
pip install -e /path/to/openvox-gui/ovox
ovox login --url https://console.example.com:4567
```

`pip install -e '.[tui]'` also installs the Textual library. There is no `ovox tui` command yet. Installing the extra does not create one.

Version matches the GUI (`ovox --version` and the footer). Resolution order:

1. `OPENVOX_CLI_VERSION` or `OPENVOX_VERSION`
2. `/opt/openvox-gui/ovox/VERSION`
3. `ovox/VERSION` next to a source checkout
4. The version baked into the installed package

## Global options

These work in front of every command.

| Option | Environment | Meaning |
| --- | --- | --- |
| `--url`, `-u` | `OPENVOX_URL` | Base URL, for example `https://console.example.com:4567`. |
| `--token`, `-t` | `OPENVOX_TOKEN` | Bearer token. Skips the saved login. |
| `--output`, `-o` | `OPENVOX_OUTPUT` | `table` (default), `json`, `yaml`, or `csv`. |
| `--no-verify` |  | Do not check TLS. On the console itself the CLI normally uses the local CA at `/etc/puppetlabs/puppet/ssl/certs/ca.pem`. |
| `--version`, `-V` |  | Print the version and exit. |
| `--help` |  | Help for this command. |

Also read, not exposed as flags:

| Variable | Meaning |
| --- | --- |
| `OPENVOX_VERIFY_SSL` | `true` or `false`. Wins over the smart local-CA behavior. |
| `OPENVOX_TIMEOUT` | HTTP timeout in seconds. Default 30. |
| `OPENVOX_REAUTH` | Password for backup restore when you cannot type it. |
| `OPENVOX_GUI_ROOT` | Checkout root, so `ovox restore` of a local archive can import the backend. |
| `XDG_CONFIG_HOME` | Config directory parent. Default `~/.config`. |
| `XDG_DATA_HOME` | Data directory parent. Default `~/.local/share`. |

Files:

| Path | Mode | Contents |
| --- | --- | --- |
| `~/.config/ovox/config.yaml` | directory `0700` | `url`, `output`, `timeout`, `verify_ssl` |
| `~/.config/ovox/token` | `0600` | JWT from `ovox login` |

On the console, with no config file, the default URL is `https://localhost:4567`.

Most API errors exit **1**. `ovox --help` and a declined confirmation exit **0**.

## Sign in

```bash
ovox login admin --url https://console.example.com:4567
ovox whoami
ovox status
ovox logout
```

| Command | Arguments | Exit |
| --- | --- | --- |
| `login USERNAME` | `--password`, `-p` (prompted when omitted). Optional `--url`. | 1 on failure |
| `logout` | none | 0 |
| `whoami` | none | 1 if there is no token |
| `status` | none | 1 on API failure |

`login` stores the token. Scripts should pass a token using `OPENVOX_TOKEN` instead of a password on the command line, or pass the CLI token option (`--token`).

## nodes

```bash
ovox nodes list
ovox nodes list --status failed --environment production --limit 20
ovox nodes show web01.example.com --json
```

| Subcommand | Options |
| --- | --- |
| `list` | `--status`, `-s` report status (`failed`, `changed`, `unchanged`, …). `--environment`, `-e`. `--limit`, `-l` (default 50). `--json`, `-j`. |
| `show CERTNAME` | `--json`, `-j`. Exit 1 when the node is missing. |

There is no `--failed` flag and no `nodes facts`, `nodes run`, or `nodes purge`. Filter with `--status failed`. Run OpenVox and purge are on the node page in the website.

## certs

`ovox certs list` with no flags shows **pending** requests only, the same idea as `puppetserver ca list`.

```bash
ovox certs list
ovox certs list --all
ovox certs sign web01.example.com
ovox certs revoke old.example.com --clean
ovox certs pending
ovox certs trusted-facts --key pp_role
```

| Subcommand | Options |
| --- | --- |
| `list` | `--all`. `--status`, `-s` (`pending`, `signed`, `revoked`). `--json`, `-j`. |
| `sign CERTNAME` | none. Needs admin or operator. |
| `revoke CERTNAME` | `--clean` also runs a CA clean. |
| `pending` | `--json`, `-j`. Same as `list` without `--all`. |
| `trusted-facts` | `--certname`, `-c`. `--key`, `-k`. `--value`, `-v`. `--all`. `--summary`. `--json`, `-j`. |
| `trusted` | Hidden alias of `trusted-facts`. |

Certificate **audit** (CA versus OpenVoxDB) is **Infrastructure → Certificate Audit** and `GET /api/certificates/audit`. There is no `ovox certs audit`.

## pql

```bash
ovox pql 'nodes { latest_report_status = "failed" }'
ovox pql 'facts { name = "os" and value ~ "Rocky" }' --format markdown
```

| Option | Meaning |
| --- | --- |
| `QUERY` | One PQL string. Required. |
| `--format`, `-f` | `table` (default), `markdown`, `csv`, `json`, `raw`. |

The table view shows at most 8 columns and 100 rows. Use `csv` or `markdown` for the rest. Exit 1 on an API error. Needs a role that can run PQL (admin or operator).

## infra

```bash
ovox infra health
ovox infra health --component puppetdb
ovox infra recommend
ovox infra tune --server --dry-run
ovox infra settings show
ovox infra settings set server.jvm.heap 8g --dry-run
```

| Subcommand | Options |
| --- | --- |
| `health` | `--component`, `-c` (`puppetserver`, `puppetdb`, `all`). `--json`, `-j`. |
| `recommend` | `--server`. `--db` / `--puppetdb`. `--json`, `-j`. |
| `tune` | `--server`. `--db` / `--puppetdb`. `--dry-run`. `--json`, `-j`. |
| `set KEY VALUE` | Shortcut for `settings set`. `--dry-run`. `--yes`, `-y`. |
| `settings show` | `--server`. `--db` / `--puppetdb`. `--json`, `-j`. |
| `settings set KEY VALUE` | `--dry-run`. `--yes`, `-y`. |
| `maintenance …` | Same commands as top-level `ovox maintenance`. |

While **Settings → Cluster** is **clustered**, `tune` and `settings set` are refused. A local write would only touch the console. Change compiler and OpenVoxDB settings on those hosts. `settings show` can read remote files over Bolt. See [TUNING.md](CLI.md#infra).

## maintenance

Turns on the maintenance page and makes the API return 503, except for health and a few allowlisted paths. `deploy.sh` does this for you during an upgrade.

```bash
ovox maintenance status
ovox maintenance enable --message "Applying 3.15.0" --eta "20 minutes" --yes
ovox maintenance disable --yes
```

| Subcommand | Options |
| --- | --- |
| `status` | `--json`, `-j` |
| `enable` | `--message`, `-m`. `--eta`, `-e`. `--yes`, `-y` skips the prompt. `--json`, `-j`. |
| `disable` | `--yes`, `-y`. `--json`, `-j`. |
| `on` / `off` | Hidden aliases of enable and disable. |

Saying no to the prompt exits 0. The flag file is `/opt/openvox-gui/data/maintenance.flag`. See [maintenance/README.md](../UPDATE.md#maintenance-page).

## token

```bash
ovox token generate --user bolt --name "bolt inventory" --expires 0
ovox token list bolt
```

| Subcommand | Options |
| --- | --- |
| `generate` | `--user`, `-u` (required). `--name`, `-n`. `--expires`, `-e` days; omit or `0` for no expiry. `--role`, `-r` (default operator). Roles the API accepts: `admin`, `operator`, `viewer`, `bolt`, `bolt-inventory-readonly`, `service`. `--output`, `-o` file. For `--user bolt` the default file is `/etc/puppetlabs/bolt/.bolt_token`. `--json`, `-j`. |
| `list USERNAME` | `--json`, `-j`. Metadata only. The secret is not stored in a form this command can print. |

The raw token is printed once. `chmod 600` the file and `chown` it to the `bolt` user. Do not use `scripts/generate_bolt_token.py` — it prints a token and does not save it where the API will accept it.

## backup and restore

Encrypted archives. Admin only. Design and the passphrase file: [BACKUP.md](BACKUP.md).

```bash
ovox backup create --scope gui --label "before upgrade"
ovox backup list
ovox backup show <id>
ovox backup verify <id-or-path>
ovox backup prune --keep 5
ovox restore <id-or-.ovbk-path> --dry-run
ovox restore <id-or-.ovbk-path> --yes
```

| Command | Options |
| --- | --- |
| `backup create` | `--scope` `gui` (default) or `estate`. `--label`. `--json`. |
| `backup list` | `--json` |
| `backup show BACKUP_ID` | `--json` |
| `backup download BACKUP_ID` | `--output`. `--json`. |
| `backup verify ID_OR_PATH` | `--json` |
| `backup prune` | `--keep` (default 5). `--json`. |
| `restore TARGET` | `--dry-run`. `--yes`. `--json`. |

Sensitive calls ask for the account password, or read `OPENVOX_REAUTH`. Exit **2** when verify fails. Exit **3** when the archive version or deployment mode does not match this console.

A local `.ovbk` path is restored on this host by the backup service. An id is restored through the API, which forwards to the console that owns the file when you are clustered.

`openvox-gui-backup.timer` runs `ovox backup create` and `prune --keep 5` daily around 02:15.

### db-backup, db-restore, db-reseed

These are older, separate tools. They are not the encrypted backup above.

| Command | What it does |
| --- | --- |
| `db-backup` | `--out`, `-o` directory (default `/backup`). Copies `/opt/openvox-gui/data` and keeps 14 copies. Run on the GUI host as a user who can read that directory. |
| `db-restore PATH` | Stops `openvox-gui`, replaces `/opt/openvox-gui/data`, starts it, `chown puppet:puppet`. Asks first. Exit 0 if you decline. |
| `db-reseed` | `POST /api/enc/reseed`. Adds live-fleet certnames that are missing from the ENC. Does not delete anything. |

Prefer `ovox backup` / `ovox restore` for anything you might need on another console. `db-backup` is a plain directory copy of one host's data directory.

## vm

Infrastructure → Provisioning, from the shell. Same roles as the page (admin or operator; destroy is admin). Walkthrough: [PROVISIONING.md](PROVISIONING.md).

```bash
ovox vm connections
ovox vm inventory --datacenter DC1
ovox vm images
ovox vm presets
ovox vm build web01.example.com --ip 192.0.2.50 --netmask 24 \
  --gateway 192.0.2.1 --dns 192.0.2.10 --preset web --wait
ovox vm builds
ovox vm status <job-id> --wait
ovox vm machines --live
ovox vm power <job-id> shutdown
ovox vm destroy <job-id> --confirm web01.example.com
```

| Subcommand | Options |
| --- | --- |
| `connections` | `--json`, `-j` |
| `inventory` | `--datacenter`, `-d`. `--connection`, `-c`. `--json`, `-j`. |
| `images` | `--connection`, `-c`. `--json`, `-j`. |
| `presets` | `--json`, `-j` |
| `build HOSTNAME` | `--ip` (required). `--netmask` / `--prefix` (required). `--gateway`. `--dns` (repeat). `--search` (repeat). `--network`. `--nic` extra NIC, repeat, `NETWORK` or `NETWORK,IP/PREFIX`. `--template` / `--image`. `--datacenter`. `--compute`. `--resource-pool`. `--folder`. `--datastore`. `--datastore-cluster`. `--cpus`. `--memory` GB. `--disk` GB. `--connection`, `-c`. `--preset`. `--no-bootstrap`. `--no-sign`. `--bootstrap-profile`. `--enc-environment`. `--enc-group` id, repeat. `--notes`. `--preview`. `--wait`, `-w`. `--json`, `-j`. |
| `builds` | `--json`, `-j` |
| `status JOB_ID` | `--wait`, `-w`. `--json`, `-j`. |
| `cancel JOB_ID` | none |
| `machines` | `--live` asks vCenter for power state. `--json`, `-j`. |
| `power JOB_ID ACTION` | `on`, `off`, `shutdown`, `reboot`. |
| `snapshot JOB_ID NAME` | `--description` |
| `destroy JOB_ID` | `--confirm CERTNAME` (required). `--keep-openvoxdb`. `--keep-cert`. `--keep-enc`. Exit 1 if a step fails. |

`--preview` prints the cloud-init and the agent command and does not create a VM. Bad input exits **2**. A failed build that you `--wait` for exits **1**.

By default the GUI installs the agent and signs the CSR only after the per-build challenge matches. `--no-sign` leaves the CSR on **Infrastructure → Certificate Authority**.

## Commands that are not in ovox

People sometimes expect these because older notes listed them. They are website features, not CLI commands:

`deploy`, `bolt`, `facts`, `enc`, `logs`, `config`, `metrics`, `users`, `tui`, `certs audit`, `nodes run`.

Code deployment, OpenBolt, Hiera, and user admin are in the website. User admin on the host is also `scripts/manage_users.py` ([SCRIPTS.md](SCRIPTS.md)).

## Examples

Failed nodes, as JSON, from a laptop:

```bash
export OPENVOX_URL=https://console.example.com:4567
export OPENVOX_TOKEN=<placeholder>
ovox nodes list --status failed --output json
```

Maintenance around a change you are doing by hand:

```bash
ovox maintenance enable -m "Network change" -e "15 minutes" -y
# do the work
ovox maintenance disable -y
```
