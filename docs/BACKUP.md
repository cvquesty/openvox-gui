# OpenVox GUI Backup & Restore

Status: shipped in **3.15.0** (Settings → Backup, `/api/v1/backups`,
`ovox backup` / `ovox restore`, nightly timer). A draft label `3.15.0-a.1`
was never tagged and is not a release. On `main` (**3.15.1-dev**), the
backup and fleet-health units wait for `/health` before they run, and the
fleet-health report uses HTTPS when the GUI listener has TLS.

Tier 1 (GUI archive, API, `ovox backup` / `ovox restore`, Settings → Backup,
nightly timer) is implemented. Tier 2 collects local role files and records
remote nodes. Remote Bolt execution stays scaffolded until a live cluster and
inventory are available; the manifest field `estate.status` is `scaffolded`.

Encryption is the age v1 scrypt (passphrase) recipient, so `age -d` opens an
`.ovbk` archive. The `age` binary is not required on the host.

## Goals

- An admin can `ovox login`, run one command, and get a complete, encrypted,
  versioned backup of OpenVox GUI and its config.
- Restore brings a dead console back to a usable state after a catastrophic failure.
- Everything is scriptable (`--json`, real exit codes) and automatable (systemd timer).
- Tier 2 extends the same mechanism to the whole OpenVox estate (AIO or clustered).
  A restored estate must be usable even if PuppetDB history is lost.

## Decisions (locked)

| Topic | Decision |
|-------|----------|
| Encryption | Always on. Passphrase in `config/backup.conf` (0600, service user). Never inside the archive. |
| Storage | Local disk only. Retention: last 5. |
| App DB | Included: SQLite online `.backup` (AIO) or `pg_dump --format=custom --schema=public` of `openvox_gui` (clustered). |
| PuppetDB | Rebuildable. No `puppetdb` dump. Node data refills as agents check in. CA + certs are kept. |
| Bolt creds | `id_bolt` and `.bolt_token` included (archive is encrypted). |
| TLS keys | GUI TLS key and Puppet client key included. |
| `config/.credentials` | Excluded (installer tells admins to delete it). |
| Version | Shipped in **3.15.0**. The health wait before the timer is **3.15.1-dev**. |

## Architecture

One backend backup service. `ovox backup` and **Settings → Backup** are thin clients
of the same API, so the CLI and UI cannot drift.

```text
ovox backup ...  ─┐
                  ├─► FastAPI /api/v1/backups ─► backup service ─► collectors
Settings → Backup ┘                                   │              ├─ gui (Tier 1)
                                                      │              └─ estate (Tier 2, Bolt)
                                                      ▼
                                   /opt/openvox-gui/data/backups/system/<id>.ovbk
```

`data/backups/` already exists (infra tuning). This feature uses its own
subdirectory `data/backups/system/` so the two never collide.

## Archive format

`<UTC timestamp>-<scope>-<host>.ovbk` = encrypted (age, passphrase mode) `tar.zst`.

```text
manifest.json
db/openvox_gui.sqlite | db/openvox_gui.pgdump
files/<absolute path mirrored>...
```

`manifest.json`: format version, GUI `VERSION`, alembic revision, scope
(`gui`|`estate`), mode (`single`|`clustered`), hostname, created_at (UTC),
created_by, label, a sha256 + mode + owner for every entry, and `warnings`.

A path that exists but cannot be read is still a successful backup. Install
and update set OpenVox unit files to mode 0644 and add the GUI service user
to the `bolt` group when that group exists, so those paths are readable
after the next deploy and service restart.

Root-only allowlisted paths are read through
`scripts/backup-root-helper.py` (`sudo -n`, mode `0750`, `root:root`). The
service user cannot read that file. `BackupService` decides whether a path
is allowlisted in-process (`backend/app/services/backup_allowlist.py`) and
does not import the helper. The helper enforces the same allowlist on its
own. The allowlist is the Tier 1/2 trees: Let's Encrypt `live/` and `archive/`,
`/etc/puppetlabs/{bolt,puppet,puppetserver,puppetdb,r10k}/`,
`/etc/systemd/system/openvox*`, and `openvox*` files in nginx/httpd
`conf.d`. A `live/<host>/` symlink is followed only when it points at a
regular file in `archive/<host>/`, and the archive stores that file (not
the symlink) so restore does not replace the symlink. The helper rejects
`..`, `backup.conf`, `.credentials`, and every other path. File bytes and
the backup passphrase stay on stdin/stdout. If the helper is not installed
or `sudo -n` fails, the path is skipped and listed in `warnings` on the
manifest and on the create result. Restore uses the same helper when a
direct write is denied; if the helper is unavailable, restore stops with
`BackupError` and does not write that path.

