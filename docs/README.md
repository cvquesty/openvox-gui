# OpenVox GUI documentation

This is the map. Start with the job you are trying to do. The reference pages are there when you need a flag, a port, or a setting name.

**This tree is whatever the root `VERSION` file says** (3.15.1-dev.4 on `main` as of 2026-12-08). The latest stable tag is **3.15.0**. Earlier stables worth knowing: **3.14.2**, then **3.12.0** and **3.10.6**. History lives in [CHANGELOG.md](../CHANGELOG.md).

## Do this first

| I want to… | Read |
| --- | --- |
| Install on the OpenVox Server (the usual path) | [INSTALL.md](../INSTALL.md) — topology 1 |
| Put the console on its own node | [INSTALL.md](../INSTALL.md#choose-a-topology) — topology 2 |
| Run two consoles, compilers, and a shared database | [INSTALL.md](../INSTALL.md#choose-a-topology) and [CLUSTERED_SHARED_DB.txt](CLUSTERED_SHARED_DB.txt) |
| Upgrade a console that is already running | [UPDATE.md](../UPDATE.md) |
| Back up or restore the GUI | [BACKUP.md](BACKUP.md) |
| Look up a setting | [CONFIGURATION.md](CONFIGURATION.md) |
| Use `ovox` | [CLI.md](CLI.md) |
| Run OpenBolt from the console | [BOLT.md](BOLT.md) |
| Fix something that is already broken | [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) |

## Pictures

| Picture | What it shows |
| --- | --- |
| [architecture.svg](images/architecture.svg) | Browser, `ovox`, the API, and the OpenVox services |
| [topology-aio.svg](images/topology-aio.svg) | All-in-one on the OpenVox Server |
| [topology-dedicated.svg](images/topology-dedicated.svg) | Dedicated console |
| [topology-cluster.svg](images/topology-cluster.svg) | Two sites, shared `openvox_gui` |
| [request-flow.svg](images/request-flow.svg) | How a click becomes an API call |
| [upgrade-path.svg](images/upgrade-path.svg) | Fetch, maintenance, deploy, check, resume |

The same pictures are drawn with Mermaid in [ARCHITECTURE.md](ARCHITECTURE.md), [INSTALL.md](../INSTALL.md), and [UPDATE.md](../UPDATE.md).

## Guides

| Guide | What you will know when you finish |
| --- | --- |
| [INSTALL.md](../INSTALL.md) | Prerequisites, the three topologies, unattended `install.conf`, checks, uninstall |
| [UPDATE.md](../UPDATE.md) | `update_local.sh`, `deploy.sh`, maintenance, rollback |
| [BACKUP.md](BACKUP.md) | Encrypted backups, the nightly timer, restore |
| [BOLT.md](BOLT.md) | OpenBolt on the console, the `openvox_enc` inventory plugin, tokens |
| [PROVISIONING.md](PROVISIONING.md) | Infrastructure → Provisioning (VMware) |
| [INSTALLER.md](INSTALLER.md) | Agent package mirror and the bootstrap one-liner |
| [LDAP.md](LDAP.md) | LDAP and Active Directory sign-in |
| [VIP_SESSIONS.md](VIP_SESSIONS.md) | Two consoles behind one hostname |
| [ESTATE_HEALTH.md](ESTATE_HEALTH.md) | Checks to run after a clustered install |
| [CLUSTERED_SHARED_DB.txt](CLUSTERED_SHARED_DB.txt) | Two databases, two Spock meshes |
| [TUNING.md](TUNING.md) | `ovox infra` for JVM and server settings |
| [PERFORMANCE.md](PERFORMANCE.md) | GUI workers, caches, and charts |
| [METRICS.md](METRICS.md) | Jolokia and `auth.conf` so Insights charts have data |
| [HOST_HEALTH.md](HOST_HEALTH.md) | OS metrics for the serving estate |
| [SUDOERS.md](SUDOERS.md) | What the service user is allowed to run |
| [puppet-agent-disabled-fact.md](puppet-agent-disabled-fact.md) | The fact Node Health uses |
| [maintenance/README.md](../maintenance/README.md) | The static maintenance page and the flag file |

## Reference

| Page | What it lists |
| --- | --- |
| [FEATURES.md](FEATURES.md) | Every sidebar page and what it does |
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the pieces talk |
| [CONFIGURATION.md](CONFIGURATION.md) | `/opt/openvox-gui/config/.env`, defaults, ports, roles |
| [CLI.md](CLI.md) | Every `ovox` command that exists today |
| [SCRIPTS.md](SCRIPTS.md) | Every script: when to use it, flags, environment, exit codes |
| [STATUS.md](STATUS.md) | Where the product is right now |
| [TESTING.md](TESTING.md) | What CI runs, and how to run it locally |
| [SECURITY.md](../SECURITY.md) | Supported versions and how to report a vulnerability |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | How to send a change |

Press-release kits for shipped stables live in [releases/](releases/). They are announcements, not the operator manual. Start from [releases/TEMPLATE.md](releases/TEMPLATE.md) when you cut the next one.

`OVBUILDER_PLAN.md` and `performance/AUDIT-3.14.md` are design notes from earlier trains. Prefer [PROVISIONING.md](PROVISIONING.md) and [PERFORMANCE.md](PERFORMANCE.md) for day-to-day work.

## Names

This product is **OpenVox GUI**. The services it manages are **OpenVox Server**, **OpenVoxDB**, and **OpenBolt**. You will still see Puppet file paths (`/etc/puppetlabs/...`) and the words Puppet Server and PuppetDB in config keys. Those names are the on-disk compatibility layer. Use them when a file or an environment variable literally says `PUPPET`. Say OpenVox when you are talking about the product.

Examples in these docs use `openvox.example.com`, `console.example.com`, and `192.0.2.0/24` (the documentation address range). Replace them with your own names. Do not paste a real password into a file you commit. Use `<placeholder>` or an environment variable.
