# Getting started

What OpenVox GUI is, the words it uses, and which guide to open first.

The same guides are published at <https://openvoxgui.org/docs/>. Links below point at the markdown in this repository.

OpenVox GUI is a control center for an OpenVox estate. You install it on a server you already run. It shows which hosts are healthy, which ones need a look, and it lets you sign certificates, classify nodes, deploy code, and run work across many machines. There is no account on this website to create. The software stays on your network.

Think of it as the dashboard in a car. OpenVox is the engine that keeps each server configured the way you said it should be. The GUI is how you watch the gauges and turn a few knobs without living in a terminal. If you prefer the terminal, it also ships **ovox**, a command-line client with the same jobs as the website.

![OpenVox GUI architecture](images/architecture.svg)

## Two ways in

The website and `ovox` are equals. Both talk to one API on the console (default port **4567**). A change you make in the browser is the same change a script would make.

The program lands at `/usr/local/bin/ovox`. On the console, with no extra setup, it talks to `https://localhost:4567`. From a laptop you point it at the console:

```bash
ovox login admin --url https://console.example.com:4567
ovox nodes list --status failed
```

The full command list is the [ovox reference](CLI.md).

## Words this guide uses

A few names show up on every page. They are worth pinning down once.

- **OpenVox Server** compiles catalogs. Agents ask it what they should look like.
- **Compiler** is an OpenVox Server that does that job. A small estate has one. A large estate has several behind a load balancer.
- **Certificate authority (CA)** signs the certificate that proves a host is allowed to talk. On a single server the CA lives next to the compiler. On a large estate it has its own address.
- **OpenVoxDB** stores facts, catalogs, and reports. The GUI reads it. It is not the GUI's own database.
- **Console** is the host running OpenVox GUI. Sometimes that host is the OpenVox Server. Sometimes it is a separate machine.
- **ENC** (external node classifier) decides which classes a node gets. The GUI stores that decision. Compilers ask the console for it.
- **OpenBolt** runs a command, a task, or a plan on many nodes. The page in the GUI is **Infrastructure → Orchestration**.

You will still see the word Puppet in file paths (`/etc/puppetlabs/...`) and in variable names that start with `PUPPET_`. Those names are the on-disk layout this stack still uses. When this guide means the product, it says OpenVox.

## Three ways to install

Most people put the GUI on the OpenVox Server and stop there. The other two shapes are for estates that have already grown.

![All-in-one topology](images/topology-aio.svg)

![Dedicated console topology](images/topology-dedicated.svg)

![Clustered topology](images/topology-cluster.svg)

| Shape | When it fits | Start here |
| --- | --- | --- |
| All-in-one | One OpenVox Server, up to the low thousands of agents | [All-in-one walkthrough](install/all-in-one.md) |
| Dedicated console | The console should live on its own node, with an agent certificate | [Dedicated console](install/dedicated-console.md) |
| Clustered | Two sites, two consoles, compilers and a shared database | [Clustered and multi-site](install/clustered.md) |

A laptop with no agent certificate is not a supported console. The GUI has to present that certificate when it calls the CA, the compilers, and OpenVoxDB.

## What you are installing

The current stable release is **3.15.0**, tagged on 7 December 2026. Install that tag unless you mean to track development.

```bash
git clone --branch v3.15.0 --depth 1 https://github.com/cvquesty/openvox-gui.git
cd openvox-gui
sudo ./install.sh
```

`main` is the development line **3.15.1-dev.4**. It moves every day. Production consoles should stay on the stable tag until you have read the [upgrade guide](../UPDATE.md).

Stable 3.15.0 is the release operators notice for three things:

- **Backup and restore** under Settings, and `ovox backup` / `ovox restore`.
- **Infrastructure → Provisioning**, which clones a VMware template and enrolls the new guest as an agent.
- **Settings → Services** explains Pacemaker, Corosync, and DRBD in words, when those tools are present.

The service also refuses to start if `OPENVOX_GUI_SECRET_KEY` is still the unset placeholder, unless debug is on. Debug does not belong on a shared console.

## A sensible first hour

1. Read [requirements](REQUIREMENTS.md) and pick a [topology](../INSTALL.md).
2. Install. Sign in as `admin`. The first password is in `/opt/openvox-gui/config/.credentials` if you did not set one. Change it, then delete that file.
3. Open the dashboard and confirm the node count looks like OpenVoxDB.
4. Take a [backup](BACKUP.md) before you change anything you would miss.
5. When something is already broken, use [troubleshooting](../TROUBLESHOOTING.md) before you reinstall.

The sidebar on the left is the map of this site. Search in the header looks through these pages in your browser. Nothing is sent to us.

## Also in this repository

These notes are not on the public docs site. They are still accurate for this tree.

| Doc | What it adds |
| --- | --- |
| [STATUS.md](STATUS.md) | Which version is the stable tag, and what `main` is today |
| [VIP_SESSIONS.md](VIP_SESSIONS.md) | Two consoles behind one hostname |
| [CLUSTERED_SHARED_DB.txt](CLUSTERED_SHARED_DB.txt) | The `puppetdb` database and the `openvox_gui` database, as two meshes |
| [ESTATE_HEALTH.md](ESTATE_HEALTH.md) | Checks after a clustered install |
| [METRICS.md](METRICS.md) | Jolokia and `auth.conf` so Insights charts have data |
| [HOST_HEALTH.md](HOST_HEALTH.md) | Operating-system metrics for the serving estate |
| [TUNING.md](TUNING.md) | `ovox infra` for JVM and server settings |
| [PERFORMANCE.md](PERFORMANCE.md) | GUI workers, caches, and charts |
| [SUDOERS.md](SUDOERS.md) | What the service user is allowed to run |
| [TESTING.md](TESTING.md) | What CI runs |
| [puppet-agent-disabled-fact.md](puppet-agent-disabled-fact.md) | The fact Node Health uses |
| [../maintenance/README.md](../maintenance/README.md) | The static maintenance HTML files and the Apache flag |
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | How to send a change |
| [../ovox/README.md](../ovox/README.md) | Short pointer next to the `ovox` package |