## Tier 1 inventory (GUI)

Paths from `install.sh` and `backend/app/config.py` on `main`.

| Path | Notes |
|------|-------|
| `/opt/openvox-gui/config/.env` | `OPENVOX_GUI_SECRET_KEY`, `OPENVOX_GUI_DATABASE_URL`, SSL paths, all settings |
| `/opt/openvox-gui/data/openvox_gui.db` | AIO default DB; taken via SQLite `.backup`, never a file copy |
| Postgres `openvox_gui` | Clustered; `pg_dump` of schema `public` from the shared DB, run on the console that makes the backup |
| `/opt/openvox-gui/data/cluster_config.json` | Topology, VIPs (lives in `data/`, not `config/`) |
| `/opt/openvox-gui/data/reports/`, `data/host_metrics/` | App data |
| systemd: `openvox-gui.service`, fleet-health and repo-sync `.service`/`.timer` | Plus `openvox-pkgs-webserver.conf` |
| `/etc/puppetlabs/bolt/` | `inventory.yaml`, `bolt-project.yaml`, `openvox-gui-estate.yaml`, `modules/openvox_enc`, `id_bolt`, `.bolt_token` |
| GUI TLS cert/key | `ssl_cert_path`/`ssl_key_path` from `.env`; `/etc/letsencrypt/live/<host>` symlinks are stored as the `archive/<host>` files they point at |
| Puppet client cert/key | `/etc/puppetlabs/puppet/ssl/{certs,private_keys}/localhost.pem` (default) |

**Excluded:** `config/backup.conf` (passphrase), `config/.credentials`, the package
mirror (rebuildable, large), `venv/`, `frontend/dist/`, `logs/`, `data/maintenance.*`,
`data/backups/`.

## Tier 2 inventory (estate, ships second)

`ovox backup create --scope estate` runs a Bolt plan per role from
`cluster_config.json` (or localhost on AIO). Each node encrypts before transfer.

| Role | Collected |
|------|-----------|
| CA | `puppetserver ca` dir (crown jewels: CA key, signed certs, CRL, inventory) |
| Server / compilers | `puppet.conf`, `auth.conf`, `hiera.yaml`, `custom_trusted_oid_mapping.yaml`, r10k config, puppetserver conf.d |
| PuppetDB | Config only (`puppetdb` data is rebuildable) |
| Code | Control repo git ref per environment only (restored by r10k) |

Restore order: CA → databases → servers/compilers → GUI.

## PostgreSQL dumps (clustered and Postgres-backed installs)

SQLite installs use the SQLite online backup API and need nothing extra.

When `OPENVOX_GUI_DATABASE_URL` is PostgreSQL, the console that serves the
create runs `pg_dump` against the shared `openvox_gui` database. That console
needs the PostgreSQL client tools, at least as new as the server major
(`pg_dump` refuses to dump a newer server).

- `install.sh`, `scripts/update_local.sh`, and `scripts/deploy.sh` run
  `scripts/ensure-pg-client.sh`. It reads the URL from `config/.env`, asks
  the server for its major version, and installs `postgresql-client-<N>`
  (apt) or `postgresql<N>` / the `postgresql:<N>` module stream (dnf). If the
  configured repositories do not have that version, it prints a warning and
  the install continues; add the PGDG repository and re-run it:
  `sudo /opt/openvox-gui/scripts/ensure-pg-client.sh`. `--check` reports
  without installing.
- **EL10 (RHEL 10 and rebuilds).** EL10 has no DNF modules, and AppStream
  ships the PostgreSQL 16 client, so a PostgreSQL 17 server needs the PGDG
  repository. Install it and the client (which lands in `/usr/pgsql-17/bin`,
  where the backup already looks):
  ```bash
  sudo dnf -y install "https://download.postgresql.org/pub/repos/yum/reporpms/EL-$(rpm -E %rhel)-$(uname -m)/pgdg-redhat-repo-latest.noarch.rpm"
  sudo dnf -y install postgresql17
  sudo /opt/openvox-gui/scripts/ensure-pg-client.sh --check
  ```
  Repeat on every console in the cluster. Networks that block outside
  repositories need an internal PGDG mirror instead.
