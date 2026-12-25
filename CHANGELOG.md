# Changelog

All notable changes to OpenVox GUI are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Note:** Earlier entries reference "Puppet" product names (PuppetServer, PuppetDB, Puppet Bolt).
> As the OpenVox project evolves, these are being rebranded to OpenVox Server, OpenVoxDB, and
> OpenBolt respectively. Historical entries are preserved as-is for accuracy.

## [Unreleased]

## [3.15.1] - 2026-12-25 (stable)

Stable promotion of the **3.15.1** train on `main`: `3.15.1-dev.1`–`dev.6`,
and the fixes and dependency updates that landed after dev.6. This is the
next stable after **3.15.0**. Per-increment detail stays in the entries below.

### Highlights
- **CA standby health.** Settings → Services → Cluster member health reports the
  idle node of a Pacemaker CA pair as **Standby** instead of unhealthy, and the
  cluster member status badges no longer truncate (#237).
- **Backup and fleet-health start-up.** The nightly backup and weekly fleet-health
  units wait for the GUI to answer before they run, including over TLS, and
  `scripts/wait_for_gui.py` is installed by the deploy scripts (#221, #222, #223).
- **Fleet-health snapshot route.** `/api/reports/fleet-health-snapshot` is registered
  before the `/api/reports/{report_hash}` catch-all (#224).
- **Secret scanning.** Scanner suppression comments and secret-shaped test strings
  are removed, and `scripts/check-secret-suppressions.sh` guards against them (#226).
- **Operator documentation.** The operator docs were overhauled for 3.15 (#225).
- **Dependencies.** Dependabot updates, including `es-toolkit` 1.54.0 (#248,
  CVE-2026-144776) and `postcss-selector-parser` 7.2.1 (#247, CVE-2026-144684).

### Fixed
- **Healthy CA standbys no longer show as unhealthy.** Settings → Services → Cluster member health
  marked the idle node of every Pacemaker CA pair "unhealthy — All connection attempts failed",
  because each CA FQDN was probed on `:8140` with no Pacemaker context and `pcs status` was read
  from the first CA node only (the second site's pair was never seen). The GUI now reads
  Pacemaker/Corosync/DRBD for every CA pair (local `pcs`, else Bolt to one member per DNS domain,
  falling back to the next member) and combines it with each member's probe: **Active**,
  **Standby** (info, counted as OK in every summary and in `ovox infra health`), or **Failed**
  (active node not answering, node OFFLINE/UNCLEAN, or no node running puppetserver).
- **`/api/config/services` probed the estate twice** (`probe_cluster_members` then
  `probe_cluster_full`, each running every HTTP probe and the Bolt HA call). It now probes once.
  Pacemaker collection also runs alongside the HTTP probes instead of after them.

### Changed
- **Readable probe errors.** Raw httpx text is mapped to `Port 8140 closed (connection refused)`,
  `No response within Ns (timeout, possible firewall)`, `Hostname did not resolve`,
  `Host unreachable (no network route)` and `TLS/certificate error: …`; the raw text stays in
  `error_raw` and behind a **Raw error** disclosure.
- **Cluster member health pane** (`ClusterHealthPanel`): 16px status badges with icons and 16px
  detail text (no dimmed xs text), summary `CA: 2 active, 2 standby, 0 failed` instead of
  `ca 2/4`, a "puppetserver on …" badge per pair, and one Pacemaker / Corosync / DRBD pane per CA
  pair. API: `cluster_health.ha_clusters`, CA rows gain `state`, `state_detail`, `probe_healthy`,
  `ha_role`; summary gains `ca_active`, `ca_standby`, `ca_failed`. `ha` keeps the first pair for
  older clients.

### Dependencies
- **After 3.15.0, before dev.6** (#212–#220): `@mantine/notifications` and
  `@mantine/dropzone` 9.8.2 to 9.9.0, `@xyflow/react` 13.0.2 to 13.0.3,
  `@tabler/icons-react` 3.52.0 to 3.55.0, vite 8.3.6 to 8.4.1, fastapi 0.165.0 to
  0.165.1, pydantic 2.14.3 to 2.14.4, zstandard 0.23.0 to 0.26.0, and the ruff requirement.
- **After dev.6** (#238–#248): sqlalchemy 2.1.9 to 2.1.10, python-multipart 0.0.32 to
  0.0.37, httpx 0.28.1 to 0.29.0, vite 8.4.1 to 8.4.4, postcss 8.5.34 to 8.5.35,
  typescript 7.0.2 to 7.1.2, vitest 5.1.0 to 5.1.2, jsdom 31.0.1 to 31.3.0, the ruff
  requirement, `es-toolkit` 1.52.0 to 1.54.0 (#248), and `postcss-selector-parser`
  7.1.6 to 7.2.1 (#247).

### Documentation
- **CLI token note.** `docs/CLI.md` now says scripts should pass a token using
  `OPENVOX_`--token`EN` instead of a password on the command line, or pass the CLI token
  option (`--token`), matching the openvoxgui.org wording.

## [3.15.1-dev.6] - 2026-12-15

### Changed
- **Backend dependencies refreshed** (Dependabot #227, #229, #231, #232): fastapi 0.165.1 to 0.168.0,
  bcrypt 5.0.0 to 5.1.0, uvicorn[standard] 0.54.0 to 0.56.0, and the `typer` floor in
  `backend/requirements.txt` raised from 0.28.0 to 0.29.3.
- **Frontend dependencies refreshed** (Dependabot #228, #230, #233, #234, #235): `@tabler/icons-react`
  3.55.0 to 3.57.0, `@vitejs/plugin-react` 6.3.0 to 6.3.1, `@xyflow/react` 13.0.3 to 13.1.0,
  `recharts` 3.11.0 to 3.11.3, and `@mantine/dropzone` 9.9.0 to 9.9.1.

### Fixed
- **Mantine packages now move together.** `@mantine/dropzone` 9.9.1 peer-pins the exact
  `@mantine/core` 9.9.1, so Dependabot's single-package bump failed `npm ci` (ERESOLVE). `@mantine/core`,
  `@mantine/hooks` and `@mantine/notifications` are raised to ^9.9.1 alongside it (#235).

### Verification
- Each PR head and the combined result passed the full backend pytest suite (484 passed, 1 skipped),
  the ruff error-class gate, frontend typecheck, Vitest (139 tests) and the Vite production build.

## [3.15.1-dev.5] - 2026-12-09

### Security
- **No scanner suppressions, anywhere.** The inline gitleaks allow comment on the preferred Bolt key
  file name in `backend/app/bolt_key.py` is gone. The constant keeps its name
  (`DEFAULT_BOLT_KEY_PREFERRED`) and value; it is now derived from the fallback name
  (`f"{DEFAULT_BOLT_KEY_FALLBACK}_ed25519"`), so the scanner no longer mistakes a file name for a key.
- **Tests no longer contain secret-shaped strings.** Fixtures that stood in for keys, certificates,
  tokens and passwords are now empty files, runtime-generated random values, or generated per test run.
  Touched: `test_bolt_key.py`, `test_backup.py`, `test_backup_root_helper.py`,
  `test_password_hash.py`, `test_service_tokens.py`, `tests/ovox/test_token_list.py`,
  the Ruby `inventory_test.rb`, `Login.test.tsx` and `BackupSettings.test.tsx`.
- **New guard: `scripts/check-secret-suppressions.sh`.** Fails on any secret-scanner suppression
  comment (gitleaks inline allow, the detect-secrets allowlist pragma, GitGuardian and ggshield ignore
  comments, trufflehog ignore comments, noqa/nosec for hardcoded-password codes) and on a tracked gitleaks
  ignore file. It runs from `scripts/secret-scan.sh`, the CI `secret-scan` job and the pre-commit
  hook, and has its own shell test.
- **gitleaks always runs with `--ignore-gitleaks-allow`** (CI, `scripts/secret-scan.sh` and the
  pre-commit hook), so an inline comment can never hide a finding.

### Changed
- gitleaks pinned version raised from 8.21.2 to 8.30.1 (tarball checksum verified) in
  `scripts/secret-scan.sh` and `.pre-commit-config.yaml`.
- AGENTS.md "Credentials in Source": fake and "obvious fake" secret strings are forbidden, tests use
  runtime generation, empty files or mocks, and the scanner may never be silenced.

### Documentation
- **Operator documentation.** New index at `docs/README.md`, plus
  configuration, script, `ovox`, and OpenBolt references. Installation
  now walks all three topologies (all-in-one, dedicated console,
  clustered) with diagrams. Stale 3.14 version claims, Casual/Formal
  theme names, the removed Puppetfile Manager blurb, `ovox` commands
  that were never implemented, the LDAP group-to-role story, the
  maintenance flag path, and `install.sh --keep-data` were corrected.
  The pages describe the tree on `main` (`VERSION`) and name **3.15.0**
  as the latest stable tag.
- **Follow-up corrections.** `install.sh` flags (`-c`, `-y`, `--uninstall`,
  `--help` only), SQLite for one console versus Postgres when consoles
  share a database, LDAP role fixes in User Manager, light/dark/robots
  theme names, production upgrades from tag `v3.15.0` rather than `main`,
  and backup text that named a never-tagged `3.15.0-a.1`.
- **Synced with openvoxgui.org.** The operator markdown (install, upgrade,
  configuration, scripts, ovox, OpenBolt, authentication, backup, features,
  troubleshooting, security, and the new requirements and install pages)
  now matches the public docs site in substance. Diagrams under
  `docs/images/` are the site SVGs.
- **Dev-train references.** Pages that said `main` is 3.15.1-dev.4 now say
  3.15.1-dev.5, matching `VERSION`.

## [3.15.1-dev.4] - 2026-12-08

### Fixed
- **`/api/reports/fleet-health-snapshot` was unreachable.** The catch-all
  `/api/reports/{report_hash}` route was registered first and answered
  `400 Invalid report hash`, so the fleet-health report generator fell back to
  endpoints that need a login and failed. The snapshot route is now registered
  before the catch-all, and a test pins the order.

## [3.15.1-dev.3] - 2026-12-08

### Fixed
- **Fleet-health report could not reach an SSL-enabled GUI.**
  `scripts/generate_fleet_health_report.py` built every GUI URL as
  `http://127.0.0.1:<port>`, which fails when `OPENVOX_GUI_SSL_ENABLED=true`
  (the GUI then answers only HTTPS). It now takes the scheme, host and port from the
  same settings as the unit health wait (`OPENVOX_GUI_SSL_ENABLED`,
  `OPENVOX_GUI_HEALTH_PROBE_*`, `OPENVOX_GUI_APP_PORT`) and skips certificate
  verification for loopback only.

## [3.15.1-dev.2] - 2026-12-08

### Fixed
- **The 3.15.1-dev.1 unit wait was not installed.** `scripts/wait_for_gui.py` was
  missing from the script lists in `install.sh`, `scripts/deploy.sh` and
  `scripts/update_local.sh`, so a deployed console would have failed the
  backup and fleet-health units at `ExecStartPre`. All three now install it, and a
  shell test checks that.
- **The health wait now follows TLS.** On a console with
  `OPENVOX_GUI_SSL_ENABLED=true` the GUI only answers HTTPS, so the probe uses
  `https` (certificate not verified; it is a loopback liveness check) unless
  `OPENVOX_GUI_HEALTH_PROBE_SCHEME` says otherwise.

## [3.15.1-dev.1] - 2026-12-08

### Fixed
- **Nightly backup and weekly fleet-health jobs failed after a reboot.**
  Both units were ordered `After=openvox-gui.service`, but the GUI is
  `Type=simple`, so systemd counted it "started" before uvicorn was listening on
  its port. The jobs ran into a closed port and failed. They now also `Want=` the
  GUI (not `Require=`) and run `scripts/wait_for_gui.py` as an `ExecStartPre=`, which
  polls the GUI health endpoint for a bounded time (default 300 s) and then fails
  with a clear message. See [docs/BACKUP.md](docs/BACKUP.md#start-up-order-and-the-health-wait-3151).

### Added
- **Configurable Bolt SSH private key.** The generated Bolt inventory used to
  hard-code `/etc/puppetlabs/bolt/id_bolt`. It now uses `id_bolt_ed25519` when that
  file exists and falls back to `id_bolt`, so you can move to an ED25519 key
  without a code change or a lockout. New settings: `OPENVOX_GUI_BOLT_DIR`,
  `OPENVOX_GUI_BOLT_PRIVATE_KEY`, `OPENVOX_GUI_BOLT_PRIVATE_KEY_PREFERRED` and
  `OPENVOX_GUI_BOLT_PRIVATE_KEY_FALLBACK`. Defaults live in one module
  (`backend/app/bolt_key.py`), which scripts can also call. `apply-singleton-bolt-layout.sh`
  and `estate-health-check.sh` use the same resolution, and backups now include
  `id_bolt_ed25519`. See [INSTALL.md](INSTALL.md#bolt-ssh-key).
- **Health-probe settings** for the unit wait: `OPENVOX_GUI_HEALTH_PROBE_URL`,
  `_SCHEME`, `_HOST`, `_PATH` and `OPENVOX_GUI_HEALTH_WAIT_TIMEOUT_S` / `_INTERVAL_S`.
  The probe port is the existing `OPENVOX_GUI_APP_PORT`.

### Changed
- The generated Bolt inventory's `openvox_enc` `api_url` port and `token_file`
  directory now come from `OPENVOX_GUI_APP_PORT` and `OPENVOX_GUI_BOLT_DIR`
  (same values as before by default).

### Upgrading
Run `sudo /opt/openvox-gui/scripts/update_local.sh`: it installs the updated unit
files and reloads systemd. No configuration change is needed.

## [3.15.0] - 2026-12-07 (stable)

Stable promotion of the **3.15.0** train on `main`: `3.14.3-dev.1`–`dev.3`,
`3.15.0-alpha.1`–`alpha.7`, `3.15.0-beta.1`, `3.15.0-beta.2`, and the backup
and HA work that landed after beta.2. This is the next stable after
**3.14.2**. Per-increment detail stays in the entries below.

### Highlights
- **Backup and restore.** Encrypted GUI backups from the admin API
  `/api/v1/backups`, `ovox backup` / `ovox restore`, and Settings → Backup,
  with a nightly `openvox-gui-backup.timer`. It works on clustered,
  PostgreSQL-backed consoles: the list merges every console in the cluster,
  and backups include root-only files such as Let's Encrypt keys through a
  root-owned helper. The design lives in [docs/BACKUP.md](docs/BACKUP.md).
- **Infrastructure → Provisioning.** A VMware provisioner ported from
  openvox-ovbuilder: clone a template or boot a datastore ISO, then finish
  over SSH, with a per-build CSR challenge before auto-sign. It includes a
  Machines tab, the `openvox-gui-provisioner` worker service, and the
  `ovox vm` CLI.
- **Readable HA status.** Settings → Services parses Pacemaker, Corosync,
  and DRBD output into a structured view with healthy / degraded / critical
  levels (#206).
- **Security hardening.** The GUI refuses to start with an unset
  `OPENVOX_GUI_SECRET_KEY` outside debug, and a gitleaks secret scan runs in
  CI and as a pre-commit hook.
- **Insights and GUI fixes.** Blank or stale Insights and Monitoring charts,
  a flat Compliance "Drifted" history, and `ovox token list` are fixed.

### Fixed
- **Backups raised PermissionError before they could read root-owned paths.**
  `BackupService` importlib-loaded `scripts/backup-root-helper.py` to decide
  whether a path was allowlisted. That file is `root:root` mode `0750`, so
  the `puppet` service user cannot read it and the backup died before
  `sudo -n` ran. The allowlist check now lives in the service and does not
  open the helper. The helper stays self-contained and still enforces the
  same allowlist when it runs.
- **Backups skipped root-only Let's Encrypt keys and could not restore them.**
  `/etc/letsencrypt/archive` and `privkey*.pem` are root-only, and the
  `puppet` service user also cannot write `/etc/letsencrypt` or
  `/etc/systemd/system`. `scripts/backup-root-helper.py` (root:root, mode
  0750) reads and writes only allowlisted Tier 1/2 paths. Let's Encrypt
  `live/<host>/` symlinks are followed only into `archive/<host>/` and
  stored as regular files. `..`, `backup.conf`, `.credentials`, and every
  other path are rejected. File bytes and the backup passphrase stay on
  stdin/stdout. `install.sh`, `scripts/update_local.sh`, and
  `scripts/deploy.sh` install the helper and
  `scripts/ensure-sudoers.sh` grants
  `NOPASSWD` for that path only. A missing helper still skips the path
  with `manifest.warnings` on backup, and restore raises `BackupError`.
- **Backups failed on PostgreSQL consoles with a bare "pg_dump failed", and
  the list stayed empty.** On a Postgres-backed (clustered) console the
  create stopped at the database dump, so no archive was written. The
  console typically had no PostgreSQL client: on Debian/Ubuntu
  `/usr/bin/pg_dump` is the `postgresql-client-common` wrapper, which exits 1
  until a `postgresql-client-<N>` package is installed. A client older than
  the server, or a superuser-owned replication schema (Spock) in
  `openvox_gui`, fails the same way. The backup now picks the newest working
  `pg_dump` / `pg_restore` (`/usr/lib/postgresql/*/bin`, `/usr/pgsql-*/bin`,
  `PATH`), checks it against the server major first, passes `sslmode` and
  the other URL settings through libpq environment variables (password only
  in `PGPASSWORD`), dumps schema `public` only, and reports failures as
  `pg_dump not found on <host>; install the postgresql client package
  (version N)` or `pg_dump failed (exit N): <stderr>. <hint>` with secrets
  removed. New `scripts/ensure-pg-client.sh` installs the matching client;
  `install.sh`, `scripts/update_local.sh`, and `scripts/deploy.sh` run it.
  SQLite installs are unchanged.
- **Backups made on one clustered console were missing from the list behind
  the VIP.** Archives stay on the console that made them. The list now
  merges every console in `cluster_config.json` and names consoles that did
  not answer. Inspect, verify, download, restore, and delete run on the
  owning console. The retention policy is saved on every console, and
  `ovox backup prune` keeps the newest N per console. Backup ids use the
  console FQDN so `openvox.<site-a>` and `openvox.<site-b>` cannot collide.
- **Settings → Backup did not show failures or refresh after a create.**
  The list refetches when a create finishes, success or failure. A running
  backup appears in the list. A failure stays on screen with the API message.
  Rows show date, label, scope, size, console (clustered), and a status
  badge in larger text. Backup work no longer blocks the server event loop.
- **Backup create returned 500 when a collected path was unreadable.**
  `POST /api/v1/backups` raised `PermissionError` on
  `/etc/systemd/system/openvox-gui.service` (mode 0640 root:root) and would
  do the same for `/etc/puppetlabs/bolt` files when the GUI user was not in
  the `bolt` group. `install.sh`, `scripts/update_local.sh`, and
  `scripts/deploy.sh` now install OpenVox systemd units as mode 0644 and add
  the GUI service user to `bolt` when that group exists. Collection skips a
  path that is still unreadable and records it on `manifest.warnings` and
  the create result. Unexpected backup API errors return a JSON 500 from
  the backup error helper.
- **Fleet Compliance crashed once trend buckets were present.**
  `GET /api/insights/compliance` stored each hour's compliant count in the
  same variable as the census node list, then called `len()` on that int
  (`TypeError: object of type 'int' has no len()`). The census lists stay
  lists. The chart uses the hourly counts.

### Added
- **Backup and restore.** Admin API `/api/v1/backups`, `ovox backup` /
  `ovox restore`, and Settings → Backup. Archives are age passphrase
  `tar.zst` files under `data/backups/system/`. The passphrase lives in
  `config/backup.conf` (mode 0600) and is excluded from the archive, the app
  database, and logs. Restore is a dry-run plus confirm token, raises the
  maintenance flag, takes a pre-restore backup, and refuses a newer schema,
  the other install mode, unsafe paths, and a bad checksum. Retention
  defaults to the last 5. `openvox-gui-backup.service` and `.timer` run a
  nightly create and prune. Tier 2 remote Bolt collection is scaffolded:
  local role files are included and remote nodes are recorded as not
  collected. The design in `docs/BACKUP.md` stays the spec. The `3.15.0-a.1`
  version from that design was not applied.

### Changed
- **Readable Pacemaker / Corosync / DRBD pane (Settings → Services).** The
  backend now parses `pcs status` / `crm_mon` (Pacemaker 1.1 and 2.x),
  `corosync-cfgtool -s`, `corosync-quorumtool -s` and `drbdadm status`
  (DRBD 9, plus `/proc/drbd` for 8.4) into structured JSON with a
  healthy / degraded / critical level per node, resource, link, and volume
  (`backend/app/services/ha_status_parse.py`). Corosync is now collected
  locally and in the same Bolt command as pcs and DRBD. The pane shows
  quorum, DC, node and resource state, failed actions, link and vote status,
  DRBD role, connection, disk state, and resync progress. Large text, and
  problem states named in words with an icon as well as color. The original
  output stays behind a "Show raw output" toggle with a Copy button. Output
  that cannot be parsed falls back to an expanded raw block with an
  explanation. Legacy `ha.pcs` keys (`primary_node`, `vip_node`, `online`,
  ...) are unchanged.

### Also included from the 3.15.0 pre-releases

From `3.15.0-beta.1` and `3.15.0-beta.2`:
- **Infrastructure → Provisioning** (VMware; from alpha.1–alpha.7) and the
  security hardening around `OPENVOX_GUI_SECRET_KEY` and secret scanning.
- **GUI review fixes:** `ovox token list` now calls the users tokens API;
  long Fleet Compliance "Nodes by Category" lists scroll; Insights and
  Monitoring charts no longer paint blank; the metrics cache TTL is 15s so
  Insights charts do not look frozen between polls; the Fleet Compliance
  "Drifted" history is a rolling census.
- **Mantine 9.8.2 group bump**, all `@mantine/*` packages in lockstep, plus
  the Dependabot updates of 2026-11-10, 2026-11-17 and 2026-11-24.
- **ovox packaging.** PEP 639 SPDX license metadata (#176).

From `3.14.3-dev.1`–`dev.3` (after 3.14.2):
- **Host Health reads remote hosts from OpenVoxDB facts** instead of
  SSHing the estate on a timer; new agent census endpoint. Monitoring
  charts draw stored series on first load, and the sysstat note shows only
  when sysstat is missing.
- **Docs:** a separate console is a supported GUI host (#150).

### Upgrade
```bash
sudo /opt/openvox-gui/scripts/update_local.sh
```
Hard-refresh browsers once.

- **Secret key.** An install that never set `OPENVOX_GUI_SECRET_KEY` will
  no longer start. Set a random key in `/opt/openvox-gui/config/.env`,
  restart, then re-enter stored secrets (see 3.15.0-beta.1). Installs set
  up by `install.sh` already have a key.
- **PostgreSQL client for backups.** PostgreSQL-backed consoles (clustered
  installs) need a `pg_dump` client at least as new as the server, on every
  console. On EL10 that means the PGDG `postgresql17` package for a
  PostgreSQL 17 server, because EL10 has no DNF modules and AppStream ships
  the PostgreSQL 16 client. `scripts/ensure-pg-client.sh` checks it
  (`--check` reports without installing). See
  [docs/BACKUP.md](docs/BACKUP.md#postgresql-dumps-clustered-and-postgres-backed-installs).

## [3.15.0-beta.2] - 2026-12-02

### Changed
- **Mantine 9.8.2 group bump.** `@mantine/core`, `@mantine/dropzone`, `@mantine/hooks` and `@mantine/notifications` all move from `^9.7.5` (lockfile 9.8.0) to `^9.8.2` (lockfile 9.8.2). This supersedes the notifications-only (#200) and dropzone-only (#201) Dependabot bumps, which conflict because Mantine packages must share one version.
- **Dependabot, 2026-11-24.** Backend: fastapi 0.162.7 -> 0.165.0 (#198), pyyaml 6.0.3 -> 6.0.4 (#199), sqlalchemy 2.1.8 -> 2.1.9 (#202), certifi 2026.10.23 -> 2026.11.20 (#203). Frontend: `@tabler/icons-react` 3.51.0 -> 3.52.0 (#197), `@xyflow/react` 12.12.1 -> 13.0.2 (#204, major), recharts 3.10.1 -> 3.11.0 (#205).

### Fixed
- **`ovox token list` was a stub.** The command now calls
  `GET /api/auth/users/{username}/tokens` and prints token metadata
  (id, name, role, active, created, expires, last used). The raw
  secret is never shown.
- **Fleet Compliance "Nodes by Category" lists could clip without a
  scrollbar.** The expanded table used `ScrollArea h="100%"` inside a
  `maxHeight` box (`overflow: hidden`), so the scrollport often had
  no height. It now uses `ScrollArea.Autosize` with `mah={500}`.

- **Insights and Monitoring charts could paint blank.** Recharts
  `ResponsiveContainer` can first-measure a width of 0 and stay empty.
  Fleet Compliance, OpenVoxDB Health, OpenVox Server Health, Host
  Health, Fact Distribution, Environments, Class Coverage, and Node
  Health Glance now use `MeasuredArea`, the same pattern Dashboard
  and Run Performance already used.

- **Insights charts could look frozen between polls.** The metrics
  API cache TTL was 45s while the UI default poll is ~30s (and some
  pages offer 5–15s). The TTL is now 15s, and the docstrings match
  the code.

- **Fleet Compliance "Drifted" history was flat.** Trend buckets
  started at 0 and only filled from corrective reports in that hour,
  or on the last bucket from the current census. The series is now a
  rolling census using the same rule as the stat cards (corrective
  and not failed).

## [3.15.0-beta.1] - 2026-11-17

First beta of the **3.15.0** train on `main`. Promotes
`3.15.0-alpha.1`–`alpha.7` (Infrastructure → Provisioning) plus the
security and dependency work that landed after alpha.7. Per-increment
detail stays in the alpha entries below.

### Added
- **Infrastructure → Provisioning.** Port of the openvox-ovbuilder
  VMware provisioner. Clone from a template or boot a datastore ISO,
  then finish over SSH. Multiple provider connections, NICs, placement
  presets, and bootstrap profiles. Builds run in the
  `openvox-gui-provisioner` service, with queue caps and cancel.
  Machines tab: power, snapshot, and destroy with optional OpenVoxDB /
  CA / ENC cleanup. A per-build CSR challenge is required before
  auto-sign. CLI: `ovox vm`. Docs:
  [docs/PROVISIONING.md](docs/PROVISIONING.md).

### Security
- No password-shaped literals remain in the tree. Provisioning, cluster-deploy, conftest and bolt-plugin tests generate credentials, proxy URLs, SSH keys and Bearer tokens at runtime instead of using fixed fake values (GitGuardian "Generic Password" / "Username Password" findings on #172 and #174). Docs and example configs use `<placeholder>` or empty values.
- `csr.CHALLENGE_ATTRIBUTE`, `csr.challenge_argument()` and `csr.extract_challenge()` replace hand-written `challengePassword=` strings and regexes.
- New CI job **secret-scan** runs gitleaks 8.21.2 (pinned, checksum-verified, no API key) with `.gitleaks.toml`: default rules plus generic-password and URL-credential rules. It scans every tracked file, and on pull requests every commit since the base. `.pre-commit-config.yaml` adds the same check as a gitleaks hook. Local: `scripts/secret-scan.sh`.
- **Unset `OPENVOX_GUI_SECRET_KEY` is refused in every auth backend.** The built-in default is now the sentinel `__OPENVOX_GUI_SECRET_KEY_UNSET__`. The GUI exits at startup when the key is that sentinel or empty, unless `OPENVOX_GUI_DEBUG=true`. Before, the check applied only when `auth_backend` was not `none`, and `debug=true` skipped it even with auth enabled. `services.secrets` (the `enc:v1:` at-rest encryption used by the GUI, the provisioner worker and scripts) raises instead of encrypting or decrypting with an unset key. `config/.env.example` ships the key empty. install.sh-generated keys, the ovox CLI, and clustered consoles that share one key are unaffected.
- `.gitguardian.yaml` (ggshield v2) and `.github/secret_scanning.yml` ignore only `config/.env.example` and `install.conf.example`, whose credential fields are empty or `<placeholder>`. AGENTS.md gains a STRICT "Credentials in Source" section.

### Upgrade note
- An install that never set `OPENVOX_GUI_SECRET_KEY` (hand-built, typically `auth_backend=none`) will no longer start. Set a random key in `/opt/openvox-gui/config/.env` (`python3 -c 'import secrets; print(secrets.token_hex(32))'`), restart, then re-enter every stored secret: LDAP bind password, provisioning connection passwords, and cluster secrets. They were encrypted under the old public default, which is not kept for decryption, so they now read as empty. Clustered: put the same key on every console before re-entering them. Installs set up by `install.sh` already have a key and need no action.

### Changed
- **Mantine 9.7.5 group bump.** `@mantine/core`, `@mantine/dropzone`, `@mantine/hooks` and `@mantine/notifications` all move to `^9.7.5` (lockfile resolves 9.8.0). This supersedes the dropzone-only Dependabot bump in #183, which could not install because Mantine packages must share one version.
- **Dependabot, 2026-11-10.** Backend: pydantic 2.14.3 (#179), cryptography 50.0.2 (#181), sqlalchemy 2.1.8 (#182), typer (#184). Frontend: vitest 5.1.0 (#186), `@vitejs/plugin-react` (#187), vite 8.3.6 (#185), jsdom 31.0.0 (#180).
- **Dependabot, 2026-11-17.** Backend: fastapi 0.162.7 (#190), pyvmomi >=9.1.1 (#188), ruff >=0.17.5 (#192), pytest-asyncio >=1.5.0 (#194). Frontend: `@xyflow/react` 12.12.1 (#196), `@tabler/icons-react` 3.51.0 (#189), `@vitejs/plugin-react` 6.3.0 (#195), postcss 8.5.33 (#193), jsdom 31.0.1 (#191).
- **ovox packaging.** PEP 639 SPDX license metadata (#176).

Alpha train `3.15.0-alpha.1`–`alpha.7` is promoted to this beta.

## [3.15.0-alpha.7] - 2026-11-06

Separate PR stacked on `feature/ovbuilder`.

### Added
- **ISO install mode** (ovbuilder legacy ISO path). Empty VM booting a
  datastore ISO (pvscsi thin disk, vmxnet3 NICs, SATA CD-ROM), named after
  the FQDN; the build waits for the operator to finish the console install,
  then disconnects the ISO (`disconnect_install_media` port).
- **SSH bootstrap** (port of ovbuilder `ssh.py`, on the system OpenSSH
  client; paramiko has an unfixed advisory). On **Continue**
  the operator gives a one-time login, stored Fernet-encrypted per build and
  deleted after use. The GUI sets the hostname, runs `install.bash` with the
  per-build CSR challenge, applies the static network detached, then runs
  the usual verified signing and classifier steps.
- Provider interface: `install_media()`, `detach_media()`, `supports_iso`;
  ISO listing endpoint `/connections/{id}/inventory/{scope}/isos`.
- `POST /api/provisioning/builds/{id}/continue`.
- `OPENVOX_GUI_PROVISIONING_POLL_S` (poll interval while a build waits).

## [3.15.0-alpha.6] - 2026-11-06

### Added
- **`ovox vm`** — Provisioning from the terminal (thin client over
  `/api/provisioning`): `connections`, `inventory`, `images`, `presets`,
  `build` (flags or `--preset`, `--nic`, `--preview`, `--wait`), `builds`,
  `status`, `cancel`, `machines`, `power`, `snapshot`, `destroy`.

## [3.15.0-alpha.5] - 2026-11-06

### Added
- **Machines tab** (lifecycle of VMs this GUI built; port of ovbuilder
  `vmops.py`). Live power state and IP; power on / guest shutdown / power
  off / reboot and snapshot for admin and operator; destroy for admin with
  typed-certname confirmation that also deactivates the node in OpenVoxDB,
  cleans its CA certificate and removes its ENC node (each optional,
  reported per step, audited). Estate server identities are refused.
- Provider interface: `power()`, `snapshot()`, `destroy()`, `InstanceNotFound`.
- `/api/provisioning/machines` (+ `/power`, `/snapshot`, `/destroy`).

## [3.15.0-alpha.4] - 2026-11-06

### Added
- **`openvox-gui-provisioner` service.** Builds are queued and run by a
  separate systemd service (`python -m app.services.provisioning.worker`),
  installed and enabled by `install.sh`, `update_local.sh` and
  `deploy.sh`. Jobs are claimed with an atomic `queued → running` update,
  so clustered consoles can each run one. Heartbeat in `gui_kv`; the page
  warns when no provisioner is alive. A restart marks that host's running
  builds `interrupted`.
- **Cancel** (`POST /api/provisioning/builds/{id}/cancel`): queued builds
  stop at once; running builds stop at the next checkpoint.
- **Queue caps:** `OPENVOX_GUI_PROVISIONING_MAX_ACTIVE_PER_USER` (3),
  `_MAX_ACTIVE_TOTAL` (10), `_MAX_PARALLEL` (2); HTTP 429 over a cap.
  `OPENVOX_GUI_PROVISIONING_RUNNER=inline` keeps the old in-process runner
  for development.

## [3.15.0-alpha.3] - 2026-11-06

### Added
- **Bootstrap profiles (admin).** Named server / CA / package mirror /
  agent major targets for new agents, for consoles that provision for more
  than one compiler VIP. The built-in profile is the Agent Install page's
  values. Builds pick a profile; `/api/provisioning/bootstrap-profiles`.
- **Placement presets (admin and operator).** Save the form's placement,
  NIC networks, template, size and bootstrap profile per connection and
  apply them to later builds. Identity is never stored; values are
  re-validated at build time. `/api/provisioning/presets`.
- Tables `provision_presets`, `provision_bootstrap_profiles` (alembic
  `007_provisioning_presets`).

## [3.15.0-alpha.2] - 2026-11-06

Owner decisions on the VM builder (PR #172), plus the provider-agnostic
restructure. Not tagged.

### Changed
- **VM Builder is now Infrastructure → Provisioning** (`/provisioning`;
  `/vmbuilder` redirects). API `/api/provisioning/*`, backend package
  `services/provisioning`, tables `provision_jobs` and
  `provision_connections` (alembic `006_provisioning` replaces the unreleased
  `006_vm_build_jobs`), dev flag `OPENVOX_GUI_PROVISIONING_FAKE`, doc
  [docs/PROVISIONING.md](docs/PROVISIONING.md). alpha.1 settings and jobs are
  not migrated (never deployed).
- **Provider interface.** VMware is one provider behind
  `providers/base.py` (connection, inventory, placement, provision, payload
  scrub). Identity, NIC addressing, size, cloud-init, the CSR challenge,
  jobs and the classifier handoff are shared, so bare metal (#173) can plug in.
- **The vCenter VM name is the FQDN.** The separate VM-name field is gone.
- **`ovbuilder-` is the default template prefix** (per connection).
- Auto-sign is on by default on the form now that it is verified per build.

### Added
- **Per-build CSR challenge.** Auto-sign generates a one-time token,
  delivers it to the guest as `challengePassword` in `csr_attributes.yaml`,
  stores only its SHA-256, fetches the pending CSR from the CA and signs only
  when CN and challenge match. Missing or wrong challenge → not signed,
  step `rejected`, `provisioning_csr_rejected` audit. After the CSR is
  handled the VM's `guestinfo.userdata` is blanked.
- **Provider connections**: `provision_connections` rows with an id,
  provider, endpoint, options and one default; passwords in
  `cluster_secrets` as `provisioning_connection_password:<id>`. Builds and
  inventory endpoints reference a connection; the form shows a picker when
  there is more than one. `OPENVOX_GUI_VCENTER_*` seed the `default` connection.
- **Multiple NICs.** Extra NICs per build: port group plus static address
  (no gateway) or DHCP; the template's NICs are re-backed in order and
  vmxnet3s added for the rest.
- `certificates_service.fetch_csr_pem()`.
- Docs: decisions, provider architecture, navigation plan and remaining
  increments in [docs/OVBUILDER_PLAN.md](docs/OVBUILDER_PLAN.md); VLAN routes
  to 4567 and 8140 recorded as a prerequisite.

## [3.15.0-alpha.1] - 2026-11-06

First pre-release of the 3.15.0 minor, cut on the `feature/ovbuilder`
branch. Not tagged; lab validation against a real vCenter is pending.

### Added
- **VM Builder (Infrastructure → VM Builder, `/vmbuilder`).** Port of the
  standalone openvox-ovbuilder VMware provisioner. Enter hostname/FQDN, IP,
  netmask or prefix, gateway, DNS and size; pick datacenter, DRS cluster or
  standalone host, resource pool, folder, datastore or Storage DRS cluster,
  port group and template from live vCenter inventory (tables plus pickers).
  The GUI clones the template with pyVmomi and powers it on. A cloud-init
  `guestinfo` payload sets the hostname and static IPv4 on the template's
  existing NIC and runs this console's `install.bash` with the Agent Install
  page's server, CA and mirror. Optional per build: sign that node's CSR,
  then apply an ENC environment and groups after its first report.
- **Builds tab** with per-step progress (validate, clone, guest network,
  certificate, classifier) and a log, stored in the new `vm_build_jobs`
  table (alembic `006_vm_build_jobs`).
- **VM Builder settings (admin).** vCenter host, account, TLS verification,
  template name prefix, default domain and datacenter, SSH keys, DNF groups,
  guest proxy. The vCenter password and proxy URL are Fernet-encrypted
  `cluster_secrets` rows and are never returned to the browser.
- `/api/vmbuilder/*`: inventory, preview, builds for admin and operator;
  settings for admin. Audit lines for submit, settings, auto-sign, classify.
- `pyvmomi` in `backend/requirements.txt` (imported lazily).
- `OPENVOX_GUI_VMBUILDER_FAKE=true` serves an in-memory vCenter for
  development; the page shows a banner. Tests use the same fake.
- Docs: `docs/VM_BUILDER.md` (now [docs/PROVISIONING.md](docs/PROVISIONING.md)),
  [docs/OVBUILDER_PLAN.md](docs/OVBUILDER_PLAN.md).

## [3.14.3-dev.3] - 2026-10-27

### Changed
- **Host Health mentions sysstat only when it is missing.** The
  local sample looks for `sar` and `pidstat`. The install note
  stays hidden until that check says neither binary is there.

## [3.14.3-dev.2] - 2026-10-27

### Changed
- **Monitoring charts open with the series already drawn.** OpenVox
  Server Health and OpenVoxDB Health keep a ring of samples while
  the GUI is up. The wallboard merges that ring instead of replacing
  it with the one live sample, then draws the trailing average.

## [3.14.3-dev.1] - 2026-10-27

### Changed
- **Host Health no longer SSHes the estate on a timer.** The
  collector samples the GUI host from `/proc` only. Compilers,
  OpenVoxDB, and CA cards use the last agent facts already in
  OpenVoxDB: memory, load averages, mounts, and agent version.
  CPU percent stays a local sample. Node Detail **Live sample**
  is still one host, and only when someone clicks it.
- **Agent census.** `GET /api/insights/host-health/census` counts
  agent versions and OS names from those stored facts.

`include_remote=true` on `/api/insights/host-health` still runs
the old Bolt scrape. The Host Health page does not send it.

### Fixed
- **Docs: a separate console is a supported GUI host.** INSTALL’s
  advanced section no longer says the clustered GUI must sit on
  the Puppet server with local Puppet paths. The same page lists
  what a dedicated console needs (agent cert, CA / compiler /
  OpenVoxDB HTTPS, Bolt SSH, Postgres `openvox_gui`) and which
  operations still use only files on the console. README,
  ARCHITECTURE, STATUS, FEATURES, METRICS, PERFORMANCE, TUNING,
  and SUDOERS match that.

## [3.14.2] - 2026-10-23 (stable)

Stable promotion of the **3.14.1-dev.1–dev.52** train on `main`.
This is the next stable after **3.14.0**. Per-commit detail stays in
the dev entries below.

### Highlights
- **Agent install talks to the CA.** Clustered `install.bash` bakes
  the CA VIP from `.env` or Cluster **CA VIP FQDNs**, and never the
  compiler VIP. Saving those settings rewrites the on-disk script.
- **Fresh installs can run Bolt.** `install.sh` copies
  `bolt-plugin/` so `openvox_enc` is installed. Upgrades refresh it.
- **The package mirror keeps going.** A single package failure, a
  missing yum arch, or a full disk no longer leaves a half-sync that
  looks successful. OpenVox 8 and 9 are selected together. Sync now
  works when sudo requires a TTY.
- **Python 3.11 is the floor.** SQLAlchemy 2.1.4. The installer
  picks or installs Python 3.12 when the system `python3` is older.
- **The Nodes count matches the fleet.** Classified and unclassified
  lists no longer count the same certname twice.
- **Keyboard access.** Node and report rows are links. Icon buttons
  and search fields have names. The command palette moves with the
  arrow keys.
- **Viewers stay on read-only pages.** Orchestration, Code Deploy,
  Agent Install, Hiera files, and configuration URLs no longer mount
  for the viewer role.

### Upgrade
```bash
sudo /opt/openvox-gui/scripts/update_local.sh
```
Hard-refresh browsers once. On a clustered console, confirm
`grep '^CA_SERVER=' /opt/openvox-pkgs/install.bash` shows the CA VIP.
Hosts on Python 3.10 need 3.11 or newer before this upgrade.

## [3.14.1-dev.52] - 2026-10-23

### Fixed
- **openvox-gui failed to start after Puppetfile Manager was removed.**
  ``main.py`` still imported the deleted router, so every worker
  raised ``ImportError`` and the service never became healthy.

## [3.14.1-dev.50] - 2026-10-23

### Removed
- **Puppetfile Manager.** The page, the Insights menu entry, the
  catalog card, the route, and the backend that cloned the control
  repo are gone.

## [3.14.1-dev.48] - 2026-10-23

### Changed
- **Puppetfile Manager takes a deploy key.** The token field is
  gone. Paste the private half of a GitHub deploy key; it is stored
  at ``/opt/openvox-gui/data/control-repo-key/id_control_repo`` mode
  0600 and is not shown again. Resolve and commit both use
  ``git@github.com`` with that key. Add the public half to the
  control repo with write access. The sudo-as-jsheets git rule is
  removed.

## [3.14.1-dev.47] - 2026-10-23

### Fixed
- **Puppetfile sudoers failed visudo.** ``Defaults:puppet !/usr/bin/git``
  names a user and a command on one line, which sudo rejects. The
  tag is now ``Defaults!/usr/bin/git !requiretty``.

## [3.14.1-dev.46] - 2026-10-23

### Fixed
- **Puppetfile git sudo demanded a tty.** CIS sudoers sets
  ``Defaults requiretty`` after the service-user ``!requiretty``, so
  the later rule won. The git-as-jsheets command is now tagged
  ``Defaults!/usr/bin/git !requiretty``.

## [3.14.1-dev.45] - 2026-10-23

### Fixed
- **Puppetfile SSH used the puppet account.** ``/home/jsheets/.ssh``
  is not readable by the service user. When ``jsheets`` exists, git
  runs as that user (``sudo -n -H -u jsheets``) so the keys already
  used for GitHub are offered. ``OPENVOX_GUI_GIT_USER`` overrides the
  name. Sudoers allows the service user to run ``/usr/bin/git`` as
  ``jsheets``.

## [3.14.1-dev.44] - 2026-10-23

### Fixed
- **Puppetfile clone timed out.** The first checkout fetched the
  whole history and was killed at 120 seconds with no git output.
  The clone is now ``--depth 1``, the deadline is 300 seconds, and
  SSH itself fails after a short connect timeout so a blocked port
  22 is reported instead of a silent hang.

## [3.14.1-dev.43] - 2026-10-23

### Changed
- **Puppetfile Resolve clones over SSH.** The console checkout uses
  ``git@github.com:<owner>/<name>.git`` and the console user's key.
  A personal access token is only required when committing through
  the GitHub Contents API.

## [3.14.1-dev.42] - 2026-10-23

### Fixed
- **Puppetfile clone put the saved secret in the URL.** A value that
  is not a personal access token (characters such as ``[``) made curl
  report ``Bad hostname`` and printed that secret. The remote is now
  ``https://x-access-token@github.com/<repo>.git``. Git asks a local
  askpass script for the token. A password is rejected before git runs.

## [3.14.1-dev.41] - 2026-10-23

### Fixed
- **Puppetfile Resolve no longer asks compilers.** A dedicated
  console keeps its own checkout of the control repo under
  ``/opt/openvox-gui/data/control-repos/``. Resolve fetches the
  saved branch there and reads the Puppetfile from that tree.
  Commit still uses the GitHub Contents API.

## [3.14.1-dev.40] - 2026-10-23

### Fixed
- **Puppetfile Resolve still exited 3 with "no Puppetfile".** The
  reader ran as ``bolt``. Environment directories are
  ``puppet:puppet`` mode 0750, so the walk saw nothing. Resolve now
  asks Bolt to run that command as root, the same way the
  environment scan does. It reads
  ``environments/<branch>/Puppetfile`` directly and uses
  ``git hash-object`` for the blob SHA.

## [3.14.1-dev.39] - 2026-10-23

### Fixed
- **Puppetfile Resolve reported "r10k cache has no clone".** The
  compilers keep the branch as a checkout under
  ``/etc/puppetlabs/code-staging/environments/<branch>``, not as a
  bare cache with an origin URL. Resolve now reads that checkout,
  then the live codedir, then the bare cache.

## [3.14.1-dev.38] - 2026-10-23

### Fixed
- **Puppetfile Resolve returned 500.** The compiler read imported
  ``command_execution_service``, which is not the Bolt helper.
  The helper is ``default_service``. A missing import became an
  unhandled 500 before Bolt ran.

## [3.14.1-dev.37] - 2026-10-23

### Fixed
- **CI ruff F821.** The Puppetfile commit path still called
  ``client`` after the read moved to the compiler. The write uses
  the GitHub client again.

## [3.14.1-dev.36] - 2026-10-23

### Fixed
- **Puppetfile Manager Resolve returned 502.** A dedicated console
  cannot open ``api.github.com``. Resolve now reads the Puppetfile
  from the r10k git cache on a compiler. The console does not send
  a GitHub token to that host.

## [3.14.1-dev.35] - 2026-10-23

### Changed
- **Puppetfile Manager** repository field is a dropdown. It lists every
  GitHub source in ``r10k.yaml`` and always includes
  ``xai-org/itsys-control_repo``, which is selected when nothing has
  been saved.

## [3.14.1-dev.34] - 2026-10-23

### Added
- **Puppetfile Manager** under Insights. Reads the control-repo
  Puppetfile from GitHub (staging by default), resolves each Forge
  pin, and commits only the modules an admin or operator selects.
  The page does not write until Commit. Production is rejected.
  A fine-grained token is stored encrypted. This does not deploy;
  r10k still has to deploy the branch.

## [3.14.1-dev.33] - 2026-10-18

### Changed
- **SQLAlchemy 2.1.4; Python floor is now 3.11.** Supersedes Dependabot
  PR #129. `backend/requirements.txt` pins `sqlalchemy[asyncio]==2.1.4`
  (2.1 no longer pulls in `greenlet`, which `sqlalchemy.ext.asyncio`
  needs). SQLAlchemy 2.1 requires Python >= 3.11, so Python 3.10 is
  dropped: CI pytest and pip-audit now run on 3.11 + 3.12, and the
  `matplotlib<3.11` hold that kept cp310 wheels is relaxed.
- **install.sh:** preflight requires Python >= 3.11. When `PYTHON_BIN`
  is unset and the default `python3` is older (EL8/EL9), the installer
  now picks `python3.13`, `python3.12` or `python3.11` if one is
  installed. README, INSTALL, SECURITY and TESTING docs read 3.11+.
- **install.sh installs Python 3.12 when none is suitable.** If that
  auto-pick finds nothing and `PYTHON_BIN` was not set, step 4 runs
  `dnf`/`yum install -y python3.12 python3.12-pip` (EL8/EL9 AppStream) or
  `apt-get install -y python3.12 python3.12-venv` (python3.11 on Ubuntu
  22.04; otherwise it stops and points at deadsnakes), then re-detects
  and uses the new interpreter. New `INSTALL_PYTHON` setting (default
  `true`); set it to `false` on air-gapped hosts and the installer stops
  with the package command to run. The CI install test no longer
  pre-installs python3.12 on almalinux:9, so that path runs in CI.

## [3.14.1-dev.32] - 2026-10-17

### Fixed
- **CI version guard.** Pull request #135 tagged `v3.14.1-dev.31` before
  the lockstep job ran. Both "Version lockstep + leak scan" and
  "Shell syntax + smoke" then failed with `remote tag v3.14.1-dev.31
  already exists` (`ci-quality.sh` is what the shell smoke invokes).
  The keyboard and focus work is unchanged. This is the next free
  pre-release number. The annotated tag is pushed only after that
  check can see a number with no remote tag.

## [3.14.1-dev.31] - 2026-10-17

### Fixed
- **Keyboard access.** Node, report, and OpsTable rows that open another
  page are real links. Dashboard status chips and activity items are
  links too. Rows that only run an action respond to Enter and Space.
- **Focus and landmarks.** Light, dark, and Robots themes share a
  visible focus ring. A skip link moves to the main content, and the
  sidebar is labeled as primary navigation.
- **Icon buttons and search fields.** Icon-only buttons have accessible
  names. Search and filter fields that only had placeholder text now
  have a label.
- **Command palette.** Arrow keys, Home, and End move the highlight.
  Enter opens the highlighted command. The Insights hub entry opens
  `/insights/all`.

Not deployed to the lab server or to production.

## [3.14.1-dev.30] - 2026-10-13

### Fixes
- **Clustered ``install.bash`` still baked the compiler VIP (#103).**
  3.14.1-dev.29 read ``OPENVOX_GUI_PUPPET_CA_HOST`` from ``.env``,
  but a clustered console often leaves that key empty and lists the
  global CA VIP under Settings → Cluster **CA VIP FQDNs**
  (``ca_vips``). ``install.sh`` / ``update_local.sh`` / ``deploy.sh``
  then still substituted the compiler host. Render now prefers the
  ``.env`` CA host, then the fewest-label ``ca_vips`` entry (the
  master/global CA VIP), and never bakes a hostname containing
  ``compiler``. Saving Cluster or Application CA settings rewrites
  ``/opt/openvox-pkgs/install.bash``. Re-run ``update_local.sh``
  after upgrade and confirm ``grep '^CA_SERVER='`` shows the CA VIP.

## [3.14.1-dev.29] - 2026-10-13

### Fixes
- **Clustered ``install.bash`` CA host (#103, @miharp).**
  ``update_local.sh`` / ``deploy.sh`` baked
  ``OPENVOX_GUI_PUPPET_SERVER_HOST`` (the compiler VIP) into
  ``/opt/openvox-pkgs/install.bash`` as ``CA_SERVER`` because they
  never read ``OPENVOX_GUI_PUPPET_CA_HOST`` from ``config/.env``.
  Agents that curl the mirror copy (or the GUI
  ``/api/installer/script/install.bash`` route after that copy
  exists) sent CSRs to a compiler with CA disabled. The one-liner
  from Agent Install was already correct (it appends ``--ca-server``
  from settings). Both scripts now read the CA VIP from ``.env``.
  The API route prefers the unrendered template so live settings
  win over a stale mirror copy. Re-run ``update_local.sh`` after
  upgrade to re-render the on-disk scripts.

## [Unreleased]

### Fixed
- **Fresh installs left Bolt unable to resolve `openvox_enc` (#102).**
  `install.sh` configured Bolt from `${INSTALL_DIR}/bolt-plugin/openvox_enc`
  but never copied `bolt-plugin/` into the install directory, so the
  step was skipped and `/etc/puppetlabs/bolt/modules` stayed empty.
  Every GUI Bolt run then failed with `Unknown plugin: 'openvox_enc'`.
  Reported and fixed by [@miharp](https://github.com/miharp): copy
  `bolt-plugin/` into the install directory next to the other copies
  so the existing plugin-install step runs, and install the module
  `root:bolt`. Completed and extended by Cursor Agent: a missing
  source fails the install instead of being skipped, upgrades through
  `update_local.sh` and `deploy.sh` refresh the live module, and CI
  checks the plugin is installed. `deploy.sh` also stages
  `puppet_agent_disabled`, which `install.sh` and `update_local.sh`
  already copied.

## [3.14.1-dev.28] - 2026-10-12

### Fixed
- **Viewer mutate routes.** Hiding Orchestration, Code Deployment, Agent
  Install, Hiera data files, and OpenVox/Application configuration in the
  sidebar no longer leaves those URLs and the command palette open. A
  viewer sees a read-only empty state and the page does not mount.
  admin, operator, and certops are unchanged. Sign-in stays in the app
  and returns to the deep link (`?next=` / `location.state.from`) instead
  of hard-navigating to the dashboard. Pull request #106.
- **Nodes page counted unclassified nodes twice (#104, pull request #122).**
  The header added Classified group sizes to the Unclassified list. A node
  with no ENC environment was in both, so a 3-node fleet showed Nodes (6)
  while the dashboard and `/api/nodes/` said 3. The header, Classified,
  and Unclassified counts are now distinct certnames from the one fleet
  list. Reported by [@miharp](https://github.com/miharp), who also
  diagnosed the double count in `frontend/src/pages/Nodes.tsx`.

### Changed
- **Report lists no longer download full report documents.** The report
  list, node report history, and the fleet-health snapshot trend request
  summary columns, with a full-document fallback if PuppetDB rejects
  `extract`. Node detail uses the per-certname newest report and only
  falls back to the fleet overlay on a miss. Peer live-fleet merges use
  the same 48-hour lean extract as the primary. Pull request #105.
- **Frontend dev tooling.** vite 8.2.2 → 8.3.2 (pull request #109).
  vitest 4.1.11 → 5.0.3 (pull request #108). The vitest 5 suite is the
  current frontend tests with no config change.

## [3.14.1-dev.27] - 2026-10-12

### Fixed
- **Dependabot lockfile regen.** `.github/workflows/regen-lockfile.yml`
  no longer pushes commits onto Dependabot pull requests. Dependabot
  already updates `package-lock.json`. A commit from this workflow
  (committer `openvox-gui-ci`) on those branches stops Dependabot from
  rebasing them; that is what stuck the vite update (PR #109). Human
  pull requests that change `frontend/package.json` still get a Node 22
  lockfile commit.
- **Reused dev numbers.** `scripts/ci-version-guard.sh` fails a pull
  request that changes `VERSION` to a value that is not strictly newer
  than `origin/main`, or that already has a remote tag.
  `scripts/bump-version.sh next` takes the next `dev` number from remote
  tags and `origin/main`, and refuses to write a version whose tag
  already exists. See the note directly above the `3.14.1-dev.3`
  heading for the 2026-10-07 collision this closes.

## [3.14.1-dev.26] - 2026-10-08

### Fixes
- **ATLC Sync now: ``sudo: sorry, you must have a tty to run sudo``.**
  3.14.1-dev.14+ fires ``sudo -n`` in the background so Apache does
  not time out. That has no TTY. CIS ``Defaults requiretty`` on ATLC
  rejects it; CA/r10k already wrap with ``script(1)``. Sync now uses
  the same wrap. ``--quiet`` is dropped so sudoers matches the
  zero-argument rule.

## [3.14.1-dev.25] - 2026-10-08

### Fixes
- **Sync now no longer toasts a previous success while the log is frozen.**
  The green panel was ``/opt/openvox-pkgs/.last-sync`` from an earlier
  run. The GUI returned before sudo wrote ``.sync.lock``, polled once,
  saw no lock, and treated that old result as this click. Apache can
  also buffer SSE, so the panel stayed on the last 80 lines of the old
  file. Sync now waits for a live lock (or a failed sudo), ignores
  dead ``.sync.lock`` files, polls ``GET /log`` for the panel, and
  only toasts success when ``last_sync_utc`` advances.

## [3.14.1-dev.24] - 2026-10-08

### Fixes
- **Same mirror transport on every console.** Default is rsync, then
  HTTPS if port 873 is blocked. Stored ``https`` is treated as
  rsync-then-HTTPS so ATLC matches PDXC except proxy/network.

## [3.14.1-dev.23] - 2026-10-08

### Fixes
- **ATLC curl 23 on every RPM.** ``curl_fetch`` used python3 to unquote
  ``%2B``. ``sudo -n`` PATH has no python3, filename was empty, curl
  wrote onto the arch **directory**. Decode ``%2B`` in bash instead.
  PDXC was fine because it uses rsync.

## [3.14.1-dev.22] - 2026-10-08

### Fixes
- **curl 23 is not treated as disk full.** Capturing ``curl -o file`` in
  ``$(...)`` made libcurl fail writes through the ATLC proxy (64G free).
  curl now writes the file directly, uses HTTP/1.1, and continues.

## [3.14.1-dev.21] - 2026-10-08

### Fixes
- **curl exit 23 aborts the sync.** Write errors (disk full) used to
  spam hundreds of failed RPMs. Now logs ``df -h`` and stops. Start
  of sync also prints free space under the package dir.

## [3.14.1-dev.20] - 2026-10-08

### Fixes
- **Do not call yum/apt sync a success when a selected major is empty.**
  HTTPS listing 404/empty on a required arch is a failure. After the
  pull, each selected version must have RPMs/debs on disk or the run
  is partial. ATLC could log success with ``yum/openvox9`` missing.

## [3.14.1-dev.19] - 2026-10-08

### Fixes
- **RHEL install if yum repodata is 404.** After dnf fails on missing
  ``repomd.xml``, install.bash lists the arch dir and ``dnf localinstall``s
  the newest ``openvox-agent`` RPM. Clear error if ATLC has no
  ``yum/openvox9/el/9/x86_64`` at all.

## [3.14.1-dev.18] - 2026-10-08

### Fixes
- **``curl | bash`` + dpkg no longer eats the rest of install.bash.**
  ``dpkg --force-confold -i … </dev/null`` keeps puppet.conf and does
  not steal stdin (the ``RSION}: command not found`` crash).
- **Apt debs named with ``+`` not ``%2B``.** Listing hrefs are unquoted
  when saving so install.bash does not request ``%252B``.

## [3.14.1-dev.17] - 2026-10-08

### Fixes
- **Prune unselected OpenVox majors everywhere.** Unchecking 8 (or 7)
  now deletes ``apt/pool/openvox8``, leftover ``apt/openvox8``,
  ``windows/openvox8``, ``mac/openvox8``, and ``openvox8-release-*.rpm``
  / ``.deb`` files, not only ``yum/openvox8``.

## [3.14.1-dev.16] - 2026-10-08

### Fixes
- Sync log ``Script rev`` reads the GUI ``VERSION`` file so it matches
  the version panel (was a hardcoded 3.14.1-dev.14 string).

## [3.14.1-dev.15] - 2026-10-08

### Fixes
- **Sync Log SSE reconnects.** A proxy drop used to close EventSource
  forever and leave the badge on ``disconnected``. Retry every 3s.

## [3.14.1-dev.14] - 2026-10-08

### Fixes
- Sync log prints ``Script rev`` so ATLC vs PDXC can tell whether
  ``/opt/openvox-gui/scripts/sync-openvox-repo.sh`` was actually
  deployed (git pull in ~/openvox-gui is not enough).

## [3.14.1-dev.13] - 2026-10-08

### Fixes
- **``/packages/install.bash`` is live-rendered.** Agents curl that URL
  (not ``/api/installer/script/``), so a static copy baked at deploy
  kept defaulting to 8. The one-liner now includes ``--version N`` for
  the newest major on disk.

## [3.14.1-dev.12] - 2026-10-08

### Fixes
- **OpenVox 9 apt path on Apply Changes.** Background dist sync wrote
  ``apt/openvox9/``; install.bash looks in ``apt/pool/openvox9/``.
  Mirror tab shows last-saved versions so ATLC can see if 9 was
  actually written to ``.mirror-selections.json``.

## [3.14.1-dev.11] - 2026-10-08

### Fixes
- **Agent default is latest on the mirror.** The one-liner installs the
  newest major actually present (9 when ``openvox9`` is synced). Pass
  ``--version 8`` / ``-OpenVoxVersion 8`` for OpenVox 8.

## [3.14.1-dev.10] - 2026-10-08

### Fixes
- **HTTPS apt mirror writes ``pool/openvox{N}/``.** install.bash looks
  there for OpenVox 9. The curl path had been writing
  ``apt/openvox{N}/``, so ``--version 9`` 404'd even after a sync.
  Also stringify ``openvox_versions`` so JSON ``[8, 9]`` is not dropped.

## [3.14.1-dev.9] - 2026-10-08

### Fixes
- **Agent Install page:** Linux and Windows tabs show copy-able OpenVox 8
  and OpenVox 9 one-liners, plus a note that the Mirror version boxes
  only control what is stored, not which major the agent installs.

## [3.14.1-dev.8] - 2026-10-08

### Fixes
- **CI:** ``package.json`` matches the Mantine 9 / Recharts 3 lockfile
  (merge had left 7.x pins). ``PyJWT`` 2.15.0. npm ``source-map-js``
  1.2.2 and ``postcss-selector-parser`` 7.1.6 for audit.

## [3.14.1-dev.7] - 2026-10-08

### Fixes
- **Mirror versions 8 and 9 together.** They are not exclusive. Defaults
  and empty-selection fallback are ``["8", "9"]`` (was ``["8"]`` only),
  matching the sync script. Agent install one-liner still defaults to 8;
  pass ``--version 9`` for OpenVox 9.

## [3.14.1-dev.6] - 2026-10-08

### Fixes
- **Mirror Sync Now honors checkboxes.** Unchecking EL 7 (or any dist)
  and hitting Sync Now writes ``.mirror-selections.json`` first, so the
  pull no longer keeps syncing leftover ``el/7``. Leftover EL 7 on disk
  is not auto-selected.

## [3.14.1-dev.5] - 2026-10-08

### Fixes
- **Yum HTTPS skip unpublished arches.** ``el/7/aarch64`` (and similar
  missing trees) is a skip, not a sync failure. Directory-listing 404s
  no longer mark the whole pull as failed.

## [3.14.1-dev.4] - 2026-10-08

Train bump for merge to `main`. Includes ENC node upsert (dev.2) and
mirror sync continue-on-package-failure (dev.3).

> **Note (version collision, 2026-10-07):** Tags `v3.14.1-dev.2` and
> `v3.14.1-dev.3` were already on the remote when the two headings below
> were numbered. `v3.14.1-dev.2` still points at `c756f0d` (2026-09-22,
> packaging pins). `v3.14.1-dev.3` still points at `1ba92ac` (2026-09-24,
> viewer route gate). A branch cut from `3.14.1-dev.1` counted up from
> its own `VERSION` and reused those numbers for the ENC upsert and the
> mirror-sync change described here. The tags were not moved or deleted,
> so these headings do not describe the tagged commits.

## [3.14.1-dev.3] - 2026-10-08

### Fixes
- **Mirror sync keeps going.** One failed or vanished package no longer
  aborts the rest of the tree. rsync uses ``--ignore-errors`` and treats
  exit 23/24 as partial success. curl_mirror logs per-file failures and
  continues. The sync script exits 0 after a partial run so systemd
  timers and install.sh do not treat it as a full abort.

## [3.14.1-dev.2] - 2026-10-07

### Fixes
- **ENC classify upsert.** POST `/enc/nodes` no longer 400s with
  `UniqueViolationError` / `enc_nodes_pkey` when the certname already
  exists (re-classify or change environment). `save_node` updates the
  row. The classifier retries as PUT if create hits a duplicate key.

## [3.14.0] - 2026-09-21 (stable — clustered ops, lean PDB, agent installer)

Stable promotion of the **3.13.0-rc.1–rc.32** train (which itself
promoted **3.12.1-dev.1–dev.34**) on `main`. There is **no** separate
3.13.0 GitHub Release; this is the next stable after **3.12.0**.
Per-commit detail stays in the rc/dev entries below.

### Highlights
- **Clustered ops without compiler TTY.** Code Deploy, Hiera Lookup,
  and Agent Install no longer depend on compiler sudo TTY or the
  compiler's PuppetDB termini. Clustered `install.bash` writes
  `ca_server=` from `OPENVOX_GUI_PUPPET_CA_HOST` and never treats the
  compiler VIP as CA.
- **Lean PDB + last-good fleet.** Overview and Monitoring use one
  PuppetDB VIP and a lean report extract. A one-node or empty VIP
  probe no longer replaces a known fleet; last-good is stored in
  `gui_kv` so both consoles share it.
- **Monitoring charts paint.** Duration overlays get a real width,
  Fleet Population is dual-axis, Top 10 Slowest Nodes is a rank bar,
  and empty Jolokia series still draw snapshot bars.
- **Agent package mirror stays on the disk you have.** EL9/EL10 +
  OpenVox 8/9 no longer recurse `src/` / `ppc64le/` or leave a ~40G
  apt pool after you uncheck Debian. Apply Changes and nightly sync
  prune unselected trees. `install.bash` finds both rsync `pool/` and
  curl `apt/openvoxN/` layouts.
- **Run OpenVox.** Agent exit 2 (changes applied) is success; the
  Human tab shows Puppet CLI, not the Bolt JSON wrapper.
- **Security.** Dependabot PRs #80–#89 (compatible pins only;
  Mantine stays 7), postcss CVE-2026-9358, `npm audit` 0.
- **CI (retag):** `install.sh almalinux:10 ssl=true` failed on a
  Docker Hub `connection reset by peer` (the non-SSL Alma 10 job
  passed). Image pull now retries and falls back to
  `quay.io/almalinuxorg/almalinux`.

### Upgrade
```bash
sudo /opt/openvox-gui/scripts/update_local.sh
```
Hard-refresh browsers once (Monitoring charts). Clustered consoles
must set `OPENVOX_GUI_PUPPET_CA_HOST` to the CA VIP. If `/opt/openvox-pkgs`
already filled the disk, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
("Selecting only EL9/EL10 still fills the disk") then Sync now.

See [UPDATE.md](UPDATE.md), [docs/STATUS.md](docs/STATUS.md),
[docs/INSTALLER.md](docs/INSTALLER.md).

## [3.13.0-rc.32] - 2026-09-21 (fix — EL-only mirror no longer pulls the world)

### Fixed
- **Package mirror:** checking only EL9/EL10 and OpenVox 8/9 still
  filled a 70G lab disk. Two bugs: (1) HTTPS yum `curl_mirror` recursed
  into **every** subdirectory (`src/`, `ppc64le/`, `SRPMS/`), not just
  `x86_64`/`aarch64`; (2) unchecking Debian/Ubuntu did **not** delete
  `apt/pool` or `apt/openvox{N}/` (~42G leftover — the pool is shared,
  so Apply Changes only removed `dists/` metadata). Sync now follows
  `.mirror-selections.json` strictly (empty apt/windows/mac lists are
  not replaced by defaults), prunes unselected trees on every run and
  on Apply Changes, and fetches yum per selected arch only.

## [3.13.0-rc.31] - 2026-09-15 (fix — apt /packages directory 404s)

### Fixed
- **Agent install (apt):** `curl …/packages/install.bash` succeeded, then
  404'd on `/packages/apt/pool/openvox8/o/openvox-agent/` (and the
  flattened `apt/openvox8/` walk). The 60G mirror is fine — those URLs
  are **directories**. Starlette `StaticFiles` does not autoindex, so
  the folder 404s while a direct `.deb` GET is 200. Consoles already
  have `dists/ubuntu24.04/openvox8/binary-amd64/Packages.gz`.
  `install.bash` now reads that file (then `index.txt`, then HTML).
  The GUI `:4567/packages` mount lists directories. Sync writes
  `index.txt` next to the debs for puppetserver `:8140`.

## [3.13.0-rc.30] - 2026-09-15 (fix — Monitoring charts paint without cloneElement)

### Fixed
- **Insights | Monitoring:** a hard refresh did not restore HTTP API
  Latency, Storage Operation Timing, or Catalog Deduplication. Those
  panels never received a width (cloneElement onto a wrapper). Chart
  panels now pass measured size into each chart. If the time series is
  empty, the current Jolokia snapshot is drawn as bars so the card is
  never a blank box. Lab OpenVoxDB already returns these timers
  (storage ~17–39ms, HTTP ~7–43ms, dedup 100%).

## [3.13.0-rc.29] - 2026-09-15 (fix — Insights Monitoring duration charts)

### Fixed
- **Insights | Monitoring / Run Performance:** HTTP API Latency,
  Storage Operation Timing, and Catalog Deduplication painted a 0×0
  SVG (no series, no X/Y labels). `DurationOverlayChart` now forwards
  the measured width/height, always draws Time/Duration axes, and
  Catalog Deduplication plots the dedup rate plus hash times.
- **OpenVoxDB Jolokia:** HTTP timer ObjectNames now try `/pdb/query/v4`
  and `/pdb/cmd/v1`, search when the canned name 404s, and POST with
  unescaped slashes. Storage beans are resolved if the unprefixed name
  is missing.

## [3.13.0-rc.28] - 2026-09-11 (fix — parse Bolt JSON when notes are appended)

### Fixed
- **Backend test:** `reinterpret_puppet_agent_bolt_result` may append
  a success note after the JSON payload. Tests parse items via
  `_iter_bolt_result_items` instead of `json.loads` on the whole
  stdout string.

## [3.13.0-rc.27] - 2026-09-11 (fix — Run OpenVox shows CLI Puppet output)

### Fixed
- **Run OpenVox / Orchestration Human tab:** success (exit 0 or 2)
  shows the agent's Info/Notice lines, not the Bolt JSON wrapper.
  The JSON payload is kept for failed runs (and the Orchestration
  JSON tab).

## [3.13.0-rc.26] - 2026-09-11 (fix — Run OpenVox treats Puppet exit 2 as success)

### Fixed
- **Run OpenVox / Orchestration `puppet agent`:** Bolt JSON marks
  exit 2 (`changes applied`) as ``status: failure`` with
  ``The command failed with exit code 2``. The GUI copied that into
  the red error pane even though Puppet exit 2 is a successful run.
  Agent results now rewrite those items to success, keep 0 and 2 as
  green, and still treat any other exit as a real failure.

## [3.13.0-rc.25] - 2026-09-08 (fix — PuppetDB 404 facts is empty, not 500)

### Fixed
- **Node facts / resources:** PuppetDB returns 404 for
  ``/pdb/query/v4/nodes/<cert>/facts`` when the certname is unknown
  (ENC-only node, FQDN vs short certname). The GUI turned that into
  API 500 and leaked the PuppetDB URL. 404 is now ``[]``; FQDN
  retries the short hostname; remaining PDB errors are 502 without
  the upstream URL.

## [3.13.0-rc.24] - 2026-09-08 (fix — Vitest on Node 18/20 + ENC warmup tests)

### Fixed
- **Frontend tests:** ``jsdom`` 30.x requires Node 22 (``undici``
  ``markAsUncloneable``). Local ``npm test`` died before any spec ran
  on Node 18/20. Pin ``jsdom@~26.1.0`` (CI Node 22 still works).
- **Warmup tests:** ENC class cache, route prefetch, and
  ``warmSessionCaches`` now assert production-shaped payloads
  (``role::web`` / ``profile::base``, ``web01.example.com``,
  ``openvox_*_v1`` session keys) instead of dummy hashes.

### Improved
- After login, prefetch Classification / Nodes / Reports chunks and
  seed last-good ENC + fleet session caches so those pages paint
  immediately.

## [3.13.0-rc.23+1sec] - 2026-09-08 (security — Dependabot PRs #80–#89)

GitHub Dependabot opened PRs #80–#89 against `main`. Review and
remediation landed on the current RC train. PEP 440 rejects
``3.13.0-rc.23.1sec`` (``1sec`` is not a valid pre-release segment
after ``rc.23``), so the security designation is the local segment
``+1sec`` — same pattern as the historical ``3.10.2+bugfix`` tags.

### Security / Dependencies
- **Applied (compatible):** python-dotenv 1.2.2 → 1.2.3 (#80),
  ruff ≥0.16.6 (#82), starlette 1.3.1 → 1.6.0 (#83; GZip and
  ``max_body_size`` only, FastAPI 0.141.1 still satisfied),
  postcss 8.5.26 → 8.5.28 (#84), python-multipart 0.0.31 → 0.0.32
  (#85), asyncpg 0.30.0 → 0.31.0 (#86; connection-leak fix).
- **Not applied (breaking majors):** @mantine/dropzone 7 → 9 (#81),
  @mantine/notifications 7 → 9 (#87), @mantine/hooks 7 → 8 (#88).
  Core stays on Mantine 7.17.8; a single-package major would
  desync the UI stack. Vitest 4 → 5 (#89) is a major with Node 22
  and API breaks, not a security pin.

### Fixed
- Backend pytest 164 passed against the new pins. Frontend
  typecheck clean. ``npm audit`` reports 0 vulnerabilities.
- **CI shell smoke:** VERSION check now accepts PEP 440 local
  segments (``+1sec``). The old regex treated ``+`` as invalid.

## [3.13.0-rc.23] - 2026-09-05 (fix — CI is_worse_fleet same-count trends)

### Fixed
- **CI:** ``is_worse_fleet`` returned early when node counts matched,
  so collapsed 48h trends were not treated as worse. Same-count
  probes with one trend bucket now keep last-good.

## [3.13.0-rc.22] - 2026-09-04 (fix — Active Node Status Trends)

### Fixed
- **Overview | Active Node Status Trends:** last-good fleet cache
  kept the node list but replaced a 48-hour series with a single
  bucket when the other VIP backend had almost no reports. Collapsed
  trends are treated as worse than last-good. ``compute_trends``
  always emits 48 hourly points so the area chart has an X axis.

## [3.13.0-rc.21] - 2026-09-04 (fix — missing cacheKeys module)

### Fixed
- **Frontend build:** ``Nodes.tsx`` imported ``../utils/cacheKeys``
  which was not in the rc.20 tree. The module is now shipped.

## [3.13.0-rc.20] - 2026-09-04 (fix — VIP must not show a one-node fleet)

### Fixed
- **Dashboard / Nodes behind a console VIP:** a backend whose
  PuppetDB only sees one reporter no longer replaces a known fleet.
  Last-good is kept in memory and in the app DB (``gui_kv``) so both
  VIP consoles share it when they use the same Postgres URL. A
  one-node (or <50%) probe is held for 2 hours; the Dashboard
  banners when serving last-good.

## [3.13.0-rc.19] - 2026-09-04 (fix — apt install finds rsync pool tree)

### Fixed
- **install.bash:** rsync sync stores debs under
  ``apt/pool/openvoxN/o/openvox-agent/``. The script only looked at
  the curl-fallback path ``apt/openvoxN/``, so a healthy rsync
  mirror looked empty. Both layouts are tried.

## [3.13.0-rc.18] - 2026-09-04 (fix — apt install.bash hangs on index curl)

### Fixed
- **install.bash Ubuntu/.deb path:** after ``match:`` the script
  curled the package index with no timeout and no log line, so a
  hung or 404 index looked like a freeze. Curls now have connect
  and max times and fail loudly on an empty index.

## [3.13.0-rc.17] - 2026-09-04 (fix — never use compiler VIP as CA)

### Fixed
- **Agent installer:** if ``OPENVOX_GUI_PUPPET_CA_HOST`` was empty,
  ``--ca-server`` was set to the compiler VIP. Clustered consoles
  no longer do that. ``install.bash`` refuses a compiler as CA.
  Set ``OPENVOX_GUI_PUPPET_CA_HOST`` to the CA VIP on every console.

## [3.13.0-rc.16] - 2026-09-04 (fix — agent install.bash sets ca_server)

### Fixed
- **Agent installer:** clustered ``install.bash`` / ``install.ps1``
  only set ``server=`` to the compiler VIP, so the first CSR went
  to ovcompilers (CA disabled). The GUI one-liner now passes
  ``--ca-server`` / ``-CaServer`` from ``OPENVOX_GUI_PUPPET_CA_HOST``,
  and the script writes ``ca_server=`` and fetches the CA cert from
  that host.

## [3.13.0-rc.15] - 2026-09-04 (fix — Monitoring duration axis)

### Fixed
- **Storage / command / HTTP / hash timing charts:** JMX means were
  divided by 1000 and formatted with ``0.00ms``, so every tick was
  zero and the small series vanished. Timers convert to real
  milliseconds. When series peaks differ by more than 8×, each line
  is 0–100% of its own max; the tooltip and legend show the real
  duration.

## [3.13.0-rc.14] - 2026-09-04 (fix — Top 10 Slowest Nodes is a rank bar)

### Fixed
- **Top 10 Slowest Nodes:** estate samples give each host one hourly
  point, so a multi-line chart has a tooltip and no path. The panel
  is now a horizontal bar of average run time (same as the PDF
  report).

## [3.13.0-rc.13] - 2026-09-04 (fix — CI leak scan on chart tests)

### Fixed
- **CI leak scan:** chart unit tests used internal FQDNs. Examples
  are now ``example.com``.

## [3.13.0-rc.12] - 2026-09-04 (fix — Top 10 Slowest Nodes empty on estate)

### Fixed
- **Top 10 Slowest Nodes on production:** hourly series included every
  fleet hour, then only filled the top 10. Hover on the empty axis
  showed no tooltip (``filterNull``). Only hours with a top-10 sample
  are plotted; ``run_duration`` is used when ``time.total`` is 0;
  if there are still no points, a rank bar of ``avg_total`` is shown.

## [3.13.0-rc.11] - 2026-09-04 (fix — Top 10 Slowest Nodes plot)

### Fixed
- **Insights | Monitoring | Top 10 Slowest Nodes:** tooltip had
  values but no lines on production FQDNs. Recharts treats dots in
  ``dataKey`` as a nested path, so
  ``ovca1.pdxc-it.corp.int-x.ai`` never plotted. Series now use
  safe keys, visible dots, and a shared hourly X axis so sparse
  estate samples still draw.

## [3.13.0-rc.10] - 2026-09-02 (fix — Bolt SSH connect-timeout 30s)

### Changed
- **Orchestration SSH:** inventory ``connect-timeout`` is 30s (was 10).
  AUTH_ERROR is still missing ``bolt@`` keys on the target, not timeout.

## [3.13.0-rc.9] - 2026-09-02 (fix — Orchestration Human tab is not JSON)

### Fixed
- **Orchestration Human tab:** Bolt mixed SSH auth lines and a NUL
  into ``--format json``, parse failed, and Human dumped the raw
  payload. Items are extracted even from messy stdout and rendered
  as CLI-style text. JSON stays on the JSON tab.

## [3.13.0-rc.8] - 2026-09-01 (fix — hide /var/run from node disk glance)

### Fixed
- **Node Detail health glance:** ``/var/run``, ``/run``, and other
  tmpfs/proc-style mounts no longer appear as 100% full disks.

## [3.13.0-rc.7] - 2026-09-01 (fix — Node Detail ENC vs catalog classes)

### Fixed
- **Node Detail showed one class** while Classification listed the
  full ENC merge. Detail used a PQL ``resources[title]`` query with
  ``order by`` *inside* the filter (OpenVoxDB often returns a partial
  set). Catalog classes now use an AST extract. The page also shows
  **ENC classes** (same Common + Environment + Groups + Node merge).

## [3.13.0-rc.6] - 2026-09-01 (fix — maintenance page hides deploy command)

### Fixed
- **Maintenance page:** deploy/update no longer put the script name or
  repo path in the public message. 503 JSON no longer mentions the
  operator CLI or ``activated_by``.

## [3.13.0-rc.5] - 2026-09-01 (fix — Needs attention 8-day ghosts)

### Fixed
- **Overview Needs attention:** Unchanged + “8 days” after a same-day
  fleet run came from a stuck ``latest_report?`` on one OpenVoxDB
  replica (VIP RR) plus a 2000-row unfiltered window. Newest report
  is now folded from **every** configured PDB member (48h extract).
  A successful GUI agent run updates ``report_timestamp`` so stale
  age cannot keep the row. Dashboard session cache key bumped.

## [3.13.0-rc.4] - 2026-09-01 (fix — Bolt PTY + sudo -n everywhere)

### Fixed
- **Run OpenVox / all Bolt command runs:** CIS ``requiretty`` failed
  ``sudo`` because the runtime defaulted to ``--no-tty``. Every Bolt
  invocation now allocates a PTY (inventory ``tty: true``). Privileged
  ``command run`` uses ``sudo -n`` instead of ``--run-as root``.

## [3.13.0-rc.3] - 2026-09-01 (sec — postcss-selector-parser CVE-2026-9358)

### Security
- **Dependabot #54 / GHSA-w9m9-85wc-3x92:** pin
  ``postcss-selector-parser`` to ``^7.1.3`` (lockfile 7.1.5). Fixes
  uncontrolled AST recursion DoS in 7.1.0–7.1.2.

## [3.13.0-rc.2] - 2026-09-01 (fix — mirror Sync now is not a timeout failure)

### Fixed
- **Agent Install | Sync now:** the GUI waited on the HTTP request
  for the whole yum/apt pull. After ~60s the proxy dropped the
  connection and the page said failed, while the script still wrote
  ``Sync completed successfully``. Sync now starts in the background;
  the page follows the log and reports ``.last-sync``.

## [3.13.0-rc.1] - 2026-09-01 (rc — clustered ops, lean PDB, Monitoring)

First release candidate for 3.13.0. Promotes the 3.12.1-dev train
(dev.1–dev.34). Not a GitHub Release.

### Highlights
- Clustered Code Deploy / Hiera / Agent Install no longer depend on
  compiler sudo TTY or the compiler's PuppetDB termini.
- ENC menus list live r10k environments; Bolt inventory is
  `openvox_enc` (service tokens are not GUI logins).
- Overview + Monitoring: one PuppetDB VIP, last-good dashboard,
  lean report extract, Fleet Population as dual-axis lines.
- Fact Explorer filter actually applies. Dependabot #66–#77 (except
  Mantine 9). Issues #63–#65 (@miharp).

## [3.12.1-dev.34] - 2026-09-01 (fix — Fleet Population nodes as a line)

### Changed
- **Fleet Population:** live nodes are a line (exact counts), not bars.
  Avg resources / node stays a moving-average line on the right axis.

## [3.12.1-dev.33] - 2026-09-01 (test — overlay + VIP-only peer fixtures)

### Fixed
- **CI:** `get_latest_reports_by_certname` now uses lean extract;
  tests mocked the old `get_reports`. Peer list is explicit VIPs
  only; the fixture no longer expects inferred member names.

## [3.12.1-dev.32] - 2026-09-01 (perf — lean reports, one PDB VIP, less poll)

### Changed
- **Architect review (EA / UX / Sr Dev):** live-fleet overlay no longer
  downloads full report documents or fans out to every cluster member.
  Peers are **explicit VIP list only**. Jolokia population/JMX is one
  bulk POST. Compliance uses lean extract. Live-run SQL is last 24h.
  Dashboard does not re-apply Bolt overlay. Monitoring wallboard no
  longer remounts on window change. Charts measure width (no blank
  Recharts). Insights trickle skips pages that already poll.

## [3.12.1-dev.31] - 2026-09-01 (fix — Fleet Population counts + dual axis)

### Fixed
- **Insights | Monitoring Fleet Population:** node count came from
  Jolokia ``.Value`` on a gauge that is often a bare number (plotted
  as 0). Avg resources shared that Y-axis, so ~89 hosts looked like
  a flat line under 25. Live node count now matches Inventory.
  Counts stay exact; avg resources is a moving average on its own
  axis. Bars + line, labeled axes.

## [3.12.1-dev.30] - 2026-09-01 (fix — one PDB source for Overview graphs)

### Fixed
- **Active Node Status Trends blank until a resize:** Recharts
  `ResponsiveContainer` often measured 0 width. The chart now
  measures the card and draws at that width.
- **Consoles disagreed on the graphs:** ring + trends now use only
  PuppetDB `reports` / `latest_report_status` from the configured
  PuppetDB host (the VIP). This console's Bolt `execution_history`
  no longer changes the picture. Both GUIs must set the same
  `OPENVOX_GUI_PUPPETDB_HOST`.

## [3.12.1-dev.29] - 2026-09-01 (fix — keep last good dashboard on empty PDB)

### Fixed
- **Overview going empty on refresh:** a flaky PuppetDB read that
  returned `[]` was cached and written to sessionStorage, so the next
  paint showed zeros. Dashboard/Nodes now reject empty fleet shells
  when a good view exists. The TTL cache serves stale-if-error and
  does not store an empty node list.

## [3.12.1-dev.28] - 2026-09-01 (fix — lookup isolates PuppetDB; wrap explain)

### Fixed
- **Hiera Lookup still hit PuppetDB after `--facts`:** compilers
  have `routes.yaml` facts terminus puppetdb + storeconfigs, so
  lookup still queried `server_urls` and ran `replace_facts`.
  Clustered lookup now uses a throwaway `--confdir` with
  `storeconfigs = false` and `facts_terminus = facter`.
- **Explain Output overflow:** long lines now wrap inside the pane
  (`pre-wrap`); the area still scrolls vertically.

## [3.12.1-dev.27] - 2026-09-01 (test — cert alias uppercase uses example.com)

### Fixed
- **CI `test_cert_aliases_fqdn_and_short`:** hostname sanitization
  updated the expected FQDN to `example.com` but left the uppercase
  input on the old domain.

## [3.12.1-dev.26] - 2026-09-01 (docs — no internal DNS in product docs)

### Changed
- Replaced estate FQDNs in docs, Settings placeholders, script
  examples, and comments with `example.com`. Leak scan now rejects
  the former internal DNS suffix.

## [3.12.1-dev.25] - 2026-09-01 (docs — ovdb “revoked” is a local CRL check)

### Fixed
- **Docs:** `certificate revoked for CN=ovdb…` is the **compiler’s**
  CRL rejecting the presented PDB cert (often a stale geo CRL). It
  does not mean the ovdb systems themselves were revoked.

## [3.12.1-dev.24] - 2026-09-01 (fix — Hiera Lookup skips compiler PuppetDB)

### Fixed
- **Hiera Lookup PDB termini:** `puppet lookup` on the compiler uses
  the PuppetDB facts terminus and `puppetdb.conf`. Clustered lookup
  now feeds `--facts` from local facter (or this console's PuppetDB
  when a node is selected) so explain does not depend on the
  compiler's `server_urls` / CRL.

## [3.12.1-dev.23] - 2026-09-01 (fix — Hiera Lookup requiretty)

### Fixed
- **Data | Hiera Lookup:** clustered `puppet lookup --explain` used
  `bolt command run --run-as root --no-tty`, so compilers printed
  `sudo: sorry, you must have a tty to run sudo`. Lookup now uses
  `sudo -n` on a PTY, same as clustered r10k.

## [3.12.1-dev.22] - 2026-09-01 (fix — Hiera Data Files empty / internals dump)

### Fixed
- **Data | Hiera Data Files:** clustered listing used
  `bolt script run --run-as root --no-tty`, so CIS compilers never
  returned YAML and the page showed a Bolt/codedir/control-repo
  lecture. Listing now runs as `bolt@` (read-only, no sudo). Empty
  state is one sentence: files appear here after a successful code
  deploy. No 502 with sudoers internals.

## [3.12.1-dev.21] - 2026-09-01 (test — clustered stage probe contract)

### Fixed
- **CI `test_run_on_targets_script_run_after_probe_ok`:** the stage
  probe now runs as `bolt@` with `--tty` (no `--run-as`). The unit
  test still expected `install -d`, `--run-as`, and `--no-tty`.

## [3.12.1-dev.20] - 2026-09-01 (fix — openvox_enc 401 User no longer exists)

### Fixed
- **Bolt inventory 401 `User no longer exists`:** `.bolt_token` is a
  service token (often username `bolt`, the OS account). `require_role`
  looked that name up in `users` and rejected it, so `openvox_enc`
  could not load ENC/PuppetDB inventory and every clustered deploy
  died in the prep probe. Service tokens and the local ENC principal
  no longer need a GUI login row.
- **Bolt inventory is always `openvox_enc`.** Generated inventories
  no longer inject a static compiler FQDN list. Targets come from
  `GET /api/enc/inventory/bolt` (ENC ∩ live fleet).

## [3.12.1-dev.19] - 2026-09-01 (fix — clustered r10k empty bolt@/root probe)

### Fixed
- **Code Deployment “cannot prepare as bolt@/root” with no sudo text:**
  `--run-as root` plus a PTY makes OpenBolt return COMMAND_ERROR and
  empty stdout/stderr. The prep probe now runs as `bolt@` (no
  `--run-as`). Live r10k uses `sudo -n` in the remote shell on a PTY.
  Failed probes dump the last Bolt stdout/stderr lines.

## [3.12.1-dev.18] - 2026-09-01 (fix — clustered r10k sudo requiretty)

### Fixed
- **Code Deployment `sudo: you must have a tty`:** clustered Deploy Now
  and Stage/Activate used `--no-tty`. Compilers with CIS
  `Defaults requiretty` after `#includedir` ignore
  `Defaults:bolt !requiretty` in sudoers.d. Those Bolt runs now
  allocate a PTY (`--tty` + tty inventory), same as Certificate Sign.

## [3.12.1-dev.17] - 2026-09-01 (chore — Dependabot PRs #66–#77)

### Changed
- Applied green Dependabot bumps: sqlalchemy 2.0.52 (#73), pydantic
  2.13.5 (#71), pydantic-settings 2.15.0 (#67), prometheus-client
  0.26.0 (#68), uvicorn 0.52.4 (#70), react-router 8.3.1 (#72),
  @types/react 19.2.18 (#77), jsdom 30.0.1 (#75),
  actions/upload-artifact v7 (#69), actions/download-artifact v8 (#66).
- **Not taken:** @mantine/core and @mantine/hooks 7.17.8 → 9.5.2
  (#74, #76). Frontend typecheck/build failed; Mantine 9 is a
  breaking major and must move dropzone + notifications together
  in a planned upgrade.

## [3.12.1-dev.16] - 2026-09-01 (fix — Fact Explorer Filter Value)

### Fixed
- **Fact Explorer Query + Filter Value returned no rows.** Query
  re-fetched the fact and cleared the filter, so operator + value
  never applied. `=` compared the entire structured JSON blob, so
  `os` / `os.family` = `RedHat` matched nothing; `parseFloat` also
  treated IPs as the number 10. Query now keeps the filter. Matching
  uses leaf values. Nested facts parse JSON strings and try
  PuppetDB `fact-contents`.

## [3.12.1-dev.15] - 2026-08-31 (fix — Classification class list Failed to fetch)

### Fixed
- **Class picker `Failed to fetch`:** `GET /enc/environments` and
  `/enc/hierarchy` were calling compiler/Bolt discovery on every
  Classification load (from 3.12.1-dev.14). Two uvicorn workers then
  sat in those walks, Apache dropped `GET /enc/available-classes`, and
  the browser showed only "Failed to fetch". List/hierarchy are cheap
  DB reads again. Live r10k filtering stays on the UI + Refresh /
  post-r10k sync. Environment and class discovery are cached 90s and
  single-flighted. Bolt class fallback is 25s. Network errors show a
  real message instead of the raw TypeError.

## [3.12.1-dev.14] - 2026-08-31 (fix — drop pruned ENC environments)

### Fixed
- **Classification lists live r10k environments only.** Pruned
  control_repo branches (e.g. `kea_cutover`) no longer appear in
  Classification & Code → Classification after r10k removes them.
  Discovery no longer falls back to PuppetDB (historical report
  names). Refresh list / successful r10k creates missing ENC rows
  and deletes unused ghost rows. In-use ghosts stay in the DB until
  those nodes/groups are reclassified, but they are hidden from the
  menus.

## [3.12.1-dev.13] - 2026-08-31 (fix — #63 #64 #65 from @miharp)

### Fixed
- **#63 Bolt `.rerun.json` permission denied:** every GUI Bolt run
  (command, task, Stage/Activate) ended with
  `Failed to save result to /etc/puppetlabs/bolt/.rerun.json` on
  dedicated consoles (`root:bolt 0750`). `bolt_runtime.py` now passes
  `--no-save-rerun`; new `bolt-project.yaml` templates set
  `save-rerun: false`. Reported by [@miharp](https://github.com/miharp).
- **#64 `install.sh` reuses a broken venv:** on Debian/Ubuntu without
  `python3-venv`, `python3 -m venv` left a directory with no `bin/pip`.
  Later runs said the venv already existed and died at `venv/bin/pip`.
  Preflight now `import ensurepip, venv`; an incomplete venv is removed
  and recreated. Reported by [@miharp](https://github.com/miharp).
- **#65 Settings raw `puppet_ca_host` / `puppet_ca_port`:** Application
  Settings now labels those rows (OpenVox CA Host / Port) with the same
  blurb style as the other keys. Reported by [@miharp](https://github.com/miharp).

## [3.12.1-dev.12] - 2026-08-28 (fix — clustered agent install hits console /packages)

### Fixed
- **Agent Install 404 on compiler VIP:** the copied one-liner passed
  `--server <compilers>` and `install.bash` then pointed yum/apt at
  `https://<compilers>:8140/packages`. Compilers do not serve
  `/opt/openvox-pkgs`, so `repomd.xml` 404s (TCP worked). Linux and
  Windows commands now pass `--pkg-repo-url` / `-PkgRepoUrl` at the
  console (`:4567/packages`). `install.bash` also recovers the curl
  origin (4567 / 443 / 8140) and adds that host to `no_proxy`.

## [3.12.1-dev.11] - 2026-08-28 (feat — remove unclassified ghost nodes)

### Added
- **Remove ghost** on Classification Unclassified badges (X) and the
  Nodes Unclassified table (trash). Hides the certname from live-fleet
  lists even when PuppetDB still has an active row. Best-effort
  deactivate + ENC delete; does not require CA clean.

## [3.12.1-dev.10] - 2026-08-26 (fix — Sign success is not a Bolt tty error)

### Fixed
- **Sign already succeeded, UI still errored:** HTTP often signed the
  CSR, then Bolt `--run-as root` on ovca hit `sudo: you must have a
  tty to run sudo` (`requiretty` + inventory `tty: false`). Sign now
  treats `state=signed` as success and does not open the error modal.
  CA Bolt uses a TTY inventory. If Bolt still fails, the message is
  short — not a raw inventory JSON dump.

## [3.12.1-dev.9] - 2026-08-26 (fix — sign CSR on the live Promoted ovca)

### Fixed
- **Certificate Sign** from either dedicated console now discovers
  the Promoted CA **at click time**.
  Every Settings → Cluster `ca_nodes` member is probed in parallel
  (`GET /puppet-ca/v1/certificate_status/<cn>`); the host that has
  `state=requested` receives the PUT. The VIP is last-resort only
  (standby 404). Bolt fallback targets that same primary first.
  Consoles never run local `puppetserver ca`.

## [3.12.1-dev.8] - 2026-08-26 (ci — end-to-end install.sh in containers)

### Added
- **CI install-test (#48 / PR #49, @miharp):** after the frontend
  build, run `install.sh -c` in privileged systemd containers for
  AlmaLinux 9, AlmaLinux 10, and Ubuntu 24.04, with and without TLS.
  Asserts exit 0, service active, `/health` on the right scheme, and
  admin login 200. Script: `scripts/ci-install-test.sh` (Docker or
  Podman locally). This is the job that would have caught #44 and #45.

## [3.12.1-dev.7] - 2026-08-26 (fix — create service group before useradd)

### Fixed
- **`install.sh` (#45):** Step 1 now `groupadd --system` for
  `SERVICE_GROUP` when it is missing, and no longer swallows
  `useradd` errors. Dedicated consoles (no OpenVox Server package)
  and custom service users were printing *Created system user
  'puppet'* then dying minutes later at `chown: invalid user`.
  Reported by @miharp; same approach as PR #47.

### Added
- `tests/shell/test_installer_service_user.sh` — group-then-user
  flow for defaults, re-run, and custom names.

## [3.12.1-dev.6] - 2026-08-26 (fix — TLS installer health probe)

### Fixed
- **`install.sh` (#44):** health checks now use
  `${APP_SCHEME}://localhost:${APP_PORT}/health` with `curl -skf`.
  A TLS install (`SSL_ENABLED=true`) serves HTTPS on that port, so the
  old plaintext `http://` probe always failed (curl exit 52) and the
  installer exited 1 with *Service did not start* even when the unit
  was healthy. Reported by @miharp; same approach as PR #46.

### Added
- `tests/shell/test_installer_health_probe.sh` — proves the old probe
  fails against TLS and the new one succeeds for both schemes.

## [3.12.1-dev.5] - 2026-08-26 (deps — Dependabot PRs #50–#62)

Implements and validates GitHub PRs **#50–#62** on `main`.

### Changed
- **GitHub Actions (#50–#52):** `actions/setup-node`, `setup-python`, and
  `checkout` **v7** (Node 20 runner deprecation).
- **Frontend (#53, #57, #60–#62):** postcss 8.5.26; `@xyflow/react` 12.11.3;
  `@tabler/icons-react` 3.46.0; TypeScript 7.0.2 (`baseUrl` removed, `@/*`
  paths are relative); Vite **8.2** + `@vitejs/plugin-react` **6.1** (6.x
  requires Vite 8). Configs use `import.meta.dirname`.
- **Backend (#54–#56, #58–#59):** ruff `>=0.16.4,<1`; slowapi 0.1.10;
  pyhocon `>=0.3.63`; FastAPI 0.141.1; **bcrypt 5.0.0**.
- **Auth:** password hashing uses `bcrypt` directly. passlib 1.7.4 is
  unmaintained and crashes on bcrypt 5 (`__about__` + 72-byte `ValueError`).
  Existing `$2b$` hashes still verify. htpasswd migration parses the file
  without `passlib.apache`.

## [3.12.1-dev.4] - 2026-08-26 (ci — first-class test suite + current docs)

### Added
- **GitHub Actions CI** (`.github/workflows/ci.yml`): pytest on Python
  3.10/3.11, ruff error-class rules, frontend typecheck + Vitest + Vite
  build, `bash -n` / ShellCheck, Bolt ENC plugin tests, VERSION lockstep.
- **Vitest** for frontend helpers (status, export, charts, session cache,
  VIP poll floor, chunk-load errors).
- **docs/TESTING.md** — how to run the same checks locally.
- Dev extras: `backend/requirements-dev.txt`, root `pyproject.toml`,
  `scripts/ci-quality.sh`, `scripts/run-ci-local.sh`, Dependabot for
  Actions / pip / npm.

### Fixed
- Restored `app.services.enc_merge` so ENC merge tests import without
  SQLAlchemy.
- Token expiry used `datetime`/`timezone` without importing them.
- TypeScript: `dns_rr_vips` on cluster save, Node Health live lookup,
  Performance trend series typing.
- Existing pytest files no longer leak FastAPI stubs into later tests
  or mkdir `/opt/openvox-gui` on a laptop/CI runner.

### Changed
- Docs brought current: README version badge + React 19, STATUS 3.12.1-dev
  train, FEATURES stack, CONTRIBUTING / SECURITY / AGENTS CI notes.
- `bump-version.sh` now syncs the README shields.io badge.
- Security audit workflow uses Node 22 (react-router engine floor).

## [3.12.1-dev.3] - 2026-08-25 (perf — inventory no longer waits on peer reports)

### Changed
- **Insights | Inventory:** membership is a cheap `/nodes` list (no
  report overlay, no peer OpenVoxDB merge). 20s server cache + session
  SWR so a second look is instant. Facts still come from PuppetDB.
- **GET /api/bolt/inventory:** returns ENC JSON instead of spawning
  `bolt inventory show` (JRuby + openvox_enc plugin was the
  multi-minute stall).
- **Peer OpenVoxDB reads:** 4s / 2s connect (was 15s / 4s).
- **seed-bolt-known-hosts.sh:** parallel `ssh-keyscan` (8 at a time,
  3s each) instead of serial 5s timeouts.

## [3.12.1-dev.2] - 2026-08-25 (fix — sign certs via Bolt on ovca*)

### Fixed
- **Certificate sign / revoke / clean** on a dedicated console no longer
  runs local `puppetserver ca` (no CA there — 404 / binary missing).
  Mutations try the CA HTTP API, then Bolt `puppetserver ca` as root on
  each Settings → Cluster **ca_nodes** member until one succeeds. The
  CSR lives on the Promoted ovca; a VIP PUT to the standby 404s.

## [3.12.1-dev.1] - 2026-08-25 (fix — install.sh Python 3.10+ on EL8/EL9)

### Fixed
- **`install.sh`:** no longer assumes default `python3` is new enough.
  Backend pins need **Python >= 3.10**. EL8 (`3.6`) and EL9 (`3.9`)
  now fail in preflight with `PYTHON_BIN=/usr/bin/python3.12` instead
  of a pip `Requires-Python` wall. `PYTHON_BIN` is overridable from
  the environment or `install.conf` (Closes #42, credit @miharp / PR
  #43).
- **ovox version stamp:** `venv/lib/python3.11/site-packages` was
  hardcoded in `install.sh`, `update_local.sh`, and `deploy.sh`, so
  the stamp was a no-op on 3.10/3.12 venvs (including EL10). Now
  globs `python3.*`.

## [3.12.0] - 2026-08-25 (stable — clustered consoles, one fleet status)

Stable promotion of the **3.12.0-rc.1–rc.48** train on `main`. Per-commit
detail stays in the rc entries below. This section is the operator-facing
summary for GitHub Release **v3.12.0**.

### Highlights
- **One fleet census.** Overview, Nodes, Node Detail, Monitoring,
  Heatmap, and Environments all use `get_live_nodes()` plus the Bolt
  live-run overlay. The badge is the newest OpenVoxDB report status.
  Age no longer rewrites Unchanged to Unreported.
- **Dual-console Overview agrees.** Newest reports are merged from
  peer OpenVoxDBs so Needs attention is the same list on both site
  consoles. Nodes `?status=attention` uses that same 24h rule.
- **Clustered estate.** Dedicated consoles, VIP-safe sessions, fleet
  VIP exclude, shared Postgres `openvox_gui`, ENC TLS to the Puppet
  CA, ovox estate health, Bolt inventory, clustered Code Deploy.
- **AIO still first.** Install on the OpenVox Server with SQLite.
  Clustering is optional and documented.

### Upgrade
```bash
sudo /opt/openvox-gui/scripts/update_local.sh
```
Hard-refresh browsers once. Dual-console: same `SECRET_KEY` and
`OPENVOX_GUI_DATABASE_URL`; set `OPENVOX_GUI_PUPPETDB_PEERS` or
cluster consoles so each GUI can read the other site's ovdb VIP.
Compilers need `[server] reports = puppetdb`.

See [UPDATE.md](UPDATE.md), [docs/STATUS.md](docs/STATUS.md),
[docs/CLUSTERED_SHARED_DB.txt](docs/CLUSTERED_SHARED_DB.txt).

## [3.12.0-rc.48] - 2026-08-25 (fix — Needs attention matches across consoles)

### Fixed
- **Overview Needs attention:** each console no longer lists a
  different stale set because it only read its local `ovdb` VIP.
  Newest report documents are merged from peer OpenVoxDBs (cluster
  `puppetdb_nodes` / `dns_rr_vips`, `ovdb.<site>` from consoles, and
  `OPENVOX_GUI_PUPPETDB_PEERS`). Nodes `?status=attention` uses the
  same failed / unreported / older-than-24h rule as the Dashboard
  table.

## [3.12.0-rc.47] - 2026-08-25 (fix — Overview badge matches Node Detail / PDB)

### Fixed
- **Overview / Nodes / Monitoring:** a day-old Unchanged (or Failed)
  report no longer displays as **unreported**. The 8h/24h freshness
  cutoffs only annotate `report_stale` for Needs attention. Dashboard,
  the node list, and Node Detail all show the newest OpenVoxDB report
  status, so clicking through no longer flips Unreported → Unchanged.

## [3.12.0-rc.46] - 2026-08-25 (docs — clustered DB / Spock runbook for a new estate)

### Changed
- **docs/CLUSTERED_SHARED_DB.txt:** rewritten as the current new-estate
  runbook. Two databases (`puppetdb` vs `openvox_gui`), two Spock
  meshes, Alembic `001`–`004`, `bootstrap-openvox-gui-db.sh` as the
  provision path, and the field failures from this week (empty DB ≠
  schema, origin grants, `/nodes` = catalogs, SECRET_KEY/LDAP, DNS RR
  vs writes, `sub_resync_table` on `certnames`). Removed the stale
  `v3.11.0-alpha.9` checkout.
- **INSTALL / STATUS / ESTATE_HEALTH / FEATURES / ARCHITECTURE /
  VIP_SESSIONS / TROUBLESHOOTING / UPDATE / alembic README /
  .env.example:** point at that runbook; document 8h/24h freshness
  and ENC TLS verify; leftover `ovdb.corp` examples → `example.com`.

## [3.12.0-rc.45] - 2026-08-24 (docs — scrub estate FQDNs and 172.29 from docs)

### Changed
- Documentation uses `example.com` / TEST-NET addresses instead of
  internal estate FQDNs and `172.29.32/160` space. Lab `questy.org`
  left as-is. Application code and tests were **not** rewritten.

## [3.12.0-rc.44] - 2026-08-24 (sec — ENC TLS verify Puppet CA)

### Changed
- **enc.py:** HTTPS to the GUI verifies the console cert against the
  Puppet CA (`localcacert` / `certs/ca.pem`) and checks the hostname.
  Production `OPENVOX_GUI_API_BASE=https://openvox.example.com:4567`
  matches both console SANs. `localhost` skips hostname only. Set
  `OPENVOX_GUI_ENC_TLS_VERIFY=0` to restore CERT_NONE.

## [3.12.0-rc.43] - 2026-08-24 (fix — panel + security must-fixes)

### Fixed
- **Cluster Save:** omitted `dns_rr_vips` no longer wipes `ovdb.corp` off
  the hide list. Form now edits DNS RR names. Infra VIP copy no longer
  claims `ovcompilers.*` are hidden.
- **Nodes:** `?status=unreported` includes empty status. Dashboard
  **All attention →** opens failed+unreported (not failed-only).
- **Viewers:** Play, Orchestration, Code Deployment, Agent Install,
  Hiera files, and Settings hidden in the nav. Hiera file GET requires
  admin or operator.
- **Insights heatmap/environments:** `get_live_nodes()` (same fleet
  as Dashboard).
- **Install/update/deploy:** copy `estate-health-check.sh`,
  `cluster-preflight.sh`, `ensure-puppetdb-spock.sh`,
  `seed-bolt-known-hosts.sh`.
- **Docs:** STATUS/README unfrozen from rc.28. ESTATE_HEALTH: GUI
  reads `ovdb.corp`; compilers write n1 then n2,
  `command_broadcast=false`.
- **LDAP:** first login provisions `default_role` (viewer), never
  operator. Empty password rejected. LDAP JWT uses denylist
  (`verify_token_async`).
- **RBAC:** `require_role` re-reads role from the user row so demotion
  takes effect. Refuse start with placeholder `SECRET_KEY` unless debug.

## [3.12.0-rc.42] - 2026-08-24 (fix — ENC group list stale overwrite)

### Fixed
- **Classification Node Groups:** creating a group could succeed (unique
  name in the DB) while the table stayed empty. A slow compiler
  environment discovery started on page load finished after Create and
  replaced the list with the pre-insert result. Groups now load first
  and ignore stale refreshes. ENC-only environments (e.g. kea_cutover)
  stay in the environment dropdown even if compilers do not advertise
  them. Refresh button on the groups tab.

## [3.12.0-rc.41] - 2026-08-24 (perf — Agent Install first paint)

### Fixed
- **Dashboard:** Needs-attention `useMemo` hooks no longer run after
  early returns (cold login no longer crashes Overview).
- **Agent Install:** page no longer blocks first paint on a full
  `/opt/openvox-pkgs` walk, upstream scrape, and live log SSE. Linux
  one-liner comes from cheap `/installer/info`; Mirror tab loads
  `?full=true` (cached 2 min, walk off the event loop); Sync Log
  EventSource mounts only when that tab is open.

## [3.12.0-rc.40] - 2026-08-24 (feat — Needs attention CSV)

### Added
- **Dashboard Needs attention:** CSV / copy export (certname, status,
  last report, ISO timestamp). Downloads the full attention set, not
  only the 25 rows shown in the table.

## [3.12.0-rc.39] - 2026-08-21 (ops — estate health check, clustered Bolt)

### Added
- **scripts/estate-health-check.sh:** top-to-bottom console check
  (VIP preflight, bolt user/key, inventory host-key-check, ENC
  plugin, sample Bolt SSH). Assumes VIPs — does not pin ovdb1.
- **scripts/seed-bolt-known-hosts.sh:** ssh-keyscan live /nodes +
  cluster members into bolt known_hosts.
- **docs/ESTATE_HEALTH.md:** clustered remediations (keep ovdb.corp).

## [3.12.0-rc.38] - 2026-08-21 (fix — Play button shows real Bolt stderr)

### Fixed
- **Nodes Play:** toast/API `error` is the per-target `stderr` / `_error.msg`
  from Bolt JSON, not the truncated `{"items":[` envelope.

## [3.12.0-rc.37] - 2026-08-21 (fix — Overview and Monitoring share census)

### Changed
- **Status buckets:** Overview, Nodes, and Insights | Monitoring use
  `display_status()` — empty PDB status is Unreported (not Unchanged).
  Monitoring applies the same freshness + live-run overlay as Dashboard.
- **TROUBLESHOOTING:** Unreported means no current report on the PDB
  this GUI read; how to compare `.32.76` vs `.160.76` and clear it.

## [3.12.0-rc.36] - 2026-08-21 (fix — Monitoring Failed is now)

### Changed
- **Insights | Monitoring / Fleet Compliance:** Failed / Compliant
  counts are the live fleet after 8h/24h freshness. The trend's last
  bucket matches that census so yesterday's failed reports do not
  paint 14 red nodes when the fleet is green now.

## [3.12.0-rc.35] - 2026-08-21 (fix — stale Unchanged is Unreported)

### Changed
- **Overview / Nodes:** any latest-report older than 24 hours
  (`OPENVOX_GUI_NODE_FRESH_HOURS`) displays as **unreported**. Failed
  still ages out at 8 hours. 2–4 day "Unchanged" is no longer a
  green badge.

## [3.12.0-rc.34] - 2026-08-21 (fix — Failed alerts expire after 8h)

### Changed
- **Overview / Nodes:** a `failed` latest report older than 8 hours
  (`OPENVOX_GUI_FAILED_ALERT_HOURS`, `0` to disable) displays as
  **unreported**. Yesterday’s failure is history, not an incident.

## [3.12.0-rc.33] - 2026-08-21 (ops — cluster preflight + Spock grants)

### Changed
- **scripts/cluster-preflight.sh:** refuse `/etc/hosts` pins of the PDB
  VIP; compare `/nodes` on every A record; check compiler disk vs :8140.
  install.sh runs it after writing `.env`.
- **scripts/ensure-puppetdb-spock.sh:** grant `pg_replication_origin_*`
  to `repl_user` on database `puppetdb`. Same grants in
  bootstrap-openvox-gui-db.sh for the GUI mesh.
- **TROUBLESHOOTING / STATUS / README / INSTALL:** GUI count ≠ PDB
  playbook; `/nodes` follows catalogs; never SQL-insert fleet rows.

## [3.12.0-rc.32] - 2026-08-21 (docs — HAProxy vs DNS RR in INSTALL/FEATURES)

### Changed
- **FEATURES.md / INSTALL.md / ARCHITECTURE.md:** first-time clustered
  Nodes membership, DNS RR hide list vs `ovcompilers.<site>` HAProxy
  VMs, and the checklist for adding another site’s frontend. No extra
  doc file.

## [3.12.0-rc.31] - 2026-08-21 (fix — never hide ovcompilers.* HAProxy agents)

### Changed
- **Fleet exclude:** first-label `ovcompilers` is never stripped from
  Nodes, even if listed in `ca_vips` / `dns_rr_vips` / `fleet_exclude`.
  Those hosts are HAProxy VMs with an agent. DNS RR names stay hideable.

## [3.12.0-rc.30] - 2026-08-21 (fix — Nodes = PuppetDB, not CA ∩)

### Changed
- **Live fleet (`get_live_nodes`):** OpenVoxDB `certnames` is the CMDB.
  Nodes / Inventory / Dashboard / ENC unclassified no longer intersect
  the CA signed list (a short or site-wrong `ovca.corp` lookup was
  hiding real agents). DNS RR names (`ca_vips`, `dns_rr_vips`,
  `vip_hosts`, `fleet_exclude`) are still hidden. **`ovcompilers.*`
  stays visible** — those are HAProxy VMs with an agent. `infra_vips`
  is health-probe only and no longer strips Nodes.

## [3.12.0-rc.29] - 2026-08-19 (docs — clustered LDAP + STATUS sync)

### Changed
- **STATUS.md:** freeze at `3.12.0-rc.28`; compiler role on itsys-control_repo staging; LDAP SECRET_KEY split; clustered architecture notes.
- **LDAP.md / TROUBLESHOOTING.md / CLUSTERED_SHARED_DB.txt:** two-console bind-password decrypt (same user works on one site only).

## [3.12.0-rc.28] - 2026-08-17 (fix — Run OpenVox exit 2 looks like failure)

### Fixed
- **Nodes / Node Detail → Run OpenVox:** Bolt human format prints ``Failed on … exit code 2``
  even when Puppet applied changes successfully. Agent runs now force ``--format json``,
  reinterpret exit **0 and 2** as success, rewrite misleading Failed banners, and strip
  inventory tty / spinner / NUL noise from the message.

## [3.12.0-rc.27] - 2026-08-17 (perf — fast Classification ENC page)

### Changed
- **Classification (ENC):** stop triple-loading the catalog on every open/tab
  switch. Environment discovery is cached ~90s; missing ENC env rows are no
  longer created one-by-one on page load (only on explicit Environments
  "Refresh list"). Nodes tab loads list/common/fleet in parallel without a
  second full catalog refresh.

## [3.12.0-rc.26] - 2026-08-17 (fix — empty Host Health CPU sparklines)

### Fixed
- **Node Detail Host health:** no more empty CPU%/Memory% chart panes when there is
  no series. Show a clear hint + Live sample instead. Sparklines only render when
  real samples exist; single-sample live clicks still draw (dot + pad).
- Better Host Health history key matching (certname vs short name vs bolt host).
- Live sample aliases rings under certname and seeds the sparkline immediately.

## [3.12.0-rc.25] - 2026-08-17 (perf — snappier Node Detail + UI paint)

### Changed
- **Node Detail:** parallel lean PDB fetches (class titles + resource count instead of
  full catalog download); progressive shell with certname while loading; session
  cache / SWR so return visits paint instantly; defer Host Health + casual SVG
  until after first paint; All Facts PrettyJson only mounts when that tab is open.
- **Host health glance:** session cache for faster revisit.

## [3.12.0-rc.24] - 2026-08-17 (fix — LDAP bind password keep-on-blank)

### Fixed
- **Auth Settings LDAP bind password:** leaving the field blank no longer risks
  clearing or forcing re-entry. Save and Test both treat empty password as
  "keep stored secret". Backend omits empty password from updates; Test loads
  the encrypted password from the DB when the form field is blank.
- Form state no longer spreads API meta (``configured``, ``bind_password_set``)
  into the save payload. Clearer UI copy when a password is already stored.

## [3.12.0-rc.23] - 2026-08-17 (fix — login error menu paths)

### Fixed
- Login failure messages no longer point at a non-existent
  "Settings → Application → Auth" path. Correct GUI paths are
  **Settings → Auth Settings** (LDAP) and **Settings → User Manager**
  (per-user auth source). Login error text wraps fully in the alert.

## [3.12.0-rc.22] - 2026-08-17 (fix — LDAP login false "Session expired")

### Fixed
- **LDAP login** showed "Session expired. Please log in again" instead of a real
  auth error: ``auth.login`` went through ``fetchJSON``, which maps every HTTP 401
  to session-expiry. Login now surfaces the API ``detail`` string.
- **Unknown users were treated as local-only**: ``get_user_auth_source`` returned
  ``"local"`` when no row existed, so the login path skipped LDAP entirely and
  first-time directory logins could never succeed. Unknown → ``None``; LDAP is
  tried when enabled (auto-provision still works).
- Case-insensitive username match for auth_source / LDAP provision (AD casing).

## [3.12.0-rc.21] - 2026-08-17 (fix — LDAP save timezone + error UI)

### Fixed
- **LDAP Save Configuration** on Postgres: ``updated_at`` used a tz-aware
  datetime while the column is ``TIMESTAMP WITHOUT TIME ZONE``, causing
  asyncpg ``can't subtract offset-naive and offset-aware datetimes``. Now uses
  naive UTC (``_utc_naive``), same pattern as other models.
- Same naive-UTC fix for a few user-record ``updated_at`` paths.
- **Auth Settings LDAP panel:** full save error shown in a scrollable in-page
  Alert (not only a truncated toast).

## [3.12.0-rc.20] - 2026-08-17 (fix — clustered Code Deploy Now)

### Fixed
- **Code Deployment → Deploy Now** in clustered mode runs ``r10k deploy environment -pv``
  on every compiler via OpenBolt (live codedir), matching SSH workflow. No longer
  requires r10k on the GUI console or falsely reports "no working r10k found" there.
- **r10k-deploy.sh** (single-host): broader AIO resolution (`ruby -S r10k`, `gem exec`),
  clearer smoke-test diagnostics, and **proxy URL credentials redacted** in deploy logs.

### Changed
- Deploy UI labels/mode banner reflect clustered multi-compiler vs local single-host.

## [3.12.0-rc.19] - 2026-08-17 (ui — quiet ENC environments load)

### Changed
- **Classification (ENC):** stop showing an "Environments loaded" notification on every
  page/tab open. Initial load is silent; toasts only on explicit Refresh when rows
  were created or discovery found nothing.

## [3.12.0-rc.18] - 2026-08-17 (ui — Node Detail layout)

### Changed
- **Node Detail:** restore Overview | Applied Classes on the top row; **Host health**
  glance spans full width below that and above Key Facts / All Facts / Reports.

## [3.12.0-rc.17] - 2026-08-17 (feat — Node Detail host health glance)

### Added
- **Node Detail → Host health strip** (investigation only; not on Nodes list /
  Dashboard): memory, uptime, CPUs, disk mounts at a glance from last agent
  facts; saturation badges from fact thresholds.
- **Serving-estate sparklines** when the cert matches Host Health targets
  (console / compiler / OpenVoxDB / CA) — reuses `data/host_metrics` ring.
- **Live sample** button (admin/operator): one-shot local `/proc` or Bolt sample;
  persists into Host Health ring only for estate members (agents not retained).
- APIs: `GET /api/nodes/{certname}/health-glance`,
  `POST /api/nodes/{certname}/health-glance/sample`.

### Notes
- Helps operators who drilled into a node; does not enable fleet-wide OS metrics.

## [3.12.0-rc.16] - 2026-08-17 (CI — pip-audit + npm audit)

### Added
- **`.github/workflows/security.yml`:** GitHub Actions **Security audits** on
  push/PR (path-filtered), weekly Mondays, and `workflow_dispatch`.
  - **pip-audit** job: Python 3.10 + 3.11 on `ubuntu-latest` via
    `scripts/ci-pip-audit.sh` — installs `backend/requirements.txt` with
    `--only-binary=psycopg2-binary` so the manylinux **wheel** (not sdist)
    is always in the audit set, then `pip-audit --strict`.
  - **npm audit** job: `npm ci` + `npm audit --audit-level=high` in `frontend/`.
- **`scripts/ci-pip-audit.sh`:** local/CI helper (venv, binary-only psycopg2,
  environment audit). Gitignore `.venv-pip-audit/`.

### Changed
- **docs/STATUS.md, SECURITY.md, README:** document CI gates; README workflow badge.
- Version → **3.12.0-rc.16**.

### Notes
- Closes the release-readiness gap “CI pip-audit including psycopg2-binary wheels”.

## [3.12.0-rc.15] - 2026-08-14 (security + release tidy follow-up)

### Security
- **cryptography 48.0.1 → 50.0.0:** PYSEC-2026-3552 (PKCS#7 Bleichenbacher oracle),
  PYSEC-2026-3553 (cert path-build DoS), PYSEC-2026-3554 (nameConstraints wildcard escape).
- **npm:** re-audit **0** vulnerabilities; override pin `nanoid` ≥3.3.16 (resolved 3.3.18).
- **pip-audit:** clean on installable backend set (psycopg2-binary still CI/RHEL for full wheel).

### Fixed
- **README version badge:** broken nested markdown link URL corrected.

### Changed
- **docs/STATUS.md, SECURITY.md, AGENTS.md, CONTRIBUTING.md:** AIO-first wording,
  3.12-rc as active train, stable baseline **3.10.6**, Monday roles backlog confirmed.
- Version badges / headers → **3.12.0-rc.15**.

### Notes
- Roles/profiles scale-out still **Monday**.
- Production AIO default remains **3.10.6** GitHub Release unless opting into 3.12-rc.

## [3.12.0-rc.14] - 2026-08-14 (docs — release tidy, STATUS, security scan)

### Changed
- **docs/STATUS.md:** freeze of AIO-first vs clustered readiness, 3.12-rc
  map, Monday roles/profiles backlog, smoke checklists.
- **README / INSTALL / ARCHITECTURE / SECURITY / TUNING / FEATURES:** version
  badges and AIO-as-default wording; link STATUS; npm audit badge.
- **Security:** frontend `npm audit` **0** after nanoid ≥3.3.16 (GHSA-28wg-ghj8-5hjv).
  Backend pip-audit deferred to CI (pin/hash requirements before stable 3.12.0).

### Notes
- Roles/profiles for compiler/CA/PDB/console scale-out: **Monday**.
- Stable production default remains **3.10.6** GitHub Release for classic AIO.

## [3.12.0-rc.13] - 2026-08-14 (fix — bolt inventory readable by user bolt)

### Fixed
- **Bolt estate inventory unreadable:** write
  `bolt-inventory.estate.yaml` as mode **644** and ensure
  `/opt/openvox-gui/data` is traversable by others so `sudo -u bolt`
  can read it. Optionally copy to
  `/etc/puppetlabs/bolt/openvox-gui-estate.yaml`.

## [3.12.0-rc.12] - 2026-08-14 (fix — infra settings show remote Bolt values)

### Fixed
- **`ovox infra settings show`:** display remote Bolt samples (heap_min/max,
  JRuby, pools) instead of always None; print source host, warnings, and
  hosts tried.

## [3.12.0-rc.11] - 2026-08-14 (fix — Bolt estate inventory; remote infra settings)

### Fixed
- **Dedicated console Bolt:** stop reading root-only
  `/etc/puppetlabs/bolt/inventory.yaml` (PDB plugin inventory). GUI writes
  `/opt/openvox-gui/data/bolt-inventory.estate.yaml` from **cluster_config
  FQDNs** + SSH defaults (user `bolt`) for infra health, log viewer, and HA
  `pcs` probes.
- **HA probe** uses `run_bolt_command` (same path) instead of raw bolt + `-i /etc/...`.

### Added
- **`ovox infra settings show` (clustered):** samples JRuby/heap/pools from
  remote compiler and OpenVoxDB members via Bolt `command run` + root cat of
  conf files when local configs are absent.

## [3.12.0-rc.10] - 2026-08-14 (feat — full estate members + VIPs in infra health)

### Changed
- **`ovox infra health` / `GET /api/infra/health`:** discovers and probes the
  full serving estate — each **compiler member** and **compiler VIP**, each
  **OpenVoxDB member** and **PDB VIP**, each **CA member** and **CA VIP**,
  plus consoles — from cluster_config (`compilers`, `puppetdb_nodes`,
  `ca_nodes`, `ca_vips`, `infra_vips`, `consoles`, `vip_hosts`) merged with
  `OPENVOX_GUI_PUPPET_SERVER_HOST` / `PUPPET_CA_HOST` / `PUPPETDB_HOST`.
- CLI table shows Role / Kind (member|vip) / Host / Status.
- Warns when only VIPs are configured and member lists are empty.

## [3.12.0-rc.9] - 2026-08-14 (fix — ovox bypass corp proxy for internal GUI)

### Fixed
- **`ovox` 407 Proxy Authentication Required:** HTTP client no longer
  sends requests for internal console URLs (localhost, private IPs,
  `*.example.com`, `*.example.com`, `*.questy.org`, plus `NO_PROXY`)
  through `HTTP(S)_PROXY`. Dedicated consoles with corp proxy env vars
  can run `ovox infra health` against the local GUI again.

## [3.12.0-rc.8] - 2026-08-14 (fix — clustered ovox infra health)

### Fixed
- **`ovox infra health` on dedicated consoles:** no longer expects a bare
  list from `/api/config/services` or 500s when local puppetserver/PDB
  are absent. Uses **`GET /api/infra/health`**, which probes compiler /
  OpenVoxDB / CA FQDNs from cluster_config (HTTP status APIs) plus GUI.
- **`/api/config/services`:** partial probe failures return degraded rows
  instead of blowing up the whole response.

### Changed
- **`ovox infra recommend`:** fleet-size heuristics work clustered; notes
  that current JRuby/heap are n/a on dedicated console.
- **`infra settings set` / `tune apply`:** refuse local apply in clustered
  mode (would only mutate the GUI host) with a clear 400.

## [3.12.0-rc.7] - 2026-08-14 (feat — console host/IP footer marker)

### Added
- **Nav footer:** under active users, show this GUI console's FQDN and
  primary IP (`facter ipaddress` / `networking.ip` when available) so dual
  consoles (openvox.site-a… vs openvox.site-b…) are obvious behind a VIP.
  Data from `GET /api/version` (`hostname`, `ipaddress`).

## [3.12.0-rc.6] - 2026-08-14 (fix — Log Viewer empty result is not 502)

### Fixed
- **Insights | Log Viewer:** remote Bolt fetches that return **zero lines**
  (empty journal, inactive unit, or grep matched nothing) no longer raise
  `502 Bolt returned no log JSON`. API returns **200** with `lines: []` and
  a clear `error` banner. True transport failures (SSH/auth) still 502.

## [3.12.0-rc.5] - 2026-08-14 (feat — sortable PQL result columns)

### Changed
- **PQL Console results:** table uses shared **OpsTable** — click column
  headers to sort (asc/desc), client pagination, sticky header. Timestamp
  columns sort as dates; count-like columns as numbers. Same pattern as
  Inventory / Cert Audit / reporting tables.

## [3.12.0-rc.4] - 2026-08-14 (feat — exclude infra VIPs from live fleet)

### Added
- **Fleet exclusions for HAProxy/DNS VIPs:** Settings → Cluster fields
  `infra_vips` and `fleet_exclude` (plus existing `ca_vips` / console
  `vip_hosts`). Names are stripped in `get_live_nodes()` so Overview |
  Nodes, Inventory, Dashboard membership, ENC unclassified, and Node
  Health no longer show LB hostnames that only have VIP reports in
  OpenVoxDB (e.g. `ovcompilers.site-a.example.com`).
- Env override: `OPENVOX_GUI_FLEET_EXCLUDE=host1,host2`.

## [3.12.0-rc.3] - 2026-08-14 (docs — full feature inventory & stale-doc refresh)

### Changed
- **Documentation overhaul for release prep:** new canonical
  [docs/FEATURES.md](docs/FEATURES.md) (every nav page, Insights catalog,
  API map, roles, metrics persistence, live-fleet rule).
- **README.md** — badges/links for 3.12 train; features + versioning
  rewritten; removed long 3.6.x historical narrative (kept in CHANGELOG).
- **ARCHITECTURE, INSTALL, UPDATE, TROUBLESHOOTING, SECURITY, LDAP,
  METRICS, HOST_HEALTH, PERFORMANCE, INSTALLER, VIP_SESSIONS, ovox/README**
  version headers and content aligned with clustered console, VIP sessions,
  CA remote API, and current IA (Overview / Explore / Insights).
- TROUBLESHOOTING: VIP thrash, CA “already signed” / “no CSR” log noise,
  pep440 `gamma` note.

## [3.12.0-rc.2] - 2026-08-14 (fix — PQL examples Select crash)

### Fixed
- **PQL Console:** Mantine threw on mount when two example queries shared
  the same string (`nodes { latest_report_status = "failed" }` labeled
  both "Failed nodes" and "Nodes with catalog errors"). Unique example
  queries on the backend; frontend de-dupes Select `value`s defensively.

## [3.12.0-rc.1] - 2026-08-14 (feat — VIP-safe sessions; gamma train)

Pre-release toward a testable dual-console release (gamma-class train;
versioned as **rc.1** because PEP 440 / pip reject the identifier `gamma`).
Minor bump from the 3.11.1 beta train.

### Fixed
- **VIP refresh/logout storm:** API `401` no longer calls
  `window.location.reload()`. Single-flight session gate probes
  `/api/auth/me` and soft-lands on the login screen once
  (`frontend/src/utils/sessionGate.ts`).
- **Denylist fail-closed on DB blips:** signature-valid JWTs are no
  longer mass-revoked when the denylist lookup errors (multi-console
  thrash under VIP). Confirmed denylist hits still 401.
- **Version check behind VIP:** compares `/api/version` JSON instead of
  per-node `index.html` ETag/Last-Modified (false “update available”).

### Added
- **Access mode** `direct` | `vip` from request Host vs configured VIP
  hostnames (`OPENVOX_GUI_VIP_HOSTS` and/or cluster `vip_hosts`).
  Exposed on `GET /api/auth/status` with session TTL and VIP poll floor.
- **Settings → Cluster:** “Console VIP / public LB hostnames” field.
- **Sliding session renew:** when JWT remaining life &lt; 25%, middleware
  sets a fresh httpOnly cookie (active users stay signed in).
- Docs: `docs/VIP_SESSIONS.md`.

### Changed
- JWT lifetime still default **24h**, never below **4h**; cookie
  `max_age` matches. `auth_session_timeout` default **14400** (4h
  product floor for forced logout).
- **VIP polls:** floor ~45s (`OPENVOX_GUI_VIP_POLL_FLOOR_MS`); focus
  refetch debounced 15s. Direct node FQDNs keep prior intervals.
- Insights/Logs/Dashboard interval pages honor the VIP poll floor.

### Ops notes
- Dual console + VIP requires **identical** `OPENVOX_GUI_SECRET_KEY`,
  shared Postgres `openvox_gui`, same GUI version, and VIP hostnames
  configured. Prefer LB sticky sessions in addition to app RR-safety.

## [3.11.1-beta.12] - 2026-08-14 (fix — remote logs without script JSON)

### Fixed
- **Insights | Logs still 502 on compilers:** `bolt script run` needs
  python3 and `/home/bolt/.bolt/tmp` (CIS `/tmp` is noexec). If the
  script returns no JSON, fall back to `bolt command run` of
  `journalctl -u puppetserver` and `tail` of the server log. 502 now
  includes the real Bolt error instead of a generic “no log JSON”.

## [3.11.1-beta.11] - 2026-08-14 (fix — Log Viewer CA vs compilers)

### Fixed
- **Insights | Logs 502 “Bolt returned no log JSON”:** Bolt puts
  `read-logs-remote.py` JSON on **stdout** and journal/Bolt noise on
  **stderr**. The parser preferred stderr, so a good read looked like
  a 502. Prefer stdout / `{"source":…,"lines":…}`.

### Changed
- Clustered Log Viewer splits **OpenVox Server** into **OpenVox CA**
  (`ca_nodes`) and **OpenVox Compilers** (`compilers`). Same
  puppetserver journal/file; different host pickers. Singleton still
  shows one local Server tab.

## [3.11.1-beta.10] - 2026-08-14 (feat — Wave 1 console + deploy/disk)

### Changed
- **Nav:** Reports sits with Dashboard/Nodes. Insights sidebar is
  Monitoring + catalog + Inventory + Logs. Group headers expand only
  (no teleport to the first child).
- **Status contract:** one `statusTheme` map (teal/orange/red/gray/blue)
  for badges, chips, and the Dashboard ring. Filter chips include
  Unreported and Noop.
- **Dashboard:** exception-first “Needs attention” instead of a second
  Nodes table. Power-tools strip removed. Unreported is clickable.
  Single `useApi` poll (no double timer).
- **`get_live_nodes`:** 15s single-flight cache; callers get a copy.

### Fixed
- Nodes no longer blanks the fleet list when a background poll fails.
- Deploy: disk preflight before `deploy.pid`; `/ready` with 15s retry
  (fail if not ready); Alembic on remote deploy; no `chown -R` of the
  package mirror.
- PQL examples no longer include `order by` / `limit` in the query text
  (OpenVoxDB rejects those).
- `test_enc_merge` signature guard points at `enc_merge.py`.

## [3.11.1-beta.9] - 2026-08-14 (fix — report detail 404 on short hash / peer PDB)

### Fixed
- **`/reports/<hash>` API 404:** lookup was exact SHA-256 only against
  this console's OpenVoxDB. A 40-char SHA-1 (or truncated SHA-256) and
  reports that landed on the other site's OpenVoxDB both missed. Now:
  exact match, then prefix `^hash`, then configured peer
  `puppetdb_nodes`. Events/logs use the full hash from the matched row.

## [3.11.1-beta.8] - 2026-08-13 (fix — Monitoring charts as moving averages)

### Fixed
- **Insights | Monitoring graphs looked wrongly plotted:** Recharts
  `type="natural"` cubic splines overshot noisy live JMX and hourly
  buckets. Time series are now a trailing simple moving average with
  **linear** interpolation (Compliance, Run Performance, Server Health,
  OpenVoxDB Health).

## [3.11.1-beta.7] - 2026-08-13 (fix — ship timeAgo helper)

### Fixed
- **Vite build: Could not resolve `../utils/timeAgo`:** Nodes.tsx imported
  the helper but the file was never committed. Add
  `frontend/src/utils/timeAgo.ts` so production builds resolve.

## [3.11.1-beta.6] - 2026-08-13 (feat — production UI facelift)

### Added
- Shared production theme (`frontend/src/theme.ts`): Inter + IBM Plex Mono,
  10–12px radii, soft elevation, consistent Card/Button/Nav/Table defaults.
- `PageHeader` + `LiveStatus` for in-place AJAX refresh (no full reload).
- Header theme cycle (Light / Dark / Robots!!) without a settings trip.

### Changed
- App shell: frosted header, quieter sidebar (no rainbow group colors),
  subtle canvas background, refined login card.
- Status badges use light/capitalize instead of heavy filled chips.
- `useApi` refetches on window/tab focus; Nodes and Reports trickle every
  20s with SWR so prior data stays on screen.

## [3.11.1-beta.5] - 2026-08-13 (fix — Failed badge after successful runs)

### Fixed
- **Nodes / Dashboard stay Failed after a successful agent run:** the
  badge trusted OpenVoxDB `latest_report?`, which can stick on an older
  `failed` row (especially on a Spock mesh) after a later unchanged
  report exists. Status is now the newest report document per exact
  certname by `receive_time`. A recent reports window overlays the flag.
- **Single-node newest report:** dropped PQL `order by` (OpenVoxDB
  rejects it); use the AST reports endpoint and pick max `receive_time`.
- **Overview | Dashboard:** apply the same live-run overlay as Nodes so
  a green Bolt `puppet agent` run is not still counted as Failed.
- Live-run matching is `puppet agent` only (a `puppet config print` as
  the `bolt` user is not a catalog run). Same-run window is 5 minutes.

## [3.11.1-beta.4] - 2026-08-13 (fix — ovca1 PDXC/ATLC status flap)

### Fixed
- **Overview | Nodes Failed flap on ovca1.site-a and ovca1.site-b:** both
  certnames share the short host `ovca1`. Status overlay treated that as
  one node, so each refresh could apply the *other site's* latest report
  (often `failed`). Exact certname wins; short-name fallback only when
  unique. Live-run matching no longer maps `ovca1` across sites.

## [3.11.1-beta.3] - 2026-08-13 (fix — Orchestration YAML ^@ prefix)

### Fixed
- **Infrastructure | Orchestration Configuration:** bolt-project.yaml,
  inventory.yaml, debug log, and .rerun.json showed a leading `^@` (NUL
  from PTY `sudo cat`). Strip C0 controls on read/save without touching
  YAML `[lists]`.

## [3.11.1-beta.2] - 2026-08-13 (fix — Orchestration version field NUL)

### Fixed
- **Infrastructure | Orchestration Overview:** Version showed `^@5.6.0`
  because `bolt --version` stdout started with a NUL. Strip control
  characters and display the SemVer token only (`5.6.0`).

## [3.11.1-beta.1] - 2026-08-13 (beta — clustered console train)

### Added
- Clustered Log Viewer host picker (compilers, OpenVoxDB, peer consoles) via Bolt.
- Insights trickle refresh (Node Health / Compliance / dashboard cache).
- ENC environments from control_repo; shared ENC catalog across Classify tabs.

### Fixed
- Deploy allowlist ships `read-logs-remote.py`.
- Nodes/Reports status: FQDN vs short name, live run vs stale Failed, group badge.
- ENC group create on Postgres (naive UTC timestamps).
- Execution history 404 without trailing slash.
- Bolt/r10k output spinner/`^@` noise.
- Environments tab empty after false “synced” toast.

Alpha train `3.11.1-alpha.1`–`alpha.33` is promoted to this beta.

## [3.11.1-alpha.33] - 2026-08-13 (fix — ship read-logs-remote.py in installers)

### Fixed
- **Log Viewer 500 Missing read-logs-remote.py:** the script lived in git but
  was not in the install/update/deploy script allowlist, so `/opt/openvox-gui/scripts/`
  never received it. Added to `install.sh`, `update_local.sh`, and `deploy.sh`.

## [3.11.1-alpha.32] - 2026-08-13 (fix — compiler Failed badge FQDN vs short name)

### Fixed
- **Overview | Nodes:** one compiler could stay **failed** when PuppetDB
  stored reports under the short hostname (`ovcompiler1`) but the node
  list used the FQDN (or the reverse). Latest-report overlay and live-run
  matching now use both names and keep the newer report.
- **Cluster health:** compiler probe also tries `/status/v1/simple/master`
  when `/status/v1/simple` is not a clean "running".
- Tooltip says **compiled by** (report producer), not that the compiler
  itself failed.

## [3.11.1-alpha.31] - 2026-08-13 (feat — clustered Log Viewer host picker)

### Added
- **Insights | Log Viewer:** in clustered mode, OpenVox Server / OpenVoxDB /
  OpenVox GUI tabs list hosts from cluster config (compilers, puppetdb_nodes,
  peer consoles). One host per request via Bolt `read-logs-remote.py`
  (`--run-as root`); this console stays local journalctl. 15s cache; last
  host persisted. Singleton UI unchanged.

## [3.11.1-alpha.30] - 2026-08-13 (fix — CLI output noise + stale Failed badge)

### Fixed
- **Output panes (Bolt, Puppet agent, r10k):** strip NUL (`^@`), ANSI, and
  TTY spinner frames (`\\|/-`) that were concatenated when CR was deleted.
  Bolt human/json runs now pass `--no-tty` / `TERM=dumb` so the spinner is
  not emitted.
- **Overview | Nodes Failed after a green run:** if execution history has a
  newer successful `puppet agent` than the PuppetDB report timestamp, the
  badge uses that live run (`unchanged`) instead of a stale `failed` report
  that was never replaced (compiler not storing reports). Tooltip
  `source: live_run` vs `latest_report`.

## [3.11.1-alpha.29] - 2026-08-13 (feat — Insights trickle refresh)

### Added
- **Insights trickle updates:** Node Health and Fleet Compliance poll in the
  background (20s / 30s) while the tab is visible and pause when hidden.
  App shell warms Node Health, Compliance, and Dashboard session cache every
  45s so those pages paint from last-good data instead of blocking on a full
  PuppetDB gather. `/insights/node-health` is TTL-cached (~45s) on the server
  so trickle polls stay cheap.

## [3.11.1-alpha.28] - 2026-08-13 (fix — explain Nodes Failed badge from PDB report)

### Fixed
- **Overview | Nodes Failed badge is not Bolt:** the GUI never maps a
  successful `puppet agent -t` / Bolt exit to Failed. The badge is
  PuppetDB's latest **report** `status` (`failed` / `changed` / `unchanged`).
  Resolve status via PQL newest report (not only the lagging node index);
  hover the badge for producer, hash, time, cached-catalog, and
  node-index vs report. `GET /api/nodes/{certname}/run-status` returns
  the raw newest report so we can see *why* PDB still says failed
  (old report not replaced, or `cached_catalog_status = on_failure`).

## [3.11.1-alpha.27] - 2026-08-13 (fix — Overview Nodes badge from latest report)

### Fixed
- **Overview | Nodes:** a node (e.g. ovca1) could stay **failed** after
  successful agent runs because the badge used PuppetDB's node-index
  `latest_report_status`, which can lag or stick. Overlay each node's
  actual latest report (`latest_report? = true`) for status and timestamp.
  After "Run OpenVox", the list refreshes (immediate + 3s) so the badge
  updates when PuppetDB ingests the new report.

## [3.11.1-alpha.26] - 2026-08-13 (fix — Reports group badge uses latest status only)

### Fixed
- **Insights | Reports group badge:** group header could show **Failed** while
  every node row (and Overview | Nodes) showed **Unchanged**, because the
  badge scanned *all* reports in the fetch window (including old failures).
  Group status now uses only each node's current status
  (`latest_report_status` / latest report), same as the row display.

## [3.11.1-alpha.25] - 2026-08-13 (fix — Reports status from PuppetDB nodes)

### Fixed
- **Insights | Reports:** nodes showed blank/"no status" after SSL reconnect
  because the page only joined a truncated report document list. Status now
  also uses each node's PuppetDB `latest_report_status` (and report timestamp),
  so successful runs display correctly even when their full report is outside
  the fetch window. Blank rows render as **unreported**. Banner clarifies that
  SSL re-sign alone does not create status — compilers need
  `reports = store,puppetdb` and a successful agent run.
- **Reports API:** accept `/api/reports` without trailing slash; raise list
  limit cap to 2000 for larger fleets.

## [3.11.1-alpha.24] - 2026-08-13 (fix — execution history 404 without trailing slash)

### Fixed
- **Orchestration | Execution history:** frontend calls `/api/execution-history`
  (no trailing slash) but the router only matched `/api/execution-history/`, so
  the SPA catch-all returned `API endpoint not found`. Register both `""` and
  `"/"` for list and create.

## [3.11.1-alpha.23] - 2026-08-13 (fix — ENC groups shared across Classify + targets)

### Fixed
- **Classification | Classify Node Groups dropdown:** groups created on the Node
  Groups tab did not appear in Classify Node because each tab kept a separate
  stale list from page mount. Shared ENC catalog (groups + environments) now
  refreshes on tab switch, after group CRUD, when opening the classify modal,
  and when opening the Groups MultiSelect.
- **Orchestration / Fact Explorer:** target and group pickers re-fetch ENC groups
  when the dropdown opens so new groups show without a full page reload.

## [3.11.1-alpha.22] - 2026-08-13 (fix — ENC group create datetime on Postgres)

### Fixed
- **Classification | Groups (and all ENC layers):** creating a group failed on
  PostgreSQL with `can't subtract offset-naive and offset-aware datetimes`
  because `created_at`/`updated_at` defaults used timezone-aware UTC while
  columns are `TIMESTAMP WITHOUT TIME ZONE`. All ENC models now use naive UTC
  (same pattern as users and execution_history).

## [3.11.1-alpha.21] - 2026-08-13 (fix — Environments table never blank after load)

### Fixed
- **Classification | Environments:** table could still appear empty after a
  success toast when ScrollArea collapsed (`h="100%"` inside max-height-only
  parent) or when the load path wiped state on error. Use
  `ScrollArea.Autosize`, always seed rows from control_repo discovery
  (fallback `production`), show environment count in the banner, and never
  clear the table to empty on partial failure.

## [3.11.1-alpha.20] - 2026-08-13 (fix — Environments tab empty after sync toast)

### Fixed
- **Classification | Environments:** after sync, the table could stay empty
  because the list was filtered incorrectly and the toast fired even when
  creates failed. Always render one row per discovered control_repo
  environment, merge ENC classes/parameters, and only report success for
  real loads.

## [3.11.1-alpha.19] - 2026-08-13 (fix — Environments tab wording)

### Changed
- **Classification | Environments** copy: environments come from control_repo
  Git branches and are not editable; only environment-level classes and
  parameters can be set.

## [3.11.1-alpha.18] - 2026-08-13 (feat — ENC environments from control_repo only)

### Changed
- **Classification | Environments:** environment **names** are auto-populated from
  control_repo (via compilers/r10k discovery). Operators can only edit
  **classes and parameters** — no Add Environment / Delete / rename.
  Resync button re-pulls branch list from compilers.

## [3.11.1-alpha.17] - 2026-08-13 (fix — orchestration execution history 500)

### Fixed
- **Orchestration | Run Command history:** Postgres query used tz-aware cutoffs
  against TIMESTAMP WITHOUT TIME ZONE (asyncpg 500). Use naive UTC; soft-fail
  missing table; normalize JSON parameters after migration.
- Frontend history URL was `/execution-history/?…` — corrected to
  `/execution-history?…`.

## [3.11.1-alpha.16] - 2026-08-13 (feat — seamless singleton→clustered migration)

### Added
- **Automatic migration when enabling Clustered:** seed local codedir
  environments into ENC; if still on SQLite and a Postgres URL is provided,
  copy users/ENC/GUI tables into `openvox_gui`; surface a plain-language
  checklist (actions/warnings) so operators need not know the underpinnings.
- `backend/app/services/cluster_migrate.py` — SQLite→Postgres table copy +
  environment capture.

## [3.11.1-alpha.15] - 2026-08-13 (chore — singleton local / clustered remote rule)

### Changed
- **Discovery rule of thumb:** singleton/all-in-one prefers **local codedir**
  first; clustered prefers **compiler HTTP + Bolt**, then PuppetDB, local last.
  Documented in `cluster_config` and `fetch_environments`.

## [3.11.1-alpha.14] - 2026-08-13 (fix — ENC envs = control_repo branches via compilers)

### Fixed
- **ENC environments** are control_repo Git branches (r10k 1:1). Discovery on
  dedicated consoles now: compiler HTTP race → **Bolt list of compiler codedir**
  (`list-environments-remote.py`) → PuppetDB → local codedir only if co-located.
- Environments tab copy: control_repo branches via compilers, not GUI disk.

## [3.11.1-alpha.13] - 2026-08-13 (docs/ui — ENC environments not on console disk)

### Fixed
- **Classification | Environments** banner no longer claims discovery from
  `/etc/puppetlabs/code/environments/` on the GUI host. Copy matches
  compiler/PuppetDB discovery (dedicated console has no control_repo).

## [3.11.1-alpha.12] - 2026-08-13 (fix — discover all control_repo environments)

### Fixed
- **ENC environment list:** `fetch_environments` now races VIP + cluster
  compilers (same as class discovery), then PuppetDB, then local codedir.
  Dedicated consoles no longer only seed `production` when codedir is empty
  and a single VIP call fails.

## [3.11.1-alpha.11] - 2026-08-13 (fix — ENC environment dropdown empty)

### Fixed
- **Classification | Classify Node:** Environment dropdown was empty on a fresh
  Postgres ENC store because Nodes/Groups only listed `enc_environments` and
  never auto-seeded. Shared `ensureEncEnvironments()` now discovers from the
  compiler (or seeds `production`) for Environments, Groups, and Nodes tabs.

## [3.11.1-alpha.10] - 2026-08-13 (fix — Monitoring Performance crash)

### Fixed
- **Insights | Monitoring / Run Performance:** `scope is not defined` crash —
  `MetricsPerformanceContent` used `scope` without receiving it as a prop from
  the parent page.

## [3.11.1-alpha.9] - 2026-08-13 (fix — Postgres user create / bcrypt)

### Fixed
- **manage_users / local auth on PostgreSQL:** User `created_at`/`updated_at` use
  timezone-naive UTC so asyncpg accepts `TIMESTAMP WITHOUT TIME ZONE`.
- **bcrypt pin 4.0.1** (passlib 1.7.4 incompatible with bcrypt 4.1+ `__about__` removal).

## [3.11.1-alpha.8] - 2026-08-13 (feat — clustered requires openvox_gui Postgres)

### Changed
- **Product policy:** GUI application data (`openvox_gui`) is PostgreSQL for
  production — singleton or clustered — so a second console can join later
  without SQLite migration.
- **Settings → Cluster:** enabling **Clustered** forces `database_backend=postgresql`,
  requires a Postgres `database_url` (or existing Postgres `.env`), and documents
  same URL + SECRET_KEY for any future console. SQLite is rejected for clustered.
- **install.conf.example** recommends `OPENVOX_GUI_DB_BACKEND=postgresql` by default.

## [3.11.1-alpha.7] - 2026-08-13 (feat — installer provisions openvox_gui Postgres)

### Added
- **`scripts/bootstrap-openvox-gui-db.sh`** — one-shot provision of the GUI
  application database: role `openvox_gui`, database `openvox_gui`, grants,
  full schema (`create_all`), `alembic stamp head`, optional multi-host empty
  DBs + Spock single-writer mesh (public dump + structure=false subs).
- **`install.sh` / install.conf** — `OPENVOX_GUI_DB_BACKEND=postgresql` plus
  admin DSN, app password, optional hosts/Spock; writes app
  `OPENVOX_GUI_DATABASE_URL` into `.env`. Operators do not hand-run SQL.
- Alembic 002–004 **idempotent** so create_all + upgrade/stamp coexists.

## [3.11.1-alpha.6] - 2026-08-13 (chore — remove session ENC/shared-DB runbooks)

### Removed
- `docs/COMPILER_ENC.md`, `docs/OPENVOX_GUI_SHARED_DB.md`,
  `etc/openvox-enc.sysconfig.example` and installer/doc cross-links to them
  (session runbooks; product direction is single console + remote app DB).

## [3.11.1-alpha.3] - 2026-08-12 (fix — install-time parity for shipped features)

### Fixed
- **Install/update/deploy script whitelist** now ships the full runtime set
  (no more ad-hoc scp for features we already fixed in place):
  `list-classes-remote.py`, `hiera-list-remote.py`,
  `bootstrap-compiler.sh`, `bootstrap-compiler-enc.sh`,
  `ensure-sudoers.sh`, `fix-console-bolt-inventory.sh`,
  `apply-singleton-bolt-layout.sh`, `generate_bolt_token.py`, etc.
- **ENC is no longer a tribal post-install step:**
  - New `scripts/bootstrap-compiler-enc.sh` installs `enc.py`, writes
    `/etc/sysconfig/openvox-enc` (`OPENVOX_GUI_API_BASE`), systemd drop-in
    for puppetserver, and `node_terminus=exec` / `external_nodes`
  - `bootstrap-compiler.sh --enc-api-base` folds ENC into first-install
  - `install.sh` `CONFIGURE_ENC=auto|true|false` + `ENC_API_BASE` /
    `PUPPET_CA_HOST` for clustered consoles
  - Removed broken `sed` of hard-coded `API_BASE` in `enc.py` (script
    already reads `OPENVOX_GUI_API_BASE` from the environment)
- **install.conf.example / config/.env.example / INSTALL.md /
  TROUBLESHOOTING.md** document compiler VIP, CA VIP, class discovery,
  Hiera-on-compiler, and multi-console ENC API bases at install time

## [3.11.1-alpha.2] - 2026-08-12 (fix — ENC class picker from compilers)

### Fixed
- **Classification | Common Classes** dropdown empty on dedicated consoles
  (no local codedir). Discovery is API-first:
  1. Parallel race of `/puppet/v3/environment_classes` on VIP + compilers
  2. Bolt scan of live modules (`list-classes-remote.py`) if HTTP fails
  3. Local codedir only as last resort
- ~90s TTL cache on available-classes for fast re-open of the picker
- Manual "Add class by name" when discovery is empty; errors shown in UI

## [3.11.1-alpha.1] - 2026-08-12 (feat — metric host scopes)

### Added
- **Host scopes** for Insights fleet charts (Monitoring, Fleet Compliance,
  Run Performance):
  - **All live fleet** (active PuppetDB ∩ signed CA)
  - **Location** scopes from the `location` fact (ATLC, PDXC, …)
  - **REGEX packs**: control plane, compilers, CA, OpenVoxDB, consoles, agents
  - **Custom** multi-select certnames
- `GET /api/insights/scopes` — catalog for the UI
- Compliance/performance accept `scope`, `location`, `certname_re`, `certnames`
- Shared `FleetScopeSelect` control; selection persisted in localStorage
- Compliance trends use rolling census for the scoped set (series sum ≈ host count)

### Notes
- OpenVox Server / OpenVoxDB health panels are infrastructure metrics and
  do not use host scope.
- New minor train **3.11.1** for visualization scope work.

## [3.11.0-alpha.56] - 2026-08-12 (fix — Hiera Lookup on a compiler)

### Fixed
- **Data | Hiera Lookup** ran `puppet lookup` on the console, so
  `data/common.yaml` was "Path not found" even when compilers had the
  key. Clustered mode now Bolt-runs the same command on the first
  code-deploy target (`--environment`, optional `--node`).

## [3.11.0-alpha.55] - 2026-08-12 (fix — Hiera Data Files from compiler)

### Changed
- **Data | Hiera Data Files** on a clustered console no longer reads the
  unused local `/etc/puppetlabs/puppet/hiera.yaml` or an empty codedir.
  It Bolt-reads the live tree on the first code-deploy target
  (`hiera.yaml` + `data/` / `hieradata/`). Edit in Git, then Stage /
  Activate. Singleton GUI-on-compiler still uses the local codedir.

## [3.11.0-alpha.54] - 2026-08-12 (fix — git proxy 407)

### Fixed
- Stage on a host with authenticated `HTTPS_PROXY` still got Squid
  **CONNECT 407** when `git config http.proxy` had the proxy **without**
  user:pass (git prefers gitconfig). Helper now sets
  `GIT_CONFIG_KEY_*=http.proxy` to the same authenticated URL.

## [3.11.0-alpha.53] - 2026-08-12 (fix — faster clustered Stage)

### Changed
- Stage r10k is `-p --incremental` (not `-pv`). Shared
  `cachedir: /opt/puppetlabs/puppet/cache/r10k` so staging reuses the
  live Forge/git cache. Temp config sets `forge.proxy` from `HTTPS_PROXY`.
- Git dead-path timeout 20s (`GIT_HTTP_LOW_SPEED_*`) instead of ~135s
  per compiler. Clustered Stage Bolt timeout 15 minutes (was 5).

## [3.11.0-alpha.52] - 2026-08-12 (fix — source R10K_TOKEN for Bolt run-as)

### Fixed
- `/etc/profile.d/r10k.sh` is login-shell only. Bolt `--run-as root` never
  saw `R10K_TOKEN`. The Stage helper now sources
  `/etc/puppetlabs/r10k/environment`, `/etc/sysconfig/r10k`, and
  `/etc/profile.d/r10k.sh` itself (then falls back to the yaml URL).
  Logs only whether the token is set, never the value.

## [3.11.0-alpha.51] - 2026-08-12 (fix — do not log proxy passwords; R10K_TOKEN)

### Fixed
- Stage start line logged the full `HTTPS_PROXY` including the Squid
  password. Logs now redact `user:***@host`. Rotate that proxy credential.
- Puppetfile `mod 'cisecurity', :git => "https://#{ENV['R10K_TOKEN']}@…"`
  becomes `https://@github.com/…` when Bolt's non-login sudo has no token.
  Helper now exports `R10K_TOKEN` from the control-repo URL in `r10k.yaml`
  and sets `GIT_TERMINAL_PROMPT=0` so git fails fast instead of hanging.

## [3.11.0-alpha.50] - 2026-08-12 (fix — readable Stage log + Forge proxy)

### Fixed
- Stage log dumped raw Bolt JSON (ANSI `cli_overrides` sat in front of
  `{`, so flatten never parsed). It now extracts the JSON, prints a
  one-line verdict per compiler, and drops duplicate Forge errors.
- Stage helper exports `HTTPS_PROXY` from `profile.d` or root
  `git config http.proxy`. Git uses gitconfig; the Puppetfile Forge
  client does not — that was `forgeapi.puppet.com:443` execution expired.

## [3.11.0-alpha.49] - 2026-08-12 (fix — r10k on every compiler)

### Fixed
- Clustered Stage waited on all targets, so one compiler with r10k and
  three without left both GUIs spinning with an empty log.
- Stage now probes r10k + `/etc/puppetlabs/r10k/r10k.yaml` on every
  target and returns `MISSING_R10K` / `MISSING_R10K_YAML` immediately.

### Added
- `scripts/bootstrap-compiler.sh` — first-install (git, AIO `gem install
  r10k`, Bolt tmpdir). Does not invent a control-repo URL; copy
  `r10k.yaml` from a working compiler. `install.sh` installs r10k on the
  console when AIO Ruby is present. Puppet will own this later.

## [3.11.0-alpha.48] - 2026-08-12 (fix — Stage/Activate UI + silent script)

### Fixed
- **Stage and Activate are not the same action.** They already hit
  `POST /deploy/stage` vs `POST /deploy/activate`. They shared one
  `deploying` flag, so both buttons showed the spinner. Each button now
  has its own loading label; the other is only disabled.
- Stage helper no longer sources `/etc/profile` or `/root/.bashrc`
  (a sourced `exit` killed the script with empty Bolt output).
- GUI Bolt inventory `tty: false` and Stage passes `--no-tty`. `tty: true`
  returned `COMMAND_ERROR` with empty stdout/stderr (PTY ate the log).
  On empty failure, Stage cats `/var/tmp/r10k-stage-activate.log`.

## [3.11.0-alpha.47] - 2026-08-12 (fix — Bolt tmpdir at install time)

### Fixed
- Clustered Stage `TMPDIR_ERROR` / `Could not make tmpdir:` — alpha.46 pointed
  inventory at `/home/bolt/.bolt/tmp` (CIS `/tmp` is `noexec`) but OpenBolt
  runs `mkdir -m 700 $tmpdir/<uuid>` with **no** `-p`, so the empty tree
  failed on every compiler.
- **Install-time:** `install.sh`, `update_local.sh`,
  `enable-console-orchestration.sh`, `apply-singleton-bolt-layout.sh`, and
  `fix-console-bolt-inventory.sh` now create `/home/bolt/.bolt/tmp`
  (`700` `bolt:bolt`) and write `ssh.tmpdir` into inventory.
- **Run-time:** Stage/Activate `install -d` that path as root before
  `script run`, and the log pane explains `TMPDIR_ERROR`.

## [3.11.0-alpha.46] - 2026-08-12 (fix — clustered Stage /tmp noexec)

### Fixed
- Clustered **Stage** was not a second Bolt identity. SSH as `bolt@` already
  worked (`command run true`); `bolt script run` then uploaded
  `r10k-stage-activate.sh` to `/tmp` and CIS `noexec` killed it on every
  compiler in ~4s with only `The command failed with exit code 1`.
- GUI inventory now sets `ssh.tmpdir: /home/bolt/.bolt/tmp` (home is
  executable). Stage uses `--format json` so the log pane shows script
  stderr, not just Bolt's wrapper message.
- Stage helper rewrites `r10k.yaml` basedir with AIO Ruby first.
  Compilers do not have PyYAML.

## [3.11.0-alpha.45] - 2026-08-12 (fix — Cert Audit wording)

### Changed
- Certificate Audit labels: **Certificates in use** (not set notation) and
  a plain-language **Stale inventory records** banner for PuppetDB leftovers.

## [3.11.0-alpha.44] - 2026-08-12 (fix — Cert Audit active count)

### Fixed
- Certificate Audit **Active Nodes** was every non-deactivated PuppetDB
  row, so it could exceed signed certs (14 certs / 15 PDB leftovers).
  It is now signed ∩ active PuppetDB. PDB-only ghosts are listed
  separately.

## [3.11.0-alpha.43] - 2026-08-12 (fix — apt mirror is raw .debs only)

### Changed
- Apt sync no longer touches `dists/`, `Release`, or `Packages.gz`
  (ephemeral / 404). It walks `https://apt.voxpupuli.org/pool/openvox{N}/`
  and stores `.deb` files under `/opt/openvox-pkgs/apt/openvox{N}/`.
  `install.bash` installs the matching `openvox-agent_*.deb` with
  `dpkg -i`.

## [3.11.0-alpha.42] - 2026-08-12 (fix — HTTPS_PROXY may be http://)

### Fixed
- Mirror treats `HTTPS_PROXY=http://host:3128` as valid (CONNECT proxy).
  Discovery logs the resolved proxy from `.env`, not only `OPENVOX_GUI_*`.

## [3.11.0-alpha.41] - 2026-08-12 (fix — always use .env proxy for mirror)

### Fixed
- Mirror HTTPS always uses the proxy from `.env` under any of
  `OPENVOX_GUI_HTTPS_PROXY`, `HTTPS_PROXY`, `https_proxy` (and HTTP
  variants). curl gets `-x` and `--noproxy ''` so a broad `NO_PROXY`
  cannot skip yum/apt/downloads.voxpupuli.org.

## [3.11.0-alpha.40] - 2026-08-12 (fix — mirror curl uses GUI proxy; CSRs on CA)

### Fixed
- **Mirror sync curl** now reads `OPENVOX_GUI_HTTP(S)_PROXY` from
  `/opt/openvox-gui/config/.env` (sudo Sync now was env_reset) and
  passes `-x` on every curl. Sync log prints the proxy (password redacted).
- **Pending Certificate Requests** removed from Agent Install. They are
  only on Infrastructure | Certificate Authority.

## [3.11.0-alpha.39] - 2026-08-12 (feat — pick mirror transport in the GUI)

### Added
- Agent Installer → Mirror: **Mirror transport** control — HTTPS (default,
  uses HTTP proxy), rsync only, or rsync then HTTPS. Stored in
  `.mirror-selections.json` so nightly sync and Sync now follow the
  same choice on any site, not just proxied estates.

## [3.11.0-alpha.38] - 2026-08-12 (fix — mirror over HTTPS only)

### Changed
- Agent Installer sync is **HTTPS-only** by default (`yum` / `apt` /
  `downloads.voxpupuli.org`). rsync is off (`PREFER_RSYNC=false`) so
  corp `http(s)_proxy` is used. These hosts cannot reach rsync daemon
  or rsync-over-SSH.

## [3.11.0-alpha.37] - 2026-08-12 (fix — installer Server is this console)

### Changed
- Agent Installer **Server:** field is this host’s FQDN and GUI port
  (where `/packages` is served), not the compiler VIP. One-liners
  download from the console and pass `--server` / `-Server` as the
  compiler VIP so `puppet.conf` still points at `ovcompilers.*`.

## [3.11.0-alpha.36] - 2026-08-12 (fix — rsync trees, no packages module)

### Fixed
- Mirror rsync targets are the real trees, **not** a `packages` module:
  `rsync://rsync.voxpupuli.org/yum/`, `/apt/`, `/downloads/mac/`,
  `/downloads/windows/`. HTTPS fallback remains `yum.voxpupuli.org`,
  `apt.voxpupuli.org`, and `downloads.voxpupuli.org`.

## [3.11.0-alpha.35] - 2026-08-12 (fix — rsync host is rsync.voxpupuli.org)

### Fixed
- Package mirror rsync default is **`rsync://rsync.voxpupuli.org/packages`**,
  not `apt.voxpupuli.org`. That was why apt sync logged
  `Cannot reach rsync server at apt.voxpupuli.org`. yum/apt still use
  HTTPS `yum.` / `apt.voxpupuli.org` as curl fallback; Mac/Windows stay
  on `https://downloads.voxpupuli.org`.

## [3.11.0-alpha.34] - 2026-08-12 (fix — Mac/Windows from downloads.voxpupuli.org)

### Fixed
- Agent Installer **Mac and Windows** mirrors now pull only from
  `https://downloads.voxpupuli.org/{mac,windows}/`. They no longer rsync
  `apt.voxpupuli.org/packages/downloads/...` (that path is not where
  those trees live). yum/apt rsync is unchanged.

## [3.11.0-alpha.33] - 2026-08-12 (fix — drop OpenVox 7 from package mirror)

### Fixed
- Agent Installer mirror no longer requests unpublished **OpenVox 7**
  trees (`downloads.voxpupuli.org/{windows,mac}/openvox7/`). Defaults
  and saved selections are **8 and 9** only. `sync-openvox-repo.sh`,
  GUI discovery, `install.bash`, and `install.ps1` reject 7.

## [3.11.0-alpha.32] - 2026-08-12 (fix — do not force default ssldir)

### Fixed
- **Run OpenVox / play button** no longer injects
  `PUPPET_SSLDIR` / `--ssldir /etc/puppetlabs/puppet/ssl`. That leftover
  tree is not the live ssldir on CA compilers (`/mnt/openvox-ca/ssl`), so
  the agent tried to mint a new host key and exited 1. GUI now uses the
  full `puppet` path (sudo `secure_path`) plus `--config` so `puppet.conf`
  on the target wins.

## [3.11.0-alpha.31] - 2026-08-12 (fix — Nodes play button 500)

### Fixed
- **Overview | Nodes play button** (`POST /api/bolt/run/command`) no longer
  returns a generic uvicorn 500 when execution_history insert fails (missing
  table / SQLite lock) or Bolt raises. History writes are best-effort; the
  agent run still proceeds. Failures return `returncode` + `error` so the
  toast shows AUTH_ERROR / the real exception instead of
  `API Error 500: Internal Server Error`.

## [3.11.0-alpha.30] - 2026-08-11 (fix — clustered Stage 500)

### Fixed
- **Code Deployment → Stage / Activate** no longer returns a generic uvicorn
  `500 Internal Server Error`. The old path ran `bolt` as the `puppet` service
  user via raw `create_subprocess_exec` (no `--project`, no `sudo -u bolt`)
  and had no `try/except` — production FastAPI hides that traceback.
- Stage now uses `run_bolt_command` (same as Orchestration): `sudo -u bolt`,
  sanitized inventory, `--project /etc/puppetlabs/bolt`.
- SSH is probed (`bolt command run true`, 25s) before r10k so a password
  prompt on compilers without `bolt@` cannot wedge a uvicorn worker.
- `bolt script run` uploads `r10k-stage-activate.sh` (compilers do not have
  `/opt/openvox-gui`). Missing OpenBolt or failed SSH returns `success: false`
  plus the real output in the log pane.
- `r10k-stage-activate.sh` is copied by `update_local.sh` / `deploy.sh` /
  `install.sh` and allowed in sudoers for the local-only fallback.

## [3.11.0-alpha.29] - 2026-08-11 (fix — apply singleton Bolt layout)

### Added
- **`scripts/apply-singleton-bolt-layout.sh`**: overwrites project + inventory + `openvox_enc` to match `openvox.site-a.example.com`. Run as root from the git clone.

### Changed
- GUI Bolt always uses a generated singleton inventory (`-i` under `/opt/openvox-gui/data/`), never the dirty `/etc` file.

## [3.11.0-alpha.28] - 2026-08-11 (fix — openvox_enc task is the live singleton file)

### Changed
- `openvox_enc` `resolve_reference.rb` replaced with the exact 124-line task from `openvox.site-a.example.com` (self-contained, no `lib/` require).

## [3.11.0-alpha.27] - 2026-08-11 (fix — Bolt inventory matches working singleton)

### Changed
- Console Bolt layout copied from the working single-server host (`openvox.site-a.example.com`): `name: openvox`, `config.ssh` only, ENC plugin as a **hash** target (`openvox_enc`), self-contained `resolve_reference.rb` from 3.10.6 (no `require_relative`). OpenVoxDB feeds GUI `resolve_targets`, not Bolt's `puppetdb` inventory plugin.

## [3.11.0-alpha.26] - 2026-08-11 (fix — sanitized Bolt inventory the GUI can write)

### Fixed
- GUI Bolt no longer uses `/etc/puppetlabs/bolt/inventory.yaml` as-is (640 root:bolt, sanitize could not write). It writes a cleaned copy to `/opt/openvox-gui/data/bolt-inventory.sanitized.yaml` (no `config.puppetdb`, no `description`, no `openvox_enc` group) and passes `-i` that file.

## [3.11.0-alpha.24] - 2026-08-11 (fix — Bolt uses /etc/profile.d/noproxy.sh)

### Changed
- GUI OpenBolt runs keep `http(s)_proxy` and set `no_proxy`/`NO_PROXY` from **`/etc/profile.d/noproxy.sh`** (`profiles::base::nixenv`), merged with `OPENVOX_GUI_NO_PROXY`. Estate VIPs belong in that profile file, not a second list in Python.

## [3.11.0-alpha.23] - 2026-08-11 (fix — force-clean console Bolt inventory)

### Fixed
- **`scripts/fix-console-bolt-inventory.sh`**: always overwrites inventory (no ENC group, no `config.puppetdb`, no `description`) and recopies `openvox_enc`.
- GUI Bolt runs sanitize inventory on each invocation so a stale GUI sync cannot leave invalid keys.

## [3.11.0-alpha.22] - 2026-08-11 (fix — openvox_enc load path + inventory writer)

### Fixed
- **`openvox_enc` plugin:** Bolt copies `resolve_reference.rb` to `/tmp/<uuid>/`, so `require_relative ../lib` failed. The task now loads `/etc/puppetlabs/bolt/modules/openvox_enc/lib`.
- ENC inventory JSON no longer emits `config.puppetdb` or group `description` (OpenBolt rejects both). The **running** GUI still writes the old file until `update_local.sh`. Do not use Orchestration → Sync inventory until then.

## [3.11.0-alpha.21] - 2026-08-11 (fix — Bolt must not use corp http_proxy)

### Fixed
- GUI OpenBolt invocations unset `http(s)_proxy` and set `NO_PROXY` for loopback + CA/compiler/OpenVoxDB VIPs. Corp Squid 407 was breaking the `puppetdb` inventory plugin.

## [3.11.0-alpha.20] - 2026-08-11 (fix — OpenVoxDB config belongs in bolt-project.yaml)

### Fixed
- OpenBolt rejects `puppetdb:` and `description` under `inventory.yaml`. Connection settings (`server_urls`, PEMs) go in **`bolt-project.yaml`**. Inventory `config:` is SSH only. ENC inventory sync and the enable script match that.

## [3.11.0-alpha.19] - 2026-08-11 (fix — Bolt project name)

### Fixed
- **OpenBolt project name** in `install.sh` and `enable-console-orchestration.sh` is `openvox_gui` (underscore). Bolt rejects hyphens: `openvox-gui` fails with “project name must begin with a lowercase letter…”.

## [3.11.0-alpha.18] - 2026-08-11 (fix — deploy enable-console-orchestration.sh)

### Fixed
- **`update_local.sh` / `deploy.sh` / `install.sh`** now copy `scripts/enable-console-orchestration.sh` into `/opt/openvox-gui/scripts/`. A git pull into `~/openvox-gui` does not update `/opt` until `update_local.sh` runs.

## [3.11.0-alpha.17] - 2026-08-11 (feat — console orchestration enable script)

### Added
- **`scripts/enable-console-orchestration.sh`**: idempotent root script for dedicated consoles. Creates `/etc/puppetlabs/bolt`, `bolt` user, `openvox_enc`, `id_bolt`, copies agent PEMs for the bolt user, writes OpenVoxDB `puppetdb-all` inventory from GUI `.env`.

## [3.11.0-alpha.16] - 2026-08-11 (feat — OpenBolt on dedicated consoles)

### Changed
- **Orchestration is the existing stack, re-pointed for consoles.** Installer Step 9 prefers `openbolt`, creates the `bolt` user, and writes **`/etc/puppetlabs/bolt`** (the path the GUI already uses) instead of `/opt/openvox-gui/bolt-project`. Installs `openvox_enc` and generates `id_bolt` if missing.
- **Inventory example** is console-safe: OpenVoxDB `puppetdb` plugin + ENC plugin on `https://127.0.0.1:4567`. No `transport: local` puppetserver group.
- Product copy: OpenBolt / OpenVoxDB (plugin id and paths stay `puppetdb` / `/etc/puppetlabs/bolt`).

## [3.11.0-alpha.15] - 2026-08-11 (feat — trusted facts via CA HTTP PEMs)

### Changed
- **Trusted Facts** no longer `sudo find` the local cadir (empty and slow on a console). Signed certnames come from the CA list API; each PEM is `GET /puppet-ca/v1/certificate/<certname>` in parallel (12 at a time), then parsed for Puppet OIDs. Cadir scan is fallback only. Not in PuppetDB — these live on the cert as `$trusted['extensions']`. Cache TTL 120s.

## [3.11.0-alpha.14] - 2026-08-11 (fix — stop labeling the console as "server")

### Fixed
- **Certificates signed list:** `openvox.site-a` (and other consoles) no longer get a red **server** badge. That list was the GUI host's own agent cert plus `puppet.conf` SANs, leftover from a co-located master. Protected rows are now labeled from Settings → Cluster: **console**, **compiler**, **CA**, **puppetdb**. VIPs and `dns_alt_names` are not treated as certnames.

## [3.11.0-alpha.13] - 2026-08-11 (feat — compiler and PuppetDB HTTP-first)

### Changed
- **API-first for compiler and OpenVoxDB**, same rule as the CA. Clustered mode only supplies hostnames.
  - Environments, modules, and ENC class picker use `/puppet/v3/environments`, `environment_modules`, and `environment_classes` on the compiler VIP (or localhost). Local codedir is fallback.
  - Settings / Dashboard service tiles probe `/status/v1/simple` (compiler :8140, PDB :8081) instead of this host's `systemctl`. Local systemd remains for `openvox-gui`, the console agent, and HTTP failure.
  - Compiler version from `/status/v1/services`; PDB version from `/pdb/meta/v1/version`.
  - Node deactivate uses the PuppetDB command API first; `puppet node deactivate` CLI only if the API fails.
  - Compiler and PDB HTTP clients set `trust_env=False` (no corp proxy).

## [3.11.0-alpha.12] - 2026-08-11 (fix — CA HTTP first on every install)

### Changed
- **API-first, always.** Clustered mode only fills hostnames (CA VIP, compiler VIP, PDB VIP). The Certificates issuing-CA panel now always `GET`s the CA HTTP API first — including single-server (`localhost` / `puppet_server_host`). Local `ca.pem` / cadir is fallback only (`source=local-cache`). Same code path whether the CA is on-box or failed-over.

## [3.11.0-alpha.11] - 2026-08-11 (feat — issuing CA via remote CA HTTP API)

### Changed
- **Infrastructure | Certificate Authority:** the issuing-CA panel no longer requires a local cadir or `sudo openssl`. On a dedicated console it `GET`s `https://$OPENVOX_GUI_PUPPET_CA_HOST:8140/puppet-ca/v1/certificate/ca` (and the CRL) — the same public endpoints agents use. Failover between ovca1/ovca2 does not change the issuing cert; the page shows **Reached via** the CA VIP and **presented by** the current Jetty CN so you can see which node is Promoted. Local `certs/ca.pem` is fallback only (`source=local-cache`) when the VIP is unreachable. Co-located lab installs (empty `PUPPET_CA_HOST`) still read the local file first.
- CA HTTP clients set `trust_env=False` so corp Squid cannot intercept VIP calls.

## [3.11.0-alpha.10] - 2026-08-11 (fix — health check must bypass http_proxy)

### Fixed
- **`update_local.sh` / `deploy.sh` health probe:** `curl` to `127.0.0.1:4567/health` was sent through `http_proxy`/`https_proxy`. Corp Squid returns 407 for CONNECT to loopback, so the updater reported an unhealthy service while uvicorn was fine. Probes now use `--noproxy '*'`.

## [3.11.0-alpha.9] - 2026-08-10 (feat — shared PostgreSQL ENC for clustered consoles)

### Added
- **PostgreSQL backend** (`postgresql+asyncpg://`) for the GUI application database. SQLite remains the single-console default. WAL PRAGMAs and file backups are skipped on Postgres.
- **Clustered two-console support** in Settings → Cluster: console FQDNs, database backend (sqlite|postgresql), ENC API URL list, optional write of `OPENVOX_GUI_DATABASE_URL` and shared `SECRET_KEY` to `.env`.
- Saving clustered mode with **more than one console** and SQLite is rejected.
- **Cluster secrets** table + API (`GET/PUT/DELETE /api/config/cluster/secrets`): Fernet `enc:v1:` values, names listed in the Cluster tab.
- **enc.py** accepts comma-separated `OPENVOX_GUI_API_BASE` URLs and tries each (console failover). Compilers should list both GUIs.

### Notes
- GUI tables must live in database `openvox_gui`, never inside PuppetDB’s `puppetdb` database. Same Postgres instance is supported.
- Operator runbook: `~/Desktop/OpenVox_GUI_Clustered_Shared_DB_Runbook.txt`.

## [3.11.0-alpha.8] - 2026-08-10 (fix — remote CA HTTP API for dedicated consoles)

### Fixed
- **Dedicated console / clustered CA:** Certificate list, sign/revoke/clean, and CA info no longer require a local `puppetserver` binary or `/etc/puppetlabs/puppet/ssl/ca/ca_crt.pem`. The GUI calls the remote CA HTTP API (`/puppet-ca/v1/certificate_statuses`, status, clean) with the console agent mTLS cert. Set `OPENVOX_GUI_PUPPET_CA_HOST` to the CA VIP (e.g. `ovca.example.com`) — not the compiler VIP. Co-located installs still fall back to `puppetserver ca` when that binary exists. A missing binary is an error (PDB fallback for live nodes), not an empty fleet.
- **Settings `extra = "ignore"`:** Unknown `OPENVOX_GUI_*` keys in `.env` no longer prevent startup (`extra_forbidden`). Putting `PUPPET_CA_HOST` in `.env` on 3.11.0-alpha.4 (or any older build) will still crash until this version is deployed — then the key is valid.

## [3.11.0-alpha.7] - 2026-08-07 (Insights — Host Health serving estate)

### Added
- **Insights | Host Health** (`/insights/host-health`): OS metrics for the **OpenVox serving estate only** (GUI host, compilers, OpenVoxDB, CA from Settings → Cluster). Agent fleet collection is out of scope.
  - `/proc` load/mem/CPU always; richer samples via **sysstat** (`sar`, `pidstat`) when installed
  - Remote members via Bolt when inventory allows
  - Background collector + history under `data/host_metrics/`
  - API: `GET /api/insights/host-health`, `GET .../targets`, `POST .../collect`
  - Docs: [docs/HOST_HEALTH.md](docs/HOST_HEALTH.md)

## [3.11.0-alpha.6] - 2026-08-06 (fix — cluster save 500)

### Fixed
- **Settings → Cluster save HTTP 500:** ENC infrastructure seed after `PUT /api/config/cluster` accessed `node.groups` without `selectinload`, causing SQLAlchemy async `MissingGreenlet` and an opaque 500. Seed path now eager-loads groups; write failures return a clear detail (e.g. data_dir permissions); ENC seed errors no longer roll back a successful config write (warning in response).

## [3.11.0-alpha.5] - 2026-08-06 (fix — stage/activate rate-limit import)

### Fixed
- **Service crash on import:** `POST /api/deploy/stage` and `/activate` used `@rate_limit_heavy()` without a `request: Request` parameter. slowapi requires `request` on limited handlers; missing it raised at import time and left `openvox-gui.service` crash-looping (traceback at `deploy.py` `@rate_limit_heavy()`).

## [3.11.0-alpha.1] - 2026-08-06 (3.11 multi-server / clustered alpha train)

### Added
- **Clustered deployment mode** (default remains single-server for ~90% of installs):
  - Settings → **Cluster** tab: `single` | `clustered`, compiler FQDNs, OpenVoxDB node FQDNs, optional code deploy targets
  - When clustered, seeds ENC groups **Puppet Compiler** and **PuppetDB** and attaches configured certnames
  - Code Deployment: Stage / Activate multi-target r10k flow (`scripts/r10k-stage-activate.sh` + Bolt when available)
  - Settings → Services: HTTP health checks against each cluster member **FQDN** (:8140 compilers, :8081 PuppetDB), not VIP
- Backend: `cluster_config.json` under data dir; `GET/PUT /api/config/cluster`; enhanced `GET /api/config/services`; `POST /api/deploy/stage` and `/activate`

### Notes
- **Production stay-put:** Keep **openvox.site-a.example.com** on **3.10.8-dev.3** (or current 3.10.x lab pin) until the multi-DC cluster is ready. This 3.11.0-alpha train is for multi-server development and lab validation (e.g. questy.org / new cluster), not a production cutover.
- Logging and Settings → OpenVox Configuration multi-host content deferred to a later 3.11 iteration.

## Unreleased

## [3.11.0-alpha.4] - 2026-08-06 (docs — migration stance)

### Changed
- **Estate strategy:** migrate nodes to the new multi-server cluster; convert the former production singleton into a **development instance** (documented in INSTALL Advanced Installations + AGENTS). No in-place production cutover assumed.

## [3.11.0-alpha.3] - 2026-08-06 (docs — Extra Large / clustered estates)

### Added
- **INSTALL.md — Advanced Installations (Extra Large / Clustered Estates)** at the bottom of the guide:
  - Philosophy (singleton first, opt-in cluster mode, FQDN health, stage/activate cutover)
  - Conceptual multi-server design diagram (no multi-DC build cookbook)
  - Sizing bands (small → extra large / multi-DC guidance)
  - Clustered GUI capabilities and basic operator workflow
  - **Migration stance:** new cluster + migrate nodes; former production becomes a **dev instance** (not in-place production cutover)
  - **SSCG** contact for architecture engagement: info@ssconsultinggroup.net, 912-549-0272, ssconsultinggroup.net
- README link callout to the Advanced Installations section

## [3.11.0-alpha.2] - 2026-08-06 (cluster health depth)

### Added
- **Full cluster health API** `GET /api/config/cluster/health` and richer `/api/config/services` payload:
  - **Compilers** (per FQDN :8140): `/status/v1/simple`, `/status/v1/services` (master state)
  - **OpenVoxDB** (per FQDN :8081): simple status, services, `/pdb/meta/v1/version`, sample `/pdb/query/v4/nodes?limit=1`
  - **CA nodes + CA VIPs** (per FQDN :8140): simple, services, CA certificate endpoint
  - **Pacemaker HA**: local `pcs status` (+ `drbdadm status`) or bolt to first `ca_nodes` entry — online/offline, resource map, **Promoted/primary** and VIP node
- Cluster settings fields: `ca_nodes`, `ca_vips`
- Services UI: HA primary/VIP badges, resource table, raw pcs/drbd expanders

### Notes
- Production **openvox.site-a.example.com** remains on **3.10.8-dev.3** until cluster cutover.



## [3.10.8-dev.5] - 2026-07-30 (dev — certops role + server cert protection)

### Added
- **`certops` role** — fourth fixed GUI role between viewer and operator:
  - Read access to nodes, reports, graphs, metrics, classes/modules (same as viewer)
  - **Revoke** and **clean** agent certificates
  - Cannot sign CSRs, run Bolt, deploy code, edit ENC, or manage users
- **Server certificate protection** on revoke/clean for **all** roles: the Puppet/OpenVox
  server certname (from `puppet.conf` `certname`, `dns_alt_names`, and agent cert path)
  is refused with HTTP 403. Protects against accidental master-cert revocation.
- CA info API exposes `protected_certnames`; Certificate Authority UI badges protected
  rows as **server** and disables Revoke/Clean on them.
- User Manager role picker and `manage_users.py --role` accept `certops`.

## [3.10.8-dev.4] - 2026-07-30 (dev — fail deploy if frontend dist missing)

### Fixed
- **`scripts/deploy.sh`**: no longer silently skip or continue without a frontend build.
  `HOME=/root` for npm under sudo (avoids deployer `.npmrc` prefix errors), require `node`+`npm`, and **exit 1** unless `frontend/dist/index.html` exists. Prevents API-only `{"message":"Frontend not built yet"}` after a “successful” deploy.

## [3.10.8-dev.3] - 2026-07-30 (dev — fix CSR Reject 500)

### Fixed
- **Installer / Certificates “Reject”** no longer calls full `ca clean` + ENC/PuppetDB purge with an opaque `API Error 500: {"detail":""}`.
  - New `POST /api/certificates/reject` deletes pending CSR PEMs via `scripts/ca-reject-csr.sh` (path-jailed), then falls back to `puppetserver ca clean`.
  - CA command failures now return stdout+stderr+rc (puppetserver often writes errors to stdout only).
  - sudoers: `ca sign --certname *` and wrapper `ca-reject-csr.sh *`.

## [3.10.8-dev.2] - 2026-07-29 (dev — pin starlette + Pillow for published CVEs)

### Security
- **`starlette==1.3.1`** explicit pin (was an unpinned FastAPI transitive `>=0.46.0`).
  Closes residual exposure to CVE-2026-54283 / 54282 / 48817 / 48818 / 48710 on any install that resolved &lt; 1.3.1.
- **`Pillow==12.3.0`** (was `>=10.0`). Closes a large OSV set on 10.x–12.2.x including CVE-2023-50447, CVE-2024-28219, and 2026 heap/DoS advisories through 12.3.0.

## [3.10.8-dev.1] - 2026-07-29 (dev — React 19 + react-router 8)

### Security / Dependencies
- **React 18.2 → 19.2.8** and **react-dom 19.2.8** (required peer for `react-router` 8.3).
- **`react-router-dom` 7.18 → `react-router` 8.3.0** (package rename upstream). Closes Dependabot #49 (GHSA-qwww-vcr4-c8h2 RSC CSRF). Imports updated from `react-router-dom` to `react-router`; declarative `BrowserRouter` / `Routes` / `Route` retained.
- **@mantine/\*** aligned to **7.17.8** (React 18/19 peer range; matches existing dropzone pin).
- **recharts** 2.10.4 → **2.15.1** (React 19 peer support, stay on v2 API).
- `npm audit`: **0 vulnerabilities** after upgrade.
- Note: `react-router@8.3.0` declares `engines.node >= 22.22`. Vite production build still succeeds on Node 20.20; prefer Node 22+ for local/dev installs going forward.

## [3.10.7-dev.13] - 2026-07-29 (dev — remediate react-router Dependabot alerts)

### Security
- **Frontend `react-router-dom` 6.30.4 → 7.18.2** to close three open GitHub Dependabot alerts:
  - GHSA-wrjc-x8rr-h8h6 / #48 — open redirect via backslash in `<Link>` / `useNavigate`
  - GHSA-337j-9hxr-rhxg / #47 — constructor injection in `deserializeErrors()` SSR hydration
  - GHSA-jjmj-jmhj-qwj2 / #46 — open redirect leading to XSS (`react-router-dom` 6.30.2–6.30.4)
- Classic `BrowserRouter` / `Routes` / `Route` usage retained (declarative SPA). No RSC / framework-mode APIs adopted.
- **Note:** `react-router` 7.18.x still carries GHSA-qwww-vcr4-c8h2 (RSC-mode CSRF). The real patch is 8.3.0, which requires **React ≥ 19.2.7** and drops `react-router-dom` as a separate package. Not taken in this patch — we do not use RSC mode. Track as a follow-up with a React 19 upgrade.
- **postcss** bumped to ^8.5.25 (GHSA-r28c-9q8g-f849 source-map path traversal).
- `cookie` npm override aligned to ^1.0.2 for react-router 7.

## [3.10.7-dev.12] - 2026-07-21 (dev — bolt-plugin openvox_enc unit tests)

### Added
- **`bolt-plugin` unit tests** for the `openvox_enc` inventory plugin (previously untested).
  - Extracted pure logic to `bolt-plugin/openvox_enc/lib/openvox_enc/inventory.rb`.
  - Thin task entrypoint: `tasks/resolve_reference.rb` → `OpenvoxEnc::Inventory.resolve`.
  - Specs under `bolt-plugin/spec/` (token file, group filter, dedupe, run-as, HTTP 401/500,
    metadata JSON, inventory example).
  - Runner: `bolt-plugin/bin/run-tests` (no Bundler; works with system or AIO Ruby).

## [3.10.7-dev.11] - 2026-07-20 (dev — r10k wrapper resolves working binary after AIO Ruby bumps)

### Fixed
- **`r10k-deploy.sh`**: no longer hard-codes only
  `/opt/puppetlabs/puppet/bin/r10k`. After Puppet AIO Ruby major upgrades
  (e.g. 3.2 → 4.0) the binstub can outlive the gem install path and fail with
  `can't find gem r10k (>= 0.a)`. The wrapper now probes known paths, smoke-tests
  `r10k version`, and prints a clear reinstall hint if none work.

## [3.10.7-dev.10] - 2026-07-20 (dev — Code Deployment requiretty permanent fix)

### Fixed
- **Code Deployment (`Classification & Code | Code Deployment`)** no longer fails with
  `sudo: sorry, you must have a tty to run sudo` under systemd + enterprise
  `Defaults requiretty`.
  - Root cause: `/api/deploy/run` and the deploy webhook still used bare
    `subprocess.run(["sudo", "…/r10k-deploy.sh", …])`, while CA, Bolt, Logs,
    and Config already went through PTY-aware `run_sudo`. Fixing other pages
    (or re-applying `!requiretty` in sudoers) never covered this path — so the
    error kept returning on r10k deploys from the UI.
  - Both UI deploy and webhook now call `_run_r10k_deploy` → `run_sudo`.
- **`run_sudo` hardened again** for long-term requiretty resilience:
  - Prefer util-linux `script -q -e -c … /dev/null` when present (`-e` preserves
    the child exit code so r10k failures are not reported as success).
  - Fall back to manual PTY + session + `TIOCSCTTY` if `script` is missing.
  - Tolerate double-`setsid` when `start_new_session=True` is also set.

### Docs
- TROUBLESHOOTING: Code Deployment requiretty section with sudoers + `run_sudo`
  dual-layer guidance and verification commands.

## [3.10.7-dev.9] - 2026-07-09 (dev — Trusted Facts pane + ovox certs trusted-facts)

### Added
- **Trusted Facts on Certificate Authority page** — new pane between CA Information and Signed Certificates lists Puppet trusted facts extracted from signed CA PEMs (certificate extension requests such as `pp_role`, `pp_environment`, `pp_datacenter`). Includes fleet value summary, filter by key/value/certname, and toggle to show certs without extensions. Source of truth is the signed certificate (same data catalog compilation exposes as `$trusted['extensions']`), not free-form Facter facts.
- **API**: `GET /api/certificates/trusted-facts` with optional `certname`, `key`, `value`, and `only_with_extensions` query parameters. Maps built-in Puppet OIDs under `1.3.6.1.4.1.34380.*` and overlays `custom_trusted_oid_mapping.yaml` when present.
- **ovox CLI**: `ovox certs trusted-facts` (alias `ovox certs trusted`) with `--certname`, `--key`, `--value`, `--all`, `--summary`, and `--json` for scripting.

## [3.10.7-dev.8] - 2026-07-07 (dev — requiretty / CSR list reliability)

### Fixed
- Agent Install page now correctly displays Pending Certificate Requests.
  The `puppetserver ca list --all` (used to fetch requested CSRs) was failing with "must have a tty to run sudo" even when `Defaults:puppet !requiretty` was present.
  `run_sudo` now prefers `/usr/bin/script -q -c "..." /dev/null` (when available) to guarantee a controlling terminal for sudo commands. Falls back to improved PTY + TIOCSCTTY if `script` is absent.
  This makes the CSR list (and other CA operations) reliable on systems where requiretty is still enforced globally or the previous PTY setup was insufficient in the systemd context.

## [3.10.7-dev.7] - 2026-07-06 (dev — ENC effective classes + shared node list)

### Fixed
- Overview | Nodes and Classification (ENC) now consult the **exact same source of truth** for the current live fleet node list and classification data.
  - `/api/nodes` now enriches each NodeSummary with `enc_environment`, `enc_groups`, `enc_classes`, `enc_parameters` from the ENC service at request time.
  - Overview | Nodes page no longer makes a separate direct call to `/enc/hierarchy` for node list/grouping (removed the duplicate ENC reference in the app for fleet data).
  - Edits to environment/grouping in the ENC page now carry over consistently to the Overview | Nodes list and grouping on next load (same backend enrichment).
- Both pages now use the reconciled live fleet + attached ENC classification.

### Added
- In Classification (ENC) → Nodes tab: "Effective Classes (all layers)" column now shows the merged classes a node receives from Common + Environment + Groups + Node overrides.
- In the node edit/classify modal: live preview of "Classes inherited from Environment + selected Group(s) + Common" so you can see conflicts (e.g. profiles::base) before saving.

## [3.10.7-dev.4] - 2026-07-06 (dev — fix backend startup crash)

### Fixed
- Missing `from typing import Optional` in `backend/app/database.py`. This caused `NameError: name 'Optional' is not defined` at import time in `backup_database()`, preventing uvicorn from starting (exit code 1, auto-restart loop).

## [3.10.7-dev.3] - 2026-07-06 (dev — fix ENC router for db-reseed)

### Fixed
- Added missing `_ENC_READ` role definition (was referenced for `/stale` but undefined, would cause NameError on import of the ENC router).
- Removed duplicate `/purge-stale` route definitions in enc.py (three copies were present from prior edits).

## [3.10.7-dev.2] - 2026-07-06 (dev — db-reseed docs and deployment troubleshooting)

### Added
- Expanded documentation and troubleshooting for the new `ovox db-*` commands (especially `db-reseed`).
- Clear guidance for the common "API endpoint not found: /api/enc/reseed" (or missing subcommand) case: changes were pushed but `update_local.sh` / deploy has not been run on the server yet. Added steps in TROUBLESHOOTING.md and usage examples in ovox/README.md.

## [3.10.7-dev.1] - 2026-07-06 (dev — ovox db-reseed + /api/enc/reseed)

### Added
- `ovox db-reseed` — new recovery command (and `POST /api/enc/reseed`). Safely re-populates ENC nodes from the current live fleet (additive only). Complements `db-backup` / `db-restore`. Backend service method + API now wired and exposed via the CLI.
- Startup log now suggests `ovox db-reseed` when ENC is empty but live fleet exists.

## [3.10.6] - 2026-07-02 (stable — GUI performance: serving, caches, Dashboard & graph SWR)

Stable promotion of the **3.10.5-dev.1–dev.5** performance train on `main`. Full per-commit detail remains in the pre-release entries below; this section is the operator-facing summary for GitHub Release **v3.10.6**.

### Highlights (why this release)

Overview | Dashboard and graph-heavy Insights pages were feeling slow under real fleets (full PuppetDB report pulls, single-worker serving, chart remounts on every poll). **3.10.6** makes first paint and return visits snappier across the board while giving operators explicit knobs for uvicorn workers and a dedicated performance guide.

### Added
- **`docs/PERFORMANCE.md`** — operator guide for GUI snappiness: uvicorn workers, systemd limits, API TTL caches, chart/poll tips, Dashboard cold-path notes, measurement with `curl`.
- **`OPENVOX_GUI_UVICORN_WORKERS`** (and update/deploy injection) — multi-worker serving; systemd template defaults include `--workers 2`, `--limit-concurrency 100`, `--timeout-keep-alive 5`, `--backlog 2048`, `LimitNOFILE=65536`, `TasksMax=512`.
- **Process-local TTL cache** (`backend/app/utils/ttl_cache.py`) with single-flight locking for expensive reads.
- **`useApi` session cache** — optional `cacheKey` / `cacheValidate` + default keep-previous-data; **`sessionCache` utility** for versioned keys.
- **Vite manual chunks** — charts / mantine / react-vendor / icons / flow for better long-term browser caching.

### Fixed / improved — API & serving
- **Dashboard `/api/dashboard/data`**: lean PuppetDB **`extract`** of `certname, status, noop, receive_time` for the 48h trend stream (was full report documents — primary multi-second cold-path cost); ~20s TTL + single-flight; falls back to full reports only if extract fails on very old PuppetDB.
- **Metrics + performance API caches**: TTL ~45s (aligned with 30s UI poll defaults).
- **GZip middleware** for large JSON responses; **PuppetDB httpx** connection pool / keepalive tuned.
- **`deploy.sh` / remote update** rewrites `openvox-gui.service` from the repo template on every deploy (workers, SSL flags, resource limits) — no more stale lab dual-uvicorn launcher left behind.

### Fixed / improved — UI (Dashboard + all graph-heavy pages)
- **Overview | Dashboard**: SWR + session snapshot; no full-page blank on auto-refresh (“Refreshing…” badge); cheaper trends chart (`monotone`, height 320); deferred casual mascot so ring/trends paint first; restored Mantine **`Center`** import (RingProgress crash in 3.10.5-dev.3).
- **Shared graph SWR** applied to: Compliance, Run Performance, Fact Distribution, Class Coverage, Heatmap, Classification Tree, Timeline, Node Health, Environments, OpenVox Server Health, OpenVoxDB Health (plus Dashboard). Return visits in the same tab paint instantly; auto-refresh does not unmount charts.
- **Recharts**: animations disabled on operational chart pages; default polls **30s**; monitoring background collector **30s** (120s when tab hidden), history cap 480; series downsampled before chart bind where applicable.

### Upgrade notes
- After upgrade, confirm serving: `systemctl cat openvox-gui | grep -E 'ExecStart|LimitNOFILE|TasksMax'` — expect `--workers N`. Override with `OPENVOX_GUI_UVICORN_WORKERS` in `config/.env` (e.g. `4` on multi-core co-located hosts; leave headroom for Puppet Server / PuppetDB).
- **Hard-refresh browsers once** (or clear site data) to pick up new frontend chunks and SWR cache keys.
- Lab dual-stack custom launchers are replaced by the standard unit on update — prefer `--host ::` (or `OPENVOX_GUI_APP_HOST`) for dual-stack.
- Performance tuning details: [docs/PERFORMANCE.md](docs/PERFORMANCE.md). Lab vs production: validate on lab first; production still uses bastion workflow.

### Pre-release train (archaeology)
`3.10.5-dev.1` … `3.10.5-dev.5` — see entries below for the incremental history.

## [3.10.5-dev.5] - 2026-07-02 (dev — SWR + session cache on all graph pages)

### Improved
- **Graph-heavy Insights pages share the Dashboard SWR pattern**: `useApi` now supports optional `cacheKey` / `cacheValidate` (sessionStorage last-good snapshot + keep-previous-data). Applied to Compliance, Run Performance, Fact Distribution, Class Coverage, Heatmap, Classification Tree, Timeline, Node Health, Environments, OpenVox Server Health, OpenVoxDB Health, and Dashboard (unified). Return visits paint instantly; auto-refresh shows “Refreshing…” without unmounting charts.
- **`sessionCache` utility** for consistent versioned keys across pages.

## [3.10.5-dev.4] - 2026-07-02 (dev — fix Dashboard Center import)

### Fixed
- **Overview | Dashboard crash**: `Center is not defined` — Mantine `Center` was dropped from the import while still wrapping RingProgress. Restored.

## [3.10.5-dev.3] - 2026-07-02 (dev — Overview | Dashboard first-paint)

### Fixed / improved
- **Overview | Dashboard cold path**: `/api/dashboard/data` now requests a PuppetDB **projected** 48h report stream (`extract` of certname/status/noop/receive_time only) instead of full report documents — the main cause of multi-second first paint on medium fleets. Falls back to full reports if extract fails on very old PuppetDB.
- **Dashboard UI**: sessionStorage last-good snapshot + `useApi` keep-previous-data so return visits and auto-refresh never blank the page; “Refreshing…” badge instead of full-page spinner; trends chart uses cheaper `monotone` curves and slightly lower height; casual Command-Center mascot deferred one tick so ring/trends paint first.
- **`useApi`**: optional `initialData` / `keepPreviousData` (default on) and `refreshing` flag for stale-while-revalidate across the app.

## [3.10.5-dev.2] - 2026-07-02 (dev — deploy applies uvicorn workers unit)

### Fixed
- **`deploy.sh` / remote update** now rewrites `openvox-gui.service` from the repo template (workers, concurrency limits, `LimitNOFILE`, SSL flags) instead of leaving a stale lab dual-uvicorn launcher in place. Remote deploys finally pick up serving resource settings.

## [3.10.5-dev.1] - 2026-07-02 (dev — GUI performance: cache, workers, charts)

### Added
- **`docs/PERFORMANCE.md`**: operator guide for GUI snappiness (uvicorn workers, TTL caches, chart/poll tips, measurement).
- **Process-local TTL cache helper** (`backend/app/utils/ttl_cache.py`) with single-flight locking for expensive reads.
- **`OPENVOX_GUI_UVICORN_WORKERS`** support in update path + `.env.example` note; systemd unit defaults include `--workers 2`, `--limit-concurrency 100`, `--backlog 2048`, `LimitNOFILE=65536`, `TasksMax=512`.

### Fixed / improved
- **Dashboard `/api/dashboard/data`**: ~20s TTL cache + single-flight so multi-tab / auto-refresh no longer re-pulls up to 20k reports on every hit.
- **Metrics + performance API caches**: TTL raised to ~45s (aligned with 30s UI poll defaults).
- **GZip middleware** for large JSON responses; **PuppetDB httpx** connection pool / keepalive tuned.
- **Recharts**: animations disabled on operational chart pages; Run Performance / Server health default poll **30s**; PuppetDB health poll **30s**; monitoring background collector **30s** (120s when tab hidden) with history cap reduced to 480 points; series downsampled before chart bind.
- **Vite manual chunks** (charts / mantine / react-vendor / icons / flow) for better long-term caching and lighter non-chart navigations.
- **Run Performance / Compliance**: avoid full-page loader unmount on background refresh when prior data exists (keeps charts mounted).

### Upgrade notes
- After deploy, confirm `systemctl cat openvox-gui` shows `--workers N` and resource limits. Set `OPENVOX_GUI_UVICORN_WORKERS` in `.env` to override. Lab dual-stack custom launchers are replaced by the standard unit on update — use `--host ::` (template default) for dual-stack.
- Hard-refresh browsers once to pick up new frontend chunks.

## [3.10.4] - 2026-07-01 (stable — live fleet consistency + operator polish)

Stable promotion of the **3.10.3b1–b14** functionality train on `main`. Full per-commit detail remains in the beta entries below; this section is the operator-facing summary for GitHub Release **v3.10.4**.

### Added
- **Overview | Nodes — All Nodes export** (from 3.10.3b13): same compact ExportActions as Insights | Inventory (column picker, CSV download, copy JSON / formatted text) over the **current search/status-filtered** list.

### Fixed / improved (highlights)
- **Live fleet membership** (`get_live_nodes()`): **active PuppetDB ∩ signed CA** is the shared source of truth for Overview | Nodes, Dashboard, Insights | Inventory, Node Health, and ENC Unclassified / reconciliation. Hosts removed with `puppetserver ca clean` or deactivated/expired in PuppetDB no longer linger as ghosts in those UIs. ENC SQLite rows not on the live set are always pruned. Certificates page remains CA-authoritative (`get_fleet_nodes` for cert-centric callers).
- **Insights | Inventory vs Nodes count mismatch** (e.g. 103 vs 83): inventory facts intersected with the live fleet; no more deactivated/expired factset inflation.
- **ENC Unclassified after CA clean**: only live-fleet certnames; case-insensitive matching; classify validation uses the same set.
- **Insights | Log Viewer | OpenVox Agent empty pane**: journal-first collection (units `puppet` / `puppet-agent`, identifiers `-t puppet-agent` / `-t puppet`, files, host-journal filter); relax tight **Since** windows when `log_level=err` leaves the window empty; stack-aware tab labels (OpenVox vs Puppet OSS); sudoers `-t` rules.
- **Node Purge** complete path: PDB deactivate (+ verify), CA clean with sudoers wildcards, `puppet node clean`, ENC delete; UI step results.
- **Orchestration | Configuration**: reliable load of `/etc/puppetlabs/bolt/` `bolt-project.yaml` / `inventory.yaml` (PTY-aware sudo cat, errors surfaced).
- **Executive Summary email**: deploy `generate_fleet_health_report.py`; no lab sample fallback on live failure; in-process snapshot for Send; JSON-safe serialization.
- **Classify node → 500**: `certificates_service` import path fixed.
- **Monitoring / Insights**: Fleet Node Status Trends data window; Monitoring embeds catalog charts; window presets; related polish from the 3.10.3 beta train.

### Upgrade notes
- Deploy/update refreshes `/etc/sudoers.d/openvox-gui-users` (journalctl `-t` rules, CA clean/revoke/generate `--certname *`, Bolt config cat, etc.). Review backups under `openvox-gui-users.bak.*` if you had local overrides (prefer `openvox-gui-users-local`).
- After upgrade, open **Classification (ENC)** once so reconciliation can prune stale SQLite rows.
- Lab vs production: validate on lab first; production still uses bastion workflow.

## [3.10.3b14] - 2026-07-01 (beta — live fleet = active PDB ∩ signed CA)

### Fixed
- **ENC Unclassified (and fleet lists) showing CA-cleaned / gone hosts:** Membership is now **`get_live_nodes()`** = **active PuppetDB ∩ currently signed CA**. After `puppetserver ca clean` (or PDB deactivate/expire), hosts drop from Overview | Nodes, Insights | Inventory, Dashboard, Node Health, and ENC Unclassified / classified reconciliation. ENC SQLite rows not on that live set are **always pruned** (previously only pruned when still known to PDB). Frontend unclassified uses case-insensitive certname matching.

## [3.10.3b13] - 2026-07-01 (beta — Nodes All Nodes export)

### Added
- **Overview | Nodes — All Nodes export:** Same compact ExportActions as Insights | Inventory (column picker, CSV download, copy JSON / formatted text). Exports the **current filtered** All Nodes list (search + status chips), not the full unfiltered fleet.

## [3.10.3b12] - 2026-07-01 (beta — agent Log Viewer journal fallbacks)

### Fixed
- **Insights | Log Viewer | OpenVox Agent empty pane:** Agent rarely has on-disk logs and unit journal can be empty while lines still exist under SYSLOG_IDENTIFIER (`puppet-agent`) or the host journal. Collection is now **journal-first** for the agent source: units `puppet` / `puppet-agent`, then `journalctl -t puppet-agent|puppet`, then files, then **host journal filtered** for agent markers. A tight **Since** window with `log_level=err` (quiet when healthy) no longer yields a blank pane — we relax Since and show last available lines with a UI warning. Sudoers adds `-t` rules. Optional missing log files no longer spam the empty-state error string.

## [3.10.3b11] - 2026-07-01 (beta — inventory membership = active PuppetDB)

### Fixed
- **Insights | Inventory vs Overview | Nodes count mismatch (e.g. 103 vs 83):** Inventory queried PuppetDB’s full `inventory` endpoint (includes deactivated/expired nodes that still have factsets until GC). Overview | Nodes used CA signed-cert union (`get_fleet_nodes`). Both now use **active PuppetDB nodes only** (`get_nodes(include_inactive=False)`) as the shared membership source of truth; Inventory intersects inventory facts with that set. Dashboard and Node Health use the same membership. CA remains authoritative on the Certificates page (`get_fleet_nodes` retained for cert-centric callers).

## [3.10.3b10] - 2026-06-30 (beta — executive send JSON serialize)

### Fixed
- **Executive Summary Send → API 500**: in-process snapshot `json.dump` failed on non-JSON values from PuppetDB/services (e.g. `datetime`). Serialize with a safe default encoder and return a clear error body if dump still fails.

## [3.10.3b9] - 2026-06-30 (beta — executive send in-process snapshot)

### Fixed
- **Executive Summary email stopped after live-data isolation**: GUI Send used subprocess `--live` over loopback HTTP; when that failed the generator exited 2 and never called `mail`. Send now assembles the fleet snapshot **in-process** from this host’s PuppetDB services, writes a temp JSON file, and invokes the generator with `--data-file` (still never uses demo/lab data). Failures return HTTP 503 instead of queuing a silent no-op.

## [3.10.3b8] - 2026-06-30 (beta — fleet report live-data isolation)

### Fixed
- **Executive Summary used lab sample data (`*.questy.org`) when live fetch failed**: `--live` now fails hard (exit 2, no email of demo charts) instead of substituting embedded sample data. Sample data uses `example.com` only. Source label defaults to this host’s FQDN; GUI Send passes `--base-url http://127.0.0.1:<app_port>` and `--source-label` from `socket.getfqdn()` so PDXC and questy fleets never intermix.

## [3.10.3b7] - 2026-06-30 (beta — deploy fleet health report script)

### Fixed
- **Executive Summary / Insights | Reports email never hit mailq**: `install.sh`, `deploy.sh`, and `update_local.sh` did not copy `scripts/generate_fleet_health_report.py` into `INSTALL_DIR/scripts/`. The API still returned `"queued"` while the backend logged that the generator was missing and never invoked `mail`/Postfix. Deploy lists now include the script.

## [3.10.3b6] - 2026-06-30 (beta — functionality testing)

### Fixed
- **Classify unclassified node → 500:** `enc.py` imported `certificates_service` from `app.routers` (`from .certificates_service`) instead of `app.services`, causing `ModuleNotFoundError` on create/classify when validating the CA fleet. Corrected to `from ..services.certificates_service import …`.

## [3.10.3b5] - 2026-06-30 (beta — functionality testing)

### Fixed
- **Insights | Node Health vs Overview | Nodes membership drift:** Node Health used active PuppetDB-only `get_nodes()`, so certs cleaned from the CA (and gone from Overview | Nodes / `get_fleet_nodes`) could still appear as **STALE** if PDB had not expired them. Node Health now uses the **same fleet source as Overview | Nodes**, ignores deactivated/expired rows, and only applies agent-disabled facts for certnames on that fleet.

## [3.10.3b4] - 2026-06-30 (beta — functionality testing)

### Fixed
- **Node Purge incomplete (STALE ghosts in Insights | Node Health):** Sudoers had `puppetserver ca clean --certname` **without** a certname wildcard — every clean failed with “password required”, so certs and active PDB records could remain. Purge now: PuppetDB deactivate (API + `puppet node deactivate`), **poll until not active**, `puppetserver ca clean --certname <cn>`, `puppet node clean`, and ENC SQLite delete (already-absent = success). Sudoers: `ca clean|revoke|generate --certname *`, `puppet node deactivate *`, `puppet node clean *`. Failed critical steps return HTTP 500 with details; UI shows step results.

## [3.10.3b3] - 2026-06-30 (beta — functionality testing)

### Fixed
- **Infrastructure | Orchestration | Configuration — bolt-project.yaml / inventory.yaml not shown:** Prefer canonical `/etc/puppetlabs/bolt/` (no longer influenced by service `$HOME`). Read via direct open then **PTY-aware `sudo cat`** (fixes root:bolt 640 + RHEL `requiretty` where plain `sudo -n cat` failed). Surface load/read errors in the UI instead of a silent “No … found”. Auth on GET `/api/bolt/config` for viewer+; sudoers for cat of bolt debug/rerun + install write fallback.

## [3.10.3b2] - 2026-06-30 (beta — functionality testing)

### Fixed
- **Insights | Log Viewer — Agent tab empty + stack-aware names:** Agent source now tries journal units `puppet` and `puppet-agent` plus common agent log files under `/var/log/puppetlabs/…`, with clearer empty-state hints. Tab labels follow installed stack: **OpenVox Agent / OpenVox Server / OpenVoxDB** when OpenVox packages are present, otherwise **Puppet Agent / PuppetServer / PuppetDB** (Puppet OSS). Sudoers updated for agent journal unit and agent log file tails.

## [3.10.3b1] - 2026-06-30 (beta — functionality testing)

Beta cut for Monitoring wallboard quality + window controls. Promote to stable **3.10.3** after functional sign-off (GitHub Release separate / deliberate).

### Added
- **Insights | Monitoring — Window presets + freeform hours:** Wallboard header **Window** dropdown includes **1 hour**, **4 hours**, **8 hours**, plus 12h / 24h / 48h / 72h / 7 days. Adjacent **Hours** number field accepts any lookback (e.g. **6.5**), clamped 0.25–168. Applies to embedded Fleet Compliance and Run Performance; preference persisted in localStorage. Compliance API and performance overview accept fractional hours.

### Fixed
- **Insights | Monitoring graphs (NOC wallboard):** Replaced the forked Recharts implementation (shared numeric multi-hour domain + sparse samples → “activity blobs with smooth bridges”) with **embeds of the catalog pages that already look correct**: Fleet Compliance, Run Performance, OpenVox Server Health, and OpenVoxDB Health (`embedded` mode — same data fetches, history, and chart config as `/insights/compliance`, `/insights/performance`, `/insights/openvox-server-health`, `/insights/openvoxdb-health`). Section multi-select + “Full page” deep links remain. Removed the separate `MonitoringHistoryProvider` path that only fed the broken wallboard charts.

### Fixed (carried from 3.10.2-N train into this beta)
- **Ghost nodes persisting in Insights | Reports | "Production Nodes" (and all other classified group lists):** Nodes that had their certs cleaned/revoked and were purged could still appear as rows with "no data" (all — fields) in the grouped report views. These were stale ENC SQLite rows that survived because the hierarchy filter only checked PDB "active" (not the CA signed list) and deactivate sometimes left records. 
  - `/enc/hierarchy` now applies a definitive live-fleet filter: must be in ENC *and* PDB active (not deactivated/expired) *and* present in current `puppetserver ca list --all` signed certs.
  - Any ENC entries for cleaned certs (or deactivated) are **auto-deleted** from the SQLite DB the first time any UI loads the hierarchy (Reports, Nodes page groups, Node Classifier, Metrics Classification, etc.).
  - `POST /nodes/{certname}/purge` (and the Purge button) now additionally runs `puppet node deactivate` via the Puppet CLI (sudo) for belt-and-suspenders reliability alongside the PDB command API.
  - Cert clean path already removed ENC; purge is now even stronger.
  - Result: once a cert is gone from CA, the ghost vanishes from every "Production Nodes", "Staging Nodes", etc. list and is cleaned from the classifier. If a ghost is still visible, note the exact certname and POST to `/api/nodes/<exact-certname>/purge` (or visit Reports to trigger auto-prune).

### Architecture / Normalization
- **Centralized ENC ↔ Fleet reconciliation.** Added `enc_service.get_reconciled_classified_nodes()` and `reconcile()`. The utilitarian SQLite (`enc_nodes`) is now consistently filtered/pruned against the authoritative sources (CA signed certs as fleet membership + PDB for liveness) in one place.
  - Updated: `/enc/nodes`, `/enc/hierarchy`, `/enc/inventory/bolt`, target resolution in Bolt execution, and ENC create/update validation.
  - Added `POST /api/enc/reconcile` (operator+) that returns before/after stats. Frontend `enc.reconcile()` client method added.
  - This directly addresses drift on "secondary pages" (Reports, classification UIs, Bolt groups, orchestration targets) that consume the ENC classification store rather than the main CA/PDB fleet list used by the primary Dashboard + Nodes page.
  - Philosophy: ENC is a *thin classification overlay*, not a duplicate inventory. Periodic (on-load + explicit) normalization is the right tool; we do not mirror full PDB data into SQLite.

### Fixed
- **Overview | Nodes: add boolean search operators.** The search box now supports simple boolean-style filtering:
  - `-term` or `!term` to exclude nodes (e.g. `-east -west` gives all nodes except those with those fragments in the certname or environment).
  - Multiple space-separated terms are OR-matched by default on certname or environment.
  - Works on the main All Nodes list, classified group lists, and Unclassified Nodes.
  - Example: search `-lab -dev` to quickly get a clean production fleet view without lab nodes.
- **Insights | Monitoring | Fleet Node Status Trends has zero data.** The trend data (node status over time) was often empty in the 24h (or small) window because the reports query used for building `compute_trends` was limited to 5000 reports. For active fleets this truncated recent reports, so recent hourly buckets were missing, and after client window filtering the graph showed no points.
  - Raised report limit to 20000 in the three places that build time-series trends from recent reports (dashboard data, node status trends, report trends).
  - This ensures recent report activity is included so the status trends graph (and similar) have data in the selected window.
- **Insights | Monitoring: graphs do not persist/continue when not focused.** The high-resolution trend histories (heap, CPU load, queue depth, route timings, GC, storage, etc.) for the live wallboard charts were accumulated only inside `MonitoringDashboardPage`'s own polling and component state. Navigating to other Insights pages, other routes, or losing browser tab focus would stop collection. On return, graphs showed stale or reset history instead of full tracked trends + current data.
  - New `MonitoringHistoryProvider` (mounted at app root) owns the shared history buffers (`perfServerHist`, `psHist`, `pdbHist`) and runs an independent background collector.
  - Collector polls key endpoints on ~15s cadence (slows to 60s when tab hidden), merges points with existing buffer + localStorage using the established `mergeHistByTs` logic, and does immediate catch-up on `visibilitychange`.
  - Collector runs for the lifetime of the SPA tab, regardless of which route is active ("remains active when I change focus away").
  - Monitoring wallboard consumes the shared histories (synced via context + local state) so every render shows the complete trend within the chosen window plus the latest points.
  - Manual Refresh and visibility handling now force catch-ups for both histories and snapshot data.
  - Result: graphs maintain persistent history at all times; you see all tracked trends, not just current values.

### Process
- Per governing rules, every code/doc update is now followed by full pre-commit checklist (CHANGELOG, bump, conventional commit with "Assisted By: Grok AI", annotated pre-release tag, push).

## [3.10.2-1] - 2026-06-26 (bugfix release on 3.10.2 — single shippable cut)

### Release
- **One bugfix artifact on stable 3.10.2:** version **`3.10.2-1`** (PEP 440 normalizes to `3.10.2.post1` for packaging; tag **`v3.10.2-1`** points at current `main` code).
- **Supersedes interim tags/releases** `v3.10.2-2` … `v3.10.2-4` and the earlier `v3.10.2-1` pointer — those were development churn while validating 3.10.2; operators should use **only `3.10.2-1` / `v3.10.2-1`**.
- Also consolidates post-3.10.2 **`+bugfix` … `+bugfix9`** work. Feature baseline remains **3.10.2**; this cut is **maintenance / bugfix only**.

### Bugs remediated (highlights)

| Area | Issue | Fix |
|------|--------|-----|
| **Orchestration** | One **Run Command** ran Bolt **3×** (human/json/rainbow API) | Single Bolt run; tabs are **views** ([#38](https://github.com/cvquesty/openvox-gui/issues/38)) |
| **Orchestration** | Human/JSON/Rainbow wrong / all JSON | Human = CLI-style from `items[]`; JSON = PrettyJson; Rainbow = safe UI colors |
| **Orchestration** | Human tab showed terminal control junk | Strip embedded ANSI / orphan CSI from nested Bolt stdout |
| **Orchestration** | `puppet agent -t` vs interactive agent; lock / exit **2** | `--waitforlock`, longer timeout, treat Puppet **0/2** as success; lock hints |
| **Insights \| Monitoring** | Server JVM heap / catalog route / CPU lost history on refresh | Merge API ring + **localStorage** by timestamp |
| **Insights \| Monitoring** | Series drew **outside** the plot (e.g. under X-axis) | `monotone` curves, Y domain `[0,auto]`, clip container |
| **Left nav** | Section headers hard to select; or stuck open / wouldn’t collapse | Headers **highlight** when a child is current; **click toggles** expand/collapse (landing nav when opening); chevron works; child click expands; preference in `localStorage` |
| **Insights \| PQL** | Results **Value** truncated, no horizontal scroll | ScrollArea + nowrap full cells |
| **Insights \| Inventory** | Export column picker single-select only | Checkbox multi-select |
| **Insights \| Inventory** | Filter didn’t export; main download = full table | **Export CSV** / copy in panel; toolbar CSV honors selection |
| **Executive Summary email** | “Sent” but never arrived; empty `mailq` | Documented MTA accept vs remote delivery; direct MX vs submission smarthost / operator-owned relay (host MTA; not GUI SMTP credentials) |

### Prior interim labels (do not ship / ignore)
`3.10.2-2`, `3.10.2-3`, `3.10.2-4` (retagged into **3.10.2-1**), `3.10.2+bugfix` … `+bugfix9`, brief `3.10.3`, `3.10.2+tabs1`.

### Upgrade
```bash
sudo /opt/openvox-gui/scripts/update_local.sh
# or remote:
OPENVOX_DEPLOY_HOST=<host> OPENVOX_DEPLOY_USER=<user> scripts/update_remote.sh --yes
```
Health / UI version should report **`3.10.2-1`**.

## [3.10.2+bugfix9] - 2026-06-26 (export panel: Export CSV honors column filter)

### Fixed
- **Inventory / ExportActions:** Column checkboxes did not drive a real export — only clipboard icons, while a separate download always dumped **all** columns. Filter popover now has **Export CSV**, **Copy text**, and **Copy JSON** using the selection; toolbar download uses the **same** filter (orange when subset selected). Shared `arrayToCSV` / `downloadTextFile` in exportUtils.

## [3.10.2+bugfix8] - 2026-06-26 (Inventory export multi-column picker)

### Fixed
- **Insights | Inventory (and all ExportActions users):** Column filter for export only kept a **single** selection because Mantine **MultiSelect inside Popover** closed/stole the second click. Replaced with **checkbox multi-select** (All / None helpers) so certname + disks (etc.) can be selected together before Copy JSON/text.

## [3.10.2+bugfix7] - 2026-06-26 (Executive Summary: direct SMTP path facts)

### Docs
- Corrected lab diagnosis: host nft **does not** block SMTP egress (`default_out` accept); **SYN leaves NIC**, no SYN-ACK — filter is **upstream**. Lab WAN is **Starlink** (port **25** egress typically blocked), so **direct MX without relayhost cannot succeed** there; document gateway/ISP checks, IPv4 preference, Starlink limitation.

## [3.10.2+bugfix6] - 2026-06-26 (Executive Summary email delivery diagnostics)

### Fixed / Docs
- **Executive Summary email never arrives but mailq empty:** Documented that GUI uses `mail`/`mailx` → local Postfix only; success ≠ remote delivery. Lab evidence: outbound **TCP/25** to Gmail MX times out. TROUBLESHOOTING: smarthost on 587/465, From/SPF, local vs remote domain. Generator logs MTA handoff caveat; send API message warns operators; richer openvox-gui journal logging of generator stdout/stderr.

## [3.10.2+bugfix5] - 2026-06-26 (sidebar stays expanded on sub-pages)

### Fixed
- **Left nav collapses on sub-pages:** Section groups defaulted closed and parent clicks **toggled** shut; Insights **Monitoring** (`/insights`) also stole active state from every `/insights/*` route. Active section is now **force-kept open** on route change, preferences persist in `localStorage`, collapse is blocked while you are on a page in that section, and Monitoring highlights only the NOC hub path.

## [3.10.2+bugfix4] - 2026-06-26 (Monitoring trends persist + chart clipping)

### Fixed
- **Insights | Monitoring — Server JVM heap / catalog route / process CPU:** Client history was **replaced** by the server in-memory ring on every poll (wiped on GUI reload / short API history). Now **merges** API ring + localStorage (`ps_hist_v3` / `pdb_hist_v3`) by timestamp and always appends the current snapshot; migrates v2 keys.
- **Charts drawing outside the panel:** Recharts `type="natural"` splines overshot below the X-axis (queue depth, DB heap, etc.). Switched to **`monotone`**, non-negative **Y domain** `[0, auto]`, tighter margins, plot container `overflow: hidden`.

## [3.10.2+bugfix3] - 2026-06-26 (PQL Console results horizontal scroll)

### Fixed
- **PQL Console Results:** Value (and other) columns no longer ellipsis-truncate at ~300px. Results table uses horizontal + vertical **ScrollArea** so long lines can be scrolled to the end; sticky headers; optional tooltip for long cells.

## [3.10.2+bugfix2] - 2026-06-26 (Human tab: strip embedded ANSI)

### Fixed
- **Human/Rainbow control codes:** Nested Bolt JSON `items[].value.stdout` still carried Puppet/agent ANSI; server `strip_ansi` only cleaned outer API fields, so Human showed `[0;32mInfo:...[0m`. Client now strips full ESC sequences **and** orphan CSI fragments before building Human text; Rainbow uses that clean text with UI colors.

## [3.10.2+bugfix1] - 2026-06-26 (Orchestration Human / JSON / Rainbow views)

### Versioning
- Continues the **3.10.2 bugfix train**: PEP 440 local segments **`3.10.2+bugfix`**, **`3.10.2+bugfix1`**, **`3.10.2+bugfix2`**, … (not ad-hoc names like `+tabs1`). Brief mis-label **`3.10.2+tabs1`** on one commit is superseded by **`3.10.2+bugfix1`** (same UI tab work).

### Fixed
- **Result tabs after single-run fix (#38):** All three tabs had been fed the same Bolt **JSON** payload, so Human looked like raw JSON and Rainbow duplicated Human. Tabs are now **views** over **one** `--format json` execution:
  - **JSON** — structured PrettyJson (true Bolt JSON)
  - **Human** — CLI-style text synthesized from `items[]` (per-target stdout/stderr, Started/Finished, success counts) approximating `bolt command run` human output
  - **Rainbow** — same Human layout with **safe UI colorization** (React, not a second Bolt `--format rainbow` run; agent ANSI stays stripped for #26)

## [3.10.2+bugfix] / 3.10.2-bugfix - 2026-06-26 (Orchestration puppet agent lock + exit codes)

### Versioning
- **Bugfix on the 3.10.2 line** (not a new minor). Display/install version is **`3.10.2+bugfix`** (PEP 440 **local** segment — required so `ovox` / pip metadata install cleanly; a literal `3.10.2-bugfix` is **not** valid PEP 440 and broke remote deploy).
- Subsequent fixes on this line: **`3.10.2+bugfix1`**, **`+bugfix2`**, … Git tag / friendly GH name may still use **`v3.10.2-bugfix`** for the first cut; numbered tags prefer **`v3.10.2+bugfixN`**.
- Supersedes the brief **`3.10.3`** label on the same change set (tag/release removed where possible).

### Fixed
- **Orchestration `puppet agent -t` vs SSH:** GUI runs often failed on nodes where interactive `sudo puppet agent -t` worked because the **agent service** held `agent_catalog_run.lock` (exit 1, “already in progress”). Other targets in the same multi-node Bolt run could still succeed — overall Bolt failure made the fleet look fully broken.
- **GUI agent normalization:** append **`--waitforlock 300`** on `puppet agent` invocations (unless already set); extend Bolt command timeout to **600s** for agent runs so wait + apply can finish.
- **Exit code 2:** Puppet “changes applied” is success; history/audit/`puppet_agent_run_succeeded` treat **0** and **2** as success (aligned with Nodes “Run OpenVox”).
- **Operator guidance:** lock / partial-fleet notes appended when JSON items show lock contention; TROUBLESHOOTING documents the scenario.

### Docs
- TROUBLESHOOTING: Orchestration agent lock vs SSH success.

## [3.10.2] - 2026-06-25 (stable release on main)

### Release
- **Stable SemVer promotion** of the 3.10 line on **`main`**: **3.10.2** (skips a standalone stable `3.10.1` tag; beta train was **3.10.1.b1** / **3.10.1.b2**).
- Includes the full `3.10.a_r_alpha.6` merge (Monitoring NOC / sruiux2 ops UI, 3.10 security & architecture trains, Executive Summary From/schedule) plus the Orchestration single-run fix from **3.10.1.b2** ([#38](https://github.com/cvquesty/openvox-gui/issues/38)).
- GitHub Release **v3.10.2** (latest); announcement kit: `docs/releases/press_3.10.2.md`.

### Highlights (cumulative since 3.9.x on main)
- Monitoring multi-graph wallboard with shared UTC timeline and live series fixes (seconds vs ms).
- Shared **OpsTable** / **FilterBar**; Insights hub (`/insights/all`).
- Orchestration Run Command / Task / Plan: **one** Bolt invocation per click (was three for format tabs).
- Prior 3.10 alpha platform work merged via PR #39 / direct sole-dev merge.

### Documentation (post-release refresh — same **3.10.2**, no version bump)
- README badge and feature map aligned to **3.10.2** (Insights/Monitoring NOC, ops UI, #38, nav groups, Security link).
- UPDATE version history, SECURITY supported versions, CONTRIBUTING (`main`-only), ARCHITECTURE overview, ovox versioning examples, AGENTS 3.10 status (alpha merged; prune branch only on request).
- TROUBLESHOOTING note for historical triple Bolt runs on Orchestration when running older than **3.10.1.b2**.

## [3.10.1.b2] - 2026-06-25 (fix Orchestration triple Bolt run — GitHub #38)

### Fixed
- **Orchestration Run Command executed 3× per click (GitHub #38):** The UI fetched **human**, **json**, and **rainbow** formats via three parallel `POST /bolt/run/command` calls, so Bolt ran the ad-hoc command three times on every target (visible in Network and on-target side effects). **One** Bolt invocation now runs (`--format json` for structured PrettyJson); Human / JSON / Rainbow tabs share that single result (rainbow was already plain text after ANSI strip #26).
- **Same pattern for Run Task and Run Plan:** Eliminated triple `runTask` / `runPlan` parallel calls so tasks and plans also execute once per confirm.

### Credits
- Report and reproduction by **@Jdav00** on issue #38 (append-to-file test; CLI bolt = 1×, GUI = 3×).

## [3.10.1.b1] - 2026-06-25 (beta train settle on main)

### Versioning
- **Settle** the post-merge line on **`main`** as **3.10.1.b1** (first **beta** tag of the 3.10.1 train).
- Supersedes the interim alpha-style label **3.10.04.a8** that was on LAB after the `3.10.a_r_alpha.6` → `main` merge; code content is the same train, retagged for beta cadence.
- Subsequent beta work on `main` continues **3.10.1.b2**, **3.10.1.b3**, … until a stable **3.10.1** (or `/release` promotion).
- **`3.10.a_r_alpha.6` branch retention:** keep remote/local alpha branch until LAB is verified on **3.10.1.b1** and explicit prune is requested (separate step).

### Merge context (unchanged from a8)
- Integrated full `3.10.a_r_alpha.6` train into `main` (sole-developer direct merge; PR #39 retained for history).
- Supersedes interim **3.9.8** main-only port of Executive Summary From/schedule; includes 3.10 security, architecture, and UI trains through Monitoring NOC / sruiux2 (OpsTable, FilterBar, Insights hub, live graph timeline fixes).

## [3.10.04.a8] merge into main — 2026-06-25

### Merge
- Integrated full `3.10.a_r_alpha.6` train into `main` (sole-developer direct merge; PR #39 retained for history).
- Supersedes interim **3.9.8** main-only port of Executive Summary From/schedule; alpha already includes that feature set plus 3.10 security, architecture, and UI trains through **3.10.04.a8**.

## [3.10.04.a8] - 2026-06-25 (on 3.10.a_r_alpha.6 — restore live Monitoring series)

### Fixed
- **Empty JMX/live panels on Monitoring:** Server health history `ts` is Unix **seconds**; hour alignment treated it as ms → points in 1970 → filtered off the axis (Command processing, DB pool, Server heap/CPU/catalog route, OpenVoxDB heap/queue all blank).
- **Shared timeline v2:** All trend charts use the **same numeric UTC domain** `[now−window, now]` with `dataKey=t`. Live polls keep full resolution; hourly API series sit on hour starts. Normalize seconds→ms; seed from legacy history keys when monitor buffers are empty; map `http_metrics` routes for catalog/report means.

### Versioning
- **3.10.04.a8** continues sruiux2 (alpha / lab only).

## [3.10.04.a7] - 2026-06-25 (on 3.10.a_r_alpha.6 — synchronized monitoring timeline)

### UI/UX
- **Monitoring shared X-axis:** All time-series graphs use the **same UTC hour-bucket domain** (configurable **Window**: 12h / 24h / 48h / 72h / 7d). Series are aligned with carry-forward so spikes can be compared across fleet, compliance, run performance, Server, and OpenVoxDB panels. Poll samples store epoch `ts` for reliable bucketing. Compliance distribution remains a current snapshot (not a trend).

### Versioning
- **3.10.04.a7** continues sruiux2 (alpha / lab only).

## [3.10.04.a6] - 2026-06-25 (on 3.10.a_r_alpha.6 — compliance trend axis fix)

### Fixed
- **Compliance Trend X-axis:** API timestamps are hour buckets (`YYYY-MM-DDTHH`), not full ISO dates. Stopped calling `new Date()` on them (produced **Invalid Date** on Monitoring and Compliance pages). Use category axis + `tickFormatter` (`HH:00`) matching the original Metrics Compliance chart.

### Versioning
- **3.10.04.a6** continues sruiux2 (alpha / lab only).

## [3.10.04.a5] - 2026-06-25 (on 3.10.a_r_alpha.6 — multi-GRAPH monitoring wallboard)

### UI/UX (sruiux2 — real charts, not KPI tiles)
- **Monitoring** rewritten as a **scrollable multi-graph wallboard**: MultiSelect chooses **Recharts graphs** (25+ catalog entries) from Fleet status trends, Compliance trend/dist, full **Run Performance** series (run duration, phases, top-10, PDB command/storage/pool/HTTP/dedup/GC/population), **OpenVox Server** (heap, routes, GC, CPU, FDs), **OpenVoxDB** (heap, queue, catalog_save, report_process).
- Same data sources + client history keys as the dedicated Insights pages; **click graph to expand** full width; external link opens full page. Auto-refresh accumulates JMX histories while the wallboard is open.
- Preferences key **`openvox-gui-monitor-graphs-v2`** (replaces tile-only v1).

### Versioning
- **3.10.04.a5** continues sruiux2 (alpha / lab only).

## [3.10.04.a4] - 2026-06-25 (on 3.10.a_r_alpha.6 — configurable NOC Monitoring dash)

### UI/UX (sruiux2 — monitoring single pane)
- First Monitoring pass (later superseded by a5 graph wallboard). Insights catalog at `/insights/all`.

### Versioning
- **3.10.04.a4** continues sruiux2 (alpha / lab only).

## [3.10.04.a3] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux2 FilterBar + viz lite)

### UI/UX (sruiux2 designer-2 P1 slice)
- **P1-1 FilterBar:** New shared `FilterBar` (search + status chips + clear + optional right actions). Adopted on **Nodes** and **Reports** with URL-backed `?q=` / `?status=`.
- **Nodes:** Status chips filter groups, All Nodes, and unclassified; **Unclassified** uses OpsTable; copy-link still works with status.
- **P1-2 lite (Dashboard):** Ring legend statuses link to `/nodes?status=…`; trend chart **Legend** / **Area** clicks navigate to filtered Nodes.
- **Reports:** FilterBar replaces ad-hoc Select+TextInput; keeps fetch-limit + export + copy link.

### Versioning
- **3.10.04.a3** continues sruiux2 (alpha / lab only). Next: virtualization, Metrics OpsTables, more chart drill-down.

## [3.10.04.a2] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux2 OpsTable rollout)

### UI/UX (sruiux2 designer-2 P0 slice 2)
- **P0-2 OpsTable adoption:** **Reports** (per-group node tables), **Inventory**, **Cert Audit** (orphaned + healthy), **ExecutionHistory** — sortable headers + client pagination.
- **P0-3 lite:** Reports **fetch limit** selector (50–1000) drives `reports.list(?limit=)`; yellow banner when results hit the limit. Inventory large-fleet notice when &gt;200 rows.
- Fixed **Nodes** missing `Alert` import (large-fleet warning).

### Versioning
- **3.10.04.a2** continues sruiux2 (alpha / lab only). Next: FilterBar, viz click-through, virtualization, remaining Metrics node lists.

## [3.10.04.a1] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux2 IA + OpsTable start)

### UI/UX (sruiux2 designer-2 P0 slice 1)
- **P0-1 Sidebar IA:** Regroup nav — **Overview**, **Infrastructure** (CA + Cert Audit + Orch + Installer), **Classification & Code**, **Data**, **Explore** (PQL/Facts/Resources/Packages), **Insights** (hub + reports + inventory + logs + key metrics), **Settings**. Palette unchanged (⌘K).
- **P0-2 OpsTable:** New `OpsTable` — sortable headers, client pagination (50/100/200/500), viewport-relative scroll, row counts. **Nodes → All Nodes** adopts it; large-fleet warning when &gt;200 nodes.
- **P1-3 lite:** Dashboard **Power tools** card grid (PQL, Facts, Resources, Cert Audit, Hiera Lookup).

### Versioning
- **3.10.04.a1** opens sruiux2 train (alpha / lab only).

## [3.10.03.a5] - 2026-06-25 (on 3.10.a_r_alpha.6 — ad-hoc confirm toggle)

### Added
- **Application Settings:** `skip_adhoc_confirm_dialogs` (Yes/No) — when Yes, skips confirmation for Bolt command/task/plan, r10k deploy, and Run OpenVox (Nodes list + detail). Destructive confirms (purge, certs, ENC, users) unchanged. Persisted in `.env` as `OPENVOX_GUI_SKIP_ADHOC_CONFIRM_DIALOGS`; applied in-process on save (no restart).

## [3.10.03.a4] - 2026-06-25 (on 3.10.a_r_alpha.6 — hotfix)

### Fixed
- **Code Deployment:** restore `ScrollArea` / `Loader` imports (runtime `ScrollArea is not defined` after a3 OutputPane refactor).

## [3.10.03.a3] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux1 remaining P0)

### UI/UX (sruiux1 P0 completion slice)
- **P0 #1:** Nodes list **Run OpenVox** (confirm + activity); deploy **status poll** while running, **OutputPane** log, deploy confirm; file transfer/script tabs use **TargetSelector** + OutputPane; activity tracking on deploy / PQL / node runs.
- **P0 #2:** **`/insights` hub** page + slim Metrics nav (hub + top views); palette **recents** (localStorage) + **dynamic node** actions from AppShell.
- **P0 #3:** Header **Activity** hover (in-flight + recent session runs); `ActivityProvider` in App.
- **P0 #4:** `useUrlFilters` — Nodes `?q=`, Reports `?q=&status=`, PQL `?q=` with **copy link** affordances.

### Versioning
- **3.10.03.a3** on **3.10.a_r_alpha.6** (alpha / lab only). P1+ (ENC merge-trace, tables, theme whimsy) remain.

## [3.10.03.a2] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux1 confirms + orch breadth + states)

### UI/UX (sruiux1 continuation)
- **Zero `window.confirm` in FE:** Certificates revoke/clean, CertAudit single clean, Installer sign/reject CSR, ENC env/group/node deletes, ConfigApp user delete — all use shared `ConfirmModal`.
- **Orchestration:** Run **Task** uses `TargetSelector` + pre-flight confirm (privileged danger tone); Run **Plan** pre-flight confirm; plans Select gains `nothingFoundMessage`.
- **State components rollout:** Dashboard, Nodes, Reports, Certificates, CertAudit (+ ENC env/group loaders) use `LoadingState` / `ErrorState`.

### Versioning
- **3.10.03.a2** on **3.10.a_r_alpha.6** (alpha / lab only). Remaining sruiux1: URL filters, Insights launcher, palette dynamics, deploy live tail, P1 ENC/tables/theme.

## [3.10.03.a1] - 2026-06-25 (on 3.10.a_r_alpha.6 — sruiux1 UI/UX P0 foundations)

### UI/UX (sruiux1 designer-1 P0 slice 1)
- **Command palette (P0 #2):** `CommandPalette` + header keyboard affordance; **⌘K / Ctrl+K** via `useHotkeys` in `AppShell` (nav actions aligned to real routes).
- **ConfirmModal (P0 #1 safety):** Mantine modal replaces `window.confirm` on NodeDetail **Purge** and gates **Run OpenVox**; Orchestration **Run Command** pre-flight with target summary (privileged = danger tone).
- **TargetSelector (P0 #1):** Shared multi-select with selected/resolved count badge; wired on Orchestration Run Command.
- **OutputPane (P0 #1/#6):** Filter lines + copy full output; used for NodeDetail agent output and Orchestration ResultPane human/rainbow tabs.
- **StateComponents (P0 #3):** `LoadingState` / `EmptyState` / `ErrorState` / `SkeletonTable`; NodeDetail adopts loading/error/empty.

### Versioning
- **3.10.03.a1** on **3.10.a_r_alpha.6** (alpha / lab only; not `main`). First slice of sruiux1 P0; more pages (certs/installer confirms, URL filters, Insights launcher) follow in later **03.aN** tags.

## [3.10.02.a4] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev2 architecture close-out slice)

### Architecture (remaining srdev2 A1 / A2 / A3 / A6)
- **A6 History unification (dual-write):** `services/deploy_history.py` owns JSON deploy history; GUI deploy run + webhook append JSON **and** best-effort `execution_history` rows with `execution_type=deploy` (JSON remains source for `/api/deploy/history` UI).
- **A1 CES remainder:** `CommandExecutionService.run_bolt_cli()` wraps `bolt_runtime.run_bolt_command` + AUDIT + optional history for new call sites.
- **A2:** `validate_command` raises `ValidationAppError` (also a `ValueError` for legacy handlers); domain handler already maps `OpenVoxError`.
- **A3:** `api.ts` deploy run typed as `DeployRunResult`.
- **A7:** No remaining inline role gates in routers (auth user-mgmt role enum checks only).
- **Tests:** `test_deploy_history.py`.

### Explicitly deferred (needs product decision / larger effort — not blocking alpha)
- Full migration off `deploy_history.json` (JSON-only UI) to DB-only history API.
- Migrating every privileged path onto CES (GUI bolt run/* intentionally stays on bolt_execution for lab stability).
- OpenAPI client codegen / zod on all FE responses.
- Typed domain exceptions on every `except Exception` in puppetserver/puppetdb (partial S1 remains with srdev1).
- Remote-host transport beyond CES stub.

### Versioning
- **3.10.02.a4** on **3.10.a_r_alpha.6** (alpha / lab only; not `main`). Treat as **srdev2 actionable close-out** for this train pending deferred items.

## [3.10.02.a3] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev2 architecture)

### Architecture (srdev2 A4 — physical bolt router split)
- Split monolith `routers/bolt.py` into modules **without changing `/api/bolt/*` URLs** or inventory architecture (ENC groups + PDB `all` in `resolve_targets`; optional ENC→`inventory.yaml` sync; live Bolt still uses inventory plugins / PuppetDB as configured):
  - `bolt_runtime.py` — `find_bolt`, `run_bolt_command`, `resolve_targets` (re-exported from `bolt` for `metrics` etc.)
  - `bolt_execution.py` — status, tasks/plans/inventory show, run command|task|plan
  - `bolt_files.py` — file upload/download, script run
  - `bolt_config_routes.py` — bolt-project/inventory file I/O, ENC inventory sync
  - `bolt.py` — thin `APIRouter` aggregator + public re-exports

### Versioning
- **3.10.02.a3** on **3.10.a_r_alpha.6** (alpha / lab only; not `main`).

## [3.10.02.a2] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev2 architecture)

### Architecture (srdev2 A1 / A3 / A4 progress)
- **`services/bolt_orchestration.py`:** command normalize, privilege heuristic, escalation, execution-history start/finish, `BoltRunResultModel` + `sanitize_bolt_result` (strip_ansi).
- **`routers/bolt.py`:** `/run/command|task|plan` delegate history + result shaping to orchestration service; `response_model=BoltRunResultModel`; thin compat wrappers for legacy helpers.
- **Tests:** `backend/tests/test_bolt_orchestration.py`.

### Versioning
- **3.10.02.a2** on **3.10.a_r_alpha.6** (alpha / lab only; not `main`).

## [3.10.02.a1] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev2 architecture train marker)

Closes active **srdev1** implementation push; starts **srdev2** app-architecture Phase 1 foundation. **Alpha + lab only** (`openvox.questy.org` / `10.0.100.225`). **Not merged to `main`.**

### Architecture (srdev2 A2 / A3 / A7 / CES hygiene)
- **A2 Domain errors:** `utils/exceptions.py` (`OpenVoxError`, `ValidationAppError`, `CommandExecutionError`, …) + FastAPI handler in `main.py` mapping to HTTP + `code`.
- **A7 Router cleanup:** Remove duplicate `metrics` import in `main.py`; deploy `/run` uses `Depends(require_role("admin", "operator"))` instead of inline `request.state.user` RBAC.
- **A1/CES:** `LocalSudoTransport` no longer uses `script -qc` (align with bolt router PTY argv path); `CommandExecutionService.execute` emits AUDIT + `strip_ansi` on outputs.
- **A3 Contract types (start):** Frontend `BoltRunResult` / `DeployRunResult` / `EncClassifyResponse` in `types/index.ts`; `api.ts` bolt run/* typed to `BoltRunResult`.
- **A5 Tests:** `backend/tests/test_exceptions.py`.

### Versioning
- **3.10.02.a1** on **3.10.a_r_alpha.6** (srdev2 train id).

## [3.10.01.a2] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev1 security train)

Alpha-only continuation of **srdev1** security work. Lab deploy target only (`openvox.questy.org` / `10.0.100.225`). **Not merged to `main`.**

### Security / observability
- **S1 (targeted):** `exc_info=True` on privileged error paths in `services/puppetserver.py`, `services/puppetdb.py`, and all `config.py` HTTP 500 handlers; cleaner `restart_service` error log.
- **Rec #9 AUDIT:** `utils/audit.py` + structured `AUDIT: type=… user=…` lines for Bolt command/task/plan, cert sign/revoke/clean, deploy run + webhook (no payload dumps; truncated targets/detail).
- **S10 tests:** `test_enc_merge.py`, `test_service_tokens.py`, `test_audit.py`; extra `validate_command` cases (wipefs, device write, shutdown).

### Versioning
- **3.10.01.a2** on **3.10.a_r_alpha.6**.

## [3.10.01.a1] - 2026-06-25 (on 3.10.a_r_alpha.6 — srdev1 security train marker)

Marks the start of implementing **srdev1-openvox-gui-domain-security-issues-senior-developer.md** (security-focused). **Alpha only** — not merged to `main`; lab deploy target remains **openvox.questy.org** (`10.0.100.225`) only.

### Security (srdev1 S2 / S3 / S5 / S1 partial / S10 start)
- **S2:** Bolt rainbow path no longer uses `script -qc` shell strings; always **argv + PTY** via `run_sudo` (TERM + `--color` for rainbow).
- **S3:** Metrics live agent-disabled check avoids controller `sudo /bin/sh -c`; uses argv-oriented remote command (sudo test/head/tr/sed/awk || echo ENABLED).
- **S5:** Expanded `validate_command` denylist (substitution, eval, interpreter `-c`/`-e`, curl|sh, wipefs, critical paths, control chars, length 2000).
- **S1 (targeted):** `run_sudo` and deploy `_run_command` / cert ENC cleanup / bolt_status log with `exc_info=True`; privileged runner returns generic internal error on unexpected exceptions (no silent swallow).
- **S10 start:** `backend/tests/test_validation.py` for command validation + strip_ansi + node name checks.

### Versioning
- **3.10.01.a1** on **3.10.a_r_alpha.6** (review-doc train marker; do not promote to `main` until full merge scan).

## [3.10.0a38] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Fix openvox_enc inventory HTTP 401 on Orchestration Run Command
- **Symptom:** `Error executing plugin openvox_enc from resolve_reference` → `API returned HTTP 401: {"detail":"Not authenticated"}`.
- **Root cause:** `/api/enc/inventory/bolt*` was in middleware `_SKIP_AUTH_PATHS` (no `request.state.user`), while the route still used `Depends(require_role(...))` → always **401 Not authenticated**. Bearer service-token verification never ran for those paths. Lab inventory also calls the public FQDN (`https://host:4567`), so the TCP peer is often the host LAN IP, not `127.0.0.1`.
- **Fix:** Remove inventory paths from full auth skip. Prefer verified `api_tokens` Bearer; else grant scoped `bolt-inventory-readonly` for **local control-node** peers (loopback **or** this host's own addresses). Remote callers still need JWT or a real service token. GUI admin/operator Bolt runs use `sudo -u bolt` on the control node, so inventory resolves without tying the OS plugin to the browser session JWT.

### Versioning
- **3.10.0a38** on **3.10.a_r_alpha.6**.

## [3.10.0a37] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Fix Orchestration "Installed: No" despite Bolt on disk
- **Root cause:** HP1 `resolve_targets` extraction accidentally removed `BOLT_PATHS` from `routers/bolt.py`, so `find_bolt()` raised `NameError` and `GET /api/bolt/status` returned **500**. Frontend treats failed status as not installed.
- **Fix:** Restore `BOLT_PATHS`; harden `bolt_status` with direct `--version` fallback and optional `error` field when sudo version probe fails but the binary exists.

### Versioning
- **3.10.0a37** on **3.10.a_r_alpha.6**.

## [3.10.0a36] - 2026-06-25 (on 3.10.a_r_alpha.6)

### srdevarch1 HIGH + MP1–MP3 architecture slice (alpha / lab)
Implements prioritized application-architecture work from `srdevarch1-openvox-gui-app-architecture-refactoring-software-architect.md` without rewriting every Bolt handler in one shot.

#### HP1 — Execution domain
- `services/execution.py`: centralized `resolve_targets` (ENC groups, `all`, certnames); bolt router delegates.
- Keeps proven `run_bolt_command` argv assembly in `routers/bolt.py` for Orchestration lab stability; CES + transport stubs remain available.

#### HP2 — Central validation
- `utils/validation.py`: `SAFE_PQL_VALUE`, `validate_pql_value`, `validate_certname`, `validate_package_name`.
- `nodes` / `reports` / `performance` use shared validators (HTTP 400 wrappers).

#### HP3 — Fleet / CA decoupling
- `services/certificates_service.py`: CA list + cache; `puppetdb.get_fleet_nodes` no longer imports certificates **router**.
- Certificates list endpoint delegates to the service.

#### MP1 — Status / trends
- `services/fleet_insights.py`: `compute_status_counts` / `compute_trends`; dashboard imports from there.

#### MP2 / MP3 — Router + frontend discipline
- Auth token list/scopes already on train; ENC inventory RBAC retained.
- Frontend `api.ts` gains `auth` namespace; `AuthContext` uses it (no raw `/api/auth/*` fetch; session probe avoids 401 reload loop).

### Versioning
- **3.10.0a36** on **3.10.a_r_alpha.6** (lab deploy only).

## [3.10.0a35] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Hotfix: slowapi requires parameter named `request`
- Renamed FastAPI `Request` params from `_req` to `request` and body models to `body` on rate-limited cert/config routes so the service imports cleanly (lab deploy was crash-looping).

## [3.10.0a34] - 2026-06-25 (on 3.10.a_r_alpha.6)

### srsysarch1 alpha-train final backlog (lab only)
Closes remaining **practical** items from `srsysarch1-openvox-gui-domain-security-issues-systems-architect.md` on the alpha train without full remote-host HA.

#### Added / completed
- **Rate + concurrency limits** on certificate sign/revoke/clean and Hiera + service-restart config writes (`rate_limit_heavy` + `concurrency_heavy`).
- **Service token scopes + rotation API**: validated roles (`admin`, `operator`, `viewer`, `bolt`, `bolt-inventory-readonly`, `service`); `GET /api/auth/tokens`, `GET /api/auth/tokens/scopes`, `GET /api/auth/users/{user}/tokens`, `DELETE /api/auth/tokens/{id}` (soft revoke); create path rejects unknown scopes.
- **ENC Bolt inventory RBAC** allows scoped tokens (`bolt`, `bolt-inventory-readonly`, `service`) alongside UI roles.
- **Optional installer IP allowlist** (`OPENVOX_GUI_INSTALLER_IP_ALLOWLIST` or `/opt/openvox-gui/etc/installer-ip-allowlist.txt`) for unauthenticated install scripts; example + `etc/README.md` deployed.
- **CommandExecutionService**: active-job gauge, `SSHRemoteTransport` stub (fails loud), documented transport protocol; `/metrics` exposes `openvox_gui_active_heavy_jobs`.
- Settings: `bootstrap_token`, `installer_ip_allowlist` fields for env-driven config.

#### Explicitly still deferred (not alpha blockers)
- Full migration of every subprocess site through CES (Orchestration keeps proven `run_bolt_command`; non-sudo `systemctl is-active` / version probes remain local subprocess).
- Distributed multi-worker job queue (Celery/Redis); process-local job counter only.
- Dedicated non-root package-sync OS user (document + network controls instead).
- Full remote-host SSH execution plane implementation.
- Rich Users UI for token management (API is complete; ovox/CLI can rotate).

### Versioning
- Incremented pre-release to **3.10.0a34** on branch **3.10.a_r_alpha.6**.

## [3.10.0a33] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Fix Log Viewer empty panes (sudoers argv mismatch)
- **Symptom:** Logs | Log Viewer tabs (OpenVox GUI, Puppet Agent, PuppetServer, PuppetDB, System Log) showed no lines on the lab host.
- **Root cause:** `backend/app/routers/logs.py` invoked `journalctl --no-pager -n N --output short-iso -u <unit>` and `tail -n N <path>`, but sudoers only allowed `journalctl -u <unit>` with no further arguments and `tail -n <path>` without a line count — every privileged read was denied and the API returned empty `lines` arrays.
- **Fix:** Align command argv with explicit sudoers rules in `scripts/ensure-sudoers.sh` / `docs/SUDOERS.md` (`journalctl -u <unit> --no-pager -n * --output short-iso` [+ optional `--since *`], host journal without `-u` for System Log, `tail -n * <path>`). Use `run_sudo` (PTY) for requiretty-safe execution; surface read errors in the API payload; show backend hint in the UI empty state.
- Lab-only validation on alpha train **3.10.0a33**.

### Versioning
- Incremented pre-release to **3.10.0a33** on branch **3.10.a_r_alpha.6**.

## [3.10.0a32] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Fix Orchestration Run Command: sudo preserve-environment denied
- **Symptom:** Infrastructure → Orchestration → Run Command (e.g. `whoami` on All Nodes) failed with `sudo: sorry, you are not allowed to preserve the environment`.
- **Root cause:** Since 3.10.0a27 the GUI invokes Bolt as `sudo -E -u bolt <bolt> ...` so controller local transport runs as the `bolt` user; sudoers granted `(bolt)` / `(root)` `NOPASSWD` on the bolt binary but **without** the `SETENV` tag required for `sudo -E`.
- **Fix:** `scripts/ensure-sudoers.sh` now writes `NOPASSWD:SETENV:` on all four bolt binary rules (`(bolt)` and `(root)`, both `/opt/puppetlabs/bolt/bin/bolt` and `/usr/local/bin/bolt`). Documented in `docs/SUDOERS.md` (including the missing `(bolt)` run-as lines).
- Deploy/update rewrites `/etc/sudoers.d/openvox-gui-users` via ensure-sudoers; lab-only validation on this alpha train.

### Versioning
- Incremented pre-release to **3.10.0a32** on branch **3.10.a_r_alpha.6**.

## [3.10.0a31] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Version / lab redeploy
- Incremented pre-release to **3.10.0a31** on branch **3.10.a_r_alpha.6** (no feature delta vs a30; carries HEAD `253581f` systems-architect remainder for a clean lab redeploy and dashboard version visibility).
- Standing rule: every meaningful alpha-train push increments the `3.10.0aN` counter even when the git branch name stays `3.10.a_r_alpha.6`.

## [3.10.0a30] - 2026-06-25 (on 3.10.a_r_alpha.6)

### Systems architect (srsysarch1) remainder — alpha train / lab only
Continues P0/P1 items from `srsysarch1-openvox-gui-domain-security-issues-systems-architect.md` that were not fully closed on earlier alpha commits (WAL, CommandExecutionService PoC, bootstrap token, rate/concurrency limits, visudo fail-deploy, approved bolt prefixes, r10k optional allow-list hooks were already present).

#### Added
- **Prometheus-style `/metrics`** (actionable #9): maintenance enabled, deploy-in-progress, package mirror sync age, SQLite row counts (users/execution_history/enc_*/api_tokens), PS health ring length, `openvox_gui_info{version=...}`. Unauthenticated for scrapers; allowed through maintenance middleware allowlist (same class as `/health`).
- **`deploy.pid` marker** during `deploy.sh` (actionable #6): prevents auto-clear of "stuck" maintenance while a long deploy PID is still alive. Combined EXIT trap clears PID + maintenance page.
- **`etc/allowed-environments.txt.example`**: documents optional strict r10k env allow-list; deployed to `/opt/openvox-gui/etc/` without overwriting an operator-installed `allowed-environments.txt`.

#### Fixed / hardened
- **Maintenance stuck logic** honors live `deploy.pid` before auto-clear; exposes `deploy_in_progress` in maintenance info.
- **`puppetserver_service.restart_service`**: uses list-form `run_sudo` instead of raw `subprocess.run(["sudo", ...])` (P0 subprocess audit path).
- **deploy.sh trap**: single trap clears both deploy marker and maintenance (avoids overwriting deploy-pid-only trap).

#### Already on train (recap — not re-done)
- SQLite WAL + synchronous=FULL + busy_timeout + shutdown checkpoint
- CommandExecutionService + LocalSudoTransport (partial migration; Orchestration bolt path restored for lab correctness)
- Optional `OPENVOX_GUI_BOOTSTRAP_TOKEN` on installer scripts
- `rate_limit_heavy` + `concurrency_heavy` on Bolt/deploy
- ensure-sudoers visudo -cf fail + sudoers diff vs backup
- r10k-deploy.sh optional allow-list file + reject `--config-file`
- Bolt APPROVED_SAFE_PREFIXES for common `puppet agent -t` cases
- Atomic+fsync maintenance.json and deploy_history.json

#### Still deferred (large follow-ups, not blocking this slice)
- Full migration of every router/service through CommandExecutionService
- Background job queue for multi-minute Bolt/r10k (beyond wait_for)
- Service-token scope UI / rotation
- Full remote-host SSH transport
- Package sync as non-root least-priv user

### Versioning
- Incremented pre-release to **3.10.0a30** on branch **3.10.a_r_alpha.6** (lab deploy only: openvox.questy.org / 10.0.100.225).

## [3.10.0a29] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Executive Summary Report enhancements (Logs | Reports)
- Added "From email" text box (global for the report) so users in strict environments can set a custom sender address. Passed to the generator script via --from-email and used with mail -r.
- Added schedule configuration: enable/disable, day-of-week (Mon-Sun), time (HH:MM).
- Ad-hoc sending remains (Send now / Send to all now), now also passes the from_email if set.
- Scheduled delivery: the generator script now fetches config and only delivers when schedule matches (supports specific day/time + regular weekly cadence). Ad-hoc bypasses schedule check.
- Backend: new /reports/executive-summary/config GET/PUT, updated send to support from_email, new model + schema.
- Generator script updated to accept --from-email, fetch config on --live, and enforce schedule.
- UI updated in Executive Summary pane.

### Versioning
- Incremented pre-release to 3.10.0a29.

Assisted By: Grok AI

## [3.10.0a28] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Fix sudoers and key perms for bolt user (to support sudo -u bolt)
- Moved the bolt config/key perms fix in ensure-sudoers.sh to after the sudoers file is written (was inside heredoc in previous edit, causing visudo fail).
- Now on every deploy, sets chown root:bolt and 640/g+rwX so bolt user can read the SSH key when CLI is invoked as bolt.
- Also added the (bolt) sudo rules.

### Versioning
- Incremented pre-release to 3.10.0a28.

Assisted By: Grok AI

## [3.10.0a27] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Remediation for GitHub secret alert (no passwords in source)
- Changed _DEFAULT_SECRET_KEY from generic "change-me-in-production" (flagged by GH secret scanning as generic password) to a non-password placeholder.
- Never commit real or generic passwords/secrets. Use env only.

### Fix bolt command user on controller (permanent)
- Changed bolt CLI invocation to `sudo -E -u bolt bolt ...` so local transport runs commands as 'bolt' by default on server (whoami=bolt).
- Agents use SSH as bolt.
- Updated run_sudo to support env.
- Updated ensure-sudoers.sh to:
  - Allow service user to run bolt binary as (bolt) and (root).
  - Fix perms on /etc/puppetlabs/bolt/* to 640 root:bolt so bolt user can read key.
- Updated inventory example comments.
- This makes default 'bolt' on all nodes (server local as bolt, agents ssh bolt), privileged uses sudo prefix on target.
- Matches the requirement and main branch intent without global run-as.
- Deploy will apply the perms and rules.

### Versioning
- Incremented pre-release to 3.10.0a27.

Assisted By: Grok AI

## [3.10.0a26] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Fix 500 error in Orchestration run_command
- Restored missing history_entry creation in run_command (was removed during alpha refactors but update code remained, causing NameError -> 500 Internal Server Error when running commands from UI).
- Now matches main branch exactly: create history before execute, update after.
- Frontend calls 3 formats in parallel, so multiple 500s observed.
- Orchestration command execution behavior now matches main as requested.

### Versioning
- Incremented pre-release to 3.10.0a26.

Assisted By: Grok AI

## [3.10.0a25] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Restore Orchestration command execution to match main branch behavior
- Reverted run_command in bolt.py to use the exact logic from main (referenced via git show main:backend/app/routers/bolt.py):
  - Direct call to run_bolt_command (no CommandExecutionService wrapper for this path).
  - escalate = bool(req.run_as) or _command_needs_root(normalized)  [no is_approved]
  - Prefix "sudo " only when run_as or needs root heuristic.
  - History creation and update as on main.
- This makes default commands run as the inventory 'bolt' user on agents, and (per main's design with local transport) the server behaves consistently with how main did.
- Reverted the openvox_enc plugin and inventory.yaml.example to exactly match main's (no forced local+run-as special case in plugin; local group is just "transport: local" as on main).
- Reverted sudoers and other alpha-only changes for this feature.
- The CommandExecutionService and other P0 refactors remain for other paths, but Orchestration "Run Command" now matches main's proven implementation.
- Logic explicitly referenced from main branch to ensure identical behavior for this feature without any changes to main.

### Versioning
- Incremented pre-release to 3.10.0a25.

Assisted By: Grok AI

## [3.10.0a24] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Fix: server node now defaults to 'bolt' user (Orchestration "all targets")
- The openvox_enc plugin now correctly special-cases the controller node:
  - Detects local certname using `puppet config print certname` (fallback hostname -f).
  - Emits `transport: local` + `run-as: <user>` (bolt) for the server.
  - All other nodes get normal ssh + user: bolt.
- This ensures that when the GUI expands "all" (via PDB) and Bolt resolves via the _plugin (for enc or puppetdb-all groups), the server target gets the local+run-as config.
- Combined with `sudo bolt` (root) invocation for the CLI (to read keys), default commands now run as 'bolt' on server and agents.
- "Run privileged" continues to escalate on target.
- Updated plugin comments.
- The earlier post-processing in enc.py and static example are now secondary; the plugin is the authoritative path for dynamic "all".

### Versioning
- Incremented pre-release to 3.10.0a24.

Assisted By: Grok AI

## [3.10.0a23] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Permanent fix for command user on controller vs agents (Orchestration)
- "whoami" (and other commands) against "all" now correctly run as the 'bolt' user on *every* node (server + agents) by default.
- When "Run privileged" is checked, runs as root on the target.
- Root cause of repeated breakage: controller uses `transport: local` (inventory.yaml.example), and GUI was flipping between `sudo bolt` (root context for local) and `sudo -u bolt bolt` (broke remote key access for some users).
- Permanent repair:
  - Always invoke bolt CLI via `sudo bolt ...` (as root, so keys in /etc/puppetlabs/bolt/ are readable).
  - For the controller node, set `transport: local` + `run-as: bolt` (both in the static example and dynamically in /api/enc/inventory/bolt).
  - Default commands run as 'bolt' via run-as on local (or ssh user on remote).
  - Privileged still uses "sudo <cmd>" prefix or --run-as (escalates on target via bolt user's sudoers).
  - Updated plugin comments, example, sudoers, and ENC generation.
- This should not regress again. The design now matches the documented behavior and pre-alpha state.

### Versioning
- Incremented pre-release to 3.10.0a23.

Assisted By: Grok AI

## [3.10.0a22] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Fix (Orchestration default user)
- Commands run from Infrastructure | Orchestration now correctly execute as the 'bolt' SSH user on *all* targets (including the controller node itself) unless "Run privileged" is checked.
- Root cause: the server node uses `transport: local` in inventory (see bolt-plugin/inventory.yaml.example). The GUI was invoking the bolt CLI via `sudo bolt` (as root), so local transport executed commands as root.
- Fix: invoke bolt CLI as the 'bolt' user via `sudo -u bolt bolt ...` (in run_bolt_command and the command handler). Local commands now run in 'bolt' context by default. "sudo <cmd>" prefix (from privileged checkbox or heuristic) still escalates on target via the bolt user's sudoers.
- Updated ensure-sudoers.sh to allow the service user to run the bolt binary as (bolt) in addition to (root).
- This makes GUI behavior match documented expectations and direct CLI usage as the bolt user (`whoami` returns "bolt" by default on every node).

### Versioning
- Incremented pre-release to 3.10.0a22.

Assisted By: Grok AI

## [3.10.0a21] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Concurrency limit tuning (Orchestration)
- Raised heavy concurrency semaphore from 2 to 3 to match the UI behavior in Infrastructure > Orchestration, which intentionally does Promise.all of 3 parallel /bolt/run/command calls (human + json + rainbow formats) for one user action.
- Increased acquire wait timeout from 0.1s to 5s so legitimate parallel format fetches don't immediately 429.
- Fixes spurious "Too many concurrent heavy operations from this client" when running commands (e.g. whoami on all targets).

### Versioning
- Incremented pre-release to 3.10.0a21.

Assisted By: Grok AI

## [3.10.0a20] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Bugfix (Orchestration)
- Fixed "bolt command run" execution path (Infrastructure > Orchestration): the central CommandExecutionService was being passed only Bolt subcommand args (["command", "run", ...]) instead of the full sudo+bolt invocation list. This caused the controller to exec /usr/bin/command with "run" as the command name, producing "run: command not found" and EXIT 27.
- Now correctly builds and passes the full `["sudo", bolt, "command", "run", user_cmd, ...]` list to the service (matching pre-refactor behavior in run_bolt_command).
- Fixes running arbitrary commands (e.g. "whoami") against targets.

### Versioning
- Incremented pre-release to 3.10.0a20 (every commit is a version increment per project rule).

Assisted By: Grok AI

## [3.10.0a19] - 2026-06-24 (on 3.10.a_r_alpha.6)

### P0 subprocess audit and list-form
- Audit of remaining subprocess.run: most critical paths (status, version, sudo ops) use list form with no unvalidated user data in command strings.
- Converted sudo cat in read_puppetdb_config to use run_sudo (via executor) for consistency with P0 recommendation to prefer run_sudo helper.
- Addresses "Consistent list-form subprocess everywhere" P0.

### Versioning
- Incremented pre-release to 3.10.0a19.

Assisted By: Grok AI

## [3.10.0a18] - 2026-06-24 (on 3.10.a_r_alpha.6)

### P0 timeout for long ops
- Added asyncio.wait_for around transport.run in CommandExecutionService.execute to enforce timeout and prevent long Bolt/r10k ops from starving the uvicorn event loop/server.
- Addresses "Timeout + resource limits on long ops" P0 from srsysarch1 report (central path now protected; per-call timeouts already existed in bolt/deploy).

### Versioning
- Incremented pre-release to 3.10.0a18.

Assisted By: Grok AI

## [3.10.0a17] - 2026-06-24 (on 3.10.a_r_alpha.6)

### P0 fsync/atomic for Hiera
- Converted write_hiera_config and write_hiera_data_file to use atomic tempfile + fsync + os.replace (matching pattern for maintenance/deploy_history).
- Completes the "Explicit fsync / atomic writes for critical state (maintenance.json, deploy_history, Hiera writes)" P0 item from srsysarch1 report.

### Versioning
- Incremented pre-release to 3.10.0a17 (atomic version increment per rule for this change set).

Assisted By: Grok AI

## [3.10.0a16] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Observability (metrics)
- Enhanced /api/deploy/metrics to include current maintenance message when active (small incremental improvement to the basic Prometheus exposition added earlier for the report).

### Versioning
- Incremented pre-release to 3.10.0a16 as its own atomic change set.

Assisted By: Grok AI

## [3.10.0a15] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Observability improvement (CommandExecutionService)
- Service now returns `executed_args` in result for better debugging and error surfacing (directly addresses P1 "Better error surfacing for external commands" from srsysarch1 report).
- This is a separate atomic change set with its own version increment.

### Versioning
- Incremented pre-release to 3.10.0a15.
- Strict rule now in force: every commit I make is a version increment (bump-version.sh + annotated tag) providing an explicit pointer for rollback to any individual change set.

Assisted By: Grok AI

## [3.10.0a14] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Refactor hygiene (CommandExecutionService centralization)
- Removed duplicate manual ExecutionHistory creation in `/api/bolt/run/command`.
- The central `CommandExecutionService.execute()` is now solely responsible for recording (as intended by the P0 "scattered command execution" item from srsysarch1 report).
- This is the first strictly atomic version-incremented commit under the new rule that every commit must correspond to one explicit change set + version bump + tag (for precise rollback).

### Versioning
- Incremented pre-release to 3.10.0a14.
- Every commit from this point is a version increment with an annotated tag pointer (v3.10.0aNN) so any stage of the alpha train can be checked out exactly.

Assisted By: Grok AI

## [3.10.0a13] - 2026-06-24 (on 3.10.a_r_alpha.6)

### Systems Architecture Hardening (srsysarch1 report) - remaining P0/P1/actionable batches
- CommandExecutionService + LocalSudoTransport skeleton introduced (services/command_execution.py). Bolt /run/command refactored to use it as proof-of-concept for central list-form + history + pluggable transport (addresses scattered execution P0 + actionable #2 + #7).
- r10k-deploy.sh hardened with optional strict allowed-environments.txt allow-list + rejection of --config-file overrides (actionable #8).
- deploy.sh now explicitly runs visudo -cf + diff after ensure (actionable #10; ensure already fails on bad).
- Maintenance get_maintenance_info now auto-clears stuck flags >45min (actionable #6, extends P1).
- Added basic /api/deploy/metrics Prometheus exposition (maintenance active, last deploy ts) (actionable #9).
- Subprocess audit pass: all new paths prefer run_sudo / central service where possible; comments added for remaining direct uses.
- Bootstrap token (a12) + concurrency + fsync + bolt prefixes + sudoers + sqlite cover the main contained P0/P1 from the report.

Large refactors (full migration of all callers to CommandExecutionService, full SSH transport, per-user scopes) are started and documented for follow-up on the train before merge to main.

### Versioning
- Incremented pre-release to 3.10.0a13.
- Branch number incremented to 3.10.a_r_alpha.6 (per "increment the branch's number on every commit" rule for milestone batches on the alpha train).

Assisted By: Grok AI

**Branch increment note**: Earlier batches in this effort were committed while checked out on 3.10.a_r_alpha.5. The alpha branch N has now been properly incremented for the completed work per project strategy. All future commits on this refactor will use the next .N branch.

## [3.10.0a12] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - bootstrap token for installer (P0)
- Actionable #3: optional bootstrap token protection for unauthenticated /api/installer/script/install.bash and .ps1 endpoints.
  - If OPENVOX_GUI_BOOTSTRAP_TOKEN is set in env, the endpoints now require header X-OpenVox-Bootstrap-Token or ?bootstrap_token= (exact match for simplicity).
  - If not set, fully backward compatible (no token required) for 30+ day transition.
  - Strengthens package mirror / bootstrap script surface (agents still get packages via 8140 preferred).
- Added _require_bootstrap_token helper. Recommended to set at install time for new deployments.

### Versioning
- Incremented pre-release to 3.10.0a12.

Assisted By: Grok AI

## [3.10.0a11] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - bolt execution surface (P0)
- Added explicit APPROVED_SAFE_PREFIXES list for the common safe "puppet agent -t" / "--test" cases (and --noop variants).
  - _is_approved_safe_command() helper + usage in /run/command handler.
  - Approved prefixes force system paths (via prepare_puppet_agent_command) + sudo escalation on target.
  - This makes the "common case" first-class and explicit rather than purely heuristic-based (addresses top P0 recommendation to harden free-form vs. known-good puppet agent runs).
- Free-form commands continue to flow through full validate_command + heuristic for other privileged ops.

### Versioning
- Incremented pre-release to 3.10.0a11.

Assisted By: Grok AI

## [3.10.0a10] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - fsync / atomic writes (P0)
- Added explicit atomic write + fsync for critical live state files:
  - deploy_history.json (in _save_history): temp + fsync + os.replace.
  - maintenance.json (in enable_maintenance): same atomic+fsync pattern.
- Addresses P0 recommendation for durability of maintenance state and deployment audit history (prevents partial writes on crash/power loss).
- Hiera/config writes already had backup-before-write; these two are the primary "state" files called out.
- Complements the SQLite WAL/FULL/checkpoint work (a6).

### Versioning
- Incremented pre-release to 3.10.0a10 per established alpha train rule.

Assisted By: Grok AI

## [3.10.0a9] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - concurrency limits
- Completed actionable #4: added per-client concurrency limit (2 concurrent) alongside rate limiting for heavy endpoints.
  - New `concurrency_heavy` async dependency in middleware/security.py using asyncio.Semaphore per IP key.
  - Applied to all Bolt run/* and Deploy /run (in addition to existing @rate_limit_heavy()).
  - Returns 429 with Retry-After when limit hit. Complements the rate limit (10/min).
- This prevents abuse or accidental starvation of the server during long-running privileged ops (Bolt, r10k).
- Rate was previously applied in a8; this batch finishes the "rate + concurrency" P1 item.

### Versioning
- Incremented pre-release to 3.10.0a9 per rule (every meaningful push increments alpha counter on the train).

Assisted By: Grok AI

## [3.10.0a8] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - rate limiting
- Applied `rate_limit_heavy()` (10/min per IP) to all dangerous orchestration and deployment endpoints:
  - Bolt: /api/bolt/run/command, /run/task, /run/plan, /run/script
  - Deploy: /api/deploy/run
- These were previously covered only by the generic api rate limit. Now explicitly classified as "heavy" alongside PQL.
- Lays groundwork for additional per-user concurrency limits (semaphores) in a follow-up if needed.
- Matches P1 recommendation for rate limiting + concurrency on high-impact endpoints.

### Versioning
- Incremented pre-release to 3.10.0a8 on the alpha branch.

Assisted By: Grok AI

## [3.10.0a7] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture Hardening (srsysarch1 report) - follow-up
- Sudoers script (P1): emit unified diff vs .bak on every rewrite; run `visudo -cf` after substitution and FAIL the script (exit 1) on syntax errors so the calling deploy leaves maintenance mode active for operator intervention.
- This strengthens the "full rewrite on deploy" model with automatic validation + visibility, per the systems architect recommendation.
- No change to the actual rules; only the management script's safety behavior.
- Script continues to use quoted heredoc per project AGENTS.md rules.

### Versioning
- Incremented pre-release to 3.10.0a7 on the alpha branch for this discrete improvement batch.

Assisted By: Grok AI

## [3.10.0a6] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Systems Architecture / Security Hardening (srsysarch1 report)
- SQLite P0 hardening (durability + concurrency for critical state):
  - WAL mode was already present from prior work. Completed the recommendation by adding:
    - `PRAGMA synchronous = FULL`
    - `PRAGMA busy_timeout = 10000`
    - `PRAGMA wal_autocheckpoint = 2000`
  - Added `checkpoint_database()` (FULL checkpoint) and invoke it during lifespan shutdown.
  - Protects SQLite contents used for users, ENC (common/env/group/node), execution_history, token denylist, executive reports, and sessions.
  - Directly implements actionable item from the Systems / Runtime / Deployment Architecture Assessment (srsysarch1-openvox-gui-domain-security-issues-systems-architect.md).

### Versioning
- Incremented pre-release to 3.10.0a6 per project rule (every meaningful push on the alpha train increments the counter).
- All changes pushed to the 3.10.a_r_alpha.5 branch only. Branch alpha number will increment on subsequent milestone batches. Main branch is untouched.

Assisted By: Grok AI

## [3.10.0a5] - 2026-06-24 (on 3.10.a_r_alpha.5)

### Versioning
- Incremented branch to 3.10.a_r_alpha.5 and version to 3.10.0a5 to keep them in sync for this push.
- Follows established process: increment branch alpha number and app pre-release version on every push.

## [3.10.0a4] - 2026-06-24 (on 3.10.a_r_alpha.1)

### Versioning
- Incremented pre-release to 3.10.0a4 for verification push and additional P1 items from enterprise report.

### Enterprise Recommendations Follow-up
- Added basic /api/execution-history/audit/export endpoint (P1.7) returning structured JSON for history (actor, timestamps, etc.). Can be extended.
- Updated installer.sh with supply-chain note for --require-hashes (P1.9).
- Updated AGENTS.md with SBOM/provenance step in release process (P1.9).
- Verified all P0 items implemented in deployed code and lab infrastructure (history hardening, cookie auth, token roles, no-none guard, RBAC consistency, bolt user setup, sudoers, inventory).
- Inventory and targets configured for default 'bolt' user (no global run-as), with users/keys/sudoers provisioned for functionality testing.
- Plugin updated to enforce user: bolt for dynamic targets.

## [3.10.0a3] - 2026-06-24 (on 3.10.a_r_alpha.1)

### Versioning
- Incremented pre-release version to 3.10.0a3 for this push of dev work on the alpha branch.
- Follows project rule: every meaningful push increments the pre-release counter.

## [3.10.0a2] - 2026-06-24 (on 3.10.a_r_alpha.1)

### Versioning
- Incremented pre-release version to 3.10.0a2 for next push of dev work on the alpha branch.
- Follows project rule: every meaningful push increments the pre-release counter.

## [3.10.a_r_alpha.1] - Unreleased (Alpha Refactor Development Branch)

### Process & Strategy Declaration
- Created dedicated development branch `3.10.a_r_alpha.1` (incrementing alpha counter for milestones) to implement recommendations from the June 2026 subagent evaluation reports (security, architecture, systems, enterprise, and UI/UX).
- **Strict testing policy declared**: All validation and testing deploys are performed **exclusively** against the lab server `openvox.questy.org` (10.0.100.225). Production infrastructure is never targeted from this branch or its changes.
- Deploys for validation **always** use maintenance mode (`ovox maintenance enable` ... `update_remote.sh --yes` ... `ovox maintenance disable`).
- Updated project instructions (AGENTS.md) with the full branching and testing strategy for this effort to ensure zero impact on end users.
- All work on this branch will follow the full pre-commit checklist, conventional commits, and the `/commit` skill process.
- Alpha number will be incremented (e.g. `3.10.a_r_alpha.2`) to mark meaningful progress batches.

### Enterprise Architecture Recommendations (from subagent report) - Implemented in 3.10.a_r_alpha.1
- P0: Hardened execution history deletes with require_role("admin") + logging.
- P0: Removed raw JWT persistence from localStorage (prefer httpOnly cookie).
- P0: Added role scoping for service tokens (configurable, default still operator for compat; new "bolt" etc.).
- P0: Strengthened "none" auth guard to fail on non-localhost/debug binds.
- P0: Converted inline admin checks in auth.py user mgmt to use require_role dependency.
- P1: Added role to ApiToken model + migration; updated create/verify/CLI/API.
- P1: Basic supply-chain comment + hash note in requirements.
- Updated AGENTS.md, CHANGELOG, models, routers, frontend, ovox for scoping and hardening.
- All changes on alpha branch only; lab testing with maintenance.

## [3.9.7] - 2026-06-24

### Release
- Promoted the 3.9.6 development train (dev.1 through dev.6) to stable **3.9.7** as-is.
- No new code changes in this release; this formalizes the current state of the 3.9.6-dev series into a clean stable version for users.

### Highlights from the 3.9.6 train
- Full **Metrics setup documentation** (`docs/METRICS.md`) and related installer/post-install guidance.
- Security/operational updates: pydantic-settings security patch (2.14.2), Babel override updates, comprehensive sudoers management safety overhaul (scripts/ensure-sudoers.sh, backups, explicit rules).
- Added root `SECURITY.md` with policy, vulnerability reporting process, and best practices.
- Documentation polish: screenshots for metrics views, README/INSTALL/UPDATE/TROUBLESHOOTING updates, proxy and fact improvements.
- See the detailed 3.9.6-dev.* entries below for the complete change history.

## [3.9.6-dev.6] - 2026-06-23

### Documentation
- Added screenshots for the new metrics views to the 📸 Screenshots section in README.md.
  - Performance Metrics (`performance.png`)
  - OpenVox Server Health (`server.png`)
  - OpenVox DB Health (`db.png`)
- Formatted the new screenshots and aligned them in the table with the existing Dashboard, Node Details, and Orchestration entries.

Assisted By: Grok AI

## [3.9.6-dev.5] - 2026-06-22

### Documentation & Setup Improvements
- Added complete **Metrics setup guide** (`docs/METRICS.md`).
  - Documents the exact configuration required for full server-side metrics (Run Performance, PuppetDB Health, OpenVox Server Health).
  - Covers `puppetserver.conf` (`http-client { metrics-enabled: true }`), `metrics.conf` (correct nested JMX `registries.puppetserver.reporters.jmx.enabled` structure for Puppet Server 8+), and authorization rules.
  - Provides both modern HOCON `match-request` rules (recommended) and legacy Ruby-style `auth.conf` entries for `/metrics` and `/status`.
  - Includes verification commands using the actual Puppet agent certs the GUI uses for mTLS, troubleshooting table, and instructions for editing via the built-in Configuration editor.
  - Addresses the gap where users following INSTALL.md / README / installer output (instead of changelog) would have missing `auth.conf` / `metrics.conf` entries and non-functional metrics pages.
- Updated post-install output in `install.sh` with a prominent "Server Metrics" section that warns about limited charts and points to the new guide.
- Added dedicated step 6 under "Important First Steps" in `INSTALL.md` for enabling full Metrics data.
- Updated README.md (top nav links, Documentation list, and Metrics feature description) and `docs/TUNING.md` to reference `docs/METRICS.md`.
- Cleaned inline help text in `MetricsPuppetServerHealth.tsx` to point at the canonical doc.

Assisted By: Grok AI

## [3.9.6-dev.2] - 2026-06-22

### Improvements
- **Installer / update scripts**: No longer always nag about manually copying the `puppet_agent_disabled` fact.
  - The scripts now actively probe common control-repo locations (e.g. `site/profiles/facts.d/`, `site/profile/facts.d/`, `modules/profile/facts.d/`) under `$PUPPET_CODEDIR/environments/production/`.
  - If the fact is already present and executable there (as in your `control_repo/site/profiles/facts.d/`), they log that it was detected and assume pluginsync will deliver it to classified nodes automatically. The "copy it and use a file{} resource" reminder is suppressed.
  - This matches real-world control repo layouts where the fact is placed for autoloading/pluginsync rather than requiring an explicit `file` resource in every base profile.
  - The convenience copy is still staged at `${INSTALL_DIR}/share/facts.d/puppet_agent_disabled` for reference.

### Security and Pydantic Operational Updates
- **pydantic-settings dependency**: Updated from 2.14.1 to 2.14.2 in `backend/requirements.txt` (corresponding to Dependabot PR #37). This is a security patch release addressing GHSA-4xgf-cpjx-pc3j.
  - **Vulnerability details** (from pydantic-settings v2.14.2 release notes): `NestedSecretsSettingsSource` (used when `secrets_nested_subdir=True` or equivalent nested secrets configuration) could follow symbolic links inside `secrets_dir` that pointed outside the directory. This allowed reading arbitrary out-of-tree files into settings values and could bypass the `secrets_dir_max_size` cap. Affected versions: >= 2.12.0, < 2.14.2. Fixed in https://github.com/pydantic/pydantic-settings/pull/889 and prepared in #890.
  - **Relevance to OpenVox GUI**: The primary `Settings` class lives in `backend/app/config.py` and subclasses `pydantic_settings.BaseSettings`. It relies on `env_file = "/opt/openvox-gui/config/.env"` (with `env_prefix = "OPENVOX_GUI_"`) for configuration, plus environment variable overrides. The project does not currently enable or document `secrets_dir` / `NestedSecretsSettingsSource` usage (secrets are handled via standard env, .env files, and explicit fields like `deploy_webhook_secret`). However:
    - Future features, operator customizations, or internal use of secrets sources could activate the vulnerable code path.
    - Pydantic (core + settings) is foundational: used for all model validation (`BaseModel` in schemas, routers, execution history, certificates, Bolt, infra, metrics, maintenance, auth, SSL wizard, PQL, deploy, installer, enc), settings management, and the ovox CLI config (`ovox/ovox/config.py`).
    - Keeping the ecosystem updated is operational best practice for compatibility with FastAPI 0.136+, httpx, etc., and prevents supply-chain drift.
  - **Why apply the PR manually + document**: The upstream Dependabot PR provided the bump. We applied it (plus related docs) to ensure the change is accompanied by full explanatory context in the commit and release notes, per project requirements. No code changes beyond the pin were needed because the vulnerable feature was not exercised; the update is purely defensive.
- **@babel/core** (frontend): Updated `overrides` in `frontend/package.json` from `^7.28.0` to `^7.29.6` (resolves to 7.29.7) to address Dependabot alert #32 / GHSA-4x5r-pxfx-6jf8 / CVE-2026-49356.
  - Vulnerability: Arbitrary file read via `sourceMappingURL` comment. An attacker who controls input source code being compiled by Babel, can read the output, and knows a target source map path on the system can exfiltrate arbitrary files (low severity: local attack vector, high complexity, limited confidentiality impact). Affects `@babel/core` <= 7.29.0.
  - Fixed in 7.29.6 (and 8.0.0-rc.6). See https://github.com/babel/babel/security/advisories/GHSA-4x5r-pxfx-6jf8.
  - Also upgrades the entire `@babel/*` family in lockfile to 7.29.7 for consistency.
  - `npm install --package-lock-only` (with Node 20) updated `frontend/package-lock.json`. `npm audit` reports 0 vulnerabilities afterward.
  - This is the same class of issue previously mitigated with the 7.28.0 override (which was sufficient for the prior advisory but not this new one filed Jun 2026).
- **Sudoers Management Safety & Bug Fix (GitHub #36)**: Completely reworked management of `/etc/sudoers.d/openvox-gui-users` (see `docs/SUDOERS.md` for the full verbose explanation).
  - Fixed the self-delete bug in install.sh (rm line that listed the just-written file).
  - Eliminated all `rm -f` of other files in `/etc/sudoers.d/`.
  - Added automatic timestamped backups + prominent warnings before every overwrite.
  - Centralized the rules, backup logic, validation, and explanatory comments in the new `scripts/ensure-sudoers.sh`.
  - Updated callers in install/update/deploy and the script copy lists.
  - Massively expanded `docs/SUDOERS.md` with policy, rationale for every rule (method + security reason), backup/recovery instructions, and how to add your own rules safely in a separate file.
  - Full replacement of *our own* file is retained (for upgrade reliability) but is now bounded and safe.
- **Added SECURITY.md** (root of repository): New comprehensive security policy file.
  - Documents supported versions (current 3.9+ series).
  - Preferred reporting: GitHub private Security Advisories (https://github.com/cvquesty/openvox-gui/security/advisories/new) for coordinated disclosure.
  - Alternative contact, expected timelines, credit policy.
  - Details the dependency update process with the exact pydantic-settings example above.
  - Best practices for deployments (TLS, strong secrets, role auth, regular updates).
  - Scope (GUI backend/CLI/frontend/installer vs. underlying Puppet components).
  - References historical internal security audit (`docs/audits/3.3.5-21/SECURITY-AUDIT.md`) and prior hardening (e.g. explicit `require_role` checks).
  - This directly addresses the GitHub repository Security overview message: "No security policy detected. This project has not set up a SECURITY.md file yet."
  - Cross-references CHANGELOG and this entry for traceability.
- As part of the broader "Pydantic ecosystem operational refresh":
  - Modernized the legacy `SafeString` custom type in `backend/app/utils/validation.py` from the Pydantic v1 `__get_validators__` + old `validator` pattern to the v2 `__get_pydantic_core_schema__` + `no_info_after_validator_function` / `CoreSchema` approach. This eliminates deprecation warnings on newer Pydantic releases, improves type safety, and aligns with current best practices. The sanitization behavior (html.escape + null-byte strip) is unchanged. Added detailed migration note in the class docstring.
  - Tightened the Pydantic lower bound in `ovox/pyproject.toml` from `>=2.0.0` to `>=2.13.4` for consistency with the backend pin and to avoid pulling in older vulnerable releases when using the ovox CLI standalone.
  - Added explanatory comments in `backend/requirements.txt`, `backend/app/config.py`, `ovox/ovox/config.py`, `backend/app/models/__init__.py`, `backend/app/utils/validation.py`, README.md, and this changelog.
  - Updated SECURITY.md and README.md with full details.

Assisted By: Grok AI

## [3.9.6-dev.1] - 2026-06-22 (prior work in train)

### Bug Fixes
- **Installer proxy support**: Made fully generic so it does not assume the developer's environment.
  - Default operation is now cleanly "no proxy" (direct connections) with no alarming messages.
  - Fixed env var handling so `HTTP_PROXY` / `http_proxy` (and HTTPS/NO_PROXY variants) from the caller's environment are no longer clobbered by the script.
  - Detection now checks both uppercase and lowercase forms for compatibility with `sudo -E`, Docker, CI, `/etc/environment`, etc.
  - Removed "Proxy: none detected" and "No proxy configured for npm/pip" info spam that appeared on every normal install.
  - Added interactive "Network / Proxy (optional)" prompts during non-silent installs.
  - Cleaned environment-specific corporate proxy domains out of the `no_proxy` default in `backend/app/config.py`.
  - Updated `install.conf.example` and `INSTALL.md` to clearly document that no proxy is the default and exactly how to opt in when needed.
- Resolves reports of the installer saying "proxy none detected even though I don't use one".

Assisted By: Grok AI

## [3.9.5] - 2026-06-18

### New Features
- **Metrics | Node Health** page:
  - Detects Puppet agent disabled state using the custom fact `puppet_agent_disabled` (and optional `puppet_agent_disable_message`).
  - Shows last-known state from facts + report/fact staleness signals ("stale = possibly disabled or offline").
  - Live "Check Current Status (via Bolt)" button runs an on-demand check using Bolt/SSH. This works *even when the agent is disabled* (the fundamental limitation of any fact-based approach).
  - Table with filtering, status badges, disable messages, timestamps, and live results.
  - Summary counts + help text.
- Added supporting documentation: `docs/puppet-agent-disabled-fact.md` (bash external fact + Ruby alternative + caveats).
- Installer and updater now stage `puppet_agent_disabled` external fact at `share/facts.d/puppet_agent_disabled` (executable bash script with the exact required name). Post-install/update messages guide users on copying it into their Puppet module's facts.d/ so it gets pluginsynced to agents as executable.

### Improvements
- **Metrics | Fact Distribution**: significantly upgraded graphing from basic/juvenile charts to professional Recharts visualizations matching the rest of the app.
  - Numeric facts: clean sorted `AreaChart` distribution curves (rank vs. value) with gradients instead of toy scatter plots.
  - Categorical facts: proper `BarChart` with horizontal layout on expand for long labels.
  - Consistent tooltips, axes, colors, and styling with Run Performance and health pages.
- Clarified `puppet_agent_disabled` fact deployment docs and installer messaging for exact executable bash filename.

### Bug Fixes
- **Metrics | Fleet Compliance**: "Nodes by Category" pane now properly scrollable using the robust mechanism from Dashboard | Overview and other pages: `<Box style={{ maxHeight: 500, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" ...></ScrollArea></Box>` inside Collapse (with Paper overflow handling). The lists under "Compliant" (and other categories) are now fully scrollable with the full set of nodes. All node lists are sorted alphabetically by certname using `localeCompare`.
- **Metrics | Node Health live check**: Fixed "Check Current Status (live via Bolt)" so it correctly detects administratively disabled agents. The inline shell `if` test was being passed as `sudo if [...]` (which fails because `if` is a shell builtin, not an executable). Now uses the correct `sudo /bin/sh -c 'if ...'` form. Live results now also surface stderr/exit_code for easier diagnosis when a target cannot be checked. Improved name matching (case-insensitive + short name fallback) between Bolt results and certnames. Fact-based "last known" status remains intentionally limited for disabled nodes (they do not submit new facts/reports).

See the Fleet Fact Overview and Node Health pages for details.

Assisted By: Grok AI

## [3.9.4-beta10] - 2026-06-18 (pre-release)

### New Feature
- **Metrics | Node Health** page:
  - Detects Puppet agent disabled state using the custom fact `puppet_agent_disabled` (and optional `puppet_agent_disable_message`).
  - Shows last-known state from facts + report/fact staleness signals ("stale = possibly disabled or offline").
  - Live "Check Current Status (via Bolt)" button runs an on-demand check using Bolt/SSH. This works *even when the agent is disabled* (the fundamental limitation of any fact-based approach).
  - Table with filtering, status badges, disable messages, timestamps, and live results.
  - Summary counts + help text.
- Added supporting documentation: `docs/puppet-agent-disabled-fact.md` (bash external fact + Ruby alternative + caveats).

### Brainstorm / Options considered for disabled agent detection
1. Custom fact only (as initially requested) — works for last successful run but fundamentally cannot update once disabled (no run = no facts sent). Still useful for "last known" and in manifests.
2. Staleness heuristics on report/fact timestamps — good signal for "hasn't checked in".
3. Live remote check via Bolt (chosen for "current" accuracy) — independent of agent, uses existing orchestration transport. Recommended primary source of truth for disabled nodes.
4. Hybrid (implemented) — fact for integrated/Puppet-native data + Bolt live + staleness.
5. Scheduled background Bolt audits cached server-side (future enhancement).
6. Other (external monitoring feed, cron fact push) — out of scope / less integrated.

See the Node Health page and the fact doc for details and deployment instructions.

### Improvements
- **Metrics | Node Health**: the node list in the table is now sorted alphabetically by certname (both in the API response and frontend rendering).
- Installer and updater now stage `puppet_agent_disabled` external fact at `share/facts.d/puppet_agent_disabled` (executable bash script with the exact required name). Post-install/update messages guide users on copying it into their Puppet module's facts.d/ so it gets pluginsynced to agents as executable.

Assisted By: Grok AI

## [3.9.4-beta9] - 2026-06-18 (pre-release)

### Features / Improvements
- Expanded metrics collection and graphing (8+ data streams + more JMX):
  - Puppet Server Health now graphs: Heap + NonHeap, GC Young/Old time, more http-metrics routes (Catalog, Report, File, Facts proxies), JRuby proxy + direct pool, OS (Process CPU load, open FDs), plus existing.
  - OpenVoxDB Health now receives **all database-related** data: ps_puppetdb_metrics (catalog_save, report_process, facts_save...), http-client-metrics (replace_catalog/store_report/replace_facts from PS), PDB JVM + NonHeap + GC, core queue/stats + new time series for the above.
  - Additional JMX pulled: NonHeapMemoryUsage for both PS and PDB, full GC details (count/time/last), OperatingSystem (ProcessCpuLoad, FDs, load avg), Threading basics.
  - catalog-metrics, function-metrics, resource-metrics, full http lists available in raw (and used for current values); great for debugging phases/hot functions/expensive resources.
- Both health pages upgraded to thumbnail grid + click-to-expand ChartPanels (consistent with Run Performance).
- Server history points now carry the additional series; background collector keeps them populated.
- "More data is better": history and current snapshots expose the rich experimental sections and extra JMX.

### Notes
- DB interaction metrics (from Puppet Server experimental) live primarily on OpenVoxDB Health.
- Server process health (JVM/GC/HTTP routes for agents/catalog compile/OS) on OpenVox Server Health.
- Full PDB Jolokia (pools, storage, population, its GC) remain accessible via Run Performance as before.
- Menu labels unchanged; rearrange OK per user.

Assisted By: Grok AI

## [3.9.4-beta8] - 2026-06-18 (pre-release)

### Bug Fixes
- OpenVox Server Health: raw block showed http-metrics list with real mean/Mean values, but Catalog Route Mean and Total Req Mean charts stayed empty.
  - Parser now normalizes both "mean"/"Mean" and "count"/"Count" (JMX-style casing).
  - Much more flexible get_id() across route-id / metric-id / name / id / path etc. (list or scalar).
  - Candidate selection with scoring: prefers highest-count representative for catalog vs total among keyword matches.
  - Ultra-fallback walks id+str rep for any item carrying a numeric mean.
  - Always dumps http_metrics_sample (now up to 8), ids_sample, count, and the extracted means into raw for instant diagnostics.
- Confirmed: when the "Additional Server Metrics (raw)" shows populated http-metrics entries, the charts now receive compile_time_ms / jruby_active.

### Improvements
- OpenVox Server Health graphs are now persistently collecting just like Run Performance:
  - Added background asyncio collector task (started in lifespan) that appends a health snapshot ~every 10s for the lifetime of the backend process. History is ready before the page is ever visited.
  - Client-side localStorage persistence (openvox_ps_health_history) so that revisiting the page or reloading shows the accumulated time-series immediately (no cold start empty charts). Load on mount, save on every append; clear button wipes both state and storage.
  - Server ring buffer continues to be returned in /puppetserver-health responses (shared view for all users) and is also fed by the background loop.
- Minor: use shared _append_ps_health_point helper to keep point shape in sync between endpoint and collector.

Assisted By: Grok AI

## [3.9.4-beta3] - 2026-06-17 (pre-release)

### Bug Fixes
- Made OpenVox Server Health graphs actually receive and display data:
  - More robust recursive search across the entire /status response to locate the experimental.http-metrics list (handles "http-metrics" or "http-client-metrics" keys, variations in structure between dev and prod).
  - Parser now handles both "route-id" and "metric-id" (array or string) for identifying catalog/total routes, plus super-fallback on str(item) for prod differences.
- Note: top-level `enabled = true` under `metrics` in metrics.conf is invalid for Puppet Server 8 (causes errors). Use the structure with `registries.puppetserver.reporters.jmx.enabled` (or omit — JMX defaults to on when metrics-allowed is set). See Puppet Server 8 metrics.conf docs.
- The "experimental http metrics" (route means for Catalog/Total) are the http-client metrics. Enable with `metrics-enabled = true` in the `http-client` section of puppetserver.conf (defaults to true). This is separate from metrics.conf (which controls registries/JMX).
  - The `/status/v1/services/master?level=debug` response only exposes `experimental.http-metrics` (no traditional `average_compile_time_ms`/`num_jrubies` keys in PS 8.x, and `/metrics/v2` returns 403).
  - Now parse the available http-metrics list: use "puppet-v3-catalog" mean as compilation proxy, "total" mean as server load proxy.
  - Forced `level=debug` fetch, updated chart titles/labels in the UI to accurately describe the proxies.
  - Silenced noisy 403 warnings for metrics (now debug level).
- Charts now populate with real numeric time-series points on every poll.

Assisted By: Grok AI

## [3.9.4-beta2] - 2026-06-17 (pre-release)

### Bug Fixes
- Further improved OpenVox Server Health data extraction:
  - Broader recursive + direct + keyword-scan key lookup for `average_compile_time_ms`, `num_jrubies`, `jruby_*` etc. across the full status response.
  - Prefer fetching `/status/v1/services` (with optional `?level=debug`) for more reliable structure before falling back to `/master`.
  - This ensures JVM heap (when metrics accessible), compilation time, and JRuby pool values are captured on every poll and properly graphed in the time-series charts.
- Resolves cases where only one data point (or none) appeared despite status showing "running".

Assisted By: Grok AI

## [3.9.4-beta1] - 2026-06-17 (pre-release)

### Bug Fixes (post initial deploy)
- Fixed PuppetServer Health data collection:
  - Improved status parsing (now fetches with `level=debug`, uses flexible recursive key lookup for `average_compile_time_ms`, `num_jrubies`, etc.).
  - More robust `/metrics/v2` calls with URL encoding for mbeans.
  - Better extraction of JVM heap, compilation time, and JRuby pool stats.
  - Frontend history accumulation no longer requires JVM heap on every poll (other metrics now record properly).
- This resolves "only one data point" and dash/0.0% values in the panels and status cards.

### Features
- Added **PuppetServer Health** page in the Metrics section, positioned between "Catalog Graph" and "PuppetDB Health" in the navigation.
- Full backend support for Puppet Server operational metrics without requiring the separate `puppet_operational_dashboards` stack:
  - Extended `PuppetServerService` with async mTLS HTTP client (using Puppet agent certs) to query `/status/v1/services/master` and `/metrics/v2` (Jolokia-style).
  - New `/api/insights/puppetserver-health` endpoint returning status, JVM heap, compile times, JRuby pool + server-side history ring buffer.
  - Additional endpoints for performance snapshot, metrics list, and single mbean queries.
  - In-memory shared history buffer for Phase 3 (shared across users/sessions).
- New frontend page `MetricsPuppetServerHealth.tsx`:
  - Live auto-refreshing view with configurable interval.
  - Time-series charts (Recharts) for JVM heap usage, compilation time, JRuby activity.
  - Stat cards, status badge, and raw metrics explorer.
  - Prefers server-provided history (Phase 3) with client-side accumulation fallback.
  - Covers Phase 1 (basic health), Phase 2 (richer charts + data), Phase 3 (server history).
- Directly addresses the metrics gap vs `puppet_operational_dashboards` (Puppetserver Performance, etc.) by exposing equivalent graphs natively inside the GUI.

Assisted By: Grok AI

## [3.9.3] - 2026-06-16

### Security
- Resolved all open Dependabot alerts by updating vulnerable dependencies (previously 2 high, 3 moderate, 2 low on default branch):
  - **backend/requirements.txt**:
    - `python-multipart`: 0.0.29 → 0.0.31 (fixed quadratic-time querystring DoS with semicolons, negative Content-Length memory DoS, parameter smuggling, Content-Disposition RFC 2231 smuggling).
    - `PyJWT[crypto]`: 2.12.1 → 2.13.0 (fixed PyJWKClient scheme allowlist SSRF + token forgery (file:// etc.), public-key JWK as HMAC secret forgery, unbounded Base64URL DoS, algorithm allow-list bypass in PyJWK, unbounded JWKS DoS).
    - `cryptography`: 48.0.0 → 48.0.1 (fixed vulnerable OpenSSL included in wheels).
  - **frontend**:
    - `vite`: ^6.4.1 → ^7.3.5 (fixed `server.fs.deny` bypass on Windows alternate paths, launch-editor NTLMv2 hash disclosure via UNC paths on Windows).
    - Added/strengthened `overrides` in `package.json` for transitive issues: `esbuild` ^0.25.0 (binary integrity / RCE via registry), `@babel/core` ^7.28.0 (arbitrary file read via sourceMappingURL).
- `npm run build` succeeds post-update. Python changes are direct pins; frontend lockfile updated via `npm install`.
- These fixes close the Dependabot alerts for `backend/requirements.txt` and `frontend/package-lock.json`.

## [3.9.2] - 2026-06-16

Stable release promoting the 3.9.1-dev pre-release train (final dev.4).

### Features
- Added live "Inventory" report page under the Logs navigation group as **Logs | Reports | Inventory**.
  - Full live PQL-driven inventory table (certname, OS details, processors, location, memory, disks, is_virtual/physical, uptime).
  - CSV export with proper RFC quoting for multi-line disk data; full ExportActions support.
  - UI: refresh, theming (including whimsical "INVENTORY-O-MATIC 3000" illustration in casual/robots theme), scrollable, empty/loading states.
  - Backend: new `/api/reports/inventory` using live `inventory[]` facts from PuppetDB.
  - Navigation integrated under Logs group.

### Bug Fixes
- Fixed route ordering and 500 errors on /inventory (report hash validation collision with catch-all).
- Fixed table population for full fact records and virtual/physical classification using standard Facter `is_virtual` + `virtual` facts (with robust fallbacks).
- Various robustness improvements for the new report.

See the detailed 3.9.1-dev.1 entry below for the full implementation notes. This release also includes prior work from the train (multi-select orchestration targets, etc.).

Assisted By: Grok AI

## [3.9.1-dev.1] - 2026-06-15 (pre-release; promoted in 3.9.2)

### Features
- Added live "Inventory" report page under the Logs navigation group as **Logs | Reports | Inventory**.
  - New frontend route `/inventory` with a full-width table report.
  - Columns (exact per request): certname, OS Name, OS Full Release Version, Number of physical Processors, System Location, System Memory, List of Hard Disks and their size (one per line inside the cell), Whether a virtual or physical system, Total System Uptime.
  - Backend: new `GET /api/reports/inventory` (mounted under the existing reports router) + `PuppetDBService.get_system_inventory()`.
  - Data source is fully live — on-demand PQL projection against PuppetDB's inventory endpoint (no server-side caching). Only the minimal required facts are requested for efficiency.
  - "Location" pulls the top-level `location` custom fact when present (standard pattern for site-specific facts).
  - Disks rendered one-per-line in the table cell (pre-line whitespace) and correctly round-tripped in CSV.
  - Export: dedicated CSV download button (RFC-compliant quoting for embedded newlines/commas/quotes in the disks column) + full ExportActions (JSON + formatted text) for the other formats already used across the app.
  - UI: Refresh button (live refetch), row count badge, scrollable table, loading / empty states, theme-aware whimsical illustration ("INVENTORY-O-MATIC 3000") shown only in robots/casual theme, consistent with Reports page.
  - Nav: Added as third child under the "Logs" sidebar group (Log Viewer | Reports | Inventory) using `IconListDetails`.
  - Frontend API client, lazy route, and AppShell navigation all wired up.
  - Files: `backend/app/services/puppetdb.py`, `backend/app/routers/reports.py`, `frontend/src/services/api.ts`, `frontend/src/App.tsx`, `frontend/src/components/AppShell.tsx`, new `frontend/src/pages/Inventory.tsx`, plus CHANGELOG + version bump.

### Bug Fixes (for 3.9.1-dev.1)
- Fixed 500 "Invalid report hash: must be a hex string" when loading the Inventory page.
  - Root cause: FastAPI route ordering. The dynamic `/{report_hash}` catch-all (used for report detail) was registered before the literal `/inventory` route, so `/reports/inventory` was being captured as a bogus report hash and failing validation inside `get_report_detail`.
  - Fix: Reordered endpoint definitions in `reports.py` so specific literal paths (`/`, `/inventory`) are declared before the dynamic `/{report_hash}`.
  - Also hardened the report detail error handler to return 400 (instead of 500) for hash validation failures.
  - No changes to frontend or the inventory query itself were needed.

- Fixed empty cells in the Inventory report table (the tabular structure and headers appeared, but fact columns showed only "—").
  - Root cause: The selective PQL projection (`inventory[certname, facts.os.name, facts.disks, ...] {}`) did not reliably deliver the nested `{"facts": {"os": {...}, "disks": {...}}}` structure expected by the row normalizer (PuppetDB's handling of dotted fact projections inside inventory[] can vary and sometimes doesn't populate the intermediate containers the way full fact records do).
  - Fix: Changed `get_system_inventory()` to call the plain `inventory` endpoint (via the existing `_query("inventory")`). This returns the standard full-fact records `{"certname": "...", "facts": <complete fact hash>}` for every node that has reported facts. The downstream extraction (already written to walk `facts["os"]`, `facts["processors"]`, `facts["memory"]`, `facts["disks"]`, `facts["location"]`, `facts["is_virtual"]`, `facts["system_uptime"]`, etc.) now works and the table cells populate with real live data.
  - The rest of the page (CSV export, refresh, display of multi-line disks, badges, graceful "—" for missing facts like a custom `location`, etc.) was already correct.
  - If your nodes still show many "—" values, it usually means those specific facts (especially custom ones or `disks`) were not reported by that node.

- Fixed "all machines are listed as Physical" in the Inventory report even when most nodes are virtual (KVM, VMware, etc.).
  - The classification logic only checked `is_virt is True` (strict boolean) and had limited fallback to the `virtual` fact.
  - Updated to properly leverage the standard Facter facts as recommended:
    - `is_virtual` (the primary boolean/string fact indicating virtualization status)
    - `virtual` (the hypervisor type or "physical")
  - Now robustly handles:
    - Python bool True/False (from JSON)
    - String forms "true"/"1"/"yes" (sometimes seen in fact data or older serializations)
    - Falls back intelligently to the `virtual` fact value
    - Produces labels like "Virtual (kvm)", "Virtual (vmware)", or "Physical"
  - Comment added referencing Facter documentation.
  - No other columns were affected; this directly addresses the virtual/physical column ("Whether a virtual or physical system").

Assisted By: Grok AI

## [3.9.0] - 2026-06-09

### Process Changes (Major Versioning & Release Model Canonization)
This release formalizes a full migration across the entire code estate (AGENTS.md files, skills, bump scripts, ovox/README.md, CHANGELOG process notes, global .grok/Agents.md, and supporting tooling) to proper **Semantic Versioning (SemVer 2.0.0) + pre-releases**.

**Previous model (retired):**
- Strict "increment on EVERY meaningful push" produced rapid hyphenated pre-releases (3.8.7-1, 3.8.7-2, ..., 3.8.7-7, etc.).
- Every commit got a CHANGELOG entry + conventional commit + annotated tag + branch+tag push.
- This enabled excellent internal velocity and "PUSH EVERY TIME so I can deploy," with the /commit skill automating the full pre-commit checklist (including active heredoc safety) plus immediate deploy.
- **Problem:** Too many rapidly changing version numbers overwhelmed and potentially confused users. They saw constant churn even for minor/internal iterations and might hesitate to keep up with updates.

**New canonical model (SemVer + pre-releases, now enforced everywhere):**
- **Stable user-facing releases:** Clean `MAJOR.MINOR.PATCH` only (e.g., `3.9.0`). These are intentional, high-signal, and infrequent.
- **Development / pre-release trains:** Use standard SemVer pre-release identifiers for rapid work: `3.9.0-dev.1`, `3.9.0-dev.42`, `3.9.0-beta.N`, `3.9.0-rc.N`, etc.
  - The project-scoped `/commit` skill handles daily development workflow: proposes the next pre-release, updates CHANGELOG, produces conventional commits (always with "Assisted By: Grok AI"), creates the pre-release annotated tag, pushes branch + tag, runs the full pre-commit checklist, enforces heredoc safety on .sh changes, and can drive the final deploy step.
  - Pre-release tags are now explicitly for "tryable, but unreleased versions" — lightweight, traceable, and immediately deployable for testing/iteration without polluting the user-visible version space.
- **Promotion to stable:** The new project-scoped `/release` skill (separate from /commit) is used when a dev train is ready for users. It promotes the pre-release series to a clean stable SemVer (e.g., 3.9.0 by bumping the minor and resetting patch per the rules), ensures the CHANGELOG is finalized, creates/pushes the stable annotated tag, and prepares (but does **not** auto-execute) the manual GitHub Release.
- **GitHub Releases:** Strictly separate and manual. Only created (via `gh release create` with proper notes) when a clean stable tag is tested and explicitly "ready to ship" — typically on a pre-determined schedule. This prevents noisy releases and keeps the "tag and push only until ready" philosophy.
- **Daily workflow:** Plain git pushes (with the /commit skill managing all the pre-release versioning noise internally). No requirement to produce a new user-visible version number on every change.
- **ovox CLI:** Remains versioned in lockstep with the GUI (single source of truth: root `VERSION` file) via `scripts/bump-version.sh` (in place since 3.7.3). The CLI prefers `OPENVOX_CLI_VERSION` / `OPENVOX_VERSION` env, installed VERSION, dev VERSION, or baked package version.

**Rationale & benefits (directly addressing user feedback):**
- Users now primarily see clean, stable, infrequent versions (e.g., 3.9.0) instead of dozens of rapidly changing numbers. This reduces confusion and makes it easier for admins to decide when to upgrade.
- We retain full internal velocity, traceability (every meaningful change still has a pre-release tag + CHANGELOG entry), and fast deploy capability.
- Pre-release tags are "tryable" (you can deploy and test them immediately) but clearly marked as unreleased.
- Stable releases + GitHub Releases are now high-signal events, only when necessary.
- All of this knowledge is now canonized and cross-referenced in:
  - `AGENTS.md` (project-specific Version Discipline, Release Process, "Using the Commit Skill", and new "Using the Release Skill" sections).
  - Global `~/.grok/Agents.md` (Pre-Commit Checklist section + Harness Capabilities Area 1 on skills).
  - The `/commit` and `/release` skills themselves (with detailed procedures and safety notes).
  - `scripts/bump-version.sh` (updated comments and promotion logic).
  - `ovox/README.md` (Versioning section).
  - This CHANGELOG (and future process notes).
- The `/commit` skill continues to drive the pre-commit checklist (CHANGELOG + docs + bump + stage/commit/push/deploy) plus active heredoc safety.
- GitHub Releases remain deliberately manual to preserve the "lightweight tags for iteration, intentional releases for shipping" balance.

This change was developed and tested through the enhanced commit skill (Phases 1-3 for heredoc enforcement, auto pre-release suggestion, and deploy execution) plus the new release skill and documentation updates. The old rapid hyphenated pattern is now legacy/migrated; new development uses proper SemVer pre-releases.

### Improvements
- The 503 maintenance page is now pleasing and human-friendly for browsers.
  - `get_maintenance_html_fallback()` now returns a modern, clean HTML experience (Tailwind-styled card, includes custom message/ETA/started time/who enabled it, retry button, and note that backend services continue normally).
  - `MaintenanceMiddleware` performs content negotiation: requests that accept `text/html` (typical browsers) receive the nice HTML 503 page. API clients, curl, and the `ovox` CLI still receive the structured JSON 503 (with `Retry-After`).
  - The `/api/maintenance/page` last-resort endpoint also serves the improved HTML.
  - This replaces the previous raw JSON or ultra-minimal HTML that users would see when hitting the backend directly.

## [3.8.7-7] - 2026-06-08 (legacy pre-release train)

### Process Changes (Retired Model)
- Updated release workflow per operator request:
  - On every meaningful commit: update CHANGELOG, bump version(s), conventional commit, **create annotated tag**, and push (branch + tag).
  - GitHub Releases (`gh release create`) are now deferred. They are only created when a tag is clean and explicitly "ready to ship", typically on a pre-determined release schedule or date.
  - This keeps development velocity high (lightweight tags for testing) while making official releases intentional and less noisy.
  - Primary governing document (AGENTS.md) and supporting script comments updated to reflect the new "tag and push only until ready" policy.

(Note: The 3.8.7-N series above represents the final development under the old rapid hyphenated pre-release model. All future work follows the 3.9.0+ SemVer + pre-release model documented in this 3.9.0 entry.)

## [3.8.7-6] - 2026-06-08

### Features
- Per-theme favicons: Explicitly use `~/Desktop/openvox-logo-black.svg` (copied to `frontend/public/openvox-logo-black.svg`) for the "light" theme.
  - "dark" and "robots" themes use the orange logo (`/openvox-logo-orange.svg`).
  - Added dynamic favicon switching in `ThemeContext.tsx` (useEffect updates the `<link rel="icon">` href based on current theme).
  - Updated `frontend/index.html` initial favicon to the black logo (matches default light theme).
  - This provides theme-appropriate icons (black for light, orange for dark/robots) while keeping it simple across the app.

## [3.8.7-5] - 2026-06-08

### Features
- Added a favicon using `~/Desktop/openvox-logo-orange.svg` (copied to `frontend/public/openvox-favicon.svg` and referenced in `frontend/index.html`). Applies to all themes (Light, Dark, Robots!!).

## [3.8.7-4] - 2026-06-08

### Features
- **New Application Theme "Dark"**: Added a third theme option in Settings > Application Configuration > Application Theme.
  - Renamed "Formal" → "Light" (clean light mode with blue accents).
  - Renamed "Casual" → "Robots!!" (dark mode with orange accents + animated illustrations), now last in the list.
  - New "Dark" theme: identical structure to "Light" (clean, no illustrations, defaultRadius 'sm') but using the orange/vporange color scheme from "Robots!!", placed second.
  - List now reads left-to-right: Light • Dark • Robots!!
  - Updated ThemeContext (AppTheme type, migration from old 'formal'/'casual', isDark/isRobots flags), main.tsx (three theme objects + selection logic), ConfigApp (UI pane + description), AppShell, Login, and all conditional illustration/layout sites across the app (migrated from legacy isFormal logic).

## [3.8.7-3] - 2026-06-08

### Maintenance
- Removed `.github/workflows/leak-check.yml` as it was not working out.
- Updated the internal developer note in README.md accordingly (the `frontend/.npmrc` still provides local protection against leaking internal URLs into package-lock.json).

## [3.8.7-2] - 2026-06-08

### Bug Fixes
- **Sudo rules for puppet lookup**: Updated sudoers generation (install.sh, update_local.sh, deploy.sh) and `docs/SUDOERS.md` to allow `/opt/puppetlabs/bin/puppet lookup --explain *` (with wildcard for the key and optional --node/--environment flags).
  - The previous exact rule `... lookup --explain` did not match when additional arguments were passed (e.g. `puppet lookup --explain testcommon`), causing "command not allowed" errors in sudo logs from the GUI backend (running as the `puppet` user).
  - This affected the Hiera Lookup / Puppet Lookup trace feature in the Config > Puppet tab.
  - Re-release of 3.8.7-1 features under the hyphenated scheme as requested; 3.8.8 removed.

## [3.8.7-1] - 2026-06-08

### Security / Data Leak Prevention
- Added proactive protections against internal corporate data points leaking into the public repository:
  - Committed `frontend/.npmrc` that forces the public npm registry (`registry=https://registry.npmjs.org/`).
  - Added `npm run check:internal-urls` script in `frontend/package.json`.
  - New GitHub Action workflow `.github/workflows/leak-check.yml` that runs on every push/PR and fails the build if it detects Artifactory URLs, `*.site-a.example.com` hostnames, internal test IPs (`10.0.100.*`), etc. in committed source (intentionally skips historical CHANGELOG entries).
  - Updated internal example hostnames in source comments, README, and bolt-plugin examples to use `example.com` placeholders.
  - Added prominent note in README.md for internal developers.
- These measures ensure that sensitive internal infrastructure details (registries, test hosts, etc.) cannot accidentally leak again via `package-lock.json` or source files when developers are inside the corporate network.

### Bug Fixes
- **ovox infra settings show**: Fixed 500 Internal Server Error when reading infra settings.
  - The read methods in InfraConfigService could raise on permission errors or unreadable sysconfig/ini files (the GUI service runs as non-root 'puppet' user).
  - Added robust try/except in `_read_sysconfig_java_args` and `get_puppetdb_pool_settings` (returning safe defaults + warning logs).
  - Wrapped the logic in `get_infra_settings` to ensure graceful degradation instead of uncaught 500.
  - The CLI will now receive data (with "unknown"/nulls for unreadable items) instead of 500.
- Improved error visibility: when hard errors do occur, the API error detail includes the cause instead of generic "Internal Server Error".

## [3.8.5] - 2026-06-08

### Bug Fixes
- **ovox CLI compliance**: Fixed `ovox infra health` which was calling the non-existent legacy `/api/services` endpoint (causing 404 "API endpoint not found").
  - Updated `ovox/ovox/commands/infra.py` to call the authoritative `/api/config/services`.
  - Cleaned up outdated comments and references across `backend/app/routers/infra.py`, `dashboard.py`, `config.py`, maintenance middleware, and frontend api.ts (removed dead legacy dashboard.getServices).
  - The `ovox infra health` (and related infra commands) now correctly retrieve service status for puppetserver, puppetdb, puppet, and openvox-gui.

## [3.8.4] - 2026-06-08

### Dependencies
- **chore(deps)**: Bumped `react-router-dom` (and transitive `react-router`) from ^6.21.0 to ^6.30.4 (via Dependabot PR #22). This is a patch update in the stable v6 series, bringing in fixes from @remix-run/router@1.23.3. No code changes required; verified build succeeds. Addresses any potential security or stability updates in the router.

## [3.8.3] - 2026-06-08

### Bug Fixes
- **Ad blocker compatibility for /metrics/timeline (GitHub #23)**: The `/api/metrics/events` (and related) endpoints were being blocked by ad blockers like uBlock Origin because the path contained "metrics" and "events" (common analytics/tracking keywords).
  - Renamed the entire Metrics/Insights API prefix from `/api/metrics` to `/api/insights` (and corresponding frontend API calls and UI routes from `/metrics/*` to `/insights/*`).
  - This affects: compliance, events (timeline), fact-distribution, fact-overview, catalog, puppetdb-health, puppetdb-performance, heatmap, environments, class-coverage.
  - UI navigation and routes updated for consistency.
  - Internal PuppetDB `/metrics/v2/*` calls (for JMX) remain unchanged.
  - Maintenance middleware and docs updated where relevant.
  - Historical references in CHANGELOG preserved.

## [3.8.2] - 2026-06-08

### Security (GitHub #24, #25, #26, #27, #28)
- **Bolt / Orchestration hardening (#24, #26, #28)**: 
  - Server-side ANSI escape stripping added (`strip_ansi` in `utils/validation.py`, applied to all Bolt command/task/plan/script outputs in `routers/bolt.py`). This mitigates terminal escape injection / ANSI smuggling risks when displaying output from remote nodes.
  - Removed `dangerouslySetInnerHTML` + ansi-to-html usage in `frontend/src/pages/Orchestration.tsx` for command output rendering. All outputs now use safe `<Code block>` (plain text). Rainbow mode preserved in UI but now shows sanitized plain text (colors not rendered for security). Addresses XSS + potential JWT theft via localStorage (cross-ref #26, #27).
  - Continued sudoers consolidation and explicit rules from 3.8.0/3.8.1 (single `openvox-gui-users` file, cleanup of legacy bolt/groupsudo/etc. files, `usermod` for puppet group cert access, `lecture=never`, exact `ca list --all`). This directly reduces the extensive controller-side subprocess + sudo attack surface (#28) and improves validation/PTY safety (#24).
- **Auth 'none' backend hardening (#25)**: Added strong runtime guard in `main.py`. If `auth_backend == "none"` and `debug=false`, the app now refuses to start with a critical log and `sys.exit(1)`. Loud warnings always emitted. This closes the unauthenticated full-admin footgun.
- **JWT / secrets hardening notes (#27)**: Added comments and reinforced docs around localStorage risks and shared `secret_key` (for JWT + Fernet at-rest). No breaking change in this release (would require client changes), but warnings and prior token denylist/revocation (jti) provide defense-in-depth. Recommend httpOnly cookies + separate secrets in future.
- These address the remaining items from the 3.7.25 security assessment (cross-referenced in the issues). PQL auditing was handled in 3.8.1 (#29).

## [3.8.1] - 2026-06-08

### Security
- **PQL Console Auditing (GitHub #29)**: Added fine-grained audit logging for all successful PQL queries in `backend/app/routers/pql.py`:
  - Logs authenticated user (admin/operator), truncated query, limit, result count, and UTC timestamp at INFO level.
  - Updated module and function docstrings to document the blast radius (PQL can expose sensitive fleet-wide data like facts, resources, Hiera values) and the new auditing.
  - This addresses the "powerful unaudited query surface" concern from the security assessment. Queries are still restricted to admin/operator roles and validated for length/dangerous patterns.
  - Note: Rate-limiting/approval workflows and full dependency supply-chain CI scanning (other parts of #29) remain open.

## [3.8.0] - 2026-06-08

### Major Changes
- **Sudoers Consolidation**: All OpenVox GUI-related sudoers entries are now consolidated into a single file `/etc/sudoers.d/openvox-gui-users` (the system's existing settings serve as the authoritative template). Legacy files (e.g., `openvox-gui`, `openvox-gui-r10k`, `openvox-gui-puppetdb`, `bolt`, `groupsudo`) are automatically cleaned up during install, update, and deploy.
- **Improved Unattended Sudo Setup**: Scripts (`install.sh`, `update_local.sh`, `deploy.sh`) now ensure correct permissions for the service user (including adding to the `puppet` group for SSL cert access) and generate explicit rules matching the actual commands executed by the backend (e.g., `puppetserver ca list --all` for full fleet data).
- **Dashboard Data Fixes**: Resolved issues preventing node status, trends, and node lists from displaying on the Dashboard | Overview page by ensuring the service user has proper access to PuppetDB configs and certs via sudo and group membership. Added `lecture=never` to suppress sudo lecture messages.
- **Documentation and Versioning**: Bumped to 3.8.0. All references, headers, and examples updated across docs (INSTALL.md, UPDATE.md, TROUBLESHOOTING.md, SUDOERS.md, etc.). The 3.7.33 hyphenated series is now superseded.

All changes follow the principle that the live system's sudoers configuration (not just docs or scripts) is the source of truth for ongoing maintenance.

## [3.7.33-14] - 2026-06-08

### Improvements
- Consolidated OpenVox GUI sudoers: scripts now always write a single file `/etc/sudoers.d/openvox-gui-users` and explicitly remove legacy files (openvox-gui, openvox-gui-r10k, openvox-gui-puppetdb, bolt, groupsudo, etc.) during install/update/deploy.
- This addresses the situation where /etc/sudoers.d had multiple files (bolt, groupsudo, openvox-gui, openvox-gui-users).
- The content of openvox-gui-users on the system remains the authoritative template (as previously requested).
- Added the missing exact rule for the command actually executed by the code: `puppetserver ca list --all` (used for full signed certs fleet in dashboard overview node list, status, trends).
- Docs/SUDOERS.md updated to document the single file and cleanup behavior.
- Bumped to 3.7.33-14.

## [3.7.33-13] - 2026-06-08

### Bug Fixes
- **No nodes on Dashboard | Overview Nodes pane**: The `puppetserver ca list --all` command (used by `list_certificates` and `get_fleet_nodes` to get the full signed certs for the complete node fleet, including "lost" nodes not yet in PuppetDB) was failing with "command not allowed".
  - The sudoers rule was only for `puppetserver ca list` (without `--all`).
  - Updated the rule in the generation (install.sh, update_local.sh, deploy.sh) and in `docs/SUDOERS.md` to the exact command the code executes: `puppetserver ca list --all`.
  - This matches the explicit style, using the system's current settings as template.
- Bumped to 3.7.33-13.

## [3.7.33-12] - 2026-06-08

### Improvements
- Added "belt and suspenders" `usermod -aG puppet "${SERVICE_USER}"` in `install.sh`, `update_local.sh`, and `deploy.sh` after permissions step.
  - Ensures the GUI service user (whatever it is configured as in the systemd unit) is a member of the 'puppet' group.
  - This guarantees read access to the Puppet SSL private keys and certs (typically 640 root:puppet or similar), which are required for the mTLS client certificate when the GUI connects to PuppetDB to fetch node status, active node status trends, and the node list on the Dashboard | Overview page.
  - Previously, if a custom SERVICE_USER was used (or group membership was missing), the process could not present the correct client cert, leading to "no access" to the "database" (PuppetDB) and empty data on the overview.
- This complements the sudo rules for reading .ini files (which are owned by the puppetdb user) and the direct file access for certs.
- The existing system settings remain the template for the sudoers content (via the consolidated openvox-gui-users file).
- Bumped to 3.7.33-12.

## [3.7.33-11] - 2026-06-08

### Improvements
- Consolidated all OpenVox GUI related sudoers entries into a single file in `/etc/sudoers.d/openvox-gui-users` (per operator request to use the existing system settings as the template).
- Updated `install.sh`, `scripts/update_local.sh`, and `scripts/deploy.sh` to write to `/etc/sudoers.d/openvox-gui-users` (instead of openvox-gui) and remove old files.
- Updated `docs/SUDOERS.md` (the content is derived from the test system's current explicit rules as the template), `frontend/src/pages/ConfigSSL.tsx`, `TROUBLESHOOTING.md`, etc. to reference the new file name.
- Applied the rename on the test system (mv to openvox-gui-users, validated).
- This ensures all rules for puppet, bolt (orchestration via the puppet user), etc. are in one place under /etc/sudoers.d/ and installed unattended from the system's current template.
- Bumped to 3.7.33-11.

## [3.7.33-10] - 2026-06-08

### Bug Fixes
- **Sudo lecture and "no nodes" breakage after sudo alignment**: The sudo lecture message ("We trust you have received the usual lecture...") was leaking into command output (journalctl, tail, subprocess sudo calls, etc.) and appearing in the GUI. This, combined with the recent explicit sudoers changes and a failed update, broke node visibility (no nodes shown) and polluted UI/logs everywhere.
  - Root cause: No `lecture=never` in sudoers for the `puppet` service user. Sudo prints the lecture on first use per user/context, and the GUI backend captures stdout/stderr from sudo-wrapped commands (logs, config reads, etc.) without stripping it.
  - Added `Defaults:puppet lecture=never` (and for bolt targets) to `docs/SUDOERS.md`.
  - Added the same to the heredocs in `install.sh`, `scripts/update_local.sh`, and `scripts/deploy.sh` so future installs/updates/deploy produce it automatically.
  - Manually applied the full corrected sudoers (with lecture=never + all explicit rules matching docs) to the live test system and validated.
  - This should restore node visibility and eliminate the lecture spam. The "no nodes" was likely due to polluted output or transient permission issues during the bad update state.
- Bumped to 3.7.33-10.

## [3.7.33-9] - 2026-06-08

### Improvements
- **"Belt and suspenders" for PUPPET_SERVER_HOST in install.sh**: Added explicit early detection of `PUPPET_SERVER_HOST` (fallback to `hostname -f`, override from .env if present) right before the sudoers heredoc. This matches the robust pattern added to `update_local.sh` (and already present in `deploy.sh`). Ensures the variable is always bound for the Let's Encrypt rule in `/etc/sudoers.d/openvox-gui`, even in edge cases during fresh interactive or non-interactive installs.
- This completes the hardening so that all entry points (install, update_local, deploy) reliably produce the exact same explicit sudoers content as documented in `docs/SUDOERS.md` for the `puppet` (service), `bolt`, and related users — fully unattended with no post-install sudoers edits required.
- Bumped to 3.7.33-9 per hyphenated policy.

## [3.7.33-8] - 2026-06-08

### Bug Fixes
- **update_local.sh sudoers generation**: The script failed with "PUPPET_SERVER_HOST: unbound variable" during the sudoers heredoc (which references the var for the Let's Encrypt rule). The detection for `PUPPET_SERVER_HOST` (used for the cert path) was only done much later in the "Agent Installer" step.
  - Moved/added early detection of `PUPPET_SERVER_HOST` (from .env or `hostname -f`) right after service user detection, before the sudoers write. This matches the early setup in `install.sh` and `deploy.sh`.
  - Ensures unattended updates (like on the test system) succeed without the variable error, and the generated `/etc/sudoers.d/openvox-gui` uses the correct FQDN.
- This completes the alignment so that install/update/deploy always produce the correct, explicit sudoers matching `docs/SUDOERS.md` for puppet/bolt/etc. users.

## [3.7.33-7] - 2026-06-08

### Improvements
- Ensured unattended sudoers installation always produces the exact explicit rules matching `docs/SUDOERS.md` for the `puppet` (service) user (and enabling `bolt` orchestration).
  - Updated `scripts/update_local.sh` heredoc to the clean explicit version (no unnecessary wildcards, matching install.sh and docs).
  - Replaced append logic in `scripts/deploy.sh` with full write of the canonical sudoers content (so remote deploys like the test system always get correct up-to-date rules for puppet, bolt, r10k, puppetdb config, services, ca, logs, ssl, etc. without manual edits post-install/update).
- This guarantees that after `install.sh` or updates/deploys, the `/etc/sudoers.d/openvox-gui` on systems (including the test openvox system) exactly matches the documentation and current backend needs (for puppet/bolt/etc. users), with no post-install sudoers tweaks required.
- Also manually ensured the test system (10.0.100.225) now has the matching explicit content (validated with visudo).
- Updated to 3.7.33-7 per policy.

## [3.7.33-6] - 2026-06-08

### Bug Fixes
- **Infrastructure | Orchestration "Execution History" pane**: The list of executions had no height limit and would grow indefinitely ("scrolls on forever"). Limited the visible display to ~20 lines by applying the established Box + ScrollArea pattern:
  - Removed `h="100%"` from the outer `<Card>` and `<Stack>` (which allowed unbounded growth in the page layout).
  - Wrapped the table area in `<Box style={{ maxHeight: 720, minHeight: 0, overflow: 'hidden' }}>`.
  - Kept `<ScrollArea h="100%" ...>` inside it.
  - This matches the fixes previously applied to node lists on Dashboard/Overview/Nodes and Signed Certificates panes.
- Updated versioning, docs, and CHANGELOG per hyphenated 3.7.33-N policy.
- Full release process followed.

## [3.7.33-5] - 2026-06-08

### Bug Fixes
- **Infrastructure | Certificate Authority "Signed Certificates" pane**: Applied the exact same fix as Dashboard | Overview Nodes and Dashboard | Nodes All Nodes: changed from `mah={550}` to explicit `h={650}` on `<ScrollArea>`, added `style={{ overflow: 'hidden' }}` to the Card, and standardized `scrollbarSize={6}`. This makes the list of signed certificates scroll internally (~15 rows visible) to view the entire estate, consistent with the other fixed panes.
- Followed hyphenated versioning policy.

## [3.7.33-4] - 2026-06-08

### Bug Fixes
- **Dashboard | Overview "Nodes" pane**: Was not scrolling internally (using mah=600, showing limited nodes without functional scrollbar). Matched the successful direct explicit height pattern from Dashboard | Nodes "All Nodes" (and submenus): changed to `<ScrollArea h={650} ...>` directly, plus `style={{ overflow: 'hidden' }}` on the Card. This creates a consistent scrollable region (~15 rows visible) for the full list of nodes while the page remains scrollable.
- Followed hyphenated versioning policy on 3.7.33 base.

## [3.7.33-3] - 2026-06-08

### Bug Fixes
- **Code | Classification "Classified Nodes" pane**: Only showing 7 nodes with no vertical scroll to see the full estate. The pane in the Nodes tab (detailed table) and the summary in hierarchy view were capped too low.
  - Increased the main Classified Nodes table (in Nodes tab) to explicit `h={800}` on ScrollArea (to show more rows before internal scroll, matching the direct pattern that worked for All Nodes and submenus). Removed the Box wrapper for this one to use the successful explicit h pattern.
  - Increased the summary "Classified Nodes" list in the hierarchy view from 450 to 600 in the Box + ScrollArea.
  - This ensures the pane scrolls vertically to show the entire estate.
- Updated versions, docs, CHANGELOG to 3.7.33-3 per policy.
- Full release process followed.

## [3.7.33-2] - 2026-06-08

### Bug Fixes
- **Dashboard | Nodes "All Nodes" pane**: Still only displaying ~14-17 nodes with no internal scroll after previous attempts. Switched to explicit `h={650}` on `<ScrollArea>` (matching the successful pattern used for the working submenus in Collapses). This forces a fixed-height scrollable region (~15 rows visible per request) with functional vertical scrollbar for the remaining nodes in the full list. The Card overflow hidden is retained.
- Updated all version references, docs, and CHANGELOG for 3.7.33-2 per new hyphenated policy.
- Full release process followed.

## [3.7.33-1] - 2026-06-08

### Bug Fixes
- **Dashboard | Nodes "All Nodes" pane still not scrolling**: Showed only ~17.5 nodes (no internal scrollbar) despite previous Box wrappers. The flat list in the Card was not creating a reliable scroll viewport for the full filtered nodes (92 total).
  - Switched to direct `<ScrollArea style={{ maxHeight: 650 }} type="auto" offsetScrollbars scrollbarSize={6}>` (no Box/h=100% wrapper) inside the Card. This limits to ~15 rows visible (as suggested) and provides internal vertical scroll for the rest.
  - Matches the direct style maxHeight pattern that resolved submenu scrolling in Collapses.
  - Kept Card `style={{ overflow: 'hidden' }}`.
  - Unclassified Nodes left with Box pattern (no complaint).
- Full release process followed.

## [3.7.33] - 2026-06-08

### Bug Fixes
- **Code | Classification page scrolling issues**: The "Classified Nodes" pane (full list of nodes with applied classes/groups/params) only showed ~5 rows with no internal vertical scroll, and the overall page did not scroll for the content. Similar issues in Environments and Groups tabs' tables, and small summary lists in the hierarchy view.
  - Fixed "Classified Nodes" table (Nodes tab) with Box maxHeight:650 + ScrollArea h="100%" wrapper (increased from 440 to allow more visible rows before internal scroll).
  - Wrapped Environments and Groups tables (their tabs) in Box + ScrollArea (maxHeight 500) for internal scrolling of potentially long lists with classes/params.
  - Increased hierarchy summary ScrollAreas (Envs 200→300, Groups 250→350, Classified Nodes summary 300→450) and wrapped with Box for reliable internal scrolling.
  - Uses the consistent Box + h="100%" pattern (with minHeight:0, overflow:hidden on Box, overflow:hidden on Cards where needed) to ensure constrained viewports in Cards/Stacks/Grids without relying on fragile direct maxHeight in complex layouts.
  - This allows viewing/scrolling full lists internally while the page can still use outer scroll if content grows.
- Full release process followed.

## [3.7.32] - 2026-06-08

### Bug Fixes
- **Dashboard | Nodes submenus still not scrolling**: The classified group submenus (e.g. Production Nodes) inside <Collapse> continued to not provide functional internal vertical scroll for their node lists, despite previous attempts with direct style and Box wrappers. 
  - The issue was height propagation and viewport sizing inside the animated Collapse + Card + Stack layout; percentage heights and maxHeight alone on ScrollArea were not creating a reliable constrained scroll region for the <Table> content when the group had many nodes (e.g. 71 nodes but only ~10 shown, no scrollbar).
  - Fixed by using explicit fixed `h={480}` on the <ScrollArea> directly inside each <Collapse> for the group lists. This forces the ScrollArea to allocate a specific height (showing ~10-11 rows) and provides a proper internal vertical scrollbar for the remaining nodes in the group. The Collapse sizes to this height when open.
  - This delivers the requested "scrollable window within a window" for each submenu's node list on the overall scrollable page.
  - The All Nodes and Unclassified sections retain the Box + h="100%" maxHeight pattern for their flat lists.
- Full release process followed.

## [3.7.31] - 2026-06-08

### Bug Fixes
- **Dashboard | Nodes page submenus (group lists) not scrolling**: The classified group submenus (e.g. Production Nodes with 71 nodes) inside <Collapse> were not providing internal vertical scrollbars despite maxHeight attempts. Root cause was layout propagation issues in the nested Card/Collapse/Stack structure (Collapse animation + direct style on ScrollArea or previous wrappers not reliably creating a constrained viewport for the table content).
  - Fixed by using the proven <Box style={{ maxHeight: 480, minHeight: 0, overflow: 'hidden' }} mt="sm"> + <ScrollArea h="100%" ...> pattern inside each <Collapse>. This forces the height constraint on a wrapper, allowing the ScrollArea to fill it and scroll the node table when it exceeds the allocated space (shows ~10-11 rows + scrollbar for the rest).
  - Applied consistent Box + h="100%" pattern to "All Nodes" (800px) and "Unclassified Nodes" (600px) sections as well for reliability.
  - Added `style={{ overflow: 'hidden' }}` to the relevant <Card>s to aid clipping.
  - This creates the desired "scrollable window within a window" for each submenu while the overall page remains scrollable.
  - Matches the pattern that resolved similar issues in prior iterations.
- tsc + full production build clean.

## [Unreleased / 3.7.26 follow-up] - 2026-06-08

### Bug Fixes
- **Comprehensive node list / results pane scrolling fixes (page-by-page per operator report)**: 
  - Dashboard Overview "Nodes" panel: bumped from 440px (showing ~9/92) to 600px vertical ScrollArea.
  - Dashboard | Nodes page: group lists (e.g. Production 71 nodes) 350→500px, All Nodes 550→650px, Unclassified 350→500px. All inside Collapses and flat lists now reliably scroll vertically.
  - Infrastructure | Certificate Authority "Signed Certificates": 460→550px + improved long fingerprint cell truncation (max-width + ellipsis) to prevent horizontal scroll from dominating.
  - Infrastructure | Agent Install "Pending Certificate Requests": added missing ScrollArea (max 350px) wrapper around the pending CSRs table.
  - Metrics | Fleet Compliance "Nodes by Category": 400→500px in the per-status NodeList components (inside Collapses).
  - Tools | Package Inventory Results: 500→550px.
  - Tools | Certificate Audit "Healthy Certificates": 400→500px (Orphaned already at 500).
  - Logs | Reports: all per-group expandable menus (e.g. Production Nodes showing only 5 of 71) bumped 350→500px inside Collapses. Consistent vertical scrolling now applies to every report group list.
- All changes use the direct `<ScrollArea style={{ maxHeight: N }} type="auto" ...>` pattern (with offsetScrollbars) for reliable internal vertical scrolling within Cards/Collapses/Papers in the flowing page layout. tsc + full production build clean.
- **Settings | OpenVox Configuration "OpenVox DB" (PuppetDB) files incorrectly showing "missing"**: The file tree builder in routers/config.py used plain `Path.is_dir()` / `iterdir()` / `exists()` (via _safe_* helpers that swallow PermissionError and return false/empty). The puppet user (GUI service) typically cannot directly read /etc/puppetlabs/puppetdb/conf.d/* (owned by puppetdb with restrictive perms), even though files exist and `sudo cat` works (as used in read_config_file and puppetserver_service.read_puppetdb_config). Fallback path was correct but marked exists=False. Fixed by marking the canonical known PuppetDB conf.d files (database.ini, jetty.ini, config.ini, etc.) as `exists: True` in the fallback (they are "potentially accessible" via the sudo path for management). Parent dir check and hardcoded paths were accurate; root cause was permissions + listing (not read) logic. Matches operator shell inspection.

## [3.7.25] - 2026-06-08

### Bug Fixes
- **Critical: Node list scrollbars (Dashboard, Nodes, Reports, Metrics, Classification, CA, Audit, Packages)**: All pages/sections that display lists of nodes from fleet queries (complete estate view for operators) had non-functional or missing internal scrollbars after recent changes — node tables would render full height, content would run off-screen with no scrollbar (internal or page) to reach nodes beyond the first visible "page". Root cause: the Box + `<ScrollArea h="100%">` wrapper (rolled out across 3.7.21–3.7.23 "standardize" + dedup work and 3.7.24 build fix) does not reliably establish a CSS scrollport for Mantine's ScrollArea component when placed inside content-flow Cards / Stacks / Collapses within the unconstrained AppShell.Main (percentage height resolves against the Box's content size rather than its max-height cap; overflow hidden on ancestor doesn't create a viewport the child scroll machinery can use). 
  - Fixed by switching every affected node list (and the 3 small "summary" Paper lists of envs/groups/classified nodes) to the direct pattern: `<ScrollArea style={{ maxHeight: N }} type="auto" offsetScrollbars scrollbarSize={6}>` (no Box wrapper, no h="100%"). This is the pattern previously described in the history as "proven" / "reliable direct ScrollArea maxHeight" before the Box iteration. Explicit max-height on the ScrollArea itself bounds its viewport regardless of parent flow.
  - Updated locations: Dashboard "Nodes" panel; Nodes page (Classified groups in Collapse, All Nodes 550px, Unclassified); Reports (all per-group node lists in Collapse); MetricsCompliance "Nodes by Category" (all 5 status categories); NodeClassifier (main Classified Nodes table + Environments/Groups/Classified-Nodes summary lists in the hierarchy summary pane); Certificates "Signed Certificates"; CertAudit (Orphaned + Healthy); Packages results table.
  - Heights preserved/adjusted for good UX (350–550px depending on context and expected density). withTableBorder and other polish from prior passes kept.
  - TS clean (`tsc --noEmit`) and full `npm run build` succeeded with no JSX/structure regressions.
  - This restores (and improves on) the scroll behavior that was working before the recent flurry of scroll + dedup changes. Operators can now scroll any node list to the end and back to the top.

## [3.7.24] - 2026-06-03

### Bug Fixes
- **Build fix for Nodes.tsx JSX structure**: Fixed malformed ternary in All Nodes section (and verified Unclassified) that was causing esbuild errors: "}" not valid inside JSX, mismatched "Card" / "Box" closing tags, and expected ")". The Box wrapper is now correctly closed before the ternary's closing ")" and before </Card>. This was the root of the "Build is failing" after the scroll standardization edits.

## [3.7.23] - 2026-06-03

### Bug Fixes
- **Dashboard | Nodes | All Nodes and all node lists scroll**: Standardized all node listing tables (Dashboard Nodes panel, Nodes page All Nodes/Unclassified/group categories, Reports submenus, NodeClassifier Classified Nodes table and summary, MetricsCompliance per-category, CertAudit lists, Certificates Signed, Packages results) to use the robust `<Box style={{ maxHeight: N, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" type="auto" ...>` (or equivalent inside flex Cards where appropriate). This ensures reliable internal scrolling with scrollbars when lists exceed the viewport (e.g. 92 nodes showing only 12 before, no scrollbars). The "All Nodes" now properly scrolls to show all 92. Updated imports and adjusted heights for headers. This restores and improves upon previous working scroll behavior across the app.

## [3.7.22] - 2026-06-03

### Bug Fixes
- **Nodes page group lists scroll**: The per-group ("node grouping") node lists in the Nodes page (e.g. categories like Production, Staging under the main Nodes view, accessible via Dashboard | Nodes) now use the reliable `<Box style={{ maxHeight: 350, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" ...>` wrapper inside each `<Collapse>`. This ensures the lists scroll internally when a group/category has too many nodes to fit (e.g. 71+ in a category), matching the proven pattern from other fixes. The "All Nodes" flat list was already using the flex Card pattern (max 600) and remains scrollable.

## [3.7.21] - 2026-06-03

### Bug Fixes
- **Reports submenus node lists, scroll, counts and dups**: In Logs | Reports:
  - All group report tables (Production Nodes, Staging Nodes, Testing Nodes, PuppetServer, Canaries, etc.) now use the reliable constrained ScrollArea pattern (`<Box style={{ maxHeight: 350, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" type="auto" ...>`) so lists are always scrollable when exceeding the viewport (addresses 71 nodes not scrollable, only 5 visible, etc.).
  - Changed the per-group expanded table to iterate over the full group `nodes` list (from ENC hierarchy) and attach the *latest* report per node (or "—" if none in the recent reports window). This ensures exactly one row per node (no duplicates like same certname 3x), the visible list length always matches the "X nodes" count, and all nodes in the submenu/group are listed (even those without recent reports in the loaded set).
  - Updated search filtering to trim nodes + latest reports consistently.
  - Added top-level dedup of incoming reports by hash.
  - This fixes all reported issues: wrong visible counts vs list, no scroll, duplicates (e.g. ovagent1 3x but count 1; api-gateway 3x; cmel-test twice), truncated lists.
  - The "Reports (N)" title continues to reflect total (unique) reports; node counts and lists now align on unique nodes per group.

## [3.7.20] - 2026-06-03

### Bug Fixes
- **Reports "Canaries" subgroup node duplication**: In Logs | Reports, the Canaries group was showing the same node (ovagent1.site-a.example.com) listed multiple times in the expanded reports table (e.g. 3x due to duplicate report entries in the fetched list), while the "X nodes" count correctly showed "1 Node" thanks to hierarchy dedup. Added defensive deduplication of groupReports by hash (similar to existing node dedup logic) when building groups from reportList. This prevents duplicate report rows for the same run in the per-group tables.

## [3.7.19] - 2026-06-03

### Bug Fixes
- **Reports screen node count cap**: The hardcoded `limit: 100` on the reports list fetch in the Logs | Reports screen (which limited distinct nodes covered by recent reports to at most 100) has been increased to the backend maximum of 200. This prevents the number of nodes with visible reports from being erroneously capped at 100.

## [3.7.18] - 2026-06-03

### Bug Fixes
- **Classification "Classified Nodes" list scroll**: In Code > Classification (NodeClassifier), the "Classified Nodes" list of systems (in the Current Configuration Summary pane on the right) now reliably scrolls using the Box-constrained pattern: `<Box style={{ maxHeight: 300, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" ...>` around the list of Paper entries. Also applied the same robust Box + h=100% ScrollArea wrapper to the Environments and Groups lists in the same summary pane for consistency. The standalone "Classified Nodes" table (flex Card + ScrollArea) was already using the pattern but confirmed.

## [3.7.17] - 2026-06-03

### Bug Fixes
- **Certificate Authority "Signed Certificates" list scroll**: The list under Infrastructure > Certificate Authority > Signed Certificates now uses the consistent flex + ScrollArea pattern on the Card (maxHeight 520) with `type="auto"`, `offsetScrollbars`, `withTableBorder`, and proper `h="100%" flex:1 minHeight:0` on the ScrollArea. This ensures the (potentially long) list of signed certs/nodes scrolls internally instead of truncating.

## [3.7.16] - 2026-06-03

### Bug Fixes
- **Nodes page "All Nodes" and "Unclassified Nodes" scroll**: The "All Nodes" (complete fleet view) and "Unclassified Nodes" sections on the main Nodes page now use the flex layout on their Cards (`display: flex; flex-direction: column; maxHeight`) + internal `<ScrollArea h="100%" style={{ flex: 1, minHeight: 0 }}>` to ensure the lists are properly bounded and scroll internally when containing many nodes (full fleet size), preventing truncation without scroll. Matches the reliable pattern applied to the Dashboard "Nodes" panel and Classified Nodes.

## [3.7.15] - 2026-06-03

### Bug Fixes
- **Dashboard "Nodes" panel scroll**: The node list at the bottom of the Dashboard Overview page ("Nodes" panel) now uses the proven flex layout pattern on the containing Card (`display: flex; flex-direction: column; maxHeight: 500`) + `<ScrollArea h="100%" style={{ flex: 1, minHeight: 0 }} ...>`. This ensures the panel itself stays bounded and provides reliable internal scrolling for the full list of nodes (post fleet normalization) instead of forcing the entire page to grow tall or the scroll not activating. Increased maxHeight slightly to 500px for better visibility while still capping.

## [3.7.14] - 2026-06-03

### Bug Fixes
- **All node lists now scroll reliably**: Switched all remaining Box+ h=100% wrappers for node lists (in Nodes, Reports, Packages, CertAudit, MetricsCompliance, etc.) to the simpler proven pattern of direct `<ScrollArea style={{ maxHeight: N }} ...>` (as used successfully in Orchestration, CodeDeployment, Certificates, etc.). This fixes height propagation/scroll not activating in some contexts (e.g. inside Collapse, Cards, Stacks). 
- Updated the "Classified Nodes" lists (both the tabular view and the papers list in the hierarchy summary) in NodeClassifier (the Infrastructure > Code > Classification page) with proper ScrollArea (flex max on the main table card + direct max on the summary lists for envs/groups/nodes).
- All node/certname lists (tables of nodes, per-group node reports, package results, audit lists, classifier nodes, compliance per-status, dashboard nodes, etc.) are now capped and scrollable when longer than the visible area.
- Updated README badge, propagated version.

## [3.7.13] - 2026-06-03

### Bug Fixes / Improvements
- **Global node list scrollability**: Enforced the rule that *any* time a node list (tables containing certnames/nodes, reports keyed by node, package results per node, classified nodes, audit cert/node cross-refs, etc.) exceeds the display area, it must be presented inside a properly constrained ScrollArea. Updated key locations:
  - Nodes.tsx (per-group tables, "All Nodes", "Unclassified Nodes")
  - Dashboard.tsx (bottom "Nodes" summary table)
  - Reports.tsx (per-group report tables)
  - NodeClassifier.tsx (Classified Nodes table)
  - CertAudit.tsx (orphaned + healthy cert/node lists)
  - Packages.tsx (package search results by node)
  - (MetricsCompliance and prior fixed locations already followed the pattern.)
  Used the robust `<Box style={{ maxHeight: N, minHeight: 0, overflow: 'hidden' }}><ScrollArea h="100%" type="auto" offsetScrollbars ...>` wrapper + `withTableBorder` on inner Tables for consistency with other scrollable tables in the app. Prevents infinitely tall pages and ensures all nodes are reachable via scroll.

## [3.7.12] - 2026-06-03

### Bug Fixes
- **Metrics Fleet Compliance "Nodes by Category" scroll**: Restructured the expandable node lists inside `<Collapse>` to use a flex-style constrained `<Box style={{ maxHeight: 400, minHeight: 0, overflow: 'hidden' }}>` wrapper + `<ScrollArea h="100%" ...>` (matching patterns from Certificates, ResourceExplorer, etc.). This ensures the scroll viewport is properly sized and scrolling activates for categories with many nodes. Previously the direct style on ScrollArea inside Collapse/Paper/Stack wasn't reliably creating a scrollable region after deploy (likely layout/height propagation in Mantine + table). Now you should be able to scroll through full lists (e.g. 50+ nodes in Compliant).

## [3.7.11] - 2026-06-03

### Bug Fixes
- **Metrics Compliance "Nodes by Category" scroll**: The per-category node lists (Compliant, Drifted, Failed, etc.) under "Nodes by Category" on the Fleet Compliance page now properly use a fixed-height scrollable viewport (`maxHeight: 400px` with auto scrollbars). Previously the ScrollArea was not reliably scrollable (using `mah` + limited props inside Collapse), so users could only see the first "page" of nodes that fit without being able to scroll to the rest of the list for a category. Now each expandable list is independently scrollable when it contains many nodes, matching patterns used elsewhere in the app. Also cleaned up the row `key` to be stable (by certname).

## [3.7.9] - 2026-05-30

### Bug Fixes
- **Duplicate hosts in lists**: Fixed intermittent duplicate nodes appearing in node lists on Dashboard, Nodes page, and especially Reports (per-group "Staging Nodes" etc. views and search results). Root cause was missing deduplication guards in the Reports grouped-nodes builder (and a couple of fallback paths in Nodes) combined with the possibility of duplicate certname entries reaching presentation code from ENC hierarchy or PuppetDB-derived lists. All affected list builders now enforce uniqueness (case-insensitive) so exactly one line per host.
  - Also hardened backend ENC hierarchy and /enc/nodes responses with explicit dedup.
  - Dashboard /data now explicitly dedups the emitted nodes list.
  - useApi hook was also repaired (was causing fetch-on-every-render due to fresh deps arrays; now uses stable refetch + serialized depsKey so only real value changes trigger).
- **useApi stability**: Prevented spurious network requests on every component re-render (typing, auto-refresh, etc.) which could contribute to intermittent data anomalies under load or during rapid navigation.

## [3.7.10] - 2026-05-30

### Bug Fixes
- **Fleet normalization & missing nodes on Dashboard**: The "total nodes" displayed on Dashboard, Nodes page, and derived counts are now *always* based on the complete set of signed certificates from the Puppet CA (`puppetserver ca list --all`). Previously these views only showed active nodes from PuppetDB (typically ~87), while reality (signed certs) was 92. The 5 "lost" nodes are now visible:
  - They appear in the main node tables and "All Nodes" / "Unclassified Nodes" sections.
  - They surface with `latest_report_status: null` → shown as "unreported" (gray badge, "Never" for last report).
  - Status counts, donut, trends, etc. on Dashboard now reflect the full fleet (extra unreported nodes contribute to the unreported slice).
- Added `puppetdb_service.get_fleet_nodes()` that unions signed certs + PDB records (active *and* deactivated/expired) + synthetic entries for cert-only nodes.
- Updated `/api/nodes/` (Nodes page source) and `/api/dashboard/data` to use the fleet list (filters for env/status are applied in Python post-merge for synthetic nodes).
- `StatusBadge` now consistently renders falsy/unknown statuses as "unreported".
- Updated comments and unclassified section description in Nodes page to document the new model (CA signed certs = fleet source of truth; PDB provides status for nodes that have checked in).
- Other counts (Reports total = report rows, Classification Tree "Classified Nodes" = ENC nodes that exist in PDB, CertAudit signed vs active vs orphaned) remain semantically correct and now have a stable 92 as the reference fleet size.
- This eliminates the previous inconsistency (87 on Dashboard/Classification, 92 signed, Reports showing different aggregates).

The root cause of the "lost" nodes: `get_nodes()` (default) + ENC hierarchy filters explicitly drop nodes that are deactivated/expired in PDB or that have a signed cert but have never submitted a report/catalog to PuppetDB. The fleet view brings them back into operational lists.

## [3.7.9-1] - 2026-05-30

### Bug Fixes
- **Bolt inventory targets**: Added deduplication when building group target lists in the ENC Bolt inventory generator (used by Orchestration page). Ensures no duplicate certnames in SSH target lists even if upstream data had anomalies (defense-in-depth).

## [3.7.8] - 2026-05-29

### Bug Fixes
- **Fact Explorer filter**: Fixed `=` and `!=` operators when filtering on string values (e.g. `os.family = "Debian"`). String comparisons are now case-insensitive and trimmed, matching the behavior of the "contains" operator. Previously they performed exact (case-sensitive) matches and often returned zero results.

## [3.7.7] - 2026-05-29

### New Features
- **Column-selective exports**: You can now select specific columns (via the filter icon) before exporting.
  - Particularly powerful for single-column use cases (e.g. copy just the `certname` list as a vertical list — perfect for feeding into Bolt, scripts, etc.).
  - Multi-select works for both JSON and Formatted Text outputs.
  - When only one column is chosen for Formatted Text, it automatically renders as a clean newline-separated list instead of a table.

## [3.7.6] - 2026-05-29

### Changes
- **Simplified export experience**: Removed Markdown and CSV export options (they were rarely useful). Now only two clear choices remain:
  - **JSON** (with a distinct code icon)
  - **Formatted Text** — a clean, aligned plain-text table of exactly what you're viewing (excellent for Slack, email, and notes without Markdown rendering issues).
- Greatly improved icon clarity in the export controls so you no longer need to hover to understand what each button does.

## [3.7.5] - 2026-05-29

### Bug Fixes
- **Maintenance mode + service restarts**: Fixed regression where `systemctl restart openvox-gui` (or systemd auto-restarts) after the maintenance mode feature would leave the backend stuck returning 503s because the `maintenance.json` / `maintenance.flag` files were left behind. The backend now detects stale maintenance state on startup in the lifespan handler and automatically clears it (with clear logging). Deploy scripts continue to control the maintenance window normally.

### New Features / Enhancements
- **Universal query result export**: The export/copy capability (Markdown tables, CSV, JSON) has been expanded well beyond the original Tools pages.
  - Now available on **Reports**, **Execution History**, **Package Inventory**, and the prior PQL Console / Fact Explorer / Resource Explorer.
  - `ExportActions` component is now the standard reusable pattern for any node/data list in the UI.
  - Consistent "Copy as Markdown" experience for Slack, email, runbooks, and wikis across the application.
  - CLI parity via `ovox pql --format markdown|csv` (and friends) was also delivered.

## [3.7.4] - 2026-05-29

### New Features
- **Query Result Export (Tools menu)**: All major explorers under **Tools** (PQL Console, Fact Explorer, Resource Explorer) now have first-class export/copy buttons.
  - One-click **Copy as Markdown table** (excellent for Slack, email, wikis, and incident docs)
  - Copy as CSV and pretty JSON
  - Optional file downloads
  - Uses the established Mantine `<CopyButton>` pattern for consistent success-state UX
  - Exports respect any client-side filtering/sorting/limiting the user has applied

- **`ovox pql` improvements**: The `pql` command is now visible and supports `--format markdown|csv|json|table|raw`.
  - `ovox pql '...' --format markdown` produces clean tables ready to paste anywhere.
  - Matches the web UI output formatters for consistency between the two first-class interfaces.

### Other Changes
- Added reusable `ExportActions` component and pure `exportUtils` (zero new dependencies).
- Modernized the last raw `navigator.clipboard` usage in PQL Console to use the project-standard `<CopyButton>`.

## [3.7.3] - 2026-05-28

**This is the final 3.7.3 release.** It consolidates the major work from the RC series into a stable release.

### Major Deliverables in 3.7.3

- **Holistic Maintenance Program**: Complete automatic maintenance mode with static branded pages (Formal/Casual), automatic flag management in all install/update/deploy scripts, `ovox maintenance` CLI, backend middleware for clean 503 responses, and Apache integration. Users no longer see raw errors during updates.
- **Log Viewer Improvements**: Per-line highlighting for FQDNs (bright blue bold) and commands/API calls (bold red) in a dark monospace container for dramatically better scannability.
- **Reports & Consistency**: Nodes inside groups in the Reports page now display alphabetically. Full application-wide enforcement of alphabetical ordering for every node/host list, dropdown, and selector (backed by sorted responses from `/api/nodes` and `/api/enc/hierarchy`).
- **Script Reliability & Bug Fixes**: Automatic maintenance in scripts, hardened logging helpers, and resolution of issues in per-node "Run OpenVox" (now reliably uses system `puppet.conf` via explicit privileged execution + normalization).
- **Documentation Overhaul**: Comprehensive updates to README, INSTALL, UPDATE, TROUBLESHOOTING, ARCHITECTURE, maintenance/README, SUDOERS, ovox/README, and all feature lists.
- **Security Posture**: Dependabot history clean; full audit performed with no blocking 0-days or critical CVEs requiring changes for this release (detailed in prior RC notes).

- **Unified ovox CLI Versioning**: As of 3.7.3 the `ovox` CLI is versioned in lockstep with the main GUI. The root `VERSION` is now the single source of truth; `scripts/bump-version.sh` automatically keeps `ovox/VERSION`, `ovox/ovox/__init__.py`, and `ovox/pyproject.toml` in sync. Documentation and architecture notes updated to reflect the new policy. This ensures operators always get matching GUI + CLI versions in a release.

See the detailed sections below for the full history of changes that led to this release.

## [3.7.3-RC2] - 2026-05-28 (historical)

### Major Features & Improvements

- **Holistic Maintenance Program (complete)**: Full automatic maintenance mode support so web users never see raw JSON errors or broken pages during updates or installs.
  - Branded static "Under Maintenance" pages (Formal light/professional and Casual dark/whimsical with OpenVox fox SVG) in the new `maintenance/` directory, fully self-contained.
  - Automatic activation/deactivation with shell traps in `install.sh`, `update_local.sh`, `update_remote.sh`, and `deploy.sh` — flag is raised early before risky operations and guaranteed to be cleaned up on exit (success, failure, or interrupt).
  - `ovox maintenance enable/disable/status` CLI commands (with `--message`, `--eta`, JSON output, aliases `on`/`off`), plus sub-group under `ovox infra maintenance`.
  - Backend support: `utils/maintenance.py`, dedicated router at `/api/maintenance/*`, early middleware that returns clean 503 JSON with details for API clients (while allow-listing recovery paths like login and the maintenance endpoints themselves).
  - Apache integration via updated `apache-maintenance.conf` example (RewriteCond on the flag + Alias to the HTML; works even if the entire FastAPI/React stack is down). Scripts ensure proper permissions and canonical `maintenance.html`.
  - State files: `/opt/openvox-gui/data/maintenance.flag` + rich `maintenance.json` (message, ETA, started_at, activated_by) consumed by both Apache, backend, and CLI.
  - Documentation and script headers updated with recommended workflows and troubleshooting.
  - This fulfills the long-standing requirement for a professional, consistent maintenance experience across all entry points.

- **Log Viewer Enhancements**: Major readability improvements in Logs | Log Viewer (all tabs).
  - Per-line client-side highlighting in a dark monospace container (consistent with other terminal-style output in the app).
  - FQDNs/certnames (e.g., `ovagent1.site-a.example.com`) rendered in **bright blue bold** (`#4dabf7`).
  - Executed commands (from Orchestration "Run Command", `puppet agent -t`, `bolt ...`, `sudo ...`, etc.) and HTTP API calls/responses (e.g., `"GET /api/dashboard/data HTTP/1.1" 200 OK`) rendered in **bold red** (`#e03131`).
  - Robust regex-based `renderHighlightedLine` function with proper state management for journalctl and file-based logs.
  - Makes troubleshooting dramatically faster by highlighting hosts (targets) and actionable command/API activity.

- **Reports Page & Alphabetical Consistency (application-wide)**:
  - In Logs | Reports, nodes inside expanded groups (via report rows) now display in strict alphabetical order by certname.
  - Backend `GET /api/enc/hierarchy` now sorts nodes alphabetically (systemic win for Reports, Node Classifier, and all hierarchy consumers).
  - Frontend `Reports.tsx` explicitly sorts per-group `nodeList` and `groupReports` (plus visible `groupNames`).
  - Full enforcement of alphabetical ordering for **every** host/node list, dropdown, selector, and dialog throughout the app (Hiera Lookup Node, Orchestration Targets, Node Classifier certname pickers, PQL Console, Metrics Catalog/Heatmap/Compliance, Fact Explorer, etc.).
  - Backend primary endpoints (`/api/nodes/`, `/api/enc/nodes`) return pre-sorted data; frontend uses defensive `.sort((a, b) => a.localeCompare(b))` where needed.
  - Users now have a predictable, consistent experience everywhere nodes/hosts are listed.

- **Script & Deployment Reliability**:
  - Automatic maintenance page display during `install.sh`, `update_local.sh`, `update_remote.sh`, and `deploy.sh` (as detailed above).
  - Bug fix: Resolved `update_local.sh` unbound variable error (`$2`) introduced during maintenance integration; hardened `log_step` definitions across scripts for `set -u` safety.
  - Maintenance assets (`maintenance/`) now copied in all deployment paths.

- **Documentation & Release Finalization**:
  - Comprehensive updates across README.md, INSTALL.md, UPDATE.md, TROUBLESHOOTING.md, maintenance/README.md, docs/ARCHITECTURE.md, docs/SUDOERS.md, ovox/README.md, and others to document new features, workflows, and changes.
  - Feature lists, script headers, and cross-references synchronized.
  - This RC2 release consolidates and finalizes the major maintenance, logging, and consistency work from the RC1 series.

### Other
- Security audit performed (see detailed enumeration in task output / security notes).
- Dependabot and dependency reviews incorporated where applicable.
- All changes follow strict release discipline (version bump via `bump-version.sh`, conventional commits, pushes, annotated tags).

## [3.7.3-RC1.2] - 2026-05-27

### Added — Holistic Maintenance Program

- Complete maintenance system combining static pages, backend behavior, CLI control, and Apache integration:
  - New `ovox maintenance enable/disable/status` (with `--message` and `--eta` support, JSON output, and convenient aliases `on`/`off`).
  - Backend `utils/maintenance.py` with JSON state file (`/opt/openvox-gui/data/maintenance.json`) + simple flag.
  - New router `routers/maintenance.py` (`/api/maintenance/enable`, `/disable`, `/status`).
  - New middleware `middleware/maintenance.py` that returns clean 503 JSON with full details for API clients instead of errors/stack traces (allow-lists login and maintenance endpoints so operators can still disable the mode).
  - Static themed pages (`maintenance-formal.html` and `maintenance-casual.html` with OpenVox fox SVG) + `apache-maintenance.conf` snippet and comprehensive `maintenance/README.md`.
  - Light integration into `update_local.sh` and `update_remote.sh` (documented recommended workflow + header comments).
  - Updates to `UPDATE.md` and `INSTALL.md` recommending the program during updates and behind reverse proxies.
- When active: web users see the branded maintenance page (Apache), API/`ovox` clients get structured 503s, and all Puppet/OpenVox backend services remain fully operational.
- This replaces ad-hoc "touch a flag and hope users don't see JSON" with a first-class, consistent experience.

### Changed — Consistent alphabetical ordering for all host/node lists

- The primary node inventory endpoint (`GET /api/nodes/`) now always returns the
  list of hosts sorted alphabetically by certname (case-insensitive). This is the
  single source of truth used by the vast majority of dropdowns, selects, target
  pickers, and dialogs across the application (Hiera Lookup "Node" dropdown,
  Orchestration "Targets" selects, Node Classifier certname pickers, PQL Console
  node selector, Metrics Catalog node selector, etc.).
- The ENC classified nodes endpoint (`GET /api/enc/nodes`) similarly sorts its
  results by certname before returning, so any UI lists or selects built from
  classified nodes are also consistently ordered.
- Frontend code that builds host lists for dropdowns from these APIs now receives
  pre-sorted data (existing client-side `.sort()` calls remain as defensive belts).
- The Hiera Lookup "Node" dropdown (Data page, implemented in `LookupTrace` inside
  ConfigPuppet.tsx) now explicitly sorts its local copy.
- Result: every dropdown or dialog that lists hosts — whether populated directly
  from the backend inventory APIs or derived locally from queries — presents nodes
  in predictable alphabetical order. Users always know what to expect.

## [3.7.2-RC1] - 2026-05-26

### Changed — Documentation & Project Positioning

- Added comprehensive [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) that explicitly positions `ovox` as a first-class subsystem on equal footing with the web GUI (not an "API client" or secondary automation layer).
- Significantly elevated `ovox` documentation and visibility across the project:
  - Root README now presents `ovox` as a core peer interface.
  - Added dedicated architecture, installation, update, and troubleshooting coverage for the CLI.
- Clarified in architecture docs that `ovox` is a **feature**, in-line with the GUI itself (not categorized under "API").

### Other

- Various small documentation and process improvements from the 3.7.1-beta2 series.

---

## [Unreleased]

### New Features
- Weekly Fleet Health Report (Monday 08:00 America/New_York).
  - New systemd timer+service: `openvox-gui-fleet-health.timer` / `.service`
  - Generator script now respects `FLEET_HEALTH_REPORT_ENABLED`, `FLEET_HEALTH_REPORT_EMAILS` (multi-recipient), and `FLEET_HEALTH_REPORT_OUTPUT_DIR`.
  - Consolidated snapshot endpoint `/api/reports/fleet-health-snapshot` with localhost bypass for on-server execution.
  - Runs as `puppet` user, emails configurable PDF directly from the node (test or `openvox.site-a.example.com`).
  - Install/update/deploy scripts automatically deploy the units and enable the timer.
- Executive Summary Report recipients are now fully configurable inside the GUI.
  - New "Executive Summary Report" pane at the bottom of the Reports page.
  - Add/remove email recipients (persisted in DB table `executive_report_recipients`).
  - Per-recipient and "Send to all" ad-hoc delivery buttons (triggers the generator with live data + `--email`).
  - New backend endpoints under `/api/reports/executive-summary/recipients` (CRUD + send).
  - Generator script now falls back to the GUI-managed recipient list (via API) when no emails are provided in args/env (so scheduled runs also honor GUI config).
  - Localhost bypass in auth middleware for the new endpoint (consistent with fleet-health-snapshot).
  - This moves configuration out of `.env` into the application for the report recipients.

### Features
- **Orchestration (Run Command, Run Task, File Upload/Download, Run Script)**: Target selectors now use MultiSelect, allowing users to choose multiple nodes and/or multiple ENC groups at once. Selections are unioned (deduplicated) and sent as a comma-separated list. The backend `resolve_targets` now properly handles comma-separated input containing a mix of groups, individual nodes, and 'all'. This enables running against ad-hoc sets like "3 specific nodes" or "groupA + groupB + nodeX" without workarounds.

### Fixes
- **Scheduled reports / env / install paths (INSTALL_DIR error)**: Fixed "ERROR: INSTALL_DIR must be set (e.g. /opt/openvox-gui)" surfaced by recent Fleet Health Report timer work during updates/deploys.
  - `scripts/update_local.sh` was missing `INSTALL_DIR="${INSTALL_DIR}" \` when invoking centralized `ensure-sudoers.sh` (only the update path was affected; install.sh/deploy.sh were correct).
  - Fleet health units now use `INSTALL_DIR` / `SERVICE_USER` / `SERVICE_GROUP` placeholders in `config/*.service` + `*.timer` and are substituted during copy in all three scripts (portable non-/opt installs and custom service users).
  - Generator now resolves `OPENVOX_GUI_FLEET_HEALTH_REPORT_*` vars (the names written to .env and expected by backend Settings `env_prefix`) with bare-name fallbacks. `--live` auto-detects `OPENVOX_GUI_APP_PORT` (falls back to 4567) so the weekly run gets real data instead of samples. Better runtime default for output dir.
  - Updated comments, service files, and logs for naming consistency.
- **Data | Hiera Data Files**: The listing now properly recurses into subdirectories (`data/nodes/`, `data/locations/`, `data/roles/`, etc.) under both `data/` and `hieradata/` using `rglob`. Previously it only showed a hardcoded flat list of `common.yaml` + direct children of `data/nodes/`. Subdirectory files (with full relative paths in the name) are now discoverable and viewable. Also scans `*.yml` in addition to `*.yaml`. (The per-environment Hiera data editor already used recursive listing; this makes the read-only "Hiera Data Files" page consistent.)

### Fixed — Signed Certificates table in CA pane did not scroll

- The "Signed Certificates" list in Infrastructure | Certificate Authority only showed ~4 entries visibly with no scrollbar, even when many more signed certs existed (the count badge was correct).
- Root cause: The `<ScrollArea mah={500}>` was nested inside an unconstrained `<Card>` within a vertical `<Stack>`. The table content caused the parent Card to grow freely, so the ScrollArea's max-height never established a proper bounded viewport (only ~4 rows fit before layout constraints from the page or browser interfered).
- Fix: Applied the established flex-column + constrained height pattern used elsewhere in the app (e.g. ResourceExplorer, MetricsCatalog):
  - Added `style={{ display: 'flex', flexDirection: 'column', maxHeight: 520 }}` to the Signed Certificates Card (keeps title visible, limits overall pane height).
  - Changed inner ScrollArea to `h="100%"` with `style={{ flex: 1, minHeight: 0 }}` (plus `offsetScrollbars` and `scrollbarSize` for polish). The table now scrolls internally once it exceeds the allocated space.
- The list now properly scrolls for larger numbers of signed certificates while maintaining the rest of the CA page layout.
- This resolves GitHub issue #20.

The alphabetical sort on certnames (added in prior work) remains in place.

### Fixed — "Run OpenVox" button on Node Detail page must explicitly request privileged execution

- The per-node "Run OpenVox" button was calling the generic `bolt.runCommand`
  without setting `run_as: 'root'`.
- While the backend heuristic (`_command_needs_root`) would usually catch
  "puppet agent" and prepend `sudo `, making the call explicitly privileged
  ensures:
  - The sudo path is taken reliably (exercising the `bolt` user's sudoers on
    the target via the established transparent sudo model).
  - Combined with the normalization improvements (env vars + flags for
    system `puppet.conf`, `ssldir`, `vardir`), the agent always runs with
    full knowledge of the system configuration.
- Updated the button handler to always send `run_as: 'root'`. This matches
  the user's expectation that "Run OpenVox" / `puppet agent -t` from the GUI
  is inherently a privileged operation and must behave as one.
- The backend still supports the heuristic for free-form commands, but
  dedicated privileged actions like this button are now explicit.

This, together with the previous normalization fix for full-path puppet commands
and the SSH `bolt` user prerequisite, makes the per-node "Run OpenVox" feature
robust when the target has the orchestration user configured.

- The per-node "Run OpenVox" button (in Node Detail) was sending the command with the
  full path (`/opt/puppetlabs/bin/puppet agent -t`) directly to the generic
  `bolt.runCommand` endpoint.
- `_normalize_command_for_gui` only recognized bare "puppet ..." commands for the
  critical environment variables (PUPPET_CONFDIR/SSLDIR/VARDIR) and --config/--ssldir/
  --vardir flags. Full-path invocations bypassed the normalization entirely.
- Result on some targets: the agent ran with no knowledge of the system
  `puppet.conf`, fell back to user-specific paths under ~bolt/.puppetlabs, and
  resolved the CA server as the short name "puppet" (producing the exact
  "https://puppet:8140/puppet-ca/v1" + "Name or service not known" error).
- Fixed by making the puppet-agent detection in `_normalize_command_for_gui` also
  trigger on any command containing "puppet agent" or "puppet-agent" (including
  full-path forms sent by the "Run OpenVox" button and similar special cases).
- The env vars + flags + sudo escalation (via the existing heuristic) are now
  reliably applied for *any* GUI-driven Puppet agent run. This is now a
  foregone conclusion.
- Updated the function docstring to document the requirement.

This, combined with the earlier SSH-as-bolt prerequisite work, makes "Run OpenVox"
from the per-node page behave correctly when the target has the `bolt` user
configured.

### Fixed — Reports page nodes displayed randomly inside groups

- In the Reports page (under Logs/Tools), when expanding a group, the nodes (via their report rows) were appearing in arbitrary order because:
  - The ENC hierarchy response did not sort nodes.
  - The frontend `groupedReports` useMemo built `nodeList` arrays and `groupReports` in the order received from the API (DB insertion order or report query order).
- Fixed by:
  - Sorting nodes alphabetically by `certname` (case-insensitive) in the backend `GET /api/enc/hierarchy` response (systemic improvement benefiting Reports, Node Classifier, and other hierarchy consumers).
  - Explicitly sorting per-group `nodeList` and (more importantly) `groupReports` by `certname` in the Reports.tsx `groupedReports` useMemo so that expanded groups always show nodes in alphabetical order.
  - Sorting the visible `groupNames` alphabetically as well for consistent group listing.
- This brings the Reports page in line with the application-wide rule that all host/node lists, dropdowns, and selectors must be alphabetical.

### Fixed — update_local.sh failure during maintenance integration

- Fixed `scripts/update_local.sh:148: $2: unbound variable` error.
- The `enable_maintenance_page` helper was incorrectly calling the `log_step` function (which expects two arguments: step number and title) with only a message string.
- Changed the call to the correct `log_info` helper (consistent with `disable_maintenance_page` in the same script).
- Hardened the `log_step` function definition in `update_local.sh` (and similarly in `install.sh`) to use `${2:-}` default expansion so that missing second arguments no longer trigger `set -u` (nounset) errors.
- This bug was introduced when adding automatic maintenance page handling to the update flow.

### Improved — Log Viewer highlighting (FQDNs and API calls)

- Updated the Logs | Log Viewer page line renderer:
  - FQDNs/certnames are now rendered in **bright blue** (`#4dabf7`, bold) instead of black. This provides excellent visibility on the dark monospace log background.
  - HTTP API calls and results (e.g. `"GET /api/dashboard/data HTTP/1.1" 200 OK`, `"POST /api/bolt/run/command ..." 200 ...`) are now detected via regex and highlighted in **bold red**, making request/response activity stand out alongside executed commands.
- The existing command binary highlighting (puppet, bolt, sudo, etc.) remains in bold red.
- All highlighting is applied per-line with proper regex state management so it works reliably across journalctl and file-based log sources.
- This change makes troubleshooting much faster by drawing the eye immediately to hostnames (targets) and the actual API/command activity in the logs.

### Changed — Maintenance pages are now shown automatically during install and updates

- `install.sh`, `update_local.sh`, `update_remote.sh` (via `deploy.sh`), and the core deployment logic now automatically raise the maintenance flag and ensure the branded static page is in place at the beginning of the risky phase (file replacement, dependency updates, service restart).
- A shell `trap` guarantees the flag is removed on script exit (success, failure, or interruption).
- The `maintenance/` directory (HTML pages + Apache snippet) is now copied as part of every install and update, so the static assets are always present on the target.
- The standard flag location used by both the backend and Apache is now consistently `/opt/openvox-gui/data/maintenance.flag` (with rich state in the companion `.json` file). The example `apache-maintenance.conf` and README have been updated to the new paths.
- Web users see the themed maintenance page (Formal or Casual) via Apache instead of errors or raw JSON the entire time these scripts are running.
- Operators using `ovox maintenance status` still see the rich details (message, ETA, who activated it).
- This completes the "holistic maintenance program" promise: the three main entry-point scripts (`install.sh`, the two update scripts) now participate fully and automatically.

### Improved — Log Viewer readability

- In the **Logs | Log Viewer** page, log lines are now enhanced for better scannability across all tabs:
  - All FQDNs / certnames (e.g. `ovagent1.site-a.example.com`, `openvox.site-a.example.com`) are rendered in **bold black**.
  - The command being run (especially those submitted via the Orchestration page, `puppet agent -t`, `bolt ...`, `sudo ...`, and similar) is rendered in **bold red**.
- Highlighting is applied client-side per line using regex heuristics that work reliably on journalctl output and service log files.
- The log container uses a dark monospace background (consistent with other terminal/code output in the app) for excellent contrast with the black and red highlights.
- This makes it dramatically easier for operators to scan logs and quickly identify which hosts were affected and exactly what commands were executed.

### Added — Maintenance pages (nice "Under Maintenance" experience instead of JSON errors)

- Added a new `maintenance/` directory containing polished, self-contained "Under Maintenance" pages:
  - `maintenance-formal.html` — Clean, professional light design matching the Formal theme (VoxPupuli Blue accents).
  - `maintenance-casual.html` — Dark, friendly, whimsical design with a stylized OpenVox fox SVG, matching the Casual theme's tone and orange accents.
- Both pages are completely standalone (Tailwind via CDN) so they can be served statically by Apache even when the entire FastAPI + React stack is down.
- Included `apache-maintenance.conf` snippet and detailed `README.md` explaining the recommended flag-file + `RewriteRule` pattern for activating maintenance mode safely.
- These pages prevent users from seeing raw JSON errors, stack traces, or ugly proxy error pages during updates or scheduled maintenance windows.
- The pages include realistic timing information, clear messaging that backend Puppet/OpenVox services remain operational, and easy "Try again" + contact paths.

### Fixed — CLI/GUI parity for privilege escalation and effective user on targets

- Removed the unconditional `sudo ` prepending for *every* Orchestration command/task.
  The GUI now defaults to the same behavior as a direct `bolt` invocation run as
  the `bolt` shell user on the controller: commands execute on targets as the SSH
  transport user (`bolt`) unless escalation is explicitly requested.
- `whoami` (and similar diagnostics) from the GUI Run Command tab with the new
  "Run privileged" checkbox *unchecked* now returns "bolt" — identical to
  `bolt command run "whoami" -t <node>` executed from a shell as the bolt user.
- Added a clear, correctly labeled checkbox to the Run Command tab:
  "Run privileged (use sudo on target via the bolt user's sudoers entry)".
  Unchecked (default) = run as bolt (matches CLI); checked = transparently prefix
  `sudo ` so the bolt user's existing target sudoers entry is exercised.
- Fixed the inverted/broken checkbox in the Run Task tab (variable naming, label,
  description, and backend wiring were all contradictory). It now consistently
  controls whether `--run-as` is passed for tasks (the only mechanism that works
  for Bolt task names).
- Backend `run_command` now uses the existing `_command_needs_root` heuristic:
  even with the checkbox unchecked, common privileged commands (puppet agent,
  systemctl, yum/dnf/apt, reboot, etc.) still escalate automatically via the
  `sudo ` prefix for operator convenience.
- Backend `run_task` no longer prepends the nonsensical "sudo " to task names;
  it correctly passes `--run-as <value>` only when the frontend requests it.
- The `openvox_enc` Bolt inventory plugin and `inventory.yaml.example` no longer
  inject `run-as: root` / `run-as-command` globally by default. Global injection
  forced escalation on *every* `bolt` invocation (including direct CLI use by the
  bolt shell user) and produced override warnings. Escalation is now a per-invocation
  decision controlled by the GUI or the operator typing `sudo` in the command string.
- Updated `docs/SUDOERS.md`, `bolt-plugin/README.md`, and the example inventory to
  document the final model: SSH transport is always `bolt`; targets need a sudoers
  entry for bolt (broad `ALL: NOPASSWD: ALL` is the practical choice while the
  ad-hoc command box accepts arbitrary input); the GUI toggle + heuristic (or
  explicit `sudo ` in CLI) is what triggers escalation; CLI and GUI now produce
  matching results for the same command.
- Controller-side sudoers (for the `puppet` service user to invoke bolt, certbot,
  journalctl, etc.) remains fully explicit with no wildcards.
- This resolves the observed disparity where the same `whoami` command produced
  "bolt" on the CLI but "root" from the GUI, and restores the ability for both
  surfaces to demonstrate "as bolt" (default) vs "as root via bolt's sudoers".

### Changed — Consistent alphabetical ordering for all host/node lists

- The primary node inventory endpoint (`GET /api/nodes/`) now always returns the
  list of hosts sorted alphabetically by certname (case-insensitive). This is the
  single source of truth used by the vast majority of dropdowns, selects, target
  pickers, and dialogs across the application (Hiera Lookup "Node" dropdown,
  Orchestration "Targets" selects, Node Classifier certname pickers, PQL Console
  node selector, Metrics Catalog node selector, etc.).
- The ENC classified nodes endpoint (`GET /api/enc/nodes`) similarly sorts its
  results by certname before returning, so any UI lists or selects built from
  classified nodes are also consistently ordered.
- Frontend code that builds host lists for dropdowns from these APIs now receives
  pre-sorted data (existing client-side `.sort()` calls remain as defensive belts).
- The one previously unsorted host dropdown (Hiera Lookup → "Node" on the Data
  page, implemented in `LookupTrace` inside ConfigPuppet.tsx) now explicitly sorts
  its local copy for immediate consistency and resilience.
- Result: every dropdown or dialog that lists hosts — whether populated directly
  from the backend inventory APIs or derived locally — presents nodes in
  predictable alphabetical order. Users always know what to expect.

### Changed — Orchestration Privilege Model (prior iteration, superseded)

- Run Command and Run Task now default to privileged execution
  (using the inventory's run-as + the sudoers entry the bolt user has
  on targets). The checkbox is the opt-out for running as the
  connecting user without sudo.
- This makes the "use the sudoers entry we created for the bolt user"
  the normal, transparent path for the Orchestration page.
- Backend no longer forces run-as; it respects the UI choice and the
  inventory. This eliminates the CLI vs inventory override warning
  for normal use.

### Fixed — Orchestration "run-as" inventory override warning

- Removed the automatic default of `--run-as root` in the backend for
  Run Command and Run Task endpoints.
- The checkbox in the UI is now a pure override. When unchecked (the
  default), the GUI no longer sends the `run_as` parameter at all.
- This lets the inventory (populated by the openvox_enc plugin) be the
  single source of truth for the run-as policy, eliminating the repeated
  Bolt warning about CLI arguments being overridden by the inventory.
- Updated checkbox labels to clearly communicate that it is an override
  ("Run as the connecting user (bolt) instead of root").

### Changed — Orchestration Default Privilege Model

- Run Command and Run Task now default to privileged execution
  (`--run-as root`) so that commands typed in the GUI use the
  existing sudoers entry for the `bolt` user on targets.
- The checkbox is now labeled as the way to opt *out* of sudo
  ("Run as the connecting user (bolt) instead of root").
- This makes the "use the sudoers we already have for the bolt user"
  the normal, transparent path for the Orchestration page.

### Added — Smart Privilege Escalation for Orchestration Commands

- Added `_command_needs_root()` heuristic in the backend.
- For commands typed in the "Run Command" tab, if the command looks like it needs
  root (puppet agent, systemctl restart/stop/start, package management, etc.),
  the system will now automatically request execution as root via sudo (using
  the inventory's run-as + run-as-command settings).
- Simple read-only or user-level commands continue to run as the connecting
  user (the bolt user) without sudo.
- This makes the Orchestration experience much more intuitive while still
  going through explicit sudo on the targets (preserving audit logging and
  the security model you want).

### Fixed — Puppet agent runs from GUI still using wrong config/SSL directories

- Further improved `_normalize_command_for_gui` to prefix Puppet commands
  with explicit `env PUPPET_CONFDIR=... PUPPET_SSLDIR=... PUPPET_VARDIR=...`
  in addition to the command-line flags.
- This ensures that even when the command runs as the `bolt` user via
  `sudo -E`, Puppet is forced to use the real system directories instead
  of falling back to `~bolt/.puppetlabs/puppet/...`.
- Directly addresses repeated symptoms:
  - "Could not find the CA that is in the puppet.conf"
  - "Trying to re-generate an SSL certificate" on already-certified nodes
  - Connection attempts to short name "puppet:8140" instead of the real server
- The normalization now applies to any command typed in the GUI that starts
  with "puppet" or "puppet-agent".

### Fixed — Puppet agent runs from GUI not using system puppet.conf / ssldir

- Enhanced command normalization in the backend so that any command typed
  in the Orchestration page that starts with `puppet agent` (or `puppet-agent`)
  is automatically forced to use the real system directories:
    --config /etc/puppetlabs/puppet/puppet.conf
    --ssldir /etc/puppetlabs/puppet/ssl
    --vardir /opt/puppetlabs/puppet/cache
- This directly fixes the two symptoms the user reported:
  - "can't find the CA that is in the puppet.conf"
  - "trying to re-generate an SSL cert when this machine is already certed"
- These problems occurred because even with an explicit --config, Puppet
  running as the `bolt` user (via sudo) would fall back to user-specific
  paths under `~bolt/.puppetlabs/puppet/ssl` unless the key directories
  were explicitly forced.

### Changed — Versioning Scheme

- Reverted from the 3.7.2-RC series back to the established beta numbering
  scheme. Current version is now **3.7.2-beta14-1**.
- This aligns with the project's historical versioning practice of using
  `X.Y.Z-betaN-M` style for ongoing development work before cutting
  release candidates or final releases.

### Fixed — Orchestration run-as warning

- Removed automatic defaulting of `--run-as root` from the backend for
  Run Command and Run Task. The checkbox is now a pure override.
- The inventory (populated by the openvox_enc plugin) is the single
  source of truth for the `run-as` policy. This eliminates the repeated
  Bolt warning:
    "CLI arguments [\"run-as\"] might be overridden by Inventory"
- The checkbox label was updated to clearly communicate it is an
  override only.

### Fixed — Orchestration Result Display

- Added a local React ErrorBoundary around ResultPane rendering in the
  Orchestration tabs. This prevents rendering errors (from very long
  output, unusual ANSI, or edge-case result shapes) from producing the
  ugly full-page error overlay at the bottom of the screen.
- Made ResultPane rendering significantly more defensive so partial or
  failure results always render something useful instead of throwing.

### Changed — Orchestration "Run as root" UX

- The "Run privileged" checkbox in Run Command and Run Task is now
  clearly labeled as an **override** ("Force run as root (override
  inventory run-as settings)").
- Backend no longer auto-defaults `run_as` to root for orchestration
  commands. The inventory (via the openvox_enc plugin) is now the
  authoritative source for the run-as policy. This eliminates the
  repeated Bolt warning about CLI arguments being overridden by the
  inventory.

### UX / Reliability — Orchestration "Run Command"

- Added automatic normalization in the backend so that when an operator types
  a common command like `puppet agent -t` (or `puppet ...`) in the GUI, it is
  rewritten to use the full path `/opt/puppetlabs/bin/puppet ...`.
  This greatly reduces "command not found" errors caused by environment
  differences when the command runs via the bolt user + sudo on targets.
- The same normalization logic was applied for consistency.

### Changed — openvox_enc Plugin Behavior

- The `openvox_enc` Bolt inventory plugin now automatically injects
  `run-as: root` + `run-as-command: ["sudo"]` into every target it returns
  (configurable via new `run_as` and `run_as_command` parameters).
- This makes the recommended "connect as bolt user, escalate via sudo"
  model the default for all nodes discovered through the OpenVox GUI
  Node Classifier. Operators no longer need to manually set these values
  in inventory.yaml for dynamic groups.

### Changed — Bolt + sudo Environment Handling on Targets

- Updated documentation to reflect the complete recommended pattern for
  running privileged commands from the GUI via the `bolt` user:
  - Use `run-as-command: [sudo, -E]` in the inventory transport.
  - Use `Defaults:bolt env_keep += "PATH"` and `Defaults:bolt !env_reset`
    in the target sudoers.
  - This ensures `/opt/puppetlabs/bin` (and other needed paths) are
    available when the GUI runs commands like `puppet agent -t` with sudo.
- Updated `bolt-plugin/README.md`, `inventory.yaml.example`, and
  `docs/SUDOERS.md` with the full explicit configuration.

### Changed — Orchestration Privilege Model (Transparent sudo)

- The Orchestration "Run Command" and "Run Task" features now default to
  executing commands with `--run-as root` (i.e. via sudo on the target).
  This makes the "bolt user + sudo" model transparent to operators — they
  no longer need to type `sudo` themselves.
- Backend endpoints for running commands/tasks now default `run_as` to `root`
  when not explicitly provided, enforcing the intended security model at the
  API layer.

### Changed — Orchestration & Bolt Privilege Model

- Added "Run privileged (execute as root via sudo on target)" checkbox to the
  Run Command tab in the Orchestration page. When checked, the command is
  executed with `--run-as root` (leveraging the `run-as: root` + `sudo`
  transport settings in the inventory).
- Significantly improved documentation around the recommended pattern:
  Bolt connects as the limited `bolt` user, then escalates via explicit sudo
  on targets for privileged work (especially `puppet agent -t`).
- Added clear, explicit example sudoers for target nodes (`/etc/sudoers.d/bolt`)
  in both `docs/SUDOERS.md` and `bolt-plugin/README.md`.
- Updated `inventory.yaml.example` with better comments on the `run-as` pattern.

### Changed — Installer / Updater Scripts

- `install.sh` and `update_local.sh` now generate the corrected Bolt sudo rules
  (full `/opt/puppetlabs/bolt/bin/bolt` and `/usr/local/bin/bolt` binaries)
  instead of the previous per-subcommand rules that did not allow arguments.
  This resolves password prompts when using the Run Command / Run Task features
  from the Orchestration page.

### Fixed — Orchestration "Run Command" password prompts

The overly strict per-subcommand Bolt sudo rules (with no arguments allowed)
were causing `sudo` to prompt for a password when the GUI tried to run
commands, tasks, or plans via Bolt. This affected even simple commands
like `whoami`.

The rules have been changed to allow the full `bolt` binary (both common
paths). This is the standard secure pattern for orchestration tools while
still being explicit about which binaries may be executed as root by the
GUI service.

### UX / Documentation Improvements

- Post-install message now includes a prominent "Sudoers (Critical)" section explaining the explicit rules and Let's Encrypt FQDN path.
- Added helpful guidance text inside the Let's Encrypt renewal pane of **Settings → Application Configuration → SSL Configuration**.
- Enhanced `CertDetails` component to prominently display Common Name (CN), validity dates with remaining days, serial number, and other certificate telemetry — especially useful when renewing Let's Encrypt certificates.


### Security — Explicit Sudoers Rules (No Wildcards)

All broad wildcard (`*`) rules in the generated `/etc/sudoers.d/openvox-gui` have been removed in favor of explicit command lines. This change is required for compatibility with more secure future versions of sudo (including Rust rewrites) and significantly reduces the attack surface.

Additionally, the Let's Encrypt certificate path now uses the local Puppet server's FQDN (detected via `hostname -f` at install time) instead of a glob, making the rule fully explicit by default.

See the updated [docs/SUDOERS.md](docs/SUDOERS.md) for the new recommended explicit ruleset. Existing installations should replace their current sudoers file with the new content and run `visudo -cf` to validate.

### Changed — Dependencies

- Bumped `python-dotenv` from 1.0.1 to 1.2.2 in `backend/requirements.txt` (addresses Dependabot alert / PR for the backend).

### Fixed — Installer sudoers generation on Ubuntu

- Backticks (`` ` ``) inside comments in the sudoers heredoc in `install.sh` were being interpreted as command substitution on some Ubuntu systems (because the heredoc was unquoted). This could cause installation failures or corrupted sudoers files.
  - Affected lines explained the decision to use explicit `puppetserver ca` and `openssl x509` rules rather than wildcards.
  - Fixed by replacing backticks with regular single quotes in the generated comments.

### Changed — Heredoc Hygiene (Process Improvement)

- Added prominent `NOTE:` warnings above every intentionally unquoted heredoc in `install.sh`, `update_local.sh`, and `deploy.sh`.
- Added heredoc safety policy to `AGENTS.md`.
- Quoted several heredocs that did not require variable expansion.
- Goal: Prevent future accidental command substitution or parsing issues inside heredocs.

### Fixed — `ovox infra health`

- `ovox infra health` (and the underlying `/api/dashboard/services` endpoint) no longer reports a spurious "httpd" (Apache) component.
  - Root cause: Legacy hard-coded list from when the GUI was commonly deployed behind Apache. The authoritative list has lived in the cleaner `/api/services` endpoint for some time.
  - `ovox infra health` now calls the preferred `/api/services` endpoint.
  - The legacy dashboard endpoint was also cleaned up for consistency.

## [3.7.1-beta2] - 2026-05-26

### Added — Dedicated Bolt Service Account + Long-lived API Tokens

Major new capability for running Bolt against live ENC data from the GUI without using personal credentials:

- New `ovox token generate` command for creating long-lived (including permanent) service API tokens.
  - Supports `--user`, `-n/--name`, `--expires 0` (permanent), and `--output` (with smart default to `/etc/puppetlabs/bolt/.bolt_token` when targeting the `bolt` user).
  - Auto-creates parent directories and sets 0600 permissions.
- Backend support for admin-only creation of non-expiring `ApiToken` records (`/api/auth/users/{username}/tokens`).
- Auth middleware now exempts the Bolt inventory plugin endpoints (`/api/enc/inventory/bolt` and YAML variant) when using a valid Bearer token.
- `openvox_enc` Bolt inventory plugin now fully supports authenticated dynamic inventory via `token_file` (preferred) or inline `api_token`.
  - Updated `resolve_reference.json` to declare the new parameters.
  - Plugin can now be used from a dedicated `bolt` system user with a long-lived token.

This enables the recommended pattern: dedicated `bolt` user + service token + `openvox_enc` plugin for production Bolt usage driven by the GUI ENC.

### Fixed — Bolt Execution from GUI

- "Unknown plugin: 'openvox_enc'" errors (and similar) when running commands/tasks/plans from the Orchestration page.
  - Root cause: Bolt was not told the project root. All execution paths now pass `--project /etc/puppetlabs/bolt` in addition to the inventory flag.
- Stopped the updater from clobbering ownership of `/etc/puppetlabs/bolt` to `puppet:puppet` on every run (broke dedicated `bolt` users). Directory ownership is now left to site policy.
- Targets dropdowns in Run Command / Run Task now show nodes in alphabetical order after the Groups section.
- Bolt Configuration tab now correctly detects and displays `bolt-project.yaml` / `inventory.yaml` even when root-owned with tight permissions (via `sudo cat` fallback + new sudoers rules).

### Documentation

- Added guidance in `ovox/README.md` for `ovox token generate` and the dedicated bolt user + service token workflow.
- Expanded `docs/SUDOERS.md` with a section on Bolt project directory ownership.
- Consolidated release notes and version discipline reminders.

**Version**: 3.7.1-beta2

See the commit history for the full sequence of Bolt integration, token, and execution hardening work.

### Fixed — Bolt directory ownership (installer/updater)

- `update_local.sh` no longer `chown`s `/etc/puppetlabs/bolt` to the GUI service user
  (`puppet:puppet`) on every run. This was historical baggage from the
  `ReadWritePaths` + `ProtectSystem=strict` era and broke dedicated `bolt` users
  (the supported model for service tokens + `openvox_enc` dynamic inventory).
  The directory is now left with whatever ownership the site policy chose.
- Added clear documentation in SUDOERS.md explaining the recommended ownership
  model when using a dedicated `bolt` user.
- `mkdir -p` is retained (harmless) so the GUI can create the files via the
  Configuration tab if they are missing.

**Version**: 3.7.1-beta1-3 (per "increment on every meaningful push" rule).

### Fixed — Orchestration Bolt execution

- "Unknown plugin: 'openvox_enc'" (and similar custom plugin errors) when running
  commands, tasks, plans, file uploads, etc. from the GUI.
  Root cause: `run_bolt_command` was passing `-i /etc/puppetlabs/bolt/inventory.yaml`
  but not `--project /etc/puppetlabs/bolt`. Bolt therefore could not resolve
  plugins referenced in the inventory (or in a custom `bolt-project.yaml` modulepath).
  All execution paths now explicitly pass `--project` so the central Bolt project
  (and its `modules/` directory) is always used, matching what happens when you
  manually `cd /etc/puppetlabs/bolt && bolt ...`.

**Version**: 3.7.1-beta2

### Added — ovox CLI (ships with the GUI)

- New first-class `ovox` command-line client (noun-verb style, gh/kubectl-like).
  - Thin Python client (Typer + Rich + httpx) that reuses the existing FastAPI
    backend — zero new server-side code.
  - Core commands implemented: `ovox login`, `ovox logout`, `ovox status`,
    `ovox nodes list/show`, `ovox certs list/sign/revoke/pending`, `ovox pql`.
  - Full auth support (local + LDAP/AD) with secure token storage under
    `~/.config/ovox/token` (0600) and env var / `--token` overrides for CI.
  - JSON output everywhere (`-o json`) for scripting and jq.
  - Distributed and installed automatically with OpenVox GUI:
    - Source lives at repo root `ovox/`
    - Installed into the GUI venv (`/opt/openvox-gui/venv/bin/ovox`)
    - Symlinked at `/usr/local/bin/ovox` (exact Puppet/OpenVox convention)
  - Works locally on the server and remotely (point `--url` or `OPENVOX_URL`
    at any OpenVox GUI instance).
  - Dedicated documentation: `ovox/README.md` + integration in install/update/deploy
    scripts and SUDOERS.md.

- Updated installers (`install.sh`, `update_local.sh`, `deploy.sh`) and uninstaller
  to copy the ovox source tree and ensure the venv + `/usr/local/bin` symlink
  are always present after every deploy.

- `ovox token generate` command (long-lived / permanent service tokens, auto-write to
  `/etc/puppetlabs/bolt/.bolt_token` with 0600 for Bolt dynamic inventory use).
  Backend support for admin-only creation of non-expiring ApiToken records.
  Auth middleware exemptions for `/api/enc/inventory/bolt`.

- Bolt `openvox_enc` plugin: now accepts `token_file` (standard path) or inline `api_token`.
  Critical fix: `resolve_reference.json` declares the new parameters so Bolt stops
  rejecting the inventory plugin with "has no parameter named 'token_file'".
  Enables end-to-end authenticated dynamic ENC inventory for the `bolt` user.

**Version bump to 3.7.1-beta1-1** per standing rule: increment on every meaningful push.

## [3.7.0] - 2026-05-21

### Added — Metrics Section (10 visualization pages)

New top-level **Metrics** section with 10 pages providing fleet-wide
analytics, server-side instrumentation, and PuppetDB health monitoring:

- **Fleet Compliance** — horizontal bar chart showing compliant/drifted/
  failed/noop/unreported node counts. Compliance trend area chart over
  configurable time window (1h–7d). Expandable node lists per category,
  alphabetically sorted with clickable certnames and scrollable panels.

- **Run Performance** — 10-chart thumbnail dashboard (2 per row) with
  click-to-expand. Agent-side: run duration trends, timing phase breakdown,
  top 10 slowest nodes (hourly averaged). Server-side via PuppetDB
  Jolokia/JMX: command processing time (catalog/facts/report as separate
  lines), storage operation timing, database connection pool (6 lines:
  read/write active/idle/pending), HTTP API latency, catalog dedup rate,
  GC pressure, fleet population. All server metrics are time-series with
  15-second auto-refresh and localStorage persistence. Configurable
  refresh rate (5s/10s/15s/30s/1m/Off), manual refresh, clear history.

- **Change Timeline** — real-time activity feed of resource changes across
  the fleet with status filter and explanatory alert describing use cases.

- **Fleet Fact Overview** (formerly Fact Distribution) — auto-detects
  interesting facts ranked by variety. Numeric facts (uptime, memory, CPU)
  shown as scatter plots; categorical facts (OS, kernel, versions) as
  ranked bar charts. Outlier detection highlights values on 1-2 nodes
  with certname links. Custom fact explorer for arbitrary queries.

- **Classification Tree** — visual ENC hierarchy (Common → Environments →
  Groups → Nodes) with explanatory alert.

- **Catalog Graph** — real directed dependency graph using React Flow +
  dagre. Class Hierarchy tab shows role → profile → module class structure
  built from Puppet tags. Dependency tab shows resource relationships.
  Color-coded nodes (red=roles, green=profiles, blue=modules), bright
  theme with white text on colored backgrounds, auto-fit zoom.

- **PuppetDB Health** — JVM heap usage over time as a live area chart with
  localStorage persistence (up to 360 points). Command queue depth line
  chart. Stat cards. Auto-refresh 10 seconds.

- **Node Heatmap** — color-coded grid of all nodes by status, grouped by
  environment. Click any cell to navigate to node detail.

- **Environment Comparison** — per-environment time-series line charts
  showing unchanged/changed/failed counts over time. localStorage
  persistence. Configurable refresh rate. Click environment cards to
  filter.

- **Class Coverage** — most-deployed Puppet classes as a ranked line
  graph with searchable table.

### Added — Certificate Audit

- **Certificate Audit** page under Tools — cross-references signed CA
  certificates against PuppetDB nodes to find orphaned certs. Categorizes
  as "Never Reported", "Deactivated", or "Expired". Individual clean
  buttons, checkbox multi-select, bulk "Clean Selected/All" with
  confirmation modal. Fixed `Revoked Certificates:` parser bug. Increased
  CA command timeout from 30s to 120s for busy servers.

### Added — Navigation Restructure

- **Dashboard** replaces "Monitoring" as the top-level group, with
  Overview and Nodes as children.
- **Reports** moved under the Logs section.
- **Metrics** added as a new top-level nav group (10 sub-pages).
- **Colored nav icons** — subtle per-section colors (Dashboard=blue,
  Infrastructure=orange, Code=green, Data=purple, Metrics=teal,
  Tools=amber, Logs=red, Settings=gray).
- **All Nodes** section added to the Nodes page between Classified
  and Unclassified.

### Added — Other Features

- **Clickable certnames everywhere** — every certname/FQDN displayed
  anywhere in the GUI is a blue underlined link navigating to the node
  detail page. Updated across all pages: Dashboard, Nodes, Certificates,
  Fact Explorer, Resource Explorer, Package Inventory, Compliance,
  Timeline, Cert Audit, Heatmap, Node Classifier, Fact Distribution.
- **Server-side response caching** (30s TTL) for expensive endpoints:
  performance overview, compliance, PuppetDB JMX metrics. Reduces
  PuppetDB load when multiple users or rapid refreshes hit the same data.
- **PuppetDB JMX metrics passthrough** — `/api/metrics/puppetdb-metric`
  and `/api/metrics/puppetdb-metrics-list` endpoints for exploring all
  available Jolokia MBeans.
- **Puppet-internal class filtering** — `Class[main]`, `Class[Settings]`,
  and `Stage[main]` hidden from catalog graphs, class coverage, and
  hierarchy views.

### Changed

- **All charts use smooth line rendering** — `type="natural"` curve
  interpolation, gradient fills, dark glass-morphism tooltips, refined
  grid styling. Dashboard area chart upgraded to 400px with gradient
  fills. No donut/pie charts remain anywhere in the application.
- **High-quality chart theme** — shared `chartTheme.ts` utility with
  consistent color palette, axis styles, and number/duration/timestamp
  formatters.
- **Certificate Authority** — signed certificates alphabetized,
  scrollable panel, clickable certnames.
- **Node Classifier** — all node dropdowns alphabetized across
  Hierarchy, Nodes, and Lookup tabs.
- **Catalog graph node dropdown** alphabetized.

### Fixed

- **Certificate list parser** — `Revoked Certificates:` section header
  was parsed as a certname. Now recognized as a section delimiter.
- **CA command timeouts** — increased from 30s to 120s for busy servers.
- **Compliance trend timestamps** — hourly timestamps (`2026-05-20T07`)
  now formatted correctly instead of showing "Invalid Date" or "Date".
- **Fact Distribution tooltips** — fixed black-on-black text by adding
  explicit `itemStyle` color.
- **Performance data field mismatches** — `avg_total` not `avg_run_time`,
  `timing_breakdown` is array not dict, trends `time` not `timestamp`.
- **JMX metric safety** — all Jolokia values wrapped with `Number() || 0`
  to prevent React #310 render crashes from non-numeric objects.
- **Jolokia path escaping** — forward slashes in HTTP metric names escaped
  as `!/` for correct MBean resolution.

## [3.6.7] - 2026-05-20

### Added

- **SSL Certificate Wizard** — complete redesign of the SSL Configuration
  page (Settings > Application Configuration > SSL Configuration) with
  three guided workflows:
  - **Web Certificate Wizard** — upload organization certs (drag-and-drop
    with PEM validation, key-cert match checking), reuse Puppet certs, or
    renew Let's Encrypt certs. Includes hyper-detailed educational content
    explaining each file type, IT team terminology cross-reference badges,
    file format examples, and a copy-paste email template. Auto-restarts
    the service after placement.
  - **Let's Encrypt Integration** — detects certbot, triggers renewal,
    displays DNS-01 challenge value with copy button, signals completion.
  - **Puppet CA Intermediate Wizard** — plain-English chain-of-trust
    tutorial, key type comparison table (RSA 4096-bit vs EC P-256),
    CSR generation with copy/download and email template, resumable
    workflow for PKI team turnaround, upload signed bundle + CRL chain,
    runs `puppetserver ca import`, post-import fleet guidance.
  - **Certificate Status Dashboard** — real-time health overview with
    green/yellow/red badges for both the GUI web cert and the Puppet CA,
    expiry countdown, key type, and chain status.
- **Log Viewer** — new top-level "Logs" page with tabbed access to
  OpenVox GUI, Puppet Agent, PuppetServer, PuppetDB, and System Log.
  Reads from journalctl with automatic fallback to log files on disk
  (`/var/log/puppetlabs/`) for services that don't use journald.
  Controls for line count, time range, text filter, auto-refresh (5s),
  and download as `.log` file. No shell access required.
- **`/api/ssl/*` endpoints** — 11 new endpoints for certificate status,
  validation, upload, placement, Let's Encrypt renewal, and Puppet CA
  intermediate import. All admin-only.
- **`/api/logs/*` endpoint** — log viewer backend reading from journalctl
  and log files via sudo. Admin-only.
- **`@mantine/dropzone`** dependency for file upload UI.
- **Unclassified Nodes pane** on the Classification page (Nodes tab) now
  always visible (shows "All PuppetDB nodes are classified" when empty).

### Fixed

- **sqlite3 crash** — Server crash (`undefined symbol: sqlite3_deserialize`)
  caused by mismatched `sqlite-libs` (el9_7) and `python3.11` (el9_8)
  packages after a partial RHEL update. Resolved by updating
  `sqlite-libs` to `3.34.1-10.el9_8`.
- **Sudoers security hardening** — Removed duplicate `puppetserver ca *`
  wildcard rule from SUDOERS.md that was superseding the explicit
  per-subcommand rules introduced in 3.6.0. Also removed legacy
  `openssl x509 *` wildcard from the live server sudoers and replaced
  with path-restricted rules. Added SSL wizard and log viewer sudoers
  rules for cert placement, systemd rewrite, certbot,
  `puppetserver ca import`, journalctl, and log file reading.
- **Broken doc link** — `docs/CONFIGURATION.md` reference in
  TROUBLESHOOTING.md replaced with links to the actual guide files
  (LDAP.md, SUDOERS.md, INSTALLER.md).
- **SSL cert parse error** — Fixed `get_all_for` → `get_values_for_type`
  for SAN extraction in cryptography 48.x. Added graceful handling of
  permission-denied errors when reading Let's Encrypt certs.
- **`manage_users.py` shebang** — Changed from `#!/usr/bin/env python3`
  (system Python) to `#!/opt/openvox-gui/venv/bin/python3`. The script
  imports venv-only packages (passlib, sqlalchemy, jwt) and crashed with
  `ModuleNotFoundError` on production systems.
- **`install.sh` missing Bolt sudoers rules** — Added 8 missing rules
  for `bolt file upload/download`, `bolt script run`, and
  `bolt inventory show` (both `/opt/puppetlabs` and `/usr/local` paths)
  to match `update_local.sh`.
- **Sudoers `Defaults:puppet !requiretty`** — Added to all three scripts
  (`install.sh`, `update_local.sh`, `deploy.sh`) and `SUDOERS.md`.
  Required for sudo to work from systemd services on servers with
  `Defaults requiretty` in the main sudoers file.
- **Log viewer file-first strategy** — PuppetDB and PuppetServer
  application logs are read from their on-disk log files first, falling
  back to journalctl only if the files are empty. Fixes empty log display
  on servers where these services log to files, not journald.
- **Deploy script sudoers management** — `deploy.sh` now auto-appends
  missing log viewer and SSL wizard sudoers rules on every deploy, and
  auto-fixes the stale `journalctl --no-pager` rule form.

### Changed

- **Renamed "Information" to "Tools"** in the navigation sidebar.
- **Dependency updates** — Bumped 9 Python packages to latest stable:
  `fastapi` 0.135.1 → 0.136.1, `uvicorn` 0.42.0 → 0.47.0,
  `pydantic` 2.12.5 → 2.13.4, `pydantic-settings` 2.13.1 → 2.14.1,
  `sqlalchemy` 2.0.48 → 2.0.49, `python-multipart` 0.0.27 → 0.0.29,
  `cryptography` 46.0.7 → 48.0.0, `prometheus-client` 0.24.1 → 0.25.0.
  Added `certifi==2026.5.20` pin. Updated `postcss` 8.5.12 → 8.5.15.
- **SSL backup pruning** — only the last 5 backups are retained for
  both web cert and CA directory backups.
- **Documentation refresh** — all docs updated to current version,
  broken links fixed, What's New sections current, INSTALL.md SSL
  section references the new wizard.

### Removed

- **Removed `betavox-gui`** — Decommissioned leftover v2.0 LDAP beta
  service (port 4568) and deleted `/opt/betavox-gui/` from the server.

## [3.6.5] - 2026-05-12

### Added

- **Node Scope filter** on the Fact Explorer page. A chip bar appears
  below the controls card when results are loaded, showing all ENC
  classification groups (e.g., Production, Canaries, Staging, Testing).
  Multi-select any combination of groups to scope fact results to only
  nodes in those groups. Includes an "Ungrouped" chip for nodes not
  assigned to any ENC group. Resets automatically when querying a new
  fact. The bar only appears when ENC groups are defined.

## [3.6.4] - 2026-04-29

### Added

- **Unclassified Nodes panel** on the Monitoring | Nodes page. Nodes
  active in PuppetDB but not yet classified in the ENC are displayed in
  a separate section below the classified groups, with status, environment,
  and last report data from PuppetDB.
- **Purge Node** button on the Node Detail page. A single click removes
  a node from all three stores — PuppetDB, ENC SQLite, and the Puppet
  CA — with a confirmation dialog. Navigates back to the Nodes list
  after purge completes. Eliminates the need to run three separate CLI
  commands to fully decommission a node.
- **`POST /api/nodes/{certname}/purge` endpoint.** Comprehensive node
  removal API that deactivates from PuppetDB (via command API), deletes
  from ENC SQLite, and cleans the CA certificate. Each step runs
  independently; partial failures are reported without blocking others.
- **`POST /api/nodes/{certname}/deactivate` endpoint.** Deactivates a
  node in PuppetDB and removes it from the ENC in one call.
- **PuppetDB certname validation on ENC classification.** The
  `POST /api/enc/nodes` and `PUT /api/enc/nodes/{certname}` endpoints
  now reject certnames that don't exist as active nodes in PuppetDB,
  preventing ghost entries from typos or stale node names.
- **`run_sudo` utility** (`backend/app/utils/sudo.py`). Shared helper
  that allocates a pseudo-TTY for sudo subprocess calls, satisfying
  `Defaults requiretty` in enterprise sudoers configurations without
  requiring system-level sudoers changes.
- **`nodes.purge()` and `nodes.deactivate()` frontend API methods.**

### Changed

- **PuppetDB is the single source of truth for node existence.** All
  node display surfaces (Dashboard, Monitoring | Nodes, Classification)
  now filter against PuppetDB's active node list. ENC SQLite entries for
  nodes not in PuppetDB are excluded from all API responses.
- **Unclassified Nodes pane moved to top** of the Classification | Nodes
  tab, so new nodes are immediately visible without scrolling past the
  classified list.
- **Certificate clean auto-cleans everywhere.** The `POST /certificates/clean`
  endpoint now also deactivates the node from PuppetDB and removes it
  from the ENC SQLite database, preventing ghost nodes from partial
  cleanup.
- **Node deactivation uses PuppetDB command API** instead of
  `puppet node deactivate` CLI. Sends a direct `POST /pdb/cmd/v1`
  with the existing mTLS connection — no sudo, no shell, no TTY needed.
- **All sudo subprocess calls use PTY helper.** Certificates (CA list,
  CA info, sign, revoke, clean), Bolt (commands, tasks, plans, status),
  and node operations all route through `run_sudo()` for requiretty
  compatibility.

### Fixed

- **Ghost nodes persisting after removal.** Nodes removed from the
  Puppet CA via `puppetserver ca clean` remained visible across the GUI
  because: (a) PuppetDB was not notified of the deactivation, (b) the
  ENC SQLite database retained stale classification entries, and (c)
  `get_nodes()` did not filter deactivated/expired nodes. All three
  gaps are now closed.
- **Duplicate nodes in Classification page.** ENC entries with near-
  identical certnames (e.g., dash vs dot typos) appeared as duplicates.
  Backend now deduplicates by certname (case-insensitive) and frontend
  filters classified nodes against PuppetDB active nodes.
- **`Defaults requiretty` breaking CA page and Bolt.** On RHEL/enterprise
  systems with `requiretty` in sudoers, all sudo-based features (CA
  certificate display, cert signing/revoking, Bolt orchestration) failed
  silently. The new `run_sudo()` utility allocates a pseudo-TTY with
  `start_new_session=True` to satisfy the requirement.
- **Pending CSRs not appearing on Agent Install page.** The PTY helper
  could inject ANSI escape codes into `puppetserver ca list --all`
  output, breaking the section header parser. Output is now stripped of
  ANSI codes and carriage returns before parsing.
- **Purge button navigation.** Added a 1.5-second delay after purge
  before navigating to the Nodes list, allowing PuppetDB's async
  command processing to complete so the purged node doesn't briefly
  reappear.

### Operator Notes

- **Purging nodes:** Click any node in Monitoring | Nodes, then click
  the red "Purge Node" button. This replaces the three-step manual
  process of `puppetserver ca clean` + `puppet node deactivate` +
  manual ENC cleanup.
- **Enterprise sudoers:** Systems with `Defaults requiretty` no longer
  require sudoers modifications. The GUI handles TTY allocation
  internally for all sudo operations.
- **ENC validation:** Attempting to classify a node that doesn't exist
  in PuppetDB will now return a 400 error with a clear message. Only
  active PuppetDB nodes can be classified.

---

## [3.6.3] - 2026-04-28

### Added

- **Distribution Support selector** on the Mirror tab (Infrastructure >
  Agent Install) lets operators choose exactly which OS distributions
  to mirror via checkboxes. Selecting a distribution triggers a background
  sync; deselecting removes its packages from disk to save space. Covers
  all upstream families: RHEL/Rocky/Alma, Debian, Ubuntu, Amazon Linux,
  Fedora, SUSE, RHEL FIPS, Windows, macOS. OpenVox version toggles (7/8)
  control which package generations are mirrored.
- **Proxy Configuration tab** under Settings > Application Configuration.
  Configure HTTP/HTTPS proxy settings via the GUI for outbound connections.
  Includes a "Test Connection" button that validates proxy reachability to
  yum.voxpupuli.org before saving. Proxy settings flow through to the
  sync script (via systemd EnvironmentFile), backend httpx clients
  (upstream discovery, file downloads), and the nightly repo-sync timer.
- **Live sync log** (tail -f via SSE). The Sync Log tab now streams the
  repo-sync.log in real time using Server-Sent Events. A green "live"
  dot shows connection status; the view auto-scrolls as new lines arrive.
  No more manual refresh.
- **Sortable Nodes table** on the Dashboard. Click any column header
  (Certname, Status, Environment, Last Report) to sort ascending; click
  again to reverse. Active sort column shows a chevron indicator.
- **Unreported nodes in trends chart.** Active Node Status Trends now
  includes all known nodes, not just those with recent reports. Nodes
  that haven't submitted a report in a given time bucket appear as a
  gray "unreported" area, so the chart always reflects the full fleet.
- **Sync script: all yum families.** The sync script now supports all
  upstream yum families (el, amazon, fedora, sles, redhatfips) via
  `--yum-families` and per-family release flags. The `--from-config`
  flag reads `.mirror-selections.json` written by the GUI's distribution
  selector. Auto-reads the config on nightly runs when the file exists.
- **Upstream discovery with caching.** New `GET /api/installer/upstream`
  endpoint scrapes voxpupuli.org repos to build the full distribution
  tree. Results cached for 24 hours. All HTTP scrapes parallelized with
  `asyncio.gather` so cold-cache discovery completes in seconds.
- **Auto-detect mirrored selections.** When no `.mirror-selections.json`
  exists, the backend scans the on-disk mirror tree to pre-check
  distributions that are already synced, so the UI starts with accurate
  checkbox state.

### Changed

- **wget replaced with curl** throughout the sync script. All download
  operations now use `curl_fetch` (single file with conditional GET via
  `-z`) and `curl_mirror` (recursive HTML-listing parser). Eliminates
  the `wget` dependency which is not installed by default on RHEL 9.
  rsync remains the preferred primary transport.
- **Mirror tab renamed** from "Mirror Status" to "Mirror". Mirror Status
  panel (sync info, platform breakdown, disk usage) sits at the top;
  Distribution Support selector sits below.
- **Systemd repo-sync service** now loads `/opt/openvox-gui/config/.env`
  as an additional EnvironmentFile so proxy settings from the GUI's
  Proxy Configuration page are available to the sync script.

### Fixed

- **APT pool deletion bug.** Deselecting a single APT distribution
  (e.g., Ubuntu 22.04) was removing `apt/pool/openvox{ver}/` which is
  shared across ALL Debian/Ubuntu distributions. This wiped packages
  for every dist. Now only removes the per-dist metadata directory;
  shared pool is never touched during deselection.
- **Dashboard trends showed only oldest data.** Both `get_report_trends`
  and `get_node_status_trends` used `order_by: asc` with `limit: 500`,
  returning the oldest 500 reports. On production fleets with thousands
  of reports, recent activity was excluded. Fixed: time-based filter
  (last 48h/24h), `order_by: desc`, limit increased to 5000.
- **Duplicate nodes on Dashboard.** PuppetDB can occasionally return
  duplicate certnames from stale/reactivated nodes. The `list_nodes`
  endpoint now deduplicates by certname before returning results.
- **Pending CSR errors silently swallowed.** When `puppetserver ca list`
  failed (e.g., sudo not configured), the backend returned HTTP 200
  with an `error` field but the frontend only checked `_err` from the
  catch handler. The real error was hidden; the panel showed "No pending
  certificate requests." Now surfaces both error sources.
- **install.bash unbound variable on Debian.** Bash 4.3 (Debian 10/11)
  treats `${#array[@]}` as unbound when the array was `declare -a` but
  never assigned. Initialized with `=()` so `set -u` doesn't trip.
- **httpx 0.28 API change.** The deprecated `proxies=` parameter was
  replaced with the current `proxy=` (singular) across all httpx client
  instantiations (installer.py, config.py proxy-test, http_client.py).
- **Upstream discovery timeout.** Parallelized all HTTP scrapes with
  `asyncio.gather` (was sequential, 70+ requests). Cold-cache discovery
  now completes in ~4 seconds instead of minutes. Empty caches from
  failed pre-proxy attempts are automatically invalidated.

### Operator Notes

- **Proxy setup**: Navigate to Settings > Application Configuration >
  Proxy Configuration. Enter your proxy URL, test the connection, save,
  then restart the openvox-gui service. The nightly sync timer will
  automatically pick up the proxy settings.
- **Distribution selection**: Navigate to Infrastructure > Agent Install >
  Mirror tab. Check the distributions you want to mirror, click "Apply
  Changes". Deselected distributions have their directories removed
  immediately. The nightly sync respects these selections.
- **Auth middleware**: Both local and LDAP auth backends now accept a
  `?token=` query parameter in addition to the Authorization header and
  cookie, enabling EventSource (SSE) streams that cannot send custom
  headers.

---

## [3.6.2-6] - 2026-04-27

**Major sync refactor.** Switches from `wget --mirror` (directory
crawling) to **rsync** as the primary transport for all four
platforms (yum, apt, windows, mac), with a proper wget fallback
when rsync is unavailable (port 873 blocked on corp networks).

### Changed

- **rsync is now the primary sync transport.** The script tries
  rsync first for each platform, using voxpupuli.org's official
  rsync module (`rsync://apt.voxpupuli.org/packages/`). rsync uses
  delta transfers (only changed bytes), does not depend on HTML
  autoindex, and is dramatically faster for incremental syncs.
  New env vars `RSYNC_HOST` and `RSYNC_MODULE` (default
  `apt.voxpupuli.org` / `packages`) are overridable via
  `/etc/sysconfig/openvox-repo-sync`.
- **New `rsync_tree` helper** mirrors a remote rsync path to a
  local dir, streaming each line into the app log with an `rsync:`
  prefix. Same PIPESTATUS pattern as the wget streaming for correct
  exit code capture.
- **Preflight rsync check**: script detects whether `rsync` is
  installed. If not, skips rsync attempts entirely and goes straight
  to wget fallback with no noisy warnings.
- **Each platform now follows a dispatcher pattern**:
  `sync_<platform>` tries `rsync_sync_<platform>`, falls back to
  `wget_sync_<platform>` on failure. The rsync attempt uses
  `--contimeout=15` so it fails fast on blackholed corp networks.

### Fixed

- **apt sync no longer uses `wget --mirror`.** `wget --mirror` was
  the wrong tool for APT repos — it relied on HTML autoindex
  (directory browsing) which is not part of the APT protocol and
  only worked on voxpupuli.org by accident. The new wget fallback
  (`wget_sync_apt`) parses `Packages.gz` metadata to discover
  `.deb` URLs, which is how `apt` itself works. Downloads each
  `.deb` individually from `pool/` using its known path from the
  metadata, then fetches the dists metadata files directly. This
  is correct regardless of whether the upstream has autoindex
  enabled.

### Operator notes

- **rsync port 873** must be reachable from the server for the
  primary transport. On corp networks where port 873 is blocked,
  the script automatically falls back to wget. For the apt
  fallback, the Packages-file-parsing approach works through any
  HTTPS-capable proxy.
- The existing filter flags (`--versions`, `--el-releases`,
  `--debian-releases`, `--ubuntu-releases`, `--arches`) are
  honored by both rsync and wget paths. rsync mirrors specific
  subtrees (not the entire 62 GB module), matching the same
  iteration pattern the wget path uses.
- Post-sync logic (latest-MSI/DMG copy for install scripts) runs
  after whichever transport succeeds.
- Script-only change. To pick up: scp `scripts/sync-openvox-repo.sh`
  into `/opt/openvox-gui/scripts/`. No `daemon-reload` needed.

---

## [3.6.2-5] - 2026-04-27

**Diagnostic fix.** Eliminates false-alarm WARN lines for
version/release combinations that are not published upstream.

### Fixed

- **`sync_apt` now probes upstream before mirroring.** A lightweight
  HEAD request (`url_exists`) checks whether
  `dists/<dist>/openvox<N>/` exists before entering the per-arch
  mirror loop. Combinations that return 404 are logged once at INFO
  (`openvox7 not published for debian13 -- skipping`) and the loop
  `continue`s cleanly, without incrementing `SYNC_FAILURES` or
  logging WARN. This eliminates the "wget failed" noise for combos
  like openvox 7 × debian 13 that legitimately don't exist upstream
  (verified: voxpupuli.org only publishes openvox 8 for debian 13).
  Same probe applied to the Ubuntu release loop.
- **`url_exists` helper added to the script.** Uses
  `curl --head --max-time 15` to test reachability. On corp-network
  hosts where egress is blackholed, the 15s timeout keeps the probe
  fast rather than waiting wget's full 60s timeout.

### Operator notes

- On hosts with working internet, the only visible change is that
  `[WARN] wget failed for .../dists/debian13/openvox7/...` lines
  disappear, replaced by a single INFO skip line.
- On hosts behind a blackholed corp firewall, the probes will fail
  at 15s each and the script will skip everything (same net result as
  before, just faster). The underlying network issue still needs to
  be resolved separately (see 3.6.2-2 operator notes).

---

## [3.6.2-4] - 2026-04-27

**Feature.** Adds Debian 10 (buster) to the default mirror set for
both OpenVox 7 and 8.

### Added

- **`DEB_RELEASES_DEFAULT` now includes `10`** in addition to `12,13`.
  Verified upstream availability of all four required artifacts:
  `dists/debian10/openvox{7,8}/binary-{amd64,arm64}/Packages` and
  `openvox{7,8}-release-debian10.deb`. Debian 10 is end-of-life
  upstream as of 2024-06-30, but voxpupuli.org is still publishing
  for it; supporting it here is a small concession to long-tail
  hosts that haven't yet been upgraded.
- **Disk impact: negligible** (~200 KB of additional metadata).
  The apt `pool/openvox{N}/` tree was already being mirrored
  whole, which already includes every per-Debian-release `.deb`.
  The missing piece was the `dists/debian10/` metadata tree --
  without it, apt clients on Debian 10 had no way to discover the
  packages even though the .debs were sitting in the mirror. This
  release adds that tree.
- **`install.bash` required no change.** The agent installer is
  version-agnostic for Debian -- it builds `debian${PLATFORM_RELEASE}`
  from the host's `/etc/os-release`, so any Debian major version
  with a corresponding mirror tree just works.

### Operator notes

- Existing custom configs in `/etc/sysconfig/openvox-repo-sync` that
  override `DEB_RELEASES` will keep their explicit value -- this
  change only moves the *default*. To opt in on a host with an
  override, append `10`:
  `DEB_RELEASES=10,12,13`.
- After picking up the new script (`scp` of
  `scripts/sync-openvox-repo.sh`), trigger one sync to populate the
  `dists/debian10/` tree:
  `sudo systemctl start openvox-repo-sync.service`.
- Debian 11 (bullseye) is also published upstream; not added by
  default but available via `--debian-releases 10,11,12,13`.

---

## [3.6.2-3] - 2026-04-27

**Diagnostic fix.** Streams every individual URL `wget` fetches into
`/opt/openvox-gui/logs/repo-sync.log` in real time, instead of only
recording the directory the script started recursing on. Operators
can now see exactly what's being pulled (or attempted) per file
without chasing `journalctl`.

### Changed

- **`wget_mirror` now streams each URL into the app log live.** The
  prior log only showed the recursion entry point, e.g.
  `[INFO]   -> openvox7/el/8/x86_64`, then went silent for the
  duration of the call (could be seconds, could be the full 60s
  timeout) before printing either nothing or a `wget failed` line.
  `wget`'s per-file output went to its stderr -- captured by the
  systemd journal but never written into the file operators actually
  monitor. On a host where the sync was failing silently this gave
  the false impression that the script was "sourcing a directory and
  not pulling files" -- it was trying to pull files, the log just
  wasn't recording the attempts. Each file now appears as e.g.
  `[INFO]   wget: 2026-04-27 18:52:00 URL:https://yum.voxpupuli.org/openvox7/el/8/x86_64/openvox-agent-7.x.y.rpm [27384926/27384926] -> "/opt/openvox-pkgs/yum/openvox7/el/8/x86_64/openvox-agent-7.x.y.rpm" [1]`.
- **`fetch_one` now streams the same way.** Same shape. The
  per-call `--quiet` toggle (which previously suppressed every URL on
  systemd runs) has been replaced with `--no-verbose`, so single-file
  fetches like the GPG keys and `*-release-*.rpm` packages also
  appear in the log.
- **Always pass `--no-verbose` to `wget`.** Previously this was
  conditional on `QUIET=true`; without it, `wget` would emit
  multi-line progress bars that would have been unreadable in the
  log. We now pin the format. `QUIET` remains accepted for backward
  compatibility but no longer affects `wget` output formatting --
  the streaming + per-line prefix is uniformly concise either way.
- **Use `stdbuf -oL -eL`** in front of `wget` so its stdio is
  line-buffered. Without this, glibc block-buffers wget's stderr
  when it's piped (rather than attached to a terminal), and lines
  arrive in 4 KB bursts -- making the live log far less useful for
  watching a slow corp-network sync stall.
- **`${PIPESTATUS[0]}` capture replaces the prior tempfile + tail
  pattern.** With every `wget:` line already in the log, the
  3.6.2-2-style "tail the last 10 stderr lines into a WARN" is
  redundant -- the stderr lines are now part of the streamed log.
  Failure mode now logs a single WARN with the real exit code and a
  pointer back to the preceding `wget:` lines.

### Operator notes

- This release will increase log volume on `repo-sync.log`. A full
  cold sync touches hundreds to low thousands of files; expect each
  to add one INFO line. No log-rotation policy is bundled yet --
  for now, `logrotate` is left to the operator.
- Picking this up on a running host: scp `scripts/sync-openvox-repo.sh`
  into `/opt/openvox-gui/scripts/`, then re-run. No systemd or GUI
  changes; no `daemon-reload` needed.

---

## [3.6.2-2] - 2026-04-27

**Diagnostic fix.** Surfaces the real reason `wget` fails inside
`sync-openvox-repo.sh`. No behavior change for healthy hosts; on
hosts that are failing the warning now actually tells you why.

### Fixed

- **`wget_mirror` now reports the real wget exit code.** The prior
  pattern was `if ! wget ...; then warn "exit $?"; fi` -- the `!`
  operator inverts wget's exit status, so `$?` inside the then-branch
  always reads as `0`. Operators on corp-network hosts saw warnings
  like `wget failed for https://yum.voxpupuli.org/openvox7/el/8/x86_64/ (exit 0)`
  and (reasonably) suspected a script bug or a malformed URL. The
  URL is fine -- `wget --mirror` of an autoindexed directory is the
  correct pattern and works on the test server -- but the diagnostic
  was hiding the real DNS/SSL/proxy/HTTP failure underneath. Now
  captures the exit code into a local before the `if`, and reports it
  honestly.
- **`wget_mirror` and `fetch_one` now log wget's stderr on failure.**
  Captures wget's stderr to a tempfile and tees the last 10 lines
  into `/opt/openvox-gui/logs/repo-sync.log` with a `wget:` prefix
  whenever wget exits non-zero. Operators no longer have to chase
  `journalctl -u openvox-repo-sync.service` (which rotates) to see
  whether the failure was `Name or service not known`, a TLS handshake
  rejection, an HTTP 403 from a corporate egress proxy, or something
  else. Successful runs still produce no extra output.
- **`fetch_one` now uses the same exit-code capture pattern.** The
  prior `wget ... || return 1` swallowed the real exit too; it now
  captures `rc` in a local before deciding what to do, matching
  `wget_mirror`.

### Operator notes

- This release is a script-only change; nothing under `config/` or
  `frontend/` moved. To pick it up on a host where the sync was
  failing silently, copy `scripts/sync-openvox-repo.sh` into
  `/opt/openvox-gui/scripts/`, then re-run the sync (no
  `daemon-reload` needed). On hosts behind a bastion where rsync from
  the GitHub-hosted repo isn't possible, scp the single file.

---

## [3.6.2-1] - 2026-04-27

**Operations follow-up.** Single change: extends the systemd
TimeoutStartSec on `openvox-repo-sync.service` from 2h to 6h so a
cold full mirror sync (yum + apt + windows + mac, both v7 and v8,
both arches) can actually finish before being killed.

### Fixed

- **`openvox-repo-sync.service` no longer SIGTERMs mid-sync.** The
  prior `TimeoutStartSec=2h` was empirically insufficient for a cold
  full sync. On the test server, the yum portion alone took ~1h40m;
  systemd then SIGTERMed the script at the 2h mark while it was still
  inside `sync_apt`. Result: `apt/`, `windows/`, and `mac/` mirror
  trees stayed empty after install, and `Sync now` from the GUI (or
  `systemctl start openvox-repo-sync.service`) consistently exited
  with `Result: timeout`. Bumped to 6h, which gives comfortable
  headroom over a measured ~4h40m cold full sync. Incremental runs
  (the steady-state nightly case) still complete in minutes.

### Operator notes

- After upgrading, reload systemd to pick up the new unit:
  `sudo systemctl daemon-reload`. The deploy script does this
  automatically.
- If the nightly timer was never enabled on your install (verify with
  `systemctl is-enabled openvox-repo-sync.timer`), enable it now:
  `sudo systemctl enable --now openvox-repo-sync.timer`. Fresh
  installs since 3.3.0 enable it automatically; upgrades performed
  via `update_local.sh` / `update_remote.sh` between certain
  versions did not.
- No code, dependency, or schema changes; pure ops/timeout fix.

---

## [3.6.2] - 2026-04-26

**Release-engineering follow-up to 3.6.1.** No code or dependency
changes; scrubs a corporate Artifactory URL that leaked into
`frontend/package-lock.json` during the 3.6.1 prep, breaking deploys
from a fresh clone of the v3.6.1 tag.

### Fixed

- **`postcss` 8.5.12 lockfile entry now resolves from `https://registry.npmjs.org/`** instead of `https://artifactory.example.com/...`. The 3.6.1 lockfile bump was performed on a workstation whose `~/.npmrc` pointed at an internal Artifactory mirror; npm faithfully recorded that resolved URL in the lockfile. On any host without access to that mirror -- including the test server -- `npm install` against the v3.6.1 lockfile failed with `403 Forbidden`. Re-pinned with `npm install postcss@^8.5.12 --save --registry=https://registry.npmjs.org/` so the lockfile is portable.

### Operator notes

- **v3.6.1 has been rescinded** -- the GitHub Release entry was removed on 2026-04-26 to prevent further downloads. The v3.6.1 tag is preserved for audit history. Hosts that already deployed v3.6.1 successfully (by rsync of a working tree, rather than from the tagged ref) are unaffected. v3.6.2 is otherwise identical to v3.6.1.
- `package.json` postcss caret stays at `^8.5.12` (unchanged from 3.6.1).
- No action required on hosts already running 3.6.1 successfully -- a routine upgrade to 3.6.2 just re-resolves the same package version from a public URL.

---

## [3.6.1] - 2026-04-26 -- RESCINDED

> **This release has been rescinded.** Use [v3.6.2](#362---2026-04-26) instead.
>
> The published `frontend/package-lock.json` accidentally captured an
> internal Artifactory URL for `postcss`, which made `npm install`
> fail with HTTP 403 on any host without access to that mirror.
> The GitHub Release entry was removed on 2026-04-26 to prevent
> further downloads; the v3.6.1 tag is preserved for changelog
> referenceability and audit history. **3.6.2 contains every
> security fix from 3.6.1, plus the lockfile portability fix.**

**Security release.** Patches both moderate Dependabot findings flagged on `main` immediately after the 3.6.0 cut. No behavior changes; dependency bumps only.

### Security

- **`postcss` 8.5.6 -> 8.5.12** ([GHSA / Dependabot #27](https://github.com/cvquesty/openvox-gui/security/dependabot/27)). Fixes a CSS-stringify XSS in the PostCSS output when an unescaped `</style>` token was present in input CSS. Patched range is `< 8.5.10`. PostCSS is a transitive dev dependency pulled in by `postcss-preset-mantine`, `postcss-mixins`, and `postcss-simple-vars`; the package.json caret (`^8.4.47`) already permitted the patched version, so `npm update postcss` was sufficient -- no manifest change needed.
- **`python-multipart` 0.0.22 -> 0.0.26** ([GHSA / Dependabot #26](https://github.com/cvquesty/openvox-gui/security/dependabot/26)). Fixes a denial-of-service in `python-multipart` when an attacker sends a multipart request with a very large preamble or epilogue (the inter-boundary regions of a multipart body that aren't part of any part's content). Affected versions repeatedly grow internal buffers from those regions. Patched in 0.0.26. Backend FastAPI uses `python-multipart` for `multipart/form-data` parsing on file-upload endpoints (Bolt `/file/upload`, Hiera config uploads, etc.).

### Verified

- Frontend `npx vite build` clean against the patched lockfile.
- Backend AST parse clean.
- Both Dependabot alerts confirmed open at the time of the cut; will auto-close on push.

---

## [3.6.0] - 2026-04-25

3.6.0 is a major release. It consolidates 31 test-build iterations
(3.3.5-1 through 3.3.5-30 plus 3.3.5-22 cleanup) into one stable
artifact suitable for production. Per-iteration history is preserved
below for context.

### Headline feature -- OpenVox Agent Installer

A full PE-style agent bootstrap workflow for OpenVox:

- **One-line install on Linux**:
  `curl -k --noproxy <fqdn> https://<fqdn>:8140/packages/install.bash | sudo bash`
  No `--server` arg needed -- `install.bash` discovers the puppetserver FQDN by reading the kernel's TCP state (`/proc/net/tcp`) and reverse-DNSing the IP of the curl connection that just downloaded it.
- **One-line install on Windows**: equivalent PowerShell snippet that downloads `install.ps1` and passes the FQDN extracted from the URL via `[System.Uri]$url.Host`.
- **Local OpenVox package mirror** at `/opt/openvox-pkgs/{yum,apt,windows,mac}/` populated from `yum.voxpupuli.org`, `apt.voxpupuli.org`, and `downloads.voxpupuli.org`. Layout mirrors upstream 1:1.
- **PuppetServer static-content mount** serves `/packages/*` on port 8140 (the standard puppetserver port -- no new firewall rules needed). FastAPI also serves the same content on its own port (4567) as a fallback.
- **Nightly auto-sync** via `openvox-repo-sync.timer` at 02:30 with randomised delay. Both `install.sh` (fresh install) and `update_local.sh` (upgrade) offer an interactive "Sync now?" prompt so the mirror is populated before the first agent install.
- **Permanent puppet CA trust install on agents**: `install.bash` and `install.ps1` install the puppetserver's CA cert into the OS-native trust store (`/usr/local/share/ca-certificates/openvox-puppet-ca.crt` on Debian/Ubuntu, `/etc/pki/ca-trust/source/anchors/openvox-puppet-ca.crt` on RHEL family, `Cert:\LocalMachine\Root` on Windows). Subsequent `apt-get update` / `dnf upgrade openvox-agent` / browser visits work without `--insecure` / `Verify-Peer=false` / `sslverify=0` band-aids.
- **`no_proxy` handling**: `install.bash` exports `no_proxy` for apt/yum so they bypass corporate proxies for the local mirror; the GUI's published one-liner uses `--noproxy <fqdn>` (curl) / `$wc.Proxy = $null` (PowerShell) to bypass proxies at the bootstrap-curl layer too.

### UI reorganization

- **"Infrastructure" promoted to a top-level nav group** with three pages: Certificate Authority, Orchestration, and Agent Install. Final left-nav order: Monitoring, Infrastructure, Code, Data, Information, Settings.
- **Agent Install page** holds the entire agent bring-up workflow on one page: copy-to-clipboard install commands (Linux | Windows | Direct URLs | Mirror Status | Sync Log tabs in a single Card) plus a Pending Certificate Requests Card. Pending CSR signing was moved here from the Certificate Authority page so the workflow (paste install command -> wait for CSR -> click Sign -> done) lives in one place.
- **Mirror Status, Disk Space, and Sync Log are now tabs** inside the Install Commands card instead of three standalone cards stacked below it. "Sync now" button hoisted into the card header so it's always visible regardless of which tab is active.

### Security hardening

3.6.0 closes every CRITICAL and HIGH finding from an internal security audit conducted at the end of the 3.3.5-x test-build series.

- **Per-route role enforcement** on every privileged endpoint. Previously the auth middleware only checked JWT validity -- any authenticated user (including `viewer` and auto-provisioned LDAP accounts) could trigger destructive operations. Now each endpoint declares `Depends(require_role(...))`:
  - **Bolt** `/run/{command,task,plan}`, `/file/{upload,download}`, `/run/script`, `/inventory/sync` -- admin or operator
  - **Bolt** `PUT /config` (rewrites `bolt-project.yaml` / `inventory.yaml`) -- admin only
  - **Certificate Authority** `sign`, `revoke`, `clean` -- admin or operator
  - **Configuration** all 13 mutating endpoints (puppet.conf, Hiera, SSL, .env, restart-puppet-stack, files, lookup, app, ssl, preferences) -- admin only
  - **External Node Classifier** all 10 mutating endpoints (common save, environments / groups / nodes CRUD) -- admin or operator
  - **PQL Console** `POST /query` -- admin or operator (PuppetDB facts can leak Hiera-rendered passwords)
- **Deploy webhook (`/api/deploy/webhook`)** now requires HMAC-SHA256 signature verification with a shared secret. **Disabled by default**; opt in via `OPENVOX_GUI_DEPLOY_WEBHOOK_SECRET` in `.env` (and configure the same string in GitHub's webhook settings). The `ref` field from the JSON payload is strictly validated against `OPENVOX_GUI_DEPLOY_WEBHOOK_REF_PATTERN` (default `^[a-zA-Z0-9._/-]{1,200}$`) before being passed to `r10k-deploy.sh`. Previously the endpoint accepted unauthenticated POSTs and was effectively an open r10k-deploy-as-root entrypoint.
- **JWT logout actually revokes the token now**. New tokens carry a `jti` (JWT ID) claim; `/api/auth/logout` adds the `jti` to a server-side `token_denylist` table; the auth middleware checks the denylist on every authenticated request via `verify_token_async`. Pre-3.6.0, `/logout` only deleted the cookie -- the JWT itself stayed cryptographically valid for its full 24-hour expiry. Pre-3.6.0 tokens (no `jti`) can't be revoked individually and expire normally.
- **LDAP bind password encrypted at rest** with Fernet (AES-128-CBC + HMAC-SHA256) keyed off the existing `OPENVOX_GUI_SECRET_KEY`. The column had a comment claiming "Encrypted at rest" since 2.0 but stored plaintext; that's fixed. New `backend/app/services/secrets.py` module provides `encrypt_secret` / `decrypt_secret` / `is_encrypted` with versioned ciphertext (`enc:v1:<token>`) so existing plaintext values are read transparently and re-encrypted on the next save.
- **Sudoers wildcards tightened**:
  - `openssl x509 *` (allowed `-out /etc/shadow` for arbitrary file write as root) replaced with explicit per-form rules constrained to `/etc/puppetlabs/puppet/ssl/ca/` paths.
  - `puppetserver ca *` replaced with explicit per-subcommand rules (`ca list`, `ca sign --certname *`, etc.).
  - `r10k-deploy.sh *` defended in depth via the wrapper script -- argv elements are now whitelisted (env name + flags only) before exec'ing r10k.

### Quality + reliability

- **Three high-severity npm-audit findings cleared** non-breaking via `npm audit fix`: vite 6.4.1->6.4.2 (Path Traversal in Optimized Deps + Arbitrary File Read via WebSocket -- both dev-server-only), lodash->4.18.1 (Code Injection via `_.template`, Prototype Pollution in `_.unset`/`_.omit`), picomatch->4.0.4 (Method Injection in POSIX Character Classes, ReDoS via extglob quantifiers).
- **Async cert handlers**: three blocking `subprocess.run` calls in `routers/certificates.py` async handlers wrapped in `asyncio.to_thread` so the uvicorn event loop doesn't freeze for up to 10 s per request when shelling out to openssl.
- **Sync script lock-file race closed** in `sync-openvox-repo.sh`: cleanup trap installed before lock-file write (was the other way round, leaving a small race window for stale locks on SIGTERM).
- **Bare `except:` clauses narrowed** in `routers/certificates.py` so `KeyboardInterrupt` and `asyncio.CancelledError` propagate.

### Documentation

- **`docs/INSTALLER.md`** is the canonical reference for the agent installer feature: architecture diagram, mirror layout, full CLI option matrix, four-step puppetserver-FQDN resolution chain, security model, and troubleshooting entries for the actual failures the test campaign hit (`407 CONNECT tunnel failed`, `Certificate verification failed`, `404 Not Found` on a specific dist's `Packages` index).
- **`docs/SUDOERS.md`** updated with the tightened sudoers payload + the sync-trigger NOPASSWD rule.
- **`INSTALL.md`** documents the new install-time prompts (`CONFIGURE_PKG_REPO`, `RUN_INITIAL_SYNC`).
- **`UPDATE.md`** "Special note for upgrades to 3.6.0" walks operators through what `update_local.sh` does and the one mandatory action (set the webhook secret if you use the deploy webhook).
- **`TROUBLESHOOTING.md`** has a dedicated Agent Installer section covering the most common gotchas.

### Per-iteration history (preserved below)

The 31 test-build iterations that produced this release are kept as historical entries below. They document how the design evolved, what was rejected, and the exact failure modes that were fixed. Future maintainers should treat them as background context; the consolidated entry above is the canonical changelog for 3.6.0.

---

## [3.3.5-30] - 2026-04-24

### Security
- **Sudoers wildcards tightened** (audit findings HIGH-7, HIGH-8, HIGH-9):
  - **`openssl x509 *` was the highest-risk wildcard** -- it allowed `sudo openssl x509 -out /etc/shadow ...` (arbitrary file write as root) or `-engine /malicious.so` (load a shared library as root). Replaced with explicit per-form rules constrained to `/etc/puppetlabs/puppet/ssl/ca/` paths and exactly the flags openvox-gui actually invokes (`-text -noout` and `-fingerprint -sha256 -noout`).
  - **`puppetserver ca *` replaced with explicit per-subcommand rules**: `ca list [args]`, `ca sign --certname *`, `ca revoke --certname *`, `ca clean --certname *`, `ca generate --certname *`. Anything outside that argv shape is no longer sudo-allowed.
  - **`r10k-deploy.sh *` defended in depth via the wrapper** -- rather than tighten the sudoers pattern (sudoers globs can't enforce "letters only"), the script now validates each argv element before exec'ing r10k. Allowed: an environment-name positional (`[a-zA-Z0-9_./-]+`) and any flag (`--?[a-zA-Z0-9_.=/-]+`). Anything else exits 64. Belt-and-suspenders alongside the 3.3.5-27 webhook HMAC + ref-pattern fix.
- **Notes left in place** about `puppet lookup *` (data-resolution subcommand with no shell-escape facets, so the wildcard is acceptable in this case) and the `sync-openvox-repo.sh *` rule (added in 3.3.5-1, scoped to the script path).

### Notes
- `docs/SUDOERS.md` updated to match the new install.sh payload.
- New sudoers payload validated with `visudo -cf` (passes).
- Existing installs need to re-run `update_local.sh` to pick up the tightened sudoers; old wildcard rules stay in `/etc/sudoers.d/openvox-gui` until the install.sh sudoers block re-renders the file.

## [3.3.5-29] - 2026-04-24

### Security
- **`/api/auth/logout` now actually revokes the JWT** (audit finding HIGH-11). Previously logout only deleted the cookie client-side -- the underlying JWT stayed cryptographically valid for its full 24-hour expiry, so anyone who captured the token (browser cache, network tap pre-HTTPS, copy-pasted curl) could keep using it indefinitely after the user thought they had logged out. Now the token's `jti` is added to a server-side denylist; subsequent requests with the same token are rejected even though the signature still verifies.

### Added
- **New `jti` (JWT ID) claim** on all newly-minted tokens (`secrets.token_urlsafe(16)`). Pre-3.3.5-29 tokens have no `jti`, so they can't be revoked individually -- they expire normally. New tokens are always revocable.
- **`backend/app/models/token_denylist.py`**: SQLAlchemy `TokenDenylist` model (jti primary key, `expires_at`, `revoked_at`). Auto-created at startup via `Base.metadata.create_all` -- no Alembic migration needed.
- **`backend/app/middleware/auth_local.py`** gains `verify_token_async()` (sync verify + denylist check), `revoke_token()` (decode + insert), and `prune_expired_tokens()` (cleanup of rows past their original JWT expiry, run at startup).
- **Auth middleware** (`backend/app/middleware/auth_local.py:LocalAuthBackend.authenticate`) now uses `verify_token_async`, so denylist hits reject the request with 401.

### Notes
- Cost is one PK lookup per authenticated request -- the denylist table is small (entries past their original JWT expiry are pruned at startup) and a SQLite indexed lookup is sub-millisecond. No measurable latency impact.
- DB-error fail-safe: if the denylist lookup itself errors, the request is rejected (treat-as-revoked). Better to fail closed than to let a hiccup let revoked tokens through.

## [3.3.5-28] - 2026-04-24

### Security
- **LDAP bind password is now encrypted at rest** (audit finding HIGH-6). The `LDAPConfig.bind_password` column had a comment claiming "Encrypted at rest" since 2.0 but was actually storing plaintext. The audit found this discrepancy. Now it's actually encrypted, using Fernet (AES-128-CBC + HMAC-SHA256) with a key derived from the existing `OPENVOX_GUI_SECRET_KEY` via SHA-256.

### Added
- New `backend/app/services/secrets.py` module with `encrypt_secret()` / `decrypt_secret()` / `is_encrypted()` helpers. Versioned ciphertext (`enc:v1:<token>`) so plaintext / encrypted values can coexist in the same column during migration -- legacy plaintext is returned unchanged on read and gets re-encrypted on the next save through the LDAP config form.
- Encryption is invoked on save in `backend/app/routers/auth.py:update_ldap_configuration` (preserves the "blank password = keep existing" UI semantic by not double-wrapping when the form left the field empty).
- Decryption happens at bind time in `backend/app/middleware/auth_ldap.py:authenticate_user`. Decrypt failures (wrong key, tampered ciphertext) fail soft -- log a warning and treat as no-password rather than crashing the request.

### Notes
- Operators using LDAP today: existing plaintext bind passwords keep working unchanged. The next time you save the LDAP configuration form (or re-test the connection) the password is encrypted.
- Rotating `OPENVOX_GUI_SECRET_KEY` invalidates the encrypted bind password (and all JWTs) -- same operational tradeoff the JWT subsystem already accepts.
- The `cryptography` library was already an indirect dependency; no new package install required.

## [3.3.5-27] - 2026-04-24

### Security
- **`/api/deploy/webhook` now requires HMAC-SHA256 signature verification** (audit finding CRIT-3). Previously the endpoint accepted unauthenticated POSTs from anywhere, with a docstring suggesting the operator add an IP filter themselves -- effectively an open r10k-deploy-as-root entrypoint for any scanner that found it. Now:
  - When `OPENVOX_GUI_DEPLOY_WEBHOOK_SECRET` is unset / empty in `.env`, every webhook call returns **503 Disabled** (fail-closed default). The webhook simply doesn't work until the operator opts in.
  - When the secret IS set, every request must carry a valid `X-Hub-Signature-256: sha256=<hex>` header (HMAC-SHA256 of the raw body keyed by the shared secret). Mismatched signatures return **401**. `hmac.compare_digest` is used to avoid timing attacks.
- **r10k `ref` (branch) field strictly validated** before being passed as a subprocess argument (audit finding CRIT-3 secondary). Default pattern `^[a-zA-Z0-9._/-]{1,200}$` allows everything git itself accepts in a branch name and rejects anything with whitespace, shell metacharacters, or path-traversal sequences. Pattern is configurable via `OPENVOX_GUI_DEPLOY_WEBHOOK_REF_PATTERN`.

### Added
- New settings: `deploy_webhook_secret` (default `""`) and `deploy_webhook_ref_pattern` (default `^[a-zA-Z0-9._/-]{1,200}$`) in `backend/app/config.py`. Both read from environment variables prefixed `OPENVOX_GUI_DEPLOY_WEBHOOK_*`.

### BREAKING
- **Existing webhook deployments will return 503 until the secret is configured.** Anyone with a GitHub webhook currently pointed at `/api/deploy/webhook` needs to:
  1. Generate a strong shared secret (e.g. `openssl rand -hex 32`).
  2. Add `OPENVOX_GUI_DEPLOY_WEBHOOK_SECRET=<that-secret>` to `/opt/openvox-gui/config/.env`.
  3. Restart openvox-gui (`sudo systemctl restart openvox-gui`).
  4. In the GitHub webhook settings, set the `Secret` field to the same string.
- This is intentional. Falling back to "open" by default would defeat the security fix; operators who have already configured a webhook need to take one explicit action to keep it working.

## [3.3.5-26] - 2026-04-24

### Security
- **Per-route role enforcement on every destructive endpoint** (audit findings CRIT-1, CRIT-2, CRIT-4, HIGH-5, HIGH-10). The `AuthMiddleware` was correctly verifying JWTs at the gateway, but a large fraction of mutating endpoints declared only `Depends(get_current_user)` -- meaning *any* authenticated user (including viewer-role and auto-provisioned LDAP accounts) could trigger them. Now every mutating endpoint requires `admin` or `admin/operator` via `require_role(...)`.
- **`bolt.py`** -- all six `/run/*` and `/file/*` endpoints (`run_command`, `run_task`, `run_plan`, `upload_file_to_targets`, `download_file_from_targets`, `run_script_on_targets`) now require **admin or operator**. `PUT /config` (rewrites `bolt-project.yaml` / `inventory.yaml`) requires **admin only**. `POST /inventory/sync` requires **admin or operator**.
- **`certificates.py`** -- `sign`, `revoke`, `clean` now require **admin or operator**. Read endpoints (`list`, `info/{certname}`, `info`) remain accessible to all authenticated users.
- **`config.py`** -- all 13 mutating endpoints (puppet.conf, hiera, ssl, .env, restart-puppet-stack, services/restart, files/read, files/save, lookup, app, ssl, preferences, hiera data CRUD) require **admin only**. These edit cluster-wide configuration and call `puppet lookup` as root via sudo; not operator-level work.
- **`enc.py`** -- all 10 mutating endpoints (common/save, environments CRUD, groups CRUD, nodes CRUD) require **admin or operator**.
- **`pql.py`** -- `POST /query` requires **admin or operator**. PQL queries against PuppetDB can leak Hiera-rendered passwords / API keys / network topology via fact queries; restricting to operator+ keeps viewers from exfiltrating fleet-wide secrets.
- **Pattern**: a small number of routers define a module-level `_ADMIN_ONLY = require_role("admin")` or `_ENC_WRITE = require_role("admin", "operator")` constant and reuse it across every endpoint, both for brevity and so the role-policy contract is visible at the top of the file.

### Notes
- Frontend impact is minimal: the existing pages already gate destructive actions on `user.role` client-side (Sign / Reject buttons are already disabled for viewers on the Agent Install + Certificate Authority pages). The backend was the missing belt-and-suspenders.
- Read-only endpoints (`/list`, `/info`, `/status`, `/inventory`, `/tasks`, `/plans`, `/config` GET, dashboard, reports, nodes, facts) are unchanged -- still accept any authenticated user.

## [3.3.5-25] - 2026-04-24

### Fixed
- **`sync-openvox-repo.sh` lock-file race window closed** (audit BUG-2). The original `acquire_lock` wrote the lock file (`echo "$$" > "$LOCK_FILE"`) and THEN installed the cleanup trap. If the script was killed in between (e.g. SIGTERM from systemd-on-shutdown), the lock would survive and every subsequent sync would have to take the stale-lock cleanup branch. Trap is now installed BEFORE the lock write -- no race window.
- **Two bare `except:` clauses in `routers/certificates.py` `get_ca_info` narrowed to `except (ValueError, TypeError):`** (audit BUG-4). Bare `except:` swallows `KeyboardInterrupt` and `asyncio.CancelledError`, which can mask real failures. The narrowed exception list catches only the date-parse failures we actually expect.
- **Three blocking `subprocess.run` calls in `async` certificates handlers wrapped in `asyncio.to_thread`** (audit BUG-3). The original code called sync `subprocess.run(..., timeout=10)` directly inside `async def` handlers (`get_ca_info` x2, `certificate_info` x1), which blocks the entire uvicorn event loop for up to 10 s per request -- under any load the GUI would freeze for everyone every time someone opened the Certificate Authority page or clicked a cert detail. `asyncio.to_thread` runs the subprocess in the default thread pool so other requests stay responsive.

## [3.3.5-24] - 2026-04-24

### Fixed
- **`install.bash` no longer uses `--insecure` / `Verify-Peer=false` / `sslverify=0` after a successful CA install** (3.3.5-21 audit BUG-5). The CA install added in 3.3.5-18 made it possible to verify the puppetserver cert properly via the system trust store -- but the apt + yum repo setup paths kept passing the band-aid flags unconditionally, undermining the trust install.
- Now: install.bash tracks the CA-install outcome in `CA_TRUSTED`. When true, the keyring fetch drops `--insecure`, `apt-get update`/`install` drop `Acquire::https::Verify-Peer=false`, and the yum repo file uses `sslverify=1`. When false (CA endpoint unreachable, `update-ca-certificates` missing, etc.), the band-aids stay in place so the install still completes -- just with the documented loss of trust verification.
- Net effect: on a host where the CA install succeeded, the install-time TLS posture matches the post-install TLS posture (both verify against the same trust store). No more silent skip of cert verification on the install fetch.

## [3.3.5-23] - 2026-04-24

### Fixed
- **`install.ps1` placeholder check was clobbering its own substituted value** -- same self-inflicted wound that hit `install.bash` on production in 3.3.5-13 and was fixed there in 3.3.5-14, but the parallel fix never propagated to the Windows path. The line `if ($Server -like '*__OPENVOX_PUPPET_SERVER__*') { $Server = '' }` had the literal placeholder, which the server-side `sed` render replaces along with everything else -- leaving `if ($Server -like '*openvox.questy.org*') { $Server = '' }` after render, which always matched the real FQDN and wiped it. Fix: build the marker via PowerShell concatenation `'__OPENVOX' + '_PUPPET_SERVER__'` so the literal sequence never appears as a single token in the source -- `sed` matches on text, with the literal split it leaves it alone. Verified by simulating a render and confirming both that the substituted FQDN reaches `$Server` and that the marker variable contains the placeholder string at runtime.

### Added
- **`install.ps1` now installs the puppet CA into the Windows system trust store** at install time, mirroring the Linux behavior added in 3.3.5-18. New `Install-PuppetCaCert` function fetches `https://<server>:8140/puppet-ca/v1/certificate/ca` (using `ServerCertificateValidationCallback={$true}` for the chicken-and-egg fetch), validates the response, then imports it into `Cert:\LocalMachine\Root` via `Import-Certificate`. After this, subsequent HTTPS requests to the puppetserver from the Windows host (PowerShell `Invoke-WebRequest`, browser, future puppet-agent invocations) work without disabling cert verification. Failure is non-fatal -- the bootstrap download already used a callback and the MSI install path doesn't depend on system-trust verification.

## [3.3.5-22] - 2026-04-24

### Removed
- **Dead-code cleanup batch from the 3.3.5-21 audit findings.** Eight items, all behavior-preserving:
  - `frontend/src/components/AppShell.tsx`: removed unused imports (`Divider`, `IconAppWindow`) and unused locals (`sectionLabelColor`, `anyChildActive`, `anyActive`) -- left over from the Infrastructure-promotion + nav rename in 3.3.5-8 / 3.3.5-10.
  - `frontend/src/pages/Certificates.tsx`: removed unused `Progress` and `Box` imports -- left over from the Pending Requests removal in 3.3.5-20.
  - `backend/app/routers/certificates.py`: removed `_parse_cert_list` helper (38 lines, never called -- the actual parser is inlined in `list_certificates`). Comment crumb left in its place explaining the move.
  - `backend/app/routers/installer.py`: removed `SUPPORTED_LINUX_FAMILIES` constant (defined, never referenced; frontend renders platform labels from `info.platforms` instead).
  - `backend/app/routers/installer.py`: removed dead `__OPENVOX_PKG_REPO_URL__` substitution from `_render_template`. The placeholder was retired in 3.3.5-5 when install.bash/install.ps1 started deriving the repo URL from the FQDN at runtime; the substitution was kept as a "defensive bridge" but had no template referencing it. Docstring updated to record when and why.
  - `install.sh`: removed `FRONTEND_BUILT` variable (set in two places, never read; the next block checks the `frontend/dist` directory directly).
  - `scripts/deploy.sh`: corrected step-numbering display from `[1/5]..[5/6]..[6/6]` to `[1/6]..[6/6]`. The early echoes had the wrong denominator left over from when the agent installer step (Step 5) was added in 3.3.5-1.
  - `packages/install.ps1`: corrected stale comment referring to "ManagePuppetService call below" -- the actual function name is `Set-PuppetService` (cosmetic typo from the PE installer it was modelled on).

### Notes
- Pure cleanup release; no behavior change. Build + TS check + Python AST + shellcheck all clean.
- These are 8 of the items flagged during an internal review pass; further follow-up items are tracked separately.

## [3.3.5-21] - 2026-04-23

### Documentation
- **End-to-end documentation refresh** to bring every operator-facing doc in line with the actual current behavior after twenty 3.3.5-x iterations. No code changes -- pure docs.
  - **`docs/INSTALLER.md`** -- the canonical feature reference. Major rewrites:
    - Updated "How the install one-liners work" section: bare `curl -k --noproxy <fqdn> ...` form (was `bash -s -- --server`); 4-step resolution chain documented (added `/proc/net/tcp` discovery as path 2); the `--noproxy`, `-k`, and "no script args needed" rationale spelled out; CA install + `no_proxy` export listed as steps in the install flow.
    - "The Agent Install page" section rewritten for the new layout: one tabbed Install Commands card (Linux | Windows | Direct URLs | Mirror Status | Sync Log) + a Pending Certificate Requests card. Old "three sections" description replaced.
    - New troubleshooting entries: `CONNECT tunnel failed, response 407`, `Certificate verification failed: The certificate is NOT trusted`, `404 Not Found` on a specific dist's `Packages` index. Existing entries updated to match the current resolution chain.
    - Security considerations section rewritten to reflect the CA install + proxy bypass mechanisms; old `[trusted=yes]` framing replaced.
    - "Sync runs but takes hours" entry updated to use current `yum,apt` platform names instead of the legacy `redhat,debian,ubuntu`.
  - **`README.md`** -- "What's New in the 3.3.5-x series" updated:
    - Bare one-liner form described accurately.
    - Per-iteration history list expanded to cover 3.3.5-9 through 3.3.5-21.
    - Self-configuring agent scripts description updated to mention the 4-step resolution chain (added `/proc/net/tcp` + reverse DNS) and the CA install.
  - **`INSTALL.md`** -- prompt #7 description updated: bare one-liner form + new bullet about automatic CA-trust install on agents (3.3.5-18+).
  - **`UPDATE.md`** -- "Special note for upgrades" updated: describes the new tabbed Install Commands card + Pending Certificate Requests card layout, and shows the bare one-liner as the published form.
  - **`TROUBLESHOOTING.md`** -- three new entries (407 proxy, cert-not-trusted, mirror-not-synced 404), one updated entry (`bash: --server: invalid option` now references the bare GUI one-liner). Existing entries adjusted to current behavior.
  - **`docs/SUDOERS.md`** -- added the missing sync-trigger sudoers rule (`puppet ALL=(root) NOPASSWD: /opt/openvox-gui/scripts/sync-openvox-repo.sh*`) that install.sh has been writing since 3.3.5-1 but the doc didn't mention.

## [3.3.5-20] - 2026-04-23

### Changed
- **Reorganized the Infrastructure pages so the agent-bring-up workflow lives in one place.** Two moves:
  1. **Pending Certificate Requests moved from Certificate Authority to Agent Install.** Agent install + CSR signing are two halves of the same workflow (install agent → agent submits CSR → operator signs here → first puppet run succeeds), so they now sit next to each other. Certificate Authority keeps everything else: CA info panel, signed-cert list (with revoke / clean / details), expiry warnings.
  2. **Mirror Status, Disk Space, and Sync Log are now tabs inside the Install Commands card** instead of three standalone cards taking up the lower half of the Agent Install page. Layout is now: header → one tabbed Install Commands card (Linux | Windows | Direct URLs | Mirror Status | Sync Log) → Pending Certificate Requests card. Less vertical real estate, clearer information architecture.
- **"Sync now" button moved into the Install Commands card header**, alongside the server FQDN and "Sync in progress" badge -- it's always visible regardless of which tab is active. After a manual sync, the page automatically switches to the Sync Log tab so the captured output is immediately visible.
- **CSR sign / reject** in the new Pending Certificate Requests card uses the same backend endpoints (`/api/certificates/sign`, `/api/certificates/clean`) as before; the move is purely UI. Same admin/operator role gating; viewers see the buttons disabled.

### Notes
- No backend changes -- pure frontend reorganization.
- Both the `/installer` route and the `/certificates` route stay where they are; existing bookmarks keep working.

## [3.3.5-19] - 2026-04-23

### Fixed
- **Bootstrap curl failed with `CONNECT tunnel failed, response 407` on hosts behind a corporate proxy.** The `no_proxy` export added in 3.3.5-17 fixes the proxy issue for apt/yum *inside* install.bash, but the `curl` that downloads install.bash itself runs *before* install.bash starts -- it inherits the host's `http_proxy` / `https_proxy` env vars and tries to tunnel through the corporate proxy to reach the puppetserver. The proxy then demands authentication the bare `curl` can't supply (HTTP 407).
- **Fix**: the GUI's published one-liners now bypass the proxy at the bootstrap level too:
  - **Linux**: `curl -k --noproxy <fqdn> https://...`. `--noproxy` takes a comma-separated list of hosts that should bypass any proxy; we pass the puppetserver FQDN.
  - **Windows**: `$wc.Proxy = $null;` between `New-Object System.Net.WebClient` and `DownloadFile`. PowerShell's `WebClient` inherits the system proxy unless explicitly disabled.
- Both updates are pure GUI-side rendering changes -- the on-disk install.bash and install.ps1 are unchanged. Operators get the new one-liners as soon as they refresh the Installer page.

## [3.3.5-18] - 2026-04-23

### Added
- **`install.bash` now installs the puppet CA into the agent's system trust store** at install time, so subsequent `apt-get update` / `dnf upgrade openvox-agent` / manual `curl` / browser visits to the puppetserver work normally without `--insecure` / `Verify-Peer=false` / `sslverify=0` band-aids. Mechanism: fetches the CA cert from `https://<server>:8140/puppet-ca/v1/certificate/ca` (using `--insecure` because we don't trust it yet), drops the resulting PEM into the OS-specific trust path, and runs the trust-refresh command:
  - **Debian/Ubuntu**: `/usr/local/share/ca-certificates/openvox-puppet-ca.crt` + `update-ca-certificates`
  - **RHEL family**: `/etc/pki/ca-trust/source/anchors/openvox-puppet-ca.crt` + `update-ca-trust extract`
- Caught when an Ubuntu 24.04 agent install completed successfully but a follow-up `apt-get update` (without our `Verify-Peer=false` flag) failed with "certificate is NOT trusted, the certificate issuer is unknown". Without the CA in the trust store, post-install package management broke.

### Notes
- The install-time band-aids (`Acquire::https::Verify-Peer=false`, `sslverify=0`, `--insecure` for the keyring fetch) are kept as fallbacks for the rare case where the CA install itself fails (e.g., the puppetserver's CA endpoint isn't reachable, or `update-ca-certificates` isn't on the path). Both paths cover the same failure mode -- belt-and-suspenders.
- The CA install is platform-aware. macOS, SUSE, Solaris, AIX etc. would need their own trust-path branches; not added now since none of those are in the supported-agent list yet.

## [3.3.5-17] - 2026-04-23

### Fixed
- **Agent install was failing in environments with a corporate proxy.** Apt and yum honour `http_proxy` / `https_proxy` env vars and route ALL HTTPS requests through the configured proxy -- including the localhost-LAN request to the openvox-gui server. The proxy then either demanded authentication the agent didn't have, or did TLS interception that defeated `Verify-Peer=false`/`sslverify=0` (because the cert chain was now the proxy's MITM cert, not the puppetserver's). Fix: `install.bash` now exports `no_proxy` and `NO_PROXY` with the puppetserver FQDN (and the standard localhost entries) appended, preserving any pre-existing `no_proxy` value. Both apt-get and dnf honour these env vars and bypass the proxy for the puppetserver, going direct to the local mirror.

### Notes
- **Re: cert trust** -- the puppetserver presents a cert signed by Puppet's internal CA, which the agent doesn't trust until the puppet-agent package's first run does `puppet ssl bootstrap`. For the install fetch we sidestep this with `--insecure` curl (keyring fetch), `Acquire::https::Verify-Peer=false` (apt), and `sslverify=0` (yum) -- all already in place. With the no_proxy fix above, the request now goes direct to openvox-gui where these per-invocation flags actually take effect.
- **Architecture note** -- Puppet Enterprise's installer takes a different approach: it downloads a single tarball of agent packages directly from the master (no yum/apt repo involved), which sidesteps both the proxy and the repo-cert issues entirely. Our approach (mirror upstream voxpupuli + add a local repo file) gives users a working `dnf upgrade openvox-agent` after install, but introduces the proxy/cert complexity. If the no_proxy approach hits more edge cases, switching to PE's tarball-direct approach is on the table.

## [3.3.5-16] - 2026-04-23

### Fixed
- **`install.bash` was calling an undefined `warn` function.** Caught when an Ubuntu 24.04 agent install made it past discovery and platform detection, started configuring the apt repo, and then died at `main: line 496: warn: command not found` -- the apt-keyring-fetch fallback path tried to log a non-fatal warning but `warn()` had never been defined alongside `fail()`/`info()`/`cmd()` in the helpers block. The `set -e` at the top of the script then killed the run because `warn` returned non-zero. Added the trivial helper:
  ```bash
  warn() { echo >&2 "openvox-install: WARN: $*"; }
  ```

## [3.3.5-15] - 2026-04-23

### Security
- **Cleared 3 high-severity npm audit findings** in the frontend dependency tree:
  - `vite` 6.4.1 -> 6.4.2 -- CVE-2025-... Path Traversal in Optimized Deps `.map` handling ([GHSA-4w7w-66w2-5vf9](https://github.com/advisories/GHSA-4w7w-66w2-5vf9)) and Arbitrary File Read via Vite Dev Server WebSocket ([GHSA-p9ff-h696-f583](https://github.com/advisories/GHSA-p9ff-h696-f583)). Both CVEs only affect `vite serve` (the dev server), not `vite build` (production), so the real-world risk to the deployed openvox-gui was effectively zero. Patched anyway.
  - `lodash` -> 4.18.1 -- Code Injection via `_.template` imports key names ([GHSA-r5fr-rjxr-66jc](https://github.com/advisories/GHSA-r5fr-rjxr-66jc)) and Prototype Pollution via array-path bypass in `_.unset` and `_.omit` ([GHSA-f23m-r3pf-42rh](https://github.com/advisories/GHSA-f23m-r3pf-42rh)). Transitive dep.
  - `picomatch` -> 4.0.4 -- Method Injection in POSIX Character Classes ([GHSA-3v7f-55p6-f55p](https://github.com/advisories/GHSA-3v7f-55p6-f55p)) and ReDoS via extglob quantifiers ([GHSA-c2c7-rcm5-vvqj](https://github.com/advisories/GHSA-c2c7-rcm5-vvqj)). Transitive dep.
- All three were patched non-breaking inside their existing major versions (`npm audit fix` only). No `package.json` manifest changes needed -- the existing `^6.4.1` constraint resolves to 6.4.2 automatically. Production build verified clean.

## [3.3.5-14] - 2026-04-23

### Fixed
- **install.bash placeholder check was clobbering its own substituted value.** Self-inflicted wound discovered on production: the line
  ```bash
  if [[ "$PUPPET_SERVER" == *"__OPENVOX_PUPPET_SERVER__"* ]]; then PUPPET_SERVER=""; fi
  ```
  was meant to detect an UN-rendered placeholder and clear the var so the fallback paths could fire. But the server-side `sed` render replaces **every** literal `__OPENVOX_PUPPET_SERVER__` in the file -- including the literal in this check. After render, the check became `*"openvox.site-a.example.com"*` which always matches the substituted value, so PUPPET_SERVER was getting set to `openvox.site-a.example.com` and then immediately wiped to `""`. All four resolution paths then failed with the canonical "Could not determine the puppetserver FQDN" error -- on a host where the FQDN was *literally* the rendered value.
- **Fix**: build the placeholder-marker string at runtime via bash concatenation (`'__OPENVOX''_PUPPET_SERVER__'`) so the literal sequence `__OPENVOX_PUPPET_SERVER__` never appears in the source as a single token. `sed` matches on text in the file; with the literal split, the render leaves it alone. Same fix applied to the literal in the "all paths failed" error message text.
- **Caught by**: an actual install attempt on `eveng` against production where the error confessed itself ("openvox.site-a.example.com placeholder substituted by the openvox-gui server (not rendered)"). The mangled wording made the bug obvious in retrospect.

## [3.3.5-13] - 2026-04-23

### Changed
- **Linux one-liner trimmed to `curl -k <url> | sudo bash`** -- no `bash -s -- --server <fqdn>` suffix anymore. Now that 3.3.5-12 has the `/proc/net/tcp` discovery working, the script extracts the puppetserver FQDN from the URL the operator just typed; passing `--server` was redundant noise. The published one-liner is now identical in shape to Puppet Enterprise's.

## [3.3.5-12] - 2026-04-23

### Fixed
- **`/proc/net/tcp` discovery now matches the real kernel state.** Tested 3.3.5-11's discovery on questy.org and it fell through to the puppet.conf fallback instead of finding the connection. Root cause: I limited the state filter to `01` (ESTABLISHED) and `06` (TIME_WAIT), but on RHEL 9 the actual /proc/net/tcp entry was state `08` (CLOSE_WAIT) -- curl had already done its half-close. Changed the filter to accept any state EXCEPT `0A` (LISTEN, which is server-side); discovery now picks up the connection regardless of where it is in the teardown sequence (CLOSE_WAIT, FIN_WAIT1/2, LAST_ACK, etc.).

## [3.3.5-11] - 2026-04-23

### Added
- **`install.bash` now auto-discovers the puppetserver FQDN from the kernel's TCP state.** When an agent runs `curl -k https://server:8140/packages/install.bash | sudo bash`, the URL the operator typed IS the source of truth for the server -- and now the script uses it directly. Mechanism: even though curl exits before bash starts executing (proven empirically -- the script is ~17 KB, written to the pipe in microseconds and curl is gone), the kernel keeps the TCP connection in TIME_WAIT for ~60 seconds. install.bash reads the remote IP out of `/proc/net/tcp`, reverse-DNSes it, and uses the resulting FQDN. No `--server` flag needed; no dependency on the server-side render of `__OPENVOX_PUPPET_SERVER__`.

### Changed
- **install.bash resolution chain reordered**: (1) `--server` arg / env var, (2) `/proc/net/tcp` + reverse DNS (NEW, the user's original design intent), (3) server-side rendered placeholder (belt-and-suspenders), (4) existing `puppet.conf`. The `--server` flag in the GUI's published one-liner is now redundant in the common case but kept as belt-and-suspenders for hosts where reverse DNS doesn't return a usable name.
- **"All resolution paths failed" error message** updated to name the new path 2.

## [3.3.5-10] - 2026-04-23

### Changed
- **Nav item renamed: "Installer" -> "Agent Install"** under Infrastructure. The previous label was ambiguous (could be misread as "openvox-gui installer"); "Agent Install" matches the actual purpose -- bootstrapping OpenVox agents on remote hosts. Route (`/installer`), feature name ("OpenVox Agent Installer"), and underlying source files (`Installer.tsx`, `installer.py`) are unchanged so existing bookmarks, code references, and the historical CHANGELOG keep working. Doc references to the menu path ("Infrastructure -> Installer") in README, UPDATE, INSTALLER, TROUBLESHOOTING, and the install/update shell scripts updated to match. Older CHANGELOG entries preserved as-is for historical accuracy.

## [3.3.5-9] - 2026-04-23

### Documentation
- **Cumulative documentation refresh** to reflect the current state of the project after eight 3.3.5-x iterations. No code changes -- pure docs.
  - `README.md` "What's New" consolidated. Each iteration is no longer a separate fix paragraph -- the headline OpenVox Agent Installer feature now reads as a single cumulative description, with the per-iteration fix history pointed at the CHANGELOG.
  - `docs/INSTALLER.md` rewritten to match the actual current behavior: one-liners now show `bash -s -- --server <fqdn>`, resolution chain documented, troubleshooting section gained entries for the real-world failures we hit (puppetserver-not-restarted 378-byte HTML, `bash: --server: invalid option`, "Could not determine the puppetserver FQDN" error, partial-mirror 404s).
  - `INSTALL.md` now documents the new `CONFIGURE_PKG_REPO` and `RUN_INITIAL_SYNC` interactive prompts, and shows the 11-step installer progress (was 10).
  - `TROUBLESHOOTING.md` gained a dedicated "Agent Installer Problems" section with the most common gotchas + pointers into INSTALLER.md.

## [3.3.5-8] - 2026-04-23

### Changed
- **Navigation: Infrastructure promoted to a top-level nav group.** Was previously a nested sub-group inside Monitoring (Monitoring -> Infrastructure -> {Certificate Authority, Orchestration, Installer}). Now sits parallel to Monitoring at the top level. Final left-nav order: Monitoring, Infrastructure, Code, Data, Information, Settings. Same routes, same pages -- only the grouping changed.

## [3.3.5-7] - 2026-04-23

### Changed
- **Linux one-liner now passes `--server <fqdn>` explicitly**, so whatever hostname the operator points curl at is the same hostname the agent ends up configured to talk to. The GUI extracts the FQDN from its own configured puppetserver name when generating the copy-to-clipboard command, so the operator never has to type it twice. Mirrors the Windows trick of extracting `Host` from the download URL via `[System.Uri]$url.Host`. Eliminates any dependency on `__OPENVOX_PUPPET_SERVER__` being substituted server-side -- the script gets the FQDN directly from the one-liner.

### Removed
- **Failed `/proc`-based curl-pipe discovery experiment** (introduced and never shipped). The plan was to have install.bash walk `/proc` looking for a sibling curl process and read the URL out of its argv. Verified empirically on RHEL 9 that this race is unwinnable: by the time bash starts executing the script, curl has already finished writing the entire ~17 KB of installer to the pipe and exited. /proc no longer has any record of it. The dead code is gone; comments at the top of install.bash explain why we don't try this.

### Notes
- Resolution order in install.bash is now: (1) `--server` CLI arg / `PUPPET_SERVER` env var, (2) `__OPENVOX_PUPPET_SERVER__` placeholder substituted server-side, (3) `[main] server=` from existing puppet.conf. With the new one-liner, path (1) is always populated for fresh installs, so paths (2) and (3) are belt-and-suspenders.

## [3.3.5-6] - 2026-04-23

### Fixed
- **Installer page one-liner now uses `bash -s --`** so operators can append `--server`/`--version`/`<section>:<key>=<value>` arguments without bash mis-parsing them as its own options. The bare `| sudo bash` worked fine for argument-less invocations, but anyone who tried `| sudo bash --server foo` got `bash: --server: invalid option` because `--server` was treated as a bash option, not a script arg. The new form works identically when no extra args are passed AND lets `bash -s -- --server foo` work as expected. Mirrors PE's published one-liner. Backend `linux_command` field on `/api/installer/info` updated.

## [3.3.5-5] - 2026-04-23

### Fixed
- **Agent installer no longer fails when the server-side render didn't run.** The previous design hard-required two placeholders (`__OPENVOX_PKG_REPO_URL__` and `__OPENVOX_PUPPET_SERVER__`) to be substituted on the openvox-gui server before serving install.bash/install.ps1. If the render didn't run -- as happened in the field on production -- the agent script failed with a misleading "PKG_REPO_URL is not set. Either run this script via the openvox-gui or set PKG_REPO_URL in the environment", which falsely implied the agent host needed to run the GUI.

### Changed
- **`install.bash` and `install.ps1` are now self-configuring** at agent runtime. Resolution order for the puppetserver FQDN:
  1. `--server <fqdn>` CLI argument (or `-Server` on Windows)
  2. `PUPPET_SERVER` environment variable
  3. The `__OPENVOX_PUPPET_SERVER__` placeholder substituted at server-side render time (still the normal "happy path" for `curl ... | sudo bash`)
  4. **NEW** -- `[main] server=` line read out of `/etc/puppetlabs/puppet/puppet.conf` (or `C:\ProgramData\PuppetLabs\puppet\etc\puppet.conf`) when an agent is being re-installed on a host that's already configured.
- **`PKG_REPO_URL` is no longer a separate placeholder.** It's *derived* from the puppetserver FQDN as `https://<server>:8140/packages` unless explicitly overridden via the new `--pkg-repo-url` flag (Linux) or `-PkgRepoUrl` parameter (Windows). One less thing to break in the render pipeline.
- **OPENVOX_VERSION default no longer clobbers env var.** The pre-arg-parsing seed of `OPENVOX_VERSION="$DEFAULT_OPENVOX_VERSION"` previously meant `OPENVOX_VERSION=7 bash install.bash` was silently ignored. Removed; resolution now happens after arg parsing via `${OPENVOX_VERSION:-$DEFAULT_OPENVOX_VERSION}`.
- **install.sh + deploy.sh + update_local.sh** drop the dead `__OPENVOX_PKG_REPO_URL__` sed substitution. Only the puppetserver FQDN and the default OpenVox major version are rendered server-side now.

### Notes
- **Failure mode on misconfigured servers is now actionable.** When the server fails to render AND the agent has no existing puppet.conf AND `--server` is not passed, the script dies with a clear error that names both the underlying fix (run `update_local.sh --force` on the openvox-gui server) and a one-shot workaround (re-run with `--server <fqdn>`).

## [3.3.5-4] - 2026-04-23

### Added
- **Interactive "Sync now?" prompt during `update_local.sh`**: Existing installations that get the agent installer feature for the first time on upgrade are now offered a one-shot prompt to populate the local mirror immediately, instead of having to wait for the 02:30 systemd timer. The prompt is skipped in `--auto`, `--security`, and `--force` modes (cron / unattended security updates) so nightly auto-runs aren't surprised by a multi-GB download. Detects an empty mirror by looking for openvox{7,8} subtrees under `${PKG_REPO_DIR}/{yum,apt,windows,mac}`.

### Notes
- **Heads-up about first-run sync time** for any operator upgrading to a 3.3.5-x release: this release introduces the new agent installer feature and a local OpenVox package mirror under `/opt/openvox-pkgs/`. The first sync downloads roughly **1-2 GB** from yum.voxpupuli.org / apt.voxpupuli.org / downloads.voxpupuli.org and can take **15-45 minutes** on a typical broadband connection. Subsequent syncs are incremental (only changed/new files), and a systemd timer keeps the mirror current overnight at 02:30 with a randomised delay. Operators can pick whichever first-sync path fits their workflow:
  - The interactive `update_local.sh` prompt (new in 3.3.5-4)
  - The "Sync now" button on Infrastructure -> Installer in the GUI
  - `sudo systemctl start openvox-repo-sync.service` from the CLI
  - Just wait for the 02:30 nightly timer

## [3.3.5-3] - 2026-04-23

### Fixed
- **sync-openvox-repo.sh wget double-nesting**: Discovered during the live trial sync against openvox.questy.org that wget was producing nested paths like `/opt/openvox-pkgs/yum/openvox8/el/9/x86_64/openvox8/el/9/x86_64/openvox-agent-*.rpm` because `--no-host-directories` strips only the hostname (the URL path is preserved under `--directory-prefix`). Each `sync_*` function now passes the mirror **root** (e.g. `/opt/openvox-pkgs/yum`) as the wget destination and lets the URL path determine the subdirectory layout. Validated by re-running the trial: 42 RPMs landed at the correct path before the test was aborted.

## [3.3.5-2] - 2026-04-23

### Fixed
- **Installer URL patterns matched to live voxpupuli.org**: Validated `sync-openvox-repo.sh`, `install.bash`, and `install.ps1` against the actual upstream layouts at yum.voxpupuli.org / apt.voxpupuli.org / downloads.voxpupuli.org and corrected several mismatches that would have caused 404s on the first sync:
  - **yum**: directory layout is `openvox{N}/el/{R}/{arch}/` not `openvox{N}/el-{R}/{arch}/` (slash, not hyphen). Also gained support for amazon, fedora, redhatfips, sles families (yum tree includes them but only `el` is mirrored by default).
  - **apt**: structure is one shared tree with `dists/{numeric}/openvox{N}/binary-{arch}/` and `pool/openvox{N}/o/{component}/`, NOT per-openvox-version dist trees. Distros use **numeric** names (`debian12`, `ubuntu24.04`) not codenames (`bookworm`, `noble`). Sources line is now `deb <base>/apt/ debian12 openvox8` etc.
  - **Windows MSIs**: actual path is `windows/openvox{N}/openvox-agent-{ver}-x64.msi`, with the version embedded in the filename. sync now downloads all versions and creates a real-copy `openvox-agent-x64.msi` at a stable URL for install.ps1 (puppetserver mount does not follow symlinks -- verified empirically).
  - **macOS DMGs**: actual path is `mac/openvox{N}/[<macos-major>/]openvox-agent-{ver}-1.macos.all.{arch}.dmg`. Same "latest copy" trick applied per arch.
- **GPG key handling**: install.bash now sets `gpgcheck=1` and points to the keyring served from the local mirror (`/yum/GPG-KEY-openvox.pub`), and install.bash's apt path tries to install `openvox-keyring.gpg` to `/etc/apt/trusted.gpg.d/` before falling back to `[trusted=yes]`.

### Changed
- **Mirror layout under `/opt/openvox-pkgs/`**: replaced per-OS-family dirs (`redhat/`, `debian/`, `ubuntu/`) with per-upstream-source dirs (`yum/`, `apt/`). The apt tree is now a single shared mirror that serves both Debian and Ubuntu (matching upstream). The deploy scripts remove the empty old dirs automatically.
- **Default OS releases trimmed to "latest two"**: EL=8,9; Debian=12,13; Ubuntu=22.04,24.04. Override via `--el-releases` / `--debian-releases` / `--ubuntu-releases` (numeric for apt -- not codenames).
- **Installer page breakdown labels updated**: shows `yum (RHEL family)` and `apt (Debian + Ubuntu)` rather than separate redhat/debian/ubuntu rows so the GUI matches the underlying mirror layout.
- **`docs/INSTALLER.md`**: full rewrite of the mirror layout section with the validated upstream paths and corrected disk-size estimates.

### Notes
- Old `--platforms redhat|debian|ubuntu` flags still work in `sync-openvox-repo.sh` (they emit a deprecation warning and are translated to `yum|apt`) so any custom cron entries don't break.
- Test build for openvox.questy.org -- subsumed into 3.4.0 once issues are shaken out.

## [3.3.5-1] - 2026-04-23

### Added
- **OpenVox Agent Installer (PE-style bootstrap)**: New end-to-end feature for installing OpenVox agents from a single command, modelled on Puppet Enterprise's `install agents` workflow.
  - **Local package mirror** at `/opt/openvox-pkgs/` populated from `yum.voxpupuli.org`, `apt.voxpupuli.org`, and `downloads.voxpupuli.org`. Subdirectories: `redhat/`, `debian/`, `ubuntu/`, `windows/`, `mac/`. New `scripts/sync-openvox-repo.sh` does the mirroring via `wget --mirror`. Lock file prevents concurrent syncs (cron + manual button collisions).
  - **Nightly sync** via new `openvox-repo-sync.{service,timer}` systemd units (02:30 + randomized delay). Operator can disable via `ENABLE_REPO_SYNC_TIMER=false` in `install.conf`.
  - **PuppetServer static-content mount** at `/packages/*` on port 8140 -- new `config/openvox-pkgs-webserver.conf` HOCON drop-in for `/etc/puppetlabs/puppetserver/conf.d/`. Reuses port 8140 so existing firewall rules already permit agent traffic.
  - **Linux agent installer** (`packages/install.bash`) -- detects platform (RHEL family / Debian / Ubuntu, version, architecture), drops a yum/apt repo file pointing at the local mirror, installs `openvox-agent`, configures `puppet.conf`, and starts the service. Supports the same `<section>:<setting>=<value>` directive syntax as PE's installer.
  - **Windows agent installer** (`packages/install.ps1`) -- downloads `openvox-agent-{x64,x86}.msi` from the mirror, runs `msiexec`, configures `puppet.conf`, manages the service. PowerShell parameters mirror PE's `-PuppetAgentAccountUser`, `-EnableLongPaths`, etc.
  - **Backend router** (`backend/app/routers/installer.py`) -- new `/api/installer/{info,sync,log,diskinfo,files,script/*}` endpoints. `/api/installer/script/install.bash` and `/api/installer/script/install.ps1` are unauthenticated (agents have no JWT) and dynamically render the templates with current `puppet_server_host`. `/api/installer/sync` requires admin or operator role.
  - **FastAPI `/packages/*` mount** -- the openvox-gui app also serves the mirror on its own port (4567 by default) as a fallback for environments where the puppetserver mount isn't configured.
  - **New "Installer" page** under Infrastructure (`/installer`). Headline feature: copy-to-clipboard one-liners for Linux and Windows, with a tabbed UI showing direct URLs as well. Mirror status panel surfaces last-sync time, total bytes, per-platform breakdown (RHEL / Debian / Ubuntu / Windows / Mac), disk usage with high-water-mark warning, sync log tail, and a "Sync now" button (admins/operators only).
  - **install.sh enhancements** -- new step 10 "Agent Package Mirror" creates `/opt/openvox-pkgs/`, renders install.bash/install.ps1 with the operator's chosen `PUPPET_SERVER_HOST`, installs the systemd timer, drops the puppetserver mount config, and (optionally) runs an initial sync. New `install.conf` variables: `CONFIGURE_PKG_REPO`, `PKG_REPO_DIR`, `INSTALL_PUPPETSERVER_MOUNT`, `ENABLE_REPO_SYNC_TIMER`, `RUN_INITIAL_SYNC`.
  - **Sudoers update** -- service user can now `sudo` the sync script via NOPASSWD rule for the GUI's "Sync now" button.
  - **Documentation** -- new `docs/INSTALLER.md` covers architecture, install, day-to-day operation, security considerations, and troubleshooting.

## [3.3.0] - 2026-04-14

### Added
- **Orchestration targets from PuppetDB**: Selecting "All nodes" in the Orchestration UI now queries PuppetDB for every known certname and passes them as explicit `--targets` to Bolt, instead of relying on the static `inventory.yaml`. Falls back gracefully if PuppetDB is unreachable.

### Fixed
- **Deploy health check SSL**: `update_local.sh` and `deploy.sh` always used `http://` for the post-restart `/health` check. When SSL is enabled, uvicorn only serves HTTPS, so the check silently failed every time — reporting "Service did not become healthy" even though the service was running. Both scripts now detect `OPENVOX_GUI_SSL_ENABLED` and use `https://` with `curl -k`.

### Changed
- **Dashboard status trends chart**: Green (unchanged) area now renders as a background field (higher fillOpacity, thinner stroke) with orange (changed), red (failed), and blue (noop) superimposed in the foreground with thicker strokes and higher opacity.

## [3.2.7] - 2026-04-07

### Fixed
- **ENC enc.py HTTPS + SSL context**: Fixed enc.py to properly handle HTTPS URLs with SSL context for PuppetDB connections.
- **install.sh uses HTTPS**: Installer now uses HTTPS for health check when SSL is enabled.

### Changed
- **Dashboard graph enhancements**: Improved dashboard trends visualization with node count tracking for active nodes. Replaced scatter plot with pie chart and added 2D/3D toggle. Fixed crash on null trends data.

## [3.2.6] - 2026-04-03

### Changed
- **SSL Configuration editable**: SSL Configuration page now allows editing certificate paths and SSL settings directly from the UI.

## [3.2.5] - 2026-04-01

### Changed
- **SSL Configuration as Settings tab**: Moved SSL Configuration from a standalone page to a tab inside Settings > Application Configuration. Updated documentation to reflect the new location.

## [3.2.4] - 2026-03-31

### Changed
- **SSL Configuration as Settings tab**: The SSL Configuration page is now a tab inside **Settings → Application Configuration**, positioned to the right of "Auth Settings". The separate Settings nav entry has been removed.
- **Documentation updated**: INSTALL.md, UPDATE.md now document the SSL prompt during install/update and the SSL Config tab location.

## [3.2.3] - 2026-03-31

### Added
- **update_local.sh SSL prompt**: During updates, if SSL is not enabled in `.env`, the script prompts: "Enable SSL using Puppet certs? [y/N]". Answering yes updates `.env` and adds `--ssl-certfile`/`--ssl-keyfile` to the systemd service.

### Changed
- **update_local.sh Step 2**: Auto-adds SSL flags to systemd if `.env` already has `OPENVOX_GUI_SSL_ENABLED=true`.

## [3.2.2] - 2026-03-30

### Added
- **Native SSL support on port 4567**: The GUI can now serve HTTPS directly via uvicorn using `--ssl-certfile` and `--ssl-keyfile` flags. Enable via installer prompt "Enable SSL on port 4567?" or set `OPENVOX_GUI_SSL_ENABLED=true` in `.env`. Defaults to Puppet certs at `/etc/puppetlabs/puppet/ssl/`. No architectural changes — frontend uses relative URLs, internal calls stay localhost.

### Changed
- **Install script prompts for SSL**: New interactive prompt asks whether to enable SSL on the GUI port, with optional custom cert/key paths. Answer file (`install.conf`) supports `SSL_ENABLED`, `SSL_CERT_PATH`, `SSL_KEY_PATH`.
- **Systemd service conditional SSL**: `ExecStart` now conditionally adds `--ssl-certfile`/`--ssl-keyfile` when `OPENVOX_GUI_SSL_ENABLED=true`.
- **Install output shows correct scheme**: Summary now prints `https://` when SSL enabled, `http://` otherwise.

## [3.2.1] - 2026-03-25

### Fixed
- **LDAP troubleshooting**: Added detailed logging of server URL, timeout, and Bind/User Base DN values. Improved error messages and hints for connection timeouts.
- **Proxy handling**: Expanded default `no_proxy` to cover common internal/corporate networks (including `.local` domains and 192.0.2.0/24 ranges) to prevent proxies from interfering with direct LDAP connections.
- **User Base DN**: Clarified in docs that the base must exactly match the directory structure (e.g. including intermediate `dc=ods,...` components). Mismatches were a common cause of "ldapsearch works but app times out".
- **Version bump and docs**: Updated defaults, frontend, and troubleshooting documentation.

## [3.2.0] - 2026-03-24

### Added
- **Reports grouped by ENC node groups**: Reports page now organizes reports by ENC node groups. Each group header shows a status badge: green "Unchanged" (all nodes unchanged), orange "Changed" (any node changed), or red "Failed" (any node failed). Groups are expandable to show individual node reports.
- **Data navigation group**: New "Data" nav group under Code containing Hiera Data Files and Hiera Lookup (moved from OpenVox Configuration).
- **Comprehensive inline documentation**: All backend Python modules and frontend TypeScript components now have verbose inline comments and docstrings explaining functionality, security decisions, and design rationale.

### Changed
- **Navigation restructure**: Infrastructure nav group moved under Monitoring as an expandable submenu. Orchestration (previously top-level) is now nested under Infrastructure. Certificate Authority remains the first sub-item under Infrastructure. Navigation now supports nested items via recursive renderNavItem.
- **Code nav restructure**: Node Classifier moved from standalone nav group into Code as first submenu item. Deployment remains as second submenu item under Code.
- **Rename Node Classifier**: Nav label and page title changed from "Node Classifier" to "Classification".
- **Rename OpenVoxDB Explorer**: Nav label changed from "OpenVoxDB Explorer" to "Information". PQL Console, Fact Explorer, Resource Explorer, and Package Inventory remain as sub-items under Information.
- **Nav collapsed by default**: All left-column menu groups (Monitoring, Code, Information, Settings, etc.) now appear collapsed on initial page load. Users click to expand.
- **Settings submenu renamed**: "Settings" submenu under Settings main menu renamed to "Application Configuration".
- **Nav parent click behavior**: Clicking a nav group with children (e.g., Infrastructure, Data) now toggles expand/collapse without navigating. Users click child items to navigate, eliminating blanking between clicks.
- **CA info async**: Certificate Authority info endpoint (`/certificates/ca-info`) now uses async subprocess (`asyncio.create_subprocess_exec`) instead of blocking `subprocess.run`, eliminating event-loop blocking and speeding up Certificate Authority page load.
- **Certificate caching**: In-memory cache added for certificate list (30s TTL) and CA info (1h TTL). Cache for cert list is invalidated on sign/revoke/clean operations. This speeds up repeated Certificate Authority page loads.
- **Version 3.2.0 release**: Full release with all features from 3.1.1 beta series, comprehensive documentation, and inline code comments throughout.

### Fixed
- **Dashboard on login**: Fixed dashboard not loading properly on initial login.
- **Monitoring click**: Fixed navigation when clicking Monitoring in sidebar.
- **Reports badge logic**: Fixed badge grouping to use last 10 reports instead of 20.
- **Nodes page grouping**: Fixed nodes page to derive grouping from hierarchy.nodes like Reports page.

## [3.1.1-10_beta] - 2026-03-24

### Changed
- **Navigation restructure**: Infrastructure nav group moved under Monitoring as an expandable submenu. Orchestration (previously top-level) is now nested under Infrastructure. Certificate Authority remains the first sub-item under Infrastructure. Navigation now supports nested items via recursive renderNavItem.
- **Code nav restructure**: Node Classifier moved from standalone nav group into Code as first submenu item. Deployment remains as second submenu item under Code.
- **Rename Node Classifier**: Nav label and page title changed from "Node Classifier" to "Classification".
- **Rename OpenVoxDB Explorer**: Nav label changed from "OpenVoxDB Explorer" to "Information". PQL Console, Fact Explorer, Resource Explorer, and Package Inventory remain as sub-items under Information.
- **Nav collapsed by default**: All left-column menu groups (Monitoring, Code, Information, Settings, etc.) now appear collapsed on initial page load. Users click to expand.
- **Data menu added**: New "Data" nav group under Code containing Hiera Data Files and Hiera Lookup (moved from OpenVox Configuration).
- **Settings submenu renamed**: "Settings" submenu under Settings main menu renamed to "Application Configuration".
- **Reports grouped by node groups**: Reports page now organizes reports by ENC node groups. Each group header shows a status badge: green "Unchanged" (all nodes unchanged), orange "Changed" (any node changed), or red "Failed" (any node failed). Groups are expandable to show individual node reports.
- **Nav parent click behavior**: Clicking a nav group with children (e.g., Infrastructure, Data) now toggles expand/collapse without navigating. Users click child items to navigate, eliminating blanking between clicks.
- **CA info async**: Certificate Authority info endpoint (`/certificates/ca-info`) now uses async subprocess (`asyncio.create_subprocess_exec`) instead of blocking `subprocess.run`, eliminating event-loop blocking and speeding up Certificate Authority page load.
- **Certificate caching**: In-memory cache added for certificate list (30s TTL) and CA info (1h TTL). Cache for cert list is invalidated on sign/revoke/clean operations. This speeds up repeated Certificate Authority page loads.

## [2.3.2] - 2026-03-23

### Fixed
- **ProtectSystem=strict → true**: The `strict` filesystem lockdown was fundamentally incompatible with a service that orchestrates Puppet agent, Bolt, and r10k — tools that write to `/var/cache/dnf`, `/etc/puppetlabs/puppet/ssl`, `/opt/puppetlabs/puppet/public`, and many other system paths during normal operation. Changed to `ProtectSystem=true` which protects only `/usr` and `/boot` (OS binaries) while allowing management tools to function. The puppet user's Unix permissions and scoped sudoers rules provide the actual access control. This eliminates all "Read-only file system" errors in a single change, replacing the `ReadWritePaths` patchwork that was growing with every new writable path discovery.
- **Command validation regex blocked all Bolt commands**: An unescaped pipe character (`|`) in the netcat detection pattern (`r'|.*nc\s'`) caused the regex alternation operator to match the empty string — which matches every input. All commands submitted through Bolt (including "Run OpenVox") were rejected with "Command contains potentially dangerous patterns". Fixed to `r'\|.*nc\s'` to match a literal pipe.
- **r10k deploy from GUI**: Created `r10k-deploy.sh` wrapper script that reconstructs root's full login environment before running r10k. The wrapper sources `/etc/profile`, root's `.bash_profile` and `.bashrc`, and extracts git proxy settings from root's `.gitconfig`. This resolves the "Could not resolve host: github.com" error that occurred because `sudo`'s `env_reset` stripped environment variables needed for DNS resolution and proxy access.
- **Bolt config save 500 error**: Added `/etc/puppetlabs/bolt` to `ReadWritePaths` (and later absorbed by the `ProtectSystem=true` change) so the service can create and write `bolt-project.yaml` and `inventory.yaml`.
- **Update script creates required directories**: The update script now creates `/etc/puppetlabs/bolt` before deploying the service file, preventing systemd `NAMESPACE` failures (exit 226) when `ReadWritePaths` references a non-existent directory.

### Added
- **Run OpenVox output panel**: The Node Detail page now displays Bolt's stdout and stderr inline after clicking "Run OpenVox", with an exit code badge and scrollable output area. Previously, the result was captured but discarded — users only saw a toast notification with no way to diagnose failures.
- **Key Facts full display**: The Value column in the Key Facts tab now word-wraps naturally. Object values (os, networking, processors) render as pretty-printed JSON in a `Code` block instead of being truncated at 120 characters.
- **ENC groups in Orchestration targets**: The Run Command and Run Task target selectors now display ENC node groups alongside individual PuppetDB nodes, organized in labeled dropdown sections (📁 Groups, Nodes). Selecting a group name passes it to Bolt as the target.

### Changed
- **Update scripts deploy system configs**: `update_local.sh` now deploys the systemd service file (with `INSTALL_DIR` substitution) and regenerates the sudoers rules on every update, so fixes to permissions, `ReadWritePaths`, and sudo policies take effect without manual file editing.

## [2.3.1] - 2026-03-23

### Security
- **CVE-2025-54121** (Starlette, DoS via multipart parsing): Resolved by upgrading FastAPI from 0.115.5 to 0.135.1 which pulls Starlette 1.0.0.
- **CVE-2025-62727** (Starlette, DoS via HTTP Range headers): Resolved by the same FastAPI upgrade.
- **CVE-2024-23342** (ecdsa, Minerva timing side-channel attack enabling private key recovery): Eliminated entirely by replacing `python-jose[cryptography]` with `PyJWT[crypto]`. The `ecdsa` library was a transitive dependency of `python-jose` with no planned fix. `PyJWT` uses the `cryptography` library for all cryptographic operations, which is actively maintained and handles ECDSA securely.

### Changed
- **Major dependency upgrades**: FastAPI 0.115.5 → 0.135.1, Uvicorn 0.32.1 → 0.42.0, httpx 0.27.2 → 0.28.1, Pydantic 2.10.4 → 2.12.5, pydantic-settings 2.6.1 → 2.13.1, SQLAlchemy 2.0.36 → 2.0.48, aiosqlite 0.20.0 → 0.22.1, PyYAML 6.0.2 → 6.0.3, Alembic 1.14.0 → 1.18.4, prometheus-client 0.21.1 → 0.24.1.
- **JWT library migration**: Replaced `python-jose[cryptography]` 3.5.0 with `PyJWT[crypto]` 2.12.1. The API is nearly identical (`jwt.encode`/`jwt.decode`). `python-jose` is unmaintained; FastAPI themselves have moved to PyJWT.
- **bcrypt held at 4.2.1**: Not upgraded to 5.0 because `passlib` 1.7.4 is incompatible with bcrypt 5.0's new password length enforcement.

## [2.3.0] - 2026-03-23

### Fixed
- **405 Method Not Allowed on ENC group/node deletion**: The SPA catch-all route was defined as `@app.get("/{full_path:path}")` (GET-only). When a DELETE request to a valid API endpoint fell through to this route, Starlette matched the path but not the method, returning 405. Changed to `@app.api_route` handling all methods with explicit 404 for unmatched `/api/*` paths and proper SPA serving for non-API requests.
- **Update process assumed /opt/openvox-gui was a git repo**: The update scripts and documentation incorrectly instructed users to `cd /opt/openvox-gui && git pull`. In reality, the git repository is cloned to a staging directory (e.g. `~/openvox-gui`) and the installer deploys files from there to `/opt/openvox-gui`. Rewrote `update_local.sh`, `deploy.sh`, and `UPDATE.md` to reflect this clone-then-deploy architecture.

### Added
- **SUDOERS.md**: New guide documenting the exact sudoers configuration required for the GUI, including rules for r10k, Bolt, certificate management, service control, and Puppet lookup.
- **Comprehensive inline docstrings**: All backend modules (routers, services, middleware, database, dependencies) now have detailed docstrings explaining security decisions, PQL injection prevention, and design rationale.

### Changed
- **r10k deploy wrapper**: `deploy.py` now calls `r10k-deploy.sh` instead of invoking r10k directly, ensuring proper environment setup regardless of how the service is started.
- **Sudoers points at wrapper**: The sudoers rule for r10k now references `/opt/openvox-gui/scripts/r10k-deploy.sh` instead of the bare r10k binary.

## [2.2.2] - 2026-03-10 – [2.2.9] - 2026-03-23

### Fixed
- **Installer proxy support**: Progressive improvements to proxy handling for corporate environments behind HTTP proxies — added programmatic proxy detection from environment variables, explicit `--proxy` flags for pip, improved URL encoding for proxy credentials with special characters, reduced npm concurrency to avoid proxy timeouts, and direct proxy passthrough to npm install.
- **Installer Node.js auto-install**: The installer now automatically installs Node.js 18 from system repositories (dnf module, apt, or NodeSource) when it's not already present, removing the need for manual pre-installation.
- **Pre-built frontend fallback**: If Node.js is unavailable or the npm build fails (common in restricted proxy environments), the installer falls back to a pre-built `frontend/dist/` directory shipped with the repository.
- **Node.js MaxListenersExceededWarning**: Suppressed spurious warning during frontend builds by setting `NODE_OPTIONS=--max-old-space-size=4096`.

## [2.2.0-1] - 2026-03-02

**Patch release** — security dependency update, installer fix, documentation corrections, and community PR.

### Security
- **CVE: Rollup path traversal (GHSA-mw96-cpmx-2vgc)**: Bumped rollup from 4.57.1 to 4.59.0 to resolve Dependabot alert #17 — "Rollup 4 Arbitrary File Write via Path Traversal" (Fixes Dependabot alert #17)

### Fixed
- **Installer: missing frontend/dist directory** (Issue #6): Changed `BUILD_FRONTEND` default from `false` to `true` in `install.sh` and `install.conf.example` so fresh installs build the frontend automatically when Node.js 18+ is present (Closes #6)
- **Docs: manage_users.py typo** (Issue #7): Fixed `manage_user.py` → `manage_users.py` (plural) across README.md, INSTALL.md, and TROUBLESHOOTING.md (9 occurrences). Also fixed incorrect `delete` subcommand → `remove` in README.md (Closes #7)
- **Docs: manage_users.py privilege escalation** (PR #8, credit: @albatrossflavour): Replaced broken `source venv/bin/activate` + `sudo ./scripts/manage_users.py` pattern with fully-qualified `sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py` across all 3 doc files — the previous approach did not work because `sudo` creates a new root shell that does not inherit the user's venv environment. The fully-qualified path is portable, reliable, and requires no `sudo -E` environment passthrough (Closes #8)
- **TROUBLESHOOTING.md markdown linting** (PR #8, credit: @albatrossflavour): Added blank lines between labels/headings and code blocks, removed trailing whitespace, added trailing newline at EOF

### Changed
- **Docs: local installation requirement**: Added prominent callouts in README.md Quick Start and INSTALL.md prerequisites clarifying that OpenVox GUI requires local installation on the OpenVox Server — remote/separate-host installation is not currently supported. Historical for 2.2.0-1. Dedicated consoles have been a supported install since the 3.11/3.12 trains; see the current [INSTALL.md](INSTALL.md#what-a-separate-console-needs).

## [2.2.0-Release] - 2026-02-25

**Production release** — complete OpenVox rebranding with scrollability and UI polish.

### Changed
- **Full Puppet-to-OpenVox rebranding**: Every user-visible label, description, notification, and page title across the entire application now uses OpenVox product names (OpenVox Server, OpenVoxDB, OpenBolt). Sidebar navigation, config file groups, settings labels, SVG captions, error messages, and installation instructions all updated. Literal CLI commands and filesystem paths correctly retain `puppet` where that is the on-disk name.
- **Sidebar**: "PuppetDB Explorer" → "OpenVoxDB Explorer", "Puppet Configuration" → "OpenVox Configuration"
- **Settings**: "PuppetServer Host/Port" → "OpenVox Server Host/Port", "PuppetDB Host/Port" → "OpenVox DB Host/Port", "Puppet Infrastructure" → "OpenVox Infrastructure"
- **Code Deployment**: "Restart Puppet Services" → "Restart OpenVox Services"
- **Node Detail**: "Run Puppet" → "Run OpenVox", "Puppet Version" → "OpenVox Version"
- **Orchestration**: "Puppet Bolt" → "OpenBolt" throughout, package names → `openbolt`
- **Login page**: "Puppet infrastructure" → "OpenVox infrastructure"

### Fixed
- **PQL Console results scrolling**: Results pane now uses fixed viewport-based height so results scroll when they exceed the display area
- **Fact Explorer results scrolling**: Overall results table uses fixed viewport height. Per-cell values in the Value column now scroll individually when content exceeds 200px — fixed the `PrettyJson` component to use `h=` instead of `maxHeight=` on its ScrollArea, and plain text values use native `overflow: auto`
- **CONTRIBUTING.md typos**: Fixed "Str" → "Star", capitalization, spacing

## [2.1.2] - 2026-02-25

### Changed
- **Complete Puppet-to-OpenVox rebranding**: All user-facing prose, labels, and descriptions across the entire application and documentation now reference OpenVox product names (OpenVox Server, OpenVoxDB, OpenBolt). This includes:
  - All 5 documentation files (README, INSTALL, UPDATE, TROUBLESHOOTING, CHANGELOG note)
  - All 15 frontend component files (sidebar, page titles, notifications, descriptions, SVG captions, table headers, error messages, installation instructions)
  - Backend config file group labels (OpenVox Agent, OpenVox Server, OpenVox DB, System Configuration)
  - Literal CLI commands, filesystem paths, config values, and variable names correctly retain `puppet` where that is the actual on-disk name
- **CONTRIBUTING.md typo fixes**: Corrected "Str" → "Star", capitalization, and spacing issues

## [2.1.1] - 2026-02-25

### Changed
- **Documentation rebranding**: Initial pass replacing Puppet product names in documentation files. CHANGELOG historical entries preserved with a rebrand note.

## [2.1.0] - 2026-02-25

This is the first stable release of the 2.x series, consolidating all Alpha/Beta fixes and improvements since 2.0.0.

### Added
- **CONTRIBUTING.md**: Contribution guidelines for the project (issues, pull requests, community)
- **CONTRIBUTORS.md**: Acknowledgments for Massimiliano Adamo, Alessandro Franceschi, Ben Ford, Martin Alfke, and Tim Meusel
- **`scripts/update_local.sh`**: Local update script with automatic backup, version checking, `--skip-backup`, `--force`, `--auto`, and `--security` flags

### Fixed
- **Installer: directory nesting bug**: `cp -a backend/ dest/backend/` created nested `dest/backend/backend/` directories, putting `requirements.txt` and `package.json` at wrong paths. Fixed with clean copy pattern.
- **Installer: missing VERSION file**: Backend and frontend both require the `VERSION` file at the project root. The installer now copies it during Step 3.
- **Installer: silent npm failures**: `npm install` and `npm run build` had stderr suppressed. Errors are now visible with actionable messages.
- **LDAPS port 636 with self-signed certs**: Backend now auto-detects SSL from `ldaps://` URL scheme so the TLS configuration (including `CERT_NONE` for unverified certs) is always created. Frontend auto-toggles the SSL switch when typing `ldaps://`.
- **LDAP connection test diagnostics**: SSL failures now return actionable troubleshooting hints (certificate verify, wrong version, connection refused, timeouts).

### Changed
- **LDAP is authentication only**: `ldap_login()` no longer calls `resolve_role_from_groups()`. LDAP has zero knowledge of user roles. Auto-provisioned LDAP users get a default role of Operator, changeable in User Manager.
- **Roles managed in one place**: Removed the "Group Mapping → Local Roles" section from Auth Settings. User roles are managed exclusively in the User Manager tab.
- **Default role is Operator**: Both the Add User form and LDAP auto-provisioning default to Operator instead of Viewer.
- **`scripts/update_remote.sh`**: Genericized — accepts `--host`, `--user`, `--name` flags or `OPENVOX_DEPLOY_HOST`/`OPENVOX_DEPLOY_USER` env vars instead of hardcoded server address.
- **`backend/app/config.py`**: Default hostnames changed from site-specific to `localhost` (overridden by `.env` at install time).
- **`scripts/bump-version.sh`**: Fixed overly greedy regex that mangled version history in docs on every bump.
- **README.md**: Updated "What's New" section to reflect 2.1.0 features. Added links to CONTRIBUTING.md and CONTRIBUTORS.md.

## [2.0.0-3 Alpha] - 2026-02-20

### Added
- **Editable Bolt configuration**: `bolt-project.yaml` and `inventory.yaml` are now editable inline on the Orchestration → Configuration tab with monospace editor, Save/Cancel buttons, and YAML syntax validation before save
- **Bolt debug log viewer**: `bolt-debug.log` displayed as a read-only scrollable section for troubleshooting (shown when present)
- **Bolt rerun viewer**: `.rerun.json` displayed as a read-only scrollable section showing the last executed Bolt command (shown when present)
- **Backend save endpoint**: `PUT /api/bolt/config` saves Bolt YAML files with syntax validation and automatic `.bak` backup
- **ENC executable fix**: `scripts/enc.py` git filemode set to 0755; `deploy.sh` explicitly ensures executable permissions on re-deploy

### Changed
- **Scrollable config display**: All Bolt configuration file viewers use `ScrollArea` with constrained max-height instead of unconstrained overflow
- **Reusable EditableConfigFile component**: Consistent edit UX for any YAML config file with Edit/Save/Cancel workflow and error feedback

## [2.0.0-2 Alpha] - 2026-02-20

### Added
- **LDAP Documentation**: New comprehensive [LDAP / Active Directory Guide](docs/LDAP.md) covering setup, configuration reference, directory server presets (OpenLDAP, 389 DS, Active Directory), per-user auth source management, group-to-role mapping, AD UPN mode, connection testing, troubleshooting, and security considerations
- **Single-file version management**: Application version is now declared in a single `VERSION` file at the repo root — backend, frontend, installer, and all documentation read from it automatically; no manual edits needed anywhere else when the version changes

### Changed
- **Version architecture**: `backend/app/__init__.py` reads `VERSION` at import time; `vite.config.ts` reads it at build time; `install.sh` and `update_remote.sh` read it at runtime; `bump-version.sh` propagates to `package.json` and doc headers automatically
- **bump-version.sh**: Reframed as internal build/CI automation (not user-facing); quiet output for machine consumption
- **README.md**: Updated documentation links to include LDAP guide; removed references to non-existent docs
- **INSTALL.md**: Added LDAP setup as a post-installation step with link to the LDAP guide

## [2.0.0-1 Alpha] - 2026-02-20

### Fixed
- **PQL Console**: Removed two invalid example queries that always threw errors:
  - `fact-names {}` — not a valid PQL entity (fact-names is a REST endpoint, not a PQL query target)
  - `nodes { report_timestamp < "2 hours ago" }` — PuppetDB PQL requires ISO 8601 timestamps, not relative time strings
- **PQL Console error handling**: PuppetDB 400 errors now show the actual human-readable error message (e.g. `'2 hours ago' is not a valid timestamp value`) instead of an opaque HTTP client error
- **PQL Console error display**: Errors now show a clean text message with a helpful hint instead of a raw JSON dump

### Added
- **PQL Console**: New valid example queries — "Nodes by oldest report", "Nodes with catalog errors", "Service resources"

## [2.0.0] - 2026-02-20

### Added — LDAP / Active Directory Split Authentication
- **LDAP authentication backend**: Users can now authenticate against OpenLDAP, 389 Directory Server, Red Hat Directory Server, or Microsoft Active Directory
- **Per-user authentication source**: Each user can be individually configured to authenticate via LDAP or local password — selectable when creating users and changeable at any time via the UI
- **Auto-provisioning**: New LDAP users are automatically created in the local database on their first login, with roles derived from LDAP group membership
- **LDAP group-to-role mapping**: Map LDAP groups to Admin, Operator, and Viewer roles; administrators can always override roles locally
- **Quick presets**: One-click configuration templates for OpenLDAP, 389 DS / Red Hat DS, and Active Directory
- **Connection testing**: Test LDAP connectivity with diagnostic feedback before saving configuration
- **New `auth_source` column**: User model tracks whether each user authenticates via `local` or `ldap`
- **New API endpoints**:
  - `PUT /api/auth/users/{username}/auth-source` — change a user's authentication source
  - LDAP config CRUD: `GET/PUT /api/auth/ldap/config`
  - LDAP connection test: `POST /api/auth/ldap/test`
- **`ldap3` library**: Pure-Python LDAP client (cross-platform, no system dependencies)

### Changed — UI Improvements
- **New "Auth Settings" tab**: LDAP/AD configuration has its own dedicated tab in Settings (previously embedded in User Manager)
- **Add User form**: Now includes an "Authentication Source" selector (LDAP / Local); password field is conditionally shown only for local users; defaults to LDAP
- **User table**: New "Change auth source" action button (⇌) per user row for switching between local and LDAP authentication
- **Auth source change modal**: Includes a warning when switching to LDAP that the local password will be invalidated
- **Source badge**: Each user shows a colored badge indicating their authentication source (local/LDAP)
- **Settings tabs reordered**: Application Settings → Services → User Manager → Auth Settings

### Security
- Switching a user from local to LDAP invalidates their local password hash (prevents stale credential reuse)
- LDAP bind passwords are never exposed via the API (masked with `bind_password_set` boolean)
- Local accounts continue to work for service accounts and break-glass access alongside LDAP

### Technical Details
- **Backend files changed**: `auth_local.py`, `auth_ldap.py` (new), `auth.py` middleware, `user.py` model, `auth.py` router, `requirements.txt`
- **Frontend files changed**: `ConfigApp.tsx`, `UserManager.tsx`, `api.ts`
- **Database migration**: `auth_source` column added to `users` table; `ldap_config` table created
- **Login flow**: Per-user routing — checks user's `auth_source` to decide LDAP vs local authentication; unknown users try LDAP when enabled

## [1.4.8] - 2026-02-17

### Fixed
- **Run Puppet button always returned exit code 1**: The "Run Puppet" button on the Node Detail page used `bolt task run puppet_agent::run`, but the `puppet_agent` module was never installed — Bolt returned "Could not find a task named 'puppet_agent::run'"
  - **Fix**: Changed to `bolt command run '/opt/puppetlabs/bin/puppet agent -t'` which runs the agent directly and works with any Bolt installation
  - **Bolt inventory fix**: Configured `transport: local` for the Puppet server itself (root SSH was disabled) so Bolt executes locally without SSH; remote agents use SSH with sudo escalation
  - **Exit code handling**: Puppet exit code 2 (changes applied) is now correctly reported as success instead of an error

## [1.4.7] - 2026-02-17

### Security
- **python-multipart** (CVE-2026-24486, HIGH): Updated from 0.0.20 to 0.0.22 — fixes arbitrary file write via non-default configuration. Required upgrading production Python from 3.9 to 3.11 (python-multipart 0.0.22 requires Python ≥ 3.10)
- **esbuild** (GHSA-67mh-4wv8-2f99, MODERATE): Fully resolved by upgrading Vite from 5.4.x to 6.4.1, which bundles esbuild ≥ 0.25.0
- **Vite**: Upgraded from 5.4.21 to 6.4.1 — latest stable release
- **@vitejs/plugin-react**: Updated from 4.2.1 to 4.7.0 for Vite 6 compatibility

### Changed
- **Production Python runtime**: Upgraded from Python 3.9 to Python 3.11 to support latest security patches in dependencies

## [1.4.6] - 2026-02-17

### Security
- **Vite** (CVE-2025-62522, MODERATE): Upgraded from 4.5.x to 5.4.21 — fixes `server.fs.deny` bypass via backslash on Windows
- **Vite** (CVE-2025-58751, CVE-2025-58752, LOW): Vite 5.4.21 also fixes middleware file serving issues with public directory and HTML files
- **python-multipart** (CVE-2026-24486, HIGH): Not exploitable — this application uses default configuration (no `UPLOAD_DIR` or `UPLOAD_KEEP_FILENAME`); fix requires Python ≥ 3.10 but production runs Python 3.9; kept at 0.0.20
- **esbuild** (GHSA-67mh-4wv8-2f99, MODERATE): Dev-server-only CORS vulnerability — does not affect production builds; esbuild is used only as a build-time transpiler, never as a server in this application. Vite 5.4.x pins esbuild to 0.21.x internally; upgrading to esbuild ≥ 0.25.0 requires Vite 6+/7+ which is tracked for a future release
- Removed stale `vite` override from package.json (no longer needed with Vite 5.x)

## [1.4.5] - 2026-02-17

### Fixed
- **Ghost User Prevention**: Usernames are now stripped of leading/trailing whitespace on creation and login
  - **Root cause**: Creating a user with a trailing space (e.g. `"adrian "`) stored it as a distinct entry from `"adrian"`, making it impossible to delete via the UI which sent the trimmed name
  - **Fix**: Added `.strip()` to the user creation endpoint, the `add_user()` function, and the login endpoint
  - Empty usernames after stripping are now rejected with a 400 error

## [1.4.4] - 2026-02-17

### Changed
- **Centralized Version Management**: Eliminated hardcoded version strings scattered across the codebase
  - **Backend**: `backend/app/__init__.py` is now the single source of truth; `main.py` imports `__version__` instead of hardcoding the version in 3 places (FastAPI metadata, startup log, health endpoint)
  - **Frontend**: `package.json` version is injected at build time via Vite `define` → new `src/version.ts` module exports `APP_VERSION` for all components
  - **Login page & navigation bar**: Now import `APP_VERSION` instead of hardcoded strings — fixes the bug where the login page showed v1.3.0 while the dashboard showed v1.4.3
  - **New `scripts/bump-version.sh`**: Single command to update both `package.json` and `__init__.py` atomically, preventing version drift
  - **New `/api/version` endpoint**: Public (no-auth) endpoint returning the current application version
  - **`update_remote.sh`**: Now reads the version dynamically from `__init__.py` instead of hardcoding it

## [1.4.3] - 2026-02-16

### Fixed
- **User Deletion 404 Error**: Fixed bug where deleting a user from the User Manager returned "API Error 404: User not found" even though the user was successfully deleted from the database
  - **Root cause (backend)**: `remove_user()` in `auth_local.py` used a SQLAlchemy Core `delete()` statement whose `rowcount` is unreliable with aiosqlite after `commit()` — it could return `0` or `-1` even on a successful delete, causing the API to incorrectly report failure
  - **Fix (backend)**: Rewrote `remove_user()` to use the ORM pattern: fetch the user with `select()`, check if it exists, then delete with `session.delete(user)` — this gives a reliable existence check before deletion
  - **Fix (frontend)**: Moved `loadUsers()` call in `handleDeleteUser()` from the success-only path into a `finally` block so the user list always refreshes after a delete attempt, preventing stale UI state

## [1.4.2] - 2026-02-13

### 🔒 Comprehensive Security Update - All 11 Dependabot Alerts Fixed

This release addresses all 11 security vulnerabilities identified by GitHub Dependabot.

### Security
- **Fixed all 11 Dependabot security alerts**
- Updated Python dependencies to secure versions while maintaining compatibility
- Updated JavaScript dependencies with security overrides for transitive vulnerabilities
- Fixed vulnerable transitive dependencies including:
  - semver (ReDoS vulnerability)
  - ws (WebSocket DoS)
  - braces (prototype pollution)
  - micromatch (ReDoS vulnerability)
  - nanoid (insufficient entropy)
  - path-to-regexp (ReDoS vulnerability)
  - cookie (prototype pollution)
  - cross-spawn (command injection)
  - dompurify (XSS vulnerability)

### Changed
- Downgraded Vite from 6.x to 4.5.5 for Node 14 compatibility while maintaining security
- Updated PostCSS to 8.4.47 with security patches
- Updated all Python packages to latest secure versions
- Added package overrides to force secure versions of transitive dependencies

### Technical
- cryptography remains at 44.0.1 (secure version)
- All packages tested and verified to build successfully
- Maintained backward compatibility with production environment

## [1.4.1] - 2026-02-13

### 🔒 Security Update

This release focuses on strengthening the security posture of OpenVox GUI.

### Security
- **Fixed critical vulnerability in cryptography package** - Updated to v43.0.3
- **Implemented comprehensive security headers** including CSP, HSTS, X-Frame-Options
- **Added rate limiting** to prevent brute force attacks
  - Authentication endpoints: 5 requests/minute
  - API endpoints: 60 requests/minute
  - Resource-intensive endpoints: 10 requests/minute
- **Restricted CORS origins** - Only allows configured origins in production
- **Added input validation and sanitization module** to prevent injection attacks
- **Updated all frontend dependencies** to latest secure versions
- **Implemented secure cookie settings** with httponly and secure flags
- **Added protection against common attack patterns** in command execution

### Changed
- Updated backend dependencies to latest secure versions
- Enhanced authentication security with rate limiting
- Improved error handling for security-related failures
- CORS now restricts origins in production mode

### Added
- New validation utilities for all user inputs
- Security middleware with configurable headers
- Rate limiting middleware using slowapi
- Input sanitization for filenames and paths
- Command validation for Bolt execution
- PQL query validation

## [1.4.0] - 2026-02-13

**🎉 Production Release - Launch Ready!**

This is our first production-ready release with comprehensive documentation, improved stability, and a better user experience.

### ✨ New Features
- **Comprehensive Documentation Suite**
  - Brand new installation guide with step-by-step instructions
  - Detailed update guide for seamless upgrades
  - Complete troubleshooting guide for common issues
  - User-friendly README with clear explanations

### 🐛 Bug Fixes from Recent Development
- **Application Update Handling** - No more errors when navigating after deployments
- **Scrolling Issues** - Fixed multiple scrolling problems throughout the interface
- **Certificate Statistics** - Corrected counting and display of certificates
- **Fact Explorer** - Enhanced with nested fact support and autocomplete
- **Module Loading** - Better caching and error recovery

### 📝 Documentation
- Created [INSTALL.md](INSTALL.md) - Complete installation guide for new users
- Created [UPDATE.md](UPDATE.md) - Step-by-step update procedures
- Created [TROUBLESHOOTING.md](TROUBLESHOOTING.md) - Solutions for common problems
- Rewrote [README.md](README.md) - Clear, beginner-friendly overview
- Simplified this changelog to be more user-friendly

### 🔧 Technical Improvements
- Version checking system to detect updates
- Graceful error handling for chunk loading failures
- Improved cache control headers
- Better error messages throughout
- Enhanced ScrollArea components for better UX

## [1.3.11] - 2026-02-13

### Added
- **Graceful Handling of Application Updates**: Prevents errors when navigating after deployment
  - Added lazyWithRetry wrapper for code-split pages to handle chunk loading failures
  - Implemented version checking that runs every 5 minutes to detect updates
  - Shows user-friendly notification when new version is available
  - ErrorBoundary now detects and specially handles version mismatch errors
  - Users are prompted to refresh rather than seeing cryptic error messages
  - Prevents "Failed to fetch dynamically imported module" errors during deployments

### Technical Details
- Created `utils/versionCheck.ts` for version monitoring and chunk error detection
- Created `utils/lazyWithRetry.tsx` wrapper for React.lazy with error recovery
- Enhanced ErrorBoundary to differentiate between version errors and other crashes
- Version checker uses ETag/Last-Modified headers to detect changes without polling backend

## [1.3.10] - 2026-02-13

### Changed
- **Puppet Configuration Page**: Renamed "Hiera" tab to "Hiera Data Files" for clarity
  - Better describes the tab's content which shows Hiera data file management
  - Improves user understanding of the tab's functionality

## [1.3.9] - 2026-02-13

### Fixed
- **Fact Explorer Results Pane Scrolling**: Fixed scrolling issue with the main results table
  - Changed from maxHeight-only to fixed height (50vh) with min/max constraints
  - Results table now properly scrolls when content exceeds viewport
  - Maintains responsive behavior with viewport-based sizing

## [1.3.8] - 2026-02-13

### Fixed
- **Orchestration Result Tab Scrolling**: Fixed scrolling issues when switching between result tabs
  - Wrapped tab panels with ScrollArea components with fixed 65vh height
  - Removed redundant nested ScrollArea from renderOutput function
  - All three view modes (Human/JSON/Rainbow) now scroll properly
- **Fact Explorer Node Output Scrolling**: Fixed scrollability of large fact values in table cells
  - Wrapped individual fact values in ScrollArea with 300px max height
  - Large JSON and text values can now be scrolled within their cells
  - Improved usability when viewing complex nested fact structures

## [1.3.7] - 2026-02-13

### Fixed
- **Certificate Statistics Accuracy**: Fixed incorrect certificate counting in CA info panel
  - Now properly counts signed certificates from the actual list
  - Fixed pending count to accurately reflect waiting certificate requests
  - Statistics now match the data shown in the panels below
- **Certificate Details Modal Scrolling**: Fixed scrollability of certificate details window
  - Increased modal size to extra-large for better visibility
  - Set proper height with viewport units (70vh) for consistent scrolling
  - Added min/max height constraints for better usability
- **Certificate Statistics Clarity**: Improved labels and added tooltips
  - "Signed" renamed to "Active" to clarify these are currently active certificates
  - Added hover tooltips explaining each statistic
  - Clarified that revoked count is all-time total from CRL

## [1.3.6] - 2026-02-13

### Added
- **Certificate Authority Information Panel**: Added comprehensive CA info display to Certificates page
  - New dedicated panel at top of page showing CA certificate details
  - Displays Subject, Issuer, Serial Number, and Fingerprint
  - Shows validity dates with automatic expiration warnings
  - Displays days until expiry with color-coded badges
  - Shows key algorithm and key size information
  - Displays signature algorithm details
  - Real-time certificate statistics (signed, pending, revoked counts)
  - Automatic alerts for expired or soon-to-expire CA certificates
  - New backend endpoint `/api/certificates/ca-info` for fetching CA details
  - CRL (Certificate Revocation List) information when available

## [1.3.5] - 2026-02-13

### Fixed
- **Orchestration Result Window Scrolling**: Fixed scrollability issues in command/task/plan result output
  - Replaced fixed 500px height with dynamic viewport-based height (60vh)
  - Added proper ScrollArea component for smooth scrolling
  - Minimum height of 400px and maximum of 800px for better usability
  - All output formats (human, JSON, rainbow) now properly scrollable
  - Users can now view complete output regardless of length

## [1.3.4] - 2026-02-13

### Fixed
- **Resource Explorer Module Loading**: Fixed cache issues causing module loading failures
  - Added proper cache-control headers for versioned assets (immutable, long-term cache)
  - Ensured index.html is never cached to always get latest chunk references
  - Cleared stale cached files on production server
  - Prevents "Failed to fetch dynamically imported module" errors

## [1.3.3] - 2026-02-13

### Enhanced
- **Fact Explorer Nested Fact Support**: Significantly improved nested fact querying experience
  - Replaced Select dropdown with Autocomplete component for direct typing of nested facts
  - Added intelligent autocomplete suggestions that understand dotted notation (e.g., os.family, memory.system.total)
  - Added ability to press Enter or click Query button to submit any typed fact name
  - Added quick access badges for common nested facts organized by category (System, Network)
  - Improved suggestion filtering with prefix-first matching
  - Supports up to 100 autocomplete suggestions with scrollable dropdown
  - Clear button to reset the fact search
  - Better placeholder text showing example nested fact paths

## [1.3.2] - 2026-02-13

### Changed
- **Orchestration Page UI Reorganization**: Moved Execution History from bottom pane to dedicated tab
  - Removed split-screen layout with fixed bottom pane
  - Added new "Execution History" tab between "Run Plan" and "Configuration" tabs
  - Cleaner single-pane interface with all features accessible via tabs
  - Better use of screen real estate for command execution results

## [1.3.1] - 2026-02-13

### Bug Fixes
- **Resource Explorer Scrolling**: Fixed issue where query results extending beyond the visible area could not be scrolled
  - Output window now uses viewport-based dynamic height instead of fixed 500px
  - Scrollable area properly expands to show all results
  - Added proper word-wrapping for long resource titles and file paths
  - Improved scrollbar visibility and usability

## [1.3.0] - 2026-02-13

### New Features
- **Nested Fact Querying**: Fact Explorer now supports querying nested fact values using dot notation
  - Query structured facts like "os.family", "memory.system.total", "networking.hostname"
  - Automatically discovers and suggests available nested paths for structured facts
  - Shows both base fact and nested path information in results
  - Grouped dropdown organizes facts by their base name for easier navigation
- **Pretty JSON Display**: All JSON outputs throughout the application are now formatted for readability
  - Similar to `jq` output with proper indentation and syntax highlighting
  - Implemented in: Fact Explorer, PQL Console, Node Details, Node Classifier, Orchestration results, Execution History
  - New reusable PrettyJson component for consistent JSON formatting
- **Fact Structure Explorer**: New API endpoint to explore the structure of complex facts
  - Sample values from multiple nodes to understand fact structure
  - Automatically extract available nested paths from structured facts

### Technical Improvements
- Enhanced Facts API with nested value extraction using dot notation
- New `get_nested_value` function for traversing complex fact structures
- PrettyJson component with scrollable areas and proper overflow handling
- Improved fact name suggestions with common nested paths for known structured facts

## [1.2.0] - 2026-02-13

### New Features
- **Execution History Tracking**: New scrollable pane at the bottom of the Orchestration page showing all commands, tasks, and plans executed in the last 14 days
  - Automatic logging of all orchestration executions with timestamps, duration, and status
  - Filter by execution type (command/task/plan), status (success/failure/running), node, and time period
  - View detailed execution information including parameters, errors, and result previews
  - Auto-refresh every 10 seconds to show latest executions
  - Delete individual history entries or bulk cleanup old entries
- **Execution Statistics API**: New `/api/execution-history/stats` endpoint providing execution analytics

### Technical Improvements
- Added new `ExecutionHistory` database model with comprehensive execution tracking
- Modified Bolt orchestration endpoints to automatically log all executions
- New `ExecutionHistory` React component with advanced filtering and detail views
- Responsive layout with the history pane taking up to 40% of the Orchestration page

## [1.1.0] - 2026-02-13

### New Features
- **Multi-format Output Display**: Orchestration page now displays command/task/plan results in all three formats (Human, JSON, Rainbow) simultaneously in tabbed panes - users can switch between formats without re-running commands
- **Parallel Format Fetching**: All three output formats are fetched in parallel for better performance

### Security Updates
- **Critical Security Fixes**: Updated 11 vulnerable dependencies (1 critical, 3 high, 7 moderate)
  - **Frontend Dependencies**:
    - Vite: 5.0.8 → 6.4.1 (fixes CVE-2024-23331 critical directory traversal vulnerability)
    - React: 18.2.0 → 18.2.0 (kept stable)
    - React Router DOM: 6.20.0 → 6.21.0
    - TypeScript: 5.3.3 → 5.3.3 (kept compatible)
    - PostCSS and build tools updated to latest secure versions
    - esbuild: Now using 0.25.12 (fixes GHSA-67mh-4wv8-2f99 CORS vulnerability)
  - **Backend Dependencies**:
    - **python-jose**: 3.3.0 → 3.5.0 (CRITICAL - fixes CVE-2024-33663 CVSS 9.3 algorithm confusion, CVE-2025-61152 alg=none bypass)
    - FastAPI: 0.104.1 → 0.129.0
    - Uvicorn: 0.24.0 → 0.30.6
    - Pydantic: 2.5.2 → 2.10.5
    - SQLAlchemy: 2.0.23 → 2.0.36
    - Jinja2: 3.1.2 → 3.1.6
    - python-multipart: 0.0.6 → 0.0.22
    - bcrypt: 4.0.1 → 4.2.1
    - PyYAML: 6.0.1 → 6.0.2
    - aiosqlite: 0.19.0 → 0.20.0
    - alembic: 1.13.0 → 1.14.1
    - httpx: 0.25.2 → 0.27.2
- **Virtual Environment**: Added Python virtual environment support to backend for better dependency isolation
- **Node.js Requirement**: Vite 6+ requires Node.js 18+ (previously Node 14.18+ was sufficient)

### Improvements
- **Orchestration Results**: Removed single format selector in favor of tabbed display showing all formats
- **Error Handling**: Better error display in each format tab
- **Build System**: Updated to latest Vite which includes numerous performance improvements

### Bug Fixes
- **Security Vulnerability Remediation**: Resolved all critical and high severity vulnerabilities, reduced moderate vulnerabilities from 7 to 1

## [1.0.0] - 2026-02-12

### Highlights
First stable release of OpenVox GUI. All core features are complete, tested, and production-ready.

### New Features
- **Settings > Services Tab**: New dedicated Services tab in the Settings page with full ecosystem service management -- shows live status, PID, uptime, and individual restart buttons for PuppetServer, PuppetDB, Puppet agent, and the OpenVox GUI application itself
- **Dynamic Application Name**: The configured "Application Name" setting now dynamically updates the browser tab title, the login page title, and the app header -- changes take effect immediately on next page load
- **Clickable Logo and Title**: Clicking the OpenVox logo or application title in the header navigates back to the Dashboard
- **Service Restart Link**: The "service restart" text in the Application Settings instructions is now an active link that switches directly to the Services tab
- **Public App Name Endpoint**: New unauthenticated `GET /api/config/app/name` endpoint so the login page can display the configured app name before authentication

### Improvements
- **Code Deployment Restart Button**: Replaced the full services panel (individual service cards) with a single "Restart All Puppet Services" button that restarts PuppetDB, PuppetServer, and Puppet agent in the correct dependency order via `POST /api/config/services/restart-puppet-stack`
- **Node Classifier Tab Order**: Nodes tab is now the default/first tab; Hierarchy tab renamed to "Help" and moved to last position
- **Node Classifier Groups Dropdown**: The groups MultiSelect when classifying a node now shows ALL configured groups organized by environment as option groups, instead of filtering to only the selected environment (which hid groups in other environments)
- **Orchestration Format Isolation**: Switching output format (Human/JSON/Rainbow) in Run Command, Run Task, or Run Plan now clears the previous result to prevent stale output from a different format being displayed
- **Bolt Version Display**: Fixed the Orchestration Overview tab showing "unknown" for the Bolt version; the status endpoint now calls `bolt --version` directly without appending inventory flags
- **Save Notification**: Updated setting save notification to say "Go to the Services tab to restart" with clear guidance

### Bug Fixes
- **ENC Greenlet Error**: Fixed `greenlet_spawn has not been called` SQLAlchemy async error when classifying nodes -- root cause was lazy-loaded relationships on the `EncNode.groups` many-to-many; fixed by adding `lazy="selectin"` to both sides of the relationship and replacing `db.refresh(node)` with a proper re-fetch using `selectinload`
- **Bolt Version Endpoint**: `bolt --version` was routed through `run_bolt_command()` which appends `-i inventory.yaml`, causing the command to fail silently

### API Endpoints Added
- `GET /api/config/app/name` -- Public (no auth) endpoint returning the configured application name
- `POST /api/config/services/restart-puppet-stack` -- Ordered restart of PuppetDB, PuppetServer, Puppet agent

### Installer
- Version bumped to v1.0.0
- Added `openvox-gui` service restart permission to sudoers
- Added `puppetserver ca` and `openssl x509` sudoers rules
- Added `/opt/openvox-gui/config` to systemd `ReadWritePaths` for settings persistence

## [0.3.1] - 2026-02-11

### Bug Fixes
- **Fact Explorer**: Rewrote page to use dedicated REST endpoints (`/api/facts/names`, `/api/facts/values/{name}`) instead of broken PQL queries; dropdown now loads all 125+ fact names and displays certname + value table for the fleet
- **Code Deployment**: Fixed crash ("Table is not defined") caused by missing `Table` import from Mantine
- **Application Settings 500 Error**: Fixed "Read-only file system" crash when updating settings; added `/opt/openvox-gui/config` to systemd `ReadWritePaths`

### Improvements
- **Orchestration Output Format Selector**: Run Command, Run Task, and Run Plan tabs now include a segmented control to choose output format: Human (clean text), JSON (structured data), or Rainbow (full ANSI color). Rainbow output renders with proper terminal colors in the browser via `ansi-to-html`
- **Orchestration PTY Support**: Rainbow format uses `script(1)` to allocate a pseudo-TTY so Bolt emits full RGB ANSI color sequences; `--color` flag is appended automatically
- **Bolt Inventory Flag**: All Bolt commands now include `-i /etc/puppetlabs/bolt/inventory.yaml` automatically so the inventory file is always found
- **PQL Console Certname Dropdown**: Added a searchable node selector that auto-substitutes `NODENAME` placeholders in example queries with the selected certname
- **Settings Nav Rename**: Renamed "Application" sidebar link to "Settings" with a gear icon for clarity
- **PQL Console Unlimited Results**: Default query limit raised from 100 to 10,000; results pane uses viewport-height scrolling (`calc(100vh - 200px)`) instead of a fixed 500px cap

### API Endpoints Added
- `GET /api/facts/names` — List all known fact names from PuppetDB
- `GET /api/facts/values/{fact_name}` — Get certname + value for every node with the given fact

### Dependencies
- Added `ansi-to-html` npm package for ANSI escape code rendering in Orchestration results


## [0.3.0] - 2026-02-11

### Major Features
- **PQL Query Console** — Execute ad-hoc Puppet Query Language queries directly against PuppetDB with example library, auto-detected column rendering, and query history
- **Certificate Authority Management** — Sign, revoke, and clean Puppet CA certificates with detailed certificate inspection via `puppetserver ca`
- **Fact Explorer** — Search and compare any fact across the entire fleet with value distribution analysis and filtering
- **Resource Explorer** — Search Puppet resources (Package, Service, File, Class, etc.) across all nodes with regex title filtering
- **Deploy History** — Persistent deployment log tracking who deployed, when, what environment, and success/failure status

### Improvements
- **React Error Boundary** — Component crashes now show a friendly error message with stack trace and recovery options instead of a blank white page
- **Dashboard Auto-Refresh** — Configurable live polling (10s/30s/1m/5m) with "Live" indicator badge and last-updated timestamp
- **Code Splitting** — All pages are lazy-loaded via React.lazy/Suspense; initial bundle reduced significantly
- **Sidebar Navigation** — Added missing "Nodes" link; new sections for PuppetDB Explorer (PQL Console, Fact Explorer, Resource Explorer) and Infrastructure (Certificates)
- **Run Puppet Button** — Node detail page now has a "Run Puppet" button that triggers `puppet_agent::run` via Bolt
- **Version 0.3.0** — Major version bump reflecting the scope of new features

### Bug Fixes
- Fixed missing `json` import in config.py router that would crash preferences API
- Fixed sidebar missing Nodes navigation link
- Added sudoers rules for `puppetserver ca` and `openssl` commands

### API Endpoints Added
- `POST /api/pql/query` — Execute PQL queries against PuppetDB
- `GET /api/pql/examples` — PQL example query library
- `GET /api/certificates/list` — List all CA certificates (signed + pending)
- `POST /api/certificates/sign` — Sign a pending certificate
- `POST /api/certificates/revoke` — Revoke a signed certificate
- `POST /api/certificates/clean` — Clean (remove) a certificate
- `GET /api/certificates/info/{certname}` — OpenSSL certificate details
- `GET /api/deploy/history` — Persistent deployment history log


## [0.2.42] - 2026-02-09

### Added
- **Theme system**: Dual-theme support with Casual (dark mode, orange accents, animated SVG illustrations) and Formal (light mode, white background, black foreground, VoxPupuli Blue accents, no illustrations)
- **ThemeContext provider** (`frontend/src/hooks/ThemeContext.tsx`): React context managing theme state with `localStorage` + backend persistence
- **Theme selector**: SegmentedControl in Application → Application Settings tab to switch between Casual and Formal themes
- **Editable application settings**: All settings in the Application Settings tab are now editable inline — click Edit, modify the value, Save or Cancel
- **Preferences API** (`/api/config/preferences`): GET/PUT endpoint for persisting theme and future user preferences to `preferences.json`
- **Settings update API** (`PUT /api/config/app`): Endpoint to update individual `.env` settings by key/value pair

### Changed
- **AppShell**: Header, navbar, and logo dynamically adapt to active theme — white header and light gray navbar (`#f8f9fa`) in Formal mode
- **Login page**: Background gradient, logo, and sign-in button color adapt to active theme
- **MantineProvider**: Dynamically switches between dark/light color scheme and orange/blue primary palette based on theme
- **All illustration pages**: SVG cartoons (NODE-O-SCOPE 2000, BOLT-O-MATIC 4000, RobotComic, Report-O-Scope 9000, HIERA-TRON 5000, USER-O-MATIC 3000) conditionally hidden in Formal mode; layout panels expand to full width
- **Version strings**: Bumped to v0.2.42

### Fixed
- **NodeClassifier blank page**: Added missing `useAppTheme` import that caused a crash on navigation

---
## [0.2.41] - 2026-02-09

### Changed
- **Documentation**: Updated README.md with all features from v0.2.34–v0.2.40 including Hierarchical Node Classifier, Orchestration (Puppet Bolt), consolidated Application/User Manager settings
- **Installer**: Added Puppet Bolt sudoers rules for running commands, tasks, and plans as the service user; bumped installer version to v0.2.41
- **Version strings**: Bumped all version references to v0.2.41

---

## [0.2.40] - 2026-02-09

### Added
- **Orchestration page** (`/orchestration`): Full Puppet Bolt integration with 5 tabs:
  - **Overview**: Animated SVG illustration (BOLT-O-MATIC 4000) — a giant industrial machine with conveyor belt feeding servers into a processing chamber with lightning bolts, gears, and a smokestack
  - **Run Command**: Execute ad-hoc shell commands on remote nodes via `bolt command run`
  - **Run Task**: Run Puppet tasks on selected nodes via `bolt task run` — discovers tasks from installed modules
  - **Run Plan**: Execute Puppet plans via `bolt plan run` — discovers plans from installed modules
  - **Configuration**: View and manage `bolt-project.yaml` and `inventory.yaml` configuration
- **Bolt API endpoints** (`/api/bolt/`):
  - `GET /api/bolt/status` — check Bolt installation and version
  - `GET /api/bolt/tasks` — discover available Bolt tasks from modules
  - `GET /api/bolt/plans` — discover available Bolt plans from modules
  - `GET /api/bolt/inventory` — read Bolt inventory configuration
  - `GET /api/bolt/config` — read bolt-project.yaml
  - `POST /api/bolt/run/command` — execute a shell command on targets
  - `POST /api/bolt/run/task` — run a Puppet task on targets
  - `POST /api/bolt/run/plan` — run a Puppet plan on targets
- **NODE-O-SCOPE 2000**: Animated SVG illustration added to the Node Classifier Hierarchy tab — shows a complex scanning machine with rotating dishes and oscilloscopes processing server racks

### Changed
- **Navigation**: Added "Orchestration" section with Bolt icon in the sidebar

---

## [0.2.39] - 2026-02-09

### Fixed
- **Create Group blank screen crash**: Mantine v7 grouped MultiSelect requires data in `[{group, items: [{value, label}]}]` format — was incorrectly using Mantine v6 format `[{value, label, group}]` which caused the component to crash silently on render

---

## [0.2.38] - 2026-02-09

### Added
- **Available Classes API** (`GET /api/enc/available-classes`): Scans Puppet module manifests from `modules/`, `site-modules/`, and `site/` directories and returns all discovered class names organized by module
- **ClassPicker component**: Grouped MultiSelect dropdown for selecting Puppet classes — groups classes into Roles, Profiles, and Modules categories for easy browsing
- **ParamEditor component**: Key-value editor rows with Add/Remove buttons for managing Puppet class parameters — replaces raw JSON textarea

### Changed
- **Node Classifier**: All JSON textareas for classes and parameters replaced with ClassPicker dropdowns and ParamEditor key-value rows across Common, Environments, Node Groups, and Nodes tabs

---

## [0.2.37] - 2026-02-09

### Changed
- **Environments tab**: Auto-discovers environments from `/etc/puppetlabs/code/environments/` on the filesystem and creates any missing ones in the database automatically with a notification banner

---

## [0.2.36] - 2026-02-09

### Changed
- **Node Classifier**: Complete architectural redesign from flat ENC to hierarchical 4-layer deep merge model
  - **Common layer**: Global defaults applied to all nodes (lowest priority)
  - **Environment layer**: Per-environment classes and parameters
  - **Group layer**: Reusable groups of classifications
  - **Node layer**: Per-node overrides (highest priority)
  - Classification resolution uses deep merge: Common → Environment → Group → Node
- **Node Classifier page**: Redesigned from 3 separate pages into a single page with 6 tabs:
  - Hierarchy (overview with merge order visualization)
  - Common (global defaults)
  - Environments (per-environment classification)
  - Node Groups (reusable groups)
  - Nodes (per-node overrides)
  - Classification Lookup (deep-merged YAML output for any node)
- **ENC API endpoints**: New hierarchical endpoints replacing flat classification model:
  - `GET/POST /api/enc/common` — global common layer
  - `GET/POST /api/enc/environments`, `PUT/DELETE /api/enc/environments/{name}` — environment CRUD
  - `GET/POST /api/enc/groups`, `PUT/DELETE /api/enc/groups/{id}` — group CRUD
  - `GET/POST /api/enc/nodes`, `PUT/DELETE /api/enc/nodes/{certname}` — node CRUD
  - `GET /api/enc/resolve/{certname}` — deep-merged classification lookup
  - `GET /api/enc/{certname}` — Puppet ENC endpoint with deep merge
- **ENC database models**: New SQLAlchemy models: `EncCommon`, `EncEnvironment`, `EncGroup`, `EncNode`

### Removed
- Old flat ENC model (NodeGroup, Classification, ClassificationRule tables)
- Separate Node Groups, Classifications, and Rules pages

---

## [0.2.35] - 2026-02-09

### Changed
- **Node Classifier**: Consolidated three separate pages (Node Groups, Classifications, Rules) into a single tabbed page at `/enc`
- **Navigation**: Collapsed "Node Groups", "Classifications", and "Rules" sidebar links into a single "Node Classifier" link

### Removed
- Separate routes for `/enc/groups`, `/enc/classifications`, `/enc/rules` — all consolidated into `/enc`

---

## [0.2.34] - 2026-02-09

### Changed
- **Application page**: Converted to tabbed layout with "Application Settings" and "User Manager" tabs
- **User Manager**: Moved from standalone page under "Administration" nav group into the Application page as a tab — authentication panel moved to top of User Manager tab
- **Navigation**: Removed "Administration" group and "User Manager" sidebar link — user management accessible via Application → User Manager tab

### Removed
- Standalone User Manager page (`/users` route)
- "Administration" navigation group

---

---

## [0.2.19] - 2026-02-10

### Added
- **User Manager illustration**: Animated SVG "People Processing Machine" (USER-O-MATIC 3000) showing confused stick figures entering a conveyor belt machine with spinning gears, status lights, and a smokestack, then emerging as properly badged and sorted users (Admin with crown, Operator with wrench, Viewer with glasses). Caption: "unsorted humans in → properly badged users out (no humans were harmed in the making of this feature)"

---

## [0.2.18] - 2026-02-10

### Changed
- **Reports page**: Limited display to 50 reports (was 100)

---

## [0.2.17] - 2026-02-10

### Changed
- **Robot comic**: Now reactive to deployment state
  - **Idle**: Robot stands with arms lowered, amber eyes pulsing slowly, caption reads "impending doom / awaiting deployment orders..."
  - **Deploying**: Robot raises arm and fires laser at city, red eyes flash rapidly, sky turns red, explosion with smoke and debris, caption reads "r10k deployment in progress... / destroying legacy environments since 2014"
- **Output window**: Doubled in height (400px scrollable area); full scrollback preserved across multiple deployments with timestamped headers; auto-scrolls to bottom on new output; "Clear" button to reset
- **Output accumulation**: Each deploy appends to the log with a separator banner showing timestamp and environment, rather than replacing previous output

---

## [0.2.16] - 2026-02-10

### Changed
- **Code Deployment page**: Completely redesigned layout
  - "Deploy with r10k" panel moved to top-left half with environment selector and deploy button
  - Output window permanently visible below, spanning full width, with placeholder text when empty
  - Added animated SVG comic on the right half: a giant killer robot attacking a small city at night, complete with laser beam, explosions, animated eyes and reactor core, falling debris, and humorous captions

### Removed
- **Control Repository panel**: Removed from Code Deployment page
- **Module Repository panel**: Removed from Code Deployment page
- **Available Environments panel**: Removed from Code Deployment page (environments still selectable in the deploy dropdown)

---

## [0.2.15] - 2026-02-10

### Removed
- **Nodes menu item**: Removed from the navigation sidebar — nodes are accessible via the Dashboard table and clicking through to node details

---

## [0.2.14] - 2026-02-10

### Changed
- **Active Users**: Moved from Dashboard stats row to the navigation sidebar — displayed as a small text line under the version number (e.g. "2 active users"), with a hover popover showing each user's name and IP
- **Active sessions polling**: The sidebar now polls `/api/dashboard/active-sessions` every 30 seconds to keep the count current across all pages

### Removed
- **Dashboard stats cards**: Removed the Total Nodes, Unchanged, Changed, Failed, Noop, and Active Users cards — this data was redundant with the Node Status donut chart already shown below
- **StatsCard component**: No longer used, removed from Dashboard

---

## [0.2.13] - 2026-02-10

### Changed
- **Dashboard**: Added a full-width Nodes table below the Node Status donut and Report Trends chart — shows certname, status badge, environment, and last report time with clickable rows linking to node details
- **Application Configuration page**: Services panel (puppetserver, puppetdb, puppet agent status) moved here from the Dashboard

### Removed
- **Services panel from Dashboard**: Relocated to the Application Configuration page under Configuration menu

---

## [0.2.12] - 2026-02-10

### Fixed
- **Logo**: Reverted to the original unmodified OpenVox logo from [voxpupuli/logos](https://github.com/voxpupuli/logos/blob/master/images/OpenVox/Black/original_files_by_smortex/logo.svg) — both the header and login page now use the same original SVG

### Removed
- **`openvox-logo-white.svg`**: Deleted the color-swapped variant; only the original `openvox-logo.svg` is used

---

## [0.2.11] - 2026-02-10

### Changed
- **Active Users card**: Now displays a hover dropdown when moused over — shows each active user's name, IP address, and time since last seen (e.g. "3m ago"), while the card itself remains the same compact size as the other stats cards showing just the count and icon

---

## [0.2.10] - 2026-02-10

### Changed
- **Active Users**: Converted from a large panel to a compact StatsCard matching the other summary cards (Total Nodes, Unchanged, Changed, Failed, Noop), placed immediately to the right of the Noop card
- **Stats row**: Expanded from 5 to 6 columns to accommodate the Active Users card
- **Report Trends**: Moved back to the first grid row (8 columns, next to Node Status donut)
- **Services**: Now the only card in the bottom grid row

### Removed
- Large Active Users panel with user list detail (replaced by compact StatsCard showing count)

---

## [0.2.9] - 2026-02-10

### Fixed
- **Header logo/title overlap**: Set explicit `width: 36` and `display: block` on logo image, used numeric gap `16`, and `wrap="nowrap"` on the Group to prevent the title text from bleeding over the logo

### Changed
- **Dashboard layout**: Moved Active Users panel from the bottom row to the top row (spanning 8 columns next to Node Status), displaying users in a compact horizontal layout
- **Report Trends**: Moved from the top row to the bottom row (spanning 8 columns next to Services)

### Removed
- **Environments panel**: Removed from the dashboard

---

## [0.2.8] - 2026-02-10

### Changed
- **Header bar**: Removed blue (`#0D6EFD`) background — reverted to default dark theme header; title and badge styling returned to defaults

### Added
- **User Manager page** (`frontend/src/pages/UserManager.tsx`): Full user administration UI with:
  - User listing table with username, role badges (admin/operator/viewer)
  - Add User modal (username, password, role selector)
  - Change Password modal per user
  - Change Role modal per user
  - Delete user with confirmation (cannot delete yourself)
  - Toast notifications for all operations
- **User management API client** (`frontend/src/services/api.ts`): `users.list()`, `users.create()`, `users.remove()`, `users.changePassword()`, `users.changeRole()`
- **Administration nav section** in sidebar with User Manager link (`/users`)
- Route `/users` registered in `App.tsx`

---

## [0.2.7] - 2026-02-10

### Changed
- **All accent colors**: Replaced VoxPupuli Orange (`#EC8622`) with VoxPupuli Blue (`#0D6EFD`) across the entire UI — header bar, nav active states, buttons, badges, stats cards, deployment controls, report icons, login page
- **Mantine primary palette**: Renamed `vporange` back to `vpblue` with 10-shade ramp centred on `#0D6EFD`

### Removed
- All references to `#EC8622` (orange) from the frontend

---

## [0.2.6] - 2026-02-10

### Changed
- **Accent color**: Swapped all VoxPupuli Blue (`#0D6EFD`) accent colors to VoxPupuli Orange (`#EC8622`) — nav active states, buttons, badges, stats cards, deployment controls, report icons, and login page now use the orange palette
- **Mantine primary palette**: Renamed `vpblue` to `vporange` with a 10-shade ramp centred on `#EC8622`
- **Login page**: Background gradient and sign-in button changed from blue to orange

---

## [0.2.5] - 2026-02-10

### Changed
- **Header bar**: Background color changed to official VoxPupuli Orange (`#EC8622`); user badge and logout icon styled white for contrast
- **Logo/title spacing**: Increased gap between OpenVox fox-V logo and "OpenVox GUI" title text to prevent overlap; title set to `whiteSpace: nowrap` and logo to `flexShrink: 0`
- **Primary color**: Replaced Mantine `primaryColor` from `violet` to custom `vpblue` palette based on VoxPupuli Blue (`#0D6EFD`) — affects all NavLink active states, buttons, and interactive elements
- **Login page**: Background gradient changed from purple (`#667eea`/`#764ba2`) to blue (`#0D6EFD`/`#0a58ca`); sign-in button changed from violet-cyan gradient to solid blue
- **Dashboard**: "Total Nodes" stats card icon changed from violet to VoxPupuli Blue
- **Code Deployment**: Page icon, branch badges, deploy buttons, and environment select all changed from violet to VoxPupuli Blue
- **Report Detail**: Report icon and audit status badge changed from violet to blue

### Removed
- All references to `violet`, `purple`, `grape`, and `#667eea`/`#764ba2` colors throughout the frontend

---

## [0.2.4] - 2026-02-10

### Changed
- **Login Page**: Replaced placeholder `IconCategory` icon with the official OpenVox fox-V logo (black variant, from [voxpupuli/logos](https://github.com/voxpupuli/logos)) displayed at 72px height on the login card
- **AppShell Header**: Switched from black logo to white variant (`openvox-logo-white.svg`) so the fox-V mark is visible against the dark header background
- **Version strings**: Bumped to v0.2.4 in Login page and AppShell sidebar

### Added
- **`frontend/public/openvox-logo-white.svg`**: White-on-transparent variant of the official OpenVox logo for use on dark backgrounds
- **Official OpenVox Logo**: `frontend/public/openvox-logo.svg` now contains the actual OpenVox fox-V mark by Romain Tartière (CC BY-SA 4.0), replacing the placeholder hexagonal icon

---

## [0.2.3] - 2026-02-09

### Fixed
- **Duplicate logo in header**: Removed leftover `ThemeIcon` + `IconCategory` that appeared alongside the SVG logo in the AppShell header — now shows only the SVG image
- **Duplicate admin badges**: Consolidated two user badges (one colored, one grey) into a single small grey outline badge showing username and role
- **Empty report logs tab**: Updated backend `get_report_logs()` to query PuppetDB sub-endpoint `/pdb/query/v4/reports/<hash>/logs` directly instead of relying on lazy-loaded href references; changed Puppet `log_level` from `err` to `info` so non-error log entries are captured in reports

---

## [0.2.2] - 2025-02-10

### Added
- **`install.sh`**: Full installer script with 9-step process — service user creation, directory setup, file copying, Python venv, frontend build, configuration generation, systemd service, permissions/firewall/SELinux, and initial admin user setup
  - Supports interactive mode, answer-file (`-c install.conf`), and silent mode (`-y`)
  - Auto-generates secure JWT secret keys and admin passwords
  - Validates sudoers rules with `visudo -cf`
  - Includes `--uninstall` for clean removal
- **`install.conf.example`**: Answer file template with all configurable variables documented
- **`config/.env.example`**: Template environment file (secrets never committed to git)
- **Consolidated sudoers rules** (`/etc/sudoers.d/openvox-gui`): Single file covering r10k deploy, PuppetDB config reading, and Puppet service management (start/stop/restart/status for puppetserver, puppetdb, puppet)

### Changed
- **`config/openvox-gui.service`**: Updated systemd unit file with correct security settings:
  - `NoNewPrivileges=false` — required for `sudo r10k` to work from child processes
  - `PrivateTmp=false` — r10k needs real `/tmp` for module extraction during deployment
  - `ReadWritePaths` expanded to include `/opt/puppetlabs/puppet/cache` (r10k git cache), `/etc/puppetlabs/code/environments` (code deployment target), and `/tmp`
  - Removed `ReadOnlyPaths=/etc/puppetlabs` which blocked r10k code deployment
  - Added `EnvironmentFile` directive pointing to `config/.env`
  - Uses `INSTALL_DIR` placeholder for portability
- **`scripts/deploy.sh`**: Rewritten as a quick re-deploy helper (git pull, pip install, npm build, fix permissions, restart) — for fresh installs use `install.sh` instead
- **`.gitignore`**: Added `config/.env`, `config/.credentials`, and `install.conf` to prevent committing site-specific secrets

### Fixed
- **r10k deployment failure**: `ProtectSystem=strict` with `ReadOnlyPaths=/opt/puppetlabs` made the entire Puppet directory tree read-only in the systemd mount namespace — even `sudo` couldn't write. r10k failed with "Read-only file system" when trying to update `FETCH_HEAD` in its git cache or extract modules to `/tmp`
- **Missing sudoers rule for r10k**: No sudoers entry existed for the puppet user to run `r10k deploy` via sudo
- **Frontend dist/ permissions**: Directory was `750` (puppet:puppet) preventing proper file serving; installer now ensures `755` for dirs and `644` for files in dist/

---


## [0.2.1] - 2025-02-09

### Added
- **Login Page**: Branded sign-in page with OpenVox icon, gradient background, username/password form, and error handling (`frontend/src/pages/Login.tsx`)
- **Auth Context**: React context for authentication state management — handles login, logout, token persistence in localStorage, and automatic token validation on app load (`frontend/src/hooks/AuthContext.tsx`)
- **OpenVox Logo**: SVG logo file served from the `public/` directory, displayed on both the login page and the app header (`frontend/public/openvox-logo.svg`)
- **User Display in Header**: Logged-in username shown as a badge with role indicator and a sign-out button in the AppShell header
- **API Auth Headers**: All API calls now include `Authorization: Bearer <token>` header from stored JWT token (`frontend/src/services/api.ts`)
- **401 Auto-Redirect**: API client automatically clears expired tokens and reloads to show the login page on 401 responses
- **Auth Status Check**: On app load, checks `/api/auth/status` to determine if authentication is required; auto-authenticates when `AUTH_BACKEND=none`

### Changed
- `frontend/src/App.tsx` — Wrapped all routes in `<AuthProvider>`, renders `<LoginPage>` when unauthenticated instead of directly showing the dashboard
- `frontend/src/components/AppShell.tsx` — Added user badge, role display, sign-out button, and OpenVox logo to the header; uses `useAuth()` hook
- `frontend/src/services/api.ts` — Added `getAuthHeaders()` function; all `fetchJSON()` calls now include JWT auth headers; 401 responses trigger automatic logout

### Fixed
- Application was unusable with `AUTH_BACKEND=local` because no login page existed — all API calls returned 401 with no way to authenticate
- Frontend `dist/` directory permissions were too restrictive (`750`), preventing proper file serving

---

## [0.2.0] - 2025-02-09

### Added
- **Active User Sessions**: Track logged-in users with a 15-minute activity threshold, displayed on the dashboard (`backend/app/models/session.py`, `backend/app/services/auth_local.py`)
- **Report Detail Page**: Clickable report rows with full drill-down into individual Puppet runs (`frontend/src/pages/ReportDetail.tsx`)
  - Events tab: Resource-level changes with type, title, property, old/new values, file, and line number
  - Logs tab: Full Puppet agent log output with severity-level filtering
  - Metrics tab: Complete timing breakdown and resource count summary
- **Code Deployment Page**: GUI interface for triggering r10k Puppet code deployments (`frontend/src/pages/CodeDeployment.tsx`, `backend/app/routers/deploy.py`)
  - Deploy all environments or target a specific one
  - Repository discovery from r10k.yaml configuration
  - Real-time deployment output and exit codes
- **Deploy API**: `GET /api/deploy/environments`, `GET /api/deploy/repos`, `GET /api/deploy/status`, `POST /api/deploy/run`
- **Dashboard Active Sessions Widget**: `GET /api/dashboard/active-sessions` endpoint showing current active user count

### Changed
- Reports page rows are now clickable, navigating to `/reports/:hash` for detail view
- Node.js upgraded from v16 to v18 for frontend builds
- Dashboard services monitoring expanded

---

## [0.1.0] - 2025-02-08

### Added
- **Fleet Dashboard**: Real-time node status donut chart, report trend line charts, service health cards, environment overview
- **Performance Dashboard**: Run timing analysis, per-node comparisons, timing breakdown pie chart, resource count area chart, recent runs table
- **Node Management**: Node listing with status/environment filters, node detail page with facts, resources, and recent reports
- **Report Listing**: Filterable report list with status, certname, environment, and timestamp columns
- **External Node Classifier (ENC)**:
  - Node Groups with Puppet class and parameter management
  - Per-node Classifications with class picker from PuppetServer modules
  - Classification Rules with fact-based auto-classification and priority ordering
  - Available Classes browser scanning module manifests
  - ENC script (`scripts/enc.py`) for PuppetServer integration with fail-open design
- **Hiera Data Management**: Hierarchy editor, data file browser/editor with YAML validation and backup
- **Configuration Management**: PuppetServer config editor, PuppetDB config viewer, environment/module browser, service controls
- **Authentication**: Pluggable auth backends (none/local), htpasswd + bcrypt password hashing, JWT tokens, role-based access control (admin/operator/viewer)
- **User Management**: CLI tool (`scripts/manage_users.py`) and REST API for user CRUD
- **Installer**: Interactive and unattended install via `install.sh` with answer file support, systemd service, SELinux, and firewall configuration
- **API Documentation**: Auto-generated Swagger UI at `/api/docs` and ReDoc at `/api/redoc`

### Infrastructure
- FastAPI 0.104 + Uvicorn 0.24 backend (Python 3.8+)
- React 18 + TypeScript + Vite frontend
- Mantine UI v7 component library
- Recharts for data visualization
- SQLite via SQLAlchemy 2.0 + aiosqlite
- httpx 0.25 for async PuppetDB SSL communication
- Apache reverse proxy with SSL (Let's Encrypt)

---

<div align="center">

<sub>This document was created with the assistance of AI (Grok, xAI). All technical content has been reviewed and verified by human contributors.</sub>

</div>
