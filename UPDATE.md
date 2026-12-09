# Upgrading

Clone a version, deploy it into /opt/openvox-gui, and check health. The install directory is not a git repo.

OpenVox GUI uses clone-then-deploy. The git checkout lives somewhere you choose, such as a home directory. The running files live in `/opt/openvox-gui`. You update the checkout, then a script copies that tree into place, rebuilds the virtualenv and the frontend, and restarts the service.

`ovox` is updated in the same step. They share one version. After the restart, `ovox --version` should match `/health` and the footer.

![Upgrade path](docs/images/upgrade-path.svg)

## Before you start

1. Read the release notes for the version you are moving to. History is on [GitHub releases](https://github.com/cvquesty/openvox-gui/releases).
2. Take a backup you can restore. `ovox backup create --label "before upgrade"` is the one that travels. A plain copy of `data/` and `config/` is a useful second copy. See [backup and restore](docs/BACKUP.md).
3. Plan on a few minutes of the website being down. The scripts put the maintenance page up for you.

### Moving from 3.14.2 to 3.15.0

Same path as any other upgrade, plus two checks:

- If the service then refuses to start, `OPENVOX_GUI_SECRET_KEY` is unset. Set it to `openssl rand -hex 32`. Use the same value on every console that shares the database. Secrets that were stored under the old built-in default (LDAP bind password, vCenter, cluster secrets) have to be typed again. The old default is not kept as a decryption key.
- Postgres consoles need a `pg_dump` at least as new as the server. The update runs `scripts/ensure-pg-client.sh`. If backup still complains, the message tells you the major version it wanted.

### Which git ref

Production consoles should deploy a **tag**, not whatever `main` happens to be this morning. `main` is **3.15.1-dev.4**, the development line. Stable is **v3.15.0**.

```bash
cd ~/openvox-gui
git fetch --tags origin
git checkout v3.15.0
sudo ./scripts/update_local.sh
```

Tracking `main` on purpose is fine on a lab console. Do not do it on the console operators use, unless you enjoy surprise changes.

## What the update script does

`update_local.sh` calls `deploy.sh`. Together they:

1. Turn maintenance on
2. Copy a snapshot of data aside (unless you passed `--skip-backup`)
3. Copy the checkout into `/opt/openvox-gui`, keeping `data/` and `config/`
4. Refresh the virtualenv, the frontend, systemd units, sudoers, and the Bolt plugin
5. Restart `openvox-gui`
6. Turn maintenance off, including when a later step fails

`deploy.sh` exits **78** when the data filesystem or `/opt` has under 2048 MB free. Free some disk and run it again. Do not delete the package mirror as your first idea unless you know you can sync it back.

Useful flags on `update_local.sh`:

| Flag | Meaning |
| --- | --- |
| `--skip-backup` | Do not copy the old tree under `/backup` first |
| `--force` | Continue even when the version check would stop you |
| `--auto` | Same as `--force`, and keep backups. This is the flag for non-interactive runs |
| `--security` | Same as `--force` |

The script must run as root. It reads `OPENVOX_GUI_APP_PORT` and `OPENVOX_GUI_APP_HOST` from the installed `.env` so the health check hits the right URL.

From a laptop, `scripts/update_remote.sh` rsyncs the checkout to the console and runs the deploy there. With `--yes` you must pass a host (`--host` or `OPENVOX_DEPLOY_HOST`). It does not call `ovox maintenance` itself. `deploy.sh` raises the flag on the console.

## Check

```bash
curl -fsS http://127.0.0.1:4567/health
ovox --version
```

Hard-refresh the browser (Ctrl+F5, or Cmd+Shift+R on a Mac). A stale page after an upgrade is almost always a cached bundle, not a failed deploy.

## Maintenance page

The flag file is `/opt/openvox-gui/data/maintenance.flag`. `maintenance.json` next to it holds the message and the ETA. While the flag exists, the API returns 503 except for health and a few recovery paths.

You can raise it yourself:

```bash
ovox maintenance enable --message "Applying 3.15.0" --eta "20 minutes" --yes
# do the work
ovox maintenance disable --yes
```

If Apache is in front, a rewrite can serve a static page whenever the flag file exists, so people still see a branded page when uvicorn is down. The sample is `maintenance/apache-maintenance.conf` in the product repo. This website's own vhost is a different file. Do not paste the GUI maintenance snippet into the openvoxgui.org vhost.

A `kill -9` skips the shell trap that clears the flag. If operators are stuck on the maintenance page and the service is healthy, see [troubleshooting](TROUBLESHOOTING.md#maintenance-stuck).

## Rollback

Find the snapshot `update_local.sh` wrote (under `/backup` unless you changed that), stop the service, restore `data/` and `config/`, and start again. To return to an older release, check out that tag in the clone and run `update_local.sh` again.

```bash
cd ~/openvox-gui
git checkout v3.14.2
sudo ./scripts/update_local.sh
```

Prefer `ovox restore` when you took an encrypted backup and the console is the one that created it. Restoring a clustered database is a single-writer operation. Read [backup and restore](docs/BACKUP.md) before you do that on a pair of consoles.

Do not edit files under `/opt/openvox-gui` and expect the next deploy to keep those edits. The next deploy overwrites the tree. Change settings in `.env` or in the UI, which deploy keeps.