- The backup looks for the newest working client in
  `/usr/lib/postgresql/*/bin` (Debian/Ubuntu), `/usr/pgsql-*/bin` (PGDG
  RPMs), and `PATH`. `OPENVOX_GUI_PG_BINDIR` adds a directory. On
  Debian/Ubuntu `/usr/bin/pg_dump` is a wrapper from `postgresql-client-common`
  that exits non-zero until a `postgresql-client-<N>` package is installed;
  that wrapper alone counts as "not installed".
- Before running, a preflight reads the server version. A missing or older
  client fails with a message such as
  `pg_dump not found on openvox.site-a.example.com; install the postgresql client package (version 17)`.
- Connection settings come from the URL through libpq environment variables:
  host, port, user, database, `sslmode` (or asyncpg `ssl=`), `sslrootcert`,
  `sslcert`, `sslkey`. The password is only ever in `PGPASSWORD` for the
  child process.
- Only schema `public` (the application tables and `alembic_version`) is
  dumped. Replication extensions such as Spock keep per-node catalogs in their
  own schema, owned by a superuser the `openvox_gui` role cannot read; a full
  database dump fails with `permission denied for schema …`, and those
  catalogs describe one Postgres node, not the GUI.
- A failed `pg_dump` returns its exit code, the last error lines of its
  stderr with any password or credential URL removed, and a hint (client too
  old, password, `pg_hba.conf`, permissions, SSL, reachability). The full
  scrubbed stderr is in the GUI journal (`journalctl -u openvox-gui`).

**No remote `pg_dump` fallback.** Running `pg_dump` on the database host
through Bolt was considered and not built. Bolt targets compilers and
consoles, not the ovdb Postgres hosts; it would have to hand the app password
to a remote command line, and the dump would need a second transfer back to
the console. Installing the client on each console keeps the password local
and the backup in one process.

## Clustered consoles behind a VIP

Each console keeps its archives in its own `data/backups/system/`. They are
not copied between consoles, because an archive holds the console's own
`.env`, TLS keys, systemd units, and Bolt files: it only restores correctly
on the console that made it. The database dump in it comes from the shared
`openvox_gui` database.

A load-balanced VIP can send the create to one console and the list to the
other. So the backup API works across the consoles listed under
`consoles` in `cluster_config.json` (Settings → Application → Cluster):

- `GET /api/v1/backups` returns this console's backups plus every peer's,
  with `node` on each row and a `nodes` list. A console that does not answer
  is listed with `ok: false` and its error; the UI shows a warning instead of
  silently dropping its backups.
- Inspect, verify, download, restore, and delete run on the owning console.
  The UI passes `?node=<console>`; without it (for example `ovox backup show
  <id>`), the console looks for the id locally and then on its peers.
- `PUT /api/v1/backups/policy` saves the retention policy on every console.
- `ovox backup prune --keep N` keeps the newest N on each console.
- Backup ids use the console FQDN, so `openvox.site-a…` and `openvox.site-b…`
  do not produce the same id when their nightly timers fire together.

Peer calls go to the base URL from `enc_api_urls` when it names the console,
else `https://<console>:<app_port>` (`http` when `OPENVOX_GUI_SSL_ENABLED` is
false). TLS is verified against the system trust store plus the Puppet CA.
They carry the caller's own session cookie or bearer token, which every
console accepts because clustered consoles share `OPENVOX_GUI_SECRET_KEY` and
the `openvox_gui` database. They add `X-OpenVox-Backup-Forwarded`, and a
console that receives it answers from its own disk only, so a request is
never forwarded twice. `node` must be one of the configured consoles.

A console finds its own entry in `consoles` by FQDN or a unique short host
name. If it is listed under another name (a service alias), set
`OPENVOX_GUI_CONSOLE_NAME=<that entry>` in its `config/.env`.

A single-host install has no peers and behaves as before.

## CLI

```text
ovox backup create [--scope gui|estate] [--label TEXT]
ovox backup list | show <id> | download <id> [--output PATH]
ovox backup verify <id|file>
ovox backup prune [--keep 5]
ovox restore <id|file> [--dry-run] [--yes]
```

