# Backup and restore

Encrypted archives from Settings or ovox. Where the passphrase lives, what is included, and how restore refuses a bad archive.

Backup and restore shipped in stable **3.15.0**. The website page is **Settings → Backup**. The commands are `ovox backup` and `ovox restore`. They call the same API, so they cannot drift apart. You need the **admin** role.

![Backup flow](images/backup-flow.svg)

Take one before an upgrade, and let the nightly timer take the rest.

```bash
ovox backup create --scope gui --label "before upgrade"
ovox backup list
ovox backup verify <id>
```

## The passphrase

Encryption is always on. The passphrase sits in `/opt/openvox-gui/config/backup.conf`, mode `0600`, owned by the service user. It is not inside the archive, not in the application database, and not in the logs.

Copy that passphrase somewhere that is not this disk. If the disk dies, the archives on that disk are not your only copies, and the passphrase has to exist for the copies you stored elsewhere. `ovox backup verify` decrypts and checks checksums, so a wrong or lost passphrase fails at backup time instead of during a disaster.

## What is in a GUI archive

An archive is an encrypted, zstd-compressed tar. The name ends in `.ovbk`. It holds:

- `/opt/openvox-gui/config/.env` (the secret key, the database URL, the rest of the settings)
- The application database: a SQLite online backup, or a `pg_dump` of schema `public` in database `openvox_gui`
- `data/cluster_config.json`, reports, and host metrics
- The systemd units for the GUI, the fleet-health timer, and the repo-sync timer
- `/etc/puppetlabs/bolt/`, including `id_bolt` and `.bolt_token`
- The GUI TLS key, if you set one, and the agent client key

It does **not** hold `backup.conf` (the passphrase), `.credentials`, the package mirror, the virtualenv, the built frontend, logs, or the `puppetdb` database. OpenVoxDB refills as agents check in. The CA on an all-in-one host is a different story: use an estate-scoped backup when you need the CA keys, and know that remote collection is still a scaffold. `ovox backup create --scope estate` records the intent. Treat Tier 1 (the GUI archive) as the one that is finished.

Root-only paths that are on an allowlist (Let's Encrypt live certs, Bolt, puppet, unit drop-ins) are read through `scripts/backup-root-helper.py`. If sudo cannot run that helper, the path is skipped and named in the manifest warnings. The helper refuses to read `backup.conf` and `.credentials`.

## Postgres clients

SQLite installs need nothing extra. When the application database is PostgreSQL, the console that runs the backup runs `pg_dump` against `openvox_gui`. The client must be at least as new as the server. A Debian or Ubuntu host can have `/usr/bin/pg_dump` that is only a wrapper and still counts as "not installed."

```bash
sudo /opt/openvox-gui/scripts/ensure-pg-client.sh
sudo /opt/openvox-gui/scripts/ensure-pg-client.sh --check
```

Only schema `public` is dumped. Replication catalogs such as Spock live in their own schema and are not part of this backup. A failed `pg_dump` returns its exit code and a scrubbed hint. The full scrubbed stderr is in `journalctl -u openvox-gui`.

## Where the file is stored

Archives stay on the console that created them, under `/opt/openvox-gui/data/backups/system/`. They are not copied between consoles. An archive contains that console's own `.env`, TLS keys, and Bolt files, so it restores correctly on the console that made it. The database dump inside it is from the shared `openvox_gui` database, which is why a clustered restore is still useful.

Behind a VIP, the list merges every console named in the cluster config. A console that does not answer is a warning, not a silent hole. Download, verify, and restore run on the console that owns the file.

Retention defaults to the last **5** archives on each console. `ovox backup prune --keep 5` is what the timer runs.

## The timer

`openvox-gui-backup.timer` runs create and prune daily, around 02:15. On the 3.15.1 development line, that unit waits until `/health` answers (default 300 seconds) so a reboot does not fail the job just because uvicorn is not listening yet. Stable 3.15.0 has the timer. The health wait is the newer behavior. You can still run a backup by hand after the service is up.

## Restore

Restore is admin only, and it asks for your password again (or `OPENVOX_REAUTH` when you cannot type).

```bash
ovox restore <id-or-path> --dry-run
ovox restore <id-or-path> --yes
```

Dry-run is not optional in spirit. The API issues a confirm token from a dry-run, and a real restore needs that token. The steps are:

1. Maintenance goes on.
2. The passphrase is checked. A wrong passphrase writes nothing.
3. Every checksum is checked. `../`, absolute paths, and symlinks are rejected.
4. A newer schema, or the other deployment mode (all-in-one versus clustered), is rejected.
5. A pre-restore backup of the current state is taken.
6. Files and the database are restored, migrations run, the service restarts, maintenance goes off.

Exit codes: **0** ok, **1** failure, **2** verify failed, **3** the archive version or the deployment mode does not match this console.

On a clustered pair, one console holds the restore lock and writes the shared database. The other console stays stopped until that finishes, then starts with the same secret and the same database URL. Do not restore on both at once.

## The older commands

`ovox db-backup`, `ovox db-restore`, and `ovox db-reseed` are still there. They are not this encrypted archive. `db-backup` copies `/opt/openvox-gui/data` to a directory. `db-reseed` adds live-fleet names that are missing from the ENC. It does not delete anything. Prefer `ovox backup` / `ovox restore` for anything you might need on another day.
