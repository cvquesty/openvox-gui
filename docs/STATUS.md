# OpenVox GUI — where we are

**As of:** 2026-12-09
**Branch:** `main`
**VERSION file:** **3.15.1-dev.4**
**Latest stable tag:** **3.15.0** (`v3.15.0`, 2026-12-07)

This page is the short operator map. The announcement voice lives in [releases/](releases/). The day-by-day list lives in [CHANGELOG.md](../CHANGELOG.md). The documentation map is [docs/README.md](README.md).

## Who this release is for

| Audience | Path |
| --- | --- |
| Most people | **All-in-one.** The GUI sits on the OpenVox Server. SQLite is fine for that one console. `install.conf.example` sets Postgres; delete that line, or set `sqlite`, unless consoles share a database. |
| A console that should survive the compiler | **Dedicated console.** Agent certificate, remote CA, shared or local Postgres `openvox_gui`. |
| Two sites, two consoles, compilers behind VIPs | **Clustered.** Shared Postgres `openvox_gui`, one `SECRET_KEY`, Settings → Cluster. |

All-in-one is still the default `install.sh` path. The other two are supported. They are not a checkbox you flip on a laptop with no agent certificate.

## Version line

| Line | What it is |
| --- | --- |
| **3.15.1-dev.4** | What `main` is shipping day to day. Bolt key selection, a health wait before backup and fleet-health, fleet-health over HTTPS. |
| **3.15.0** | Latest stable tag. Backup and restore, VMware provisioning, readable Pacemaker / Corosync / DRBD status, secret-key refusal. |
| **3.14.2** | Previous stable. Agent install uses the CA VIP, Bolt plugin on a fresh install, Python 3.11 floor. |
| **3.12.0** | First clustered-console stable. |
| **3.10.6** | Earlier all-in-one performance stable. |
| **3.11.x** | Historical betas. Move off them. |

Daily work on `main` stays on `3.15.1-dev.N` until the next stable (or `3.16.0-rc.N` for a new minor). Pre-release labels are PEP 440 (`dev`, `a`, `b`, `rc`). Never put `gamma` in `VERSION`.

`ovox` uses the same `VERSION` file. `scripts/bump-version.sh` keeps the copies in lockstep. Pull requests do not bump it.

## What 3.15.0 added that operators notice

- **Settings → Backup**, `ovox backup`, `ovox restore`, and a nightly timer. Works on Postgres consoles, including root-only files such as Let's Encrypt keys. [BACKUP.md](BACKUP.md).
- **Infrastructure → Provisioning** for VMware, plus `ovox vm` and `openvox-gui-provisioner.service`. [PROVISIONING.md](PROVISIONING.md).
- **Settings → Services** shows Pacemaker, Corosync, and DRBD in words, not only a wall of text.
- The service **will not start** with an unset `OPENVOX_GUI_SECRET_KEY` unless `OPENVOX_GUI_DEBUG=true`.
- Insights and Monitoring charts, and `ovox token list`, behave again. See the changelog for the fixes.

Puppetfile Manager was removed before this stable. It is not in the sidebar. Do not look for it.

## Still true from 3.14 and 3.12

- One fleet census: active OpenVoxDB nodes, DNS round-robin names hidden, HAProxy `ovcompilers` VMs kept.
- A dedicated console talks to the CA with `OPENVOX_GUI_PUPPET_CA_HOST`. That value is the CA VIP, never a compiler.
- Two consoles behind one name need the same secret key, the same Postgres URL, and `OPENVOX_GUI_VIP_HOSTS`. [VIP_SESSIONS.md](VIP_SESSIONS.md).
- Code on many compilers uses stage, then activate. [INSTALL.md](../INSTALL.md).
- The agent mirror serves OpenVox 8 and 9. Unselected trees are deleted on sync. [INSTALLER.md](INSTALLER.md).
- Python 3.11 or newer. The installer can add 3.12 from the OS repos.

## Pictures

![All-in-one](images/topology-aio.svg)

![Dedicated console](images/topology-dedicated.svg)

![Clustered](images/topology-cluster.svg)

The install steps for each picture are [INSTALL.md](../INSTALL.md#choose-a-topology).

## Ops truths

1. A node shown as **Failed** has a failed **OpenVoxDB report**. It does not mean the certificate is bad.
2. Report processors run on the **compilers** (`reports = puppetdb`). A CA-only host does not send reports.
3. `OPENVOX_GUI_PUPPET_CA_HOST` is the CA VIP. Compilers have the CA turned off.
4. Two databases: `puppetdb` and `openvox_gui`. Creating one does not copy the other.
5. Every console that shares `openvox_gui` must share `OPENVOX_GUI_SECRET_KEY`, or encrypted settings decrypt on one site and fail on the other.
6. Do not hide a name whose first label is `ovcompilers`. That is a real VM. Hide DNS round-robin names (`ovca.example.com`, `ovdb.example.com`) because they are not computers.
7. The package mirror follows `.mirror-selections.json`. Unchecked distros are removed, including apt `pool/`.
8. An upgrade that finds an unset secret key must set one (`openssl rand -hex 32`) and then re-enter secrets that were stored under the old built-in default (LDAP bind password, vCenter passwords, cluster secrets). The old default is not kept as a decryption key.

## What is not in this release

- A bare-metal provisioner. VMware is the provider that ships. Bare metal is tracked separately.
- `ovox` commands for deploy, Bolt, ENC edits, or a full-screen TUI. Those jobs are in the website. [CLI.md](CLI.md).
- An air-gapped installer that vendors PyPI and npm. Use a proxy, or install the OS packages first and set `INSTALL_PYTHON=false` / `INSTALL_NODEJS=false`. Agent packages can be served from the local mirror after the first online sync.
- LDAP group names do not pick the GUI role. Sign-in checks the password. You set the role in User Manager. [LDAP.md](LDAP.md).

## Documentation map

[docs/README.md](README.md) is the index. The pages people ask for first:

| Doc | Role |
| --- | --- |
| [INSTALL.md](../INSTALL.md) | Three topologies |
| [UPDATE.md](../UPDATE.md) | Upgrade |
| [BACKUP.md](BACKUP.md) | Backup and restore |
| [CONFIGURATION.md](CONFIGURATION.md) | `.env` |
| [CLI.md](CLI.md) | `ovox` |
| [SCRIPTS.md](SCRIPTS.md) | Every script |
| [BOLT.md](BOLT.md) | OpenBolt |
| [FEATURES.md](FEATURES.md) | Every page |
| [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) | When it is already broken |
| [SECURITY.md](../SECURITY.md) | Supported versions |

## Continuous integration

Every push and pull request to `main` runs [`.github/workflows/ci.yml`](../.github/workflows/ci.yml): pytest, ruff, frontend typecheck and Vitest and the Vite build, shell syntax, the Bolt plugin, VERSION lockstep, and the secret scan. Dependency audits stay on [`.github/workflows/security.yml`](../.github/workflows/security.yml). Local equivalent: `./scripts/run-ci-local.sh`. [TESTING.md](TESTING.md).