All take `--json`. Exit codes: 0 ok, 1 failure, 2 verify failed, 3 version/mode mismatch.

## API (admin only, `/api/v1/backups`)

`POST /` create (scope, label) → job id · `GET /` list · `GET /{id}` manifest ·
`GET /{id}/download` · `POST /{id}/verify` · `POST /{id}/restore` (`dry_run`;
a real restore needs the confirm token issued by a dry run) · `DELETE /{id}` ·
`PUT /policy` (retention, schedule).

## Restore safety

1. Raise the maintenance flag (existing maintenance program).
2. Decrypt; wrong passphrase fails with no writes.
3. Verify every sha256; reject `../`, absolute paths, and symlinks.
4. Refuse a newer schema or the other mode (AIO vs clustered).
5. Take an automatic pre-restore backup of current state.
6. Write files, restore DB, run `alembic upgrade head`, restart, clear the flag.

**Clustered restore:** exactly one console holds the maintenance lock and performs
the restore against the shared `openvox_gui` DB; every other console stays stopped
until it finishes, then starts with the same `SECRET_KEY` and DSN.

**Verify test-decrypts:** `ovox backup verify` (and every scheduled create) decrypts
and checksums the archive, so a wrong or lost passphrase fails at backup time,
not during a disaster.

## Security

- Admin role only; restore and download require fresh re-auth; every call audited.
- Passphrase never stored in the app DB, archive, or logs. **Escrow it off the box**:
  if the host dies, the passphrase dies with it.
- Download over TLS only, archive already encrypted.
- No real backup content in tests, fixtures, or docs; obvious fakes only.

## Automation

```bash
ovox token generate --user backup --name "Nightly backup" --expires 0
```

Ship `openvox-gui-backup.service` + `.timer` (nightly), running
`ovox backup create --json && ovox backup prune --keep 5`.

### Start-up order and the health wait (3.15.1)

After a reboot the timers can fire while the GUI is still starting. systemd's
`After=openvox-gui.service` only orders against the *start job*, and the GUI is
a `Type=simple` service, so the unit counts as "active" a moment before uvicorn
is actually listening. Both `openvox-gui-backup.service` and
`openvox-gui-fleet-health.service` therefore now:

- order `After=` **and** pull in `Wants=openvox-gui.service` (not `Requires=`,
  so a GUI restart does not tear a running backup down), and
- run `scripts/wait_for_gui.py` as an `ExecStartPre=`, which polls the GUI health
  endpoint for a bounded time (default 300 s, every 3 s) and fails the unit with
  a clear message if the GUI never answers.

Nothing is hard-coded. Defaults live in `backend/app/bolt_key.py` and the
`Settings` class; override any of them in `config/.env`:

| Variable | Default | Meaning |
|----------|---------|---------|
| `OPENVOX_GUI_HEALTH_PROBE_URL` | (built from the parts below) | Full URL to probe |
| `OPENVOX_GUI_HEALTH_PROBE_SCHEME` | auto | `https` when `OPENVOX_GUI_SSL_ENABLED` is true, else `http` |
| `OPENVOX_GUI_HEALTH_PROBE_HOST` | `127.0.0.1` | Host to probe (not the bind address) |
| `OPENVOX_GUI_APP_PORT` | `4567` | Existing GUI port setting |
| `OPENVOX_GUI_HEALTH_PROBE_PATH` | `/health` | Path to probe |
| `OPENVOX_GUI_HEALTH_WAIT_TIMEOUT_S` | `300` | Give up after this many seconds |
| `OPENVOX_GUI_HEALTH_WAIT_INTERVAL_S` | `3` | Pause between probes |

## Required tests (review gate)

- Wrong passphrase: non-zero exit, no partial writes, state untouched.
- Tampered archive fails checksum.
- Newer schema or other-mode archive rejected.
- `../` paths or symlinks rejected.
- Retention keeps exactly the last 5.
- Passphrase never appears in the archive or logs.
- Backup, wipe, restore round trip on SQLite and Postgres in CI.

## What already shipped

Tier 1 (the service, the API, `ovox backup` / `ovox restore`, and Settings → Backup) shipped in **3.15.0**. The start-up wait in the section above shipped in **3.15.1-dev**. Tier 2 remote Bolt collection is still the scaffold described at the top of this page. There is no `3.15.0-a.1` release.
