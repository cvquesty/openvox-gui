# Choose a topology

Three supported shapes. The installer is the same script. The answer file is what changes.

Pick a shape before you edit `install.conf`. All three use `sudo ./install.sh`. What changes is where the console sits, which hostnames you give it, and whether the application database is a local SQLite file or a shared PostgreSQL database named `openvox_gui`.

![All-in-one](docs/images/topology-aio.svg)

![Dedicated console](docs/images/topology-dedicated.svg)

![Clustered](docs/images/topology-cluster.svg)

## 1. All-in-one

The GUI, the CA, the compiler, and usually OpenVoxDB share one host. This is what an interactive `sudo ./install.sh` is built for. Leave `PUPPET_CA_HOST` empty. The GUI uses this host, including local `puppetserver ca` when that command exists.

SQLite at `/opt/openvox-gui/data/openvox_gui.db` is the right database here. Give the host at least 2 GB of RAM for the GUI on top of OpenVox Server, and 1 GB of disk before you even think about the package mirror.

[Walk through all-in-one](docs/install/all-in-one.md).

## 2. Dedicated console

The GUI moves to its own node inside the environment. That node is an **agent**. It is not a compiler, and it does not run the CA. Install the agent, sign the certificate, and make sure the service user can read the private key. Then point the answer file at the compiler VIP, the CA VIP, and the OpenVoxDB read address.

Do this when you want the console to survive a compiler rebuild, or when you do not want the GUI competing with catalog compiles.

[Walk through a dedicated console](docs/install/dedicated-console.md).

## 3. Clustered and multi-site

Two or more consoles, compilers behind a VIP, a CA VIP, OpenVoxDB behind its own VIP, and **one** PostgreSQL database named `openvox_gui` that every console shares. That database is not `puppetdb`. Every console also shares one `OPENVOX_GUI_SECRET_KEY`. If the keys differ, encrypted settings decrypt on one site and fail on the other.

This is an estate design, not a checkbox on a laptop. The GUI records the topology and drives stage-then-activate deploys. It does not build your load balancers for you.

[Walk through clustered](docs/install/clustered.md).

## Shared pieces, wherever you land

Every topology uses the same surrounding pages:

| Topic | Page |
| --- | --- |
| Ports, both directions, and the proxy | [Firewall and ports](docs/install/firewall.md) |
| The GUI certificate versus the agent certificate | [TLS certificates](docs/install/ssl.md) |
| `install.conf`, `-y`, and where secrets go | [Unattended install](docs/install/unattended.md) |
| `/health`, the first login, estate checks | [Check the install](docs/install/verify.md) |
| What uninstall removes, and what it leaves | [Uninstall](docs/install/uninstall.md) |

## Get the code

Install the stable tag. `main` is 3.15.1-dev.4, which is the development line.

```bash
git clone --branch v3.15.0 --depth 1 https://github.com/cvquesty/openvox-gui.git
cd openvox-gui
```

Keep this clone. The directory `/opt/openvox-gui` is a deploy target, not a git repo. You will come back to the clone when you [upgrade](UPDATE.md).

**Warning:** `install.conf.example` sets `OPENVOX_GUI_DB_BACKEND=postgresql`. If you copy that file and delete the line, the installer falls back to SQLite. That fallback is right for all-in-one. It is the wrong surprise for a clustered console. Copying the example and leaving the database password empty does not create a database.

The example file's comment calls SQLite lab-only. The install guide for all-in-one treats SQLite as fine. Both statements are in the product docs. For one server, SQLite is the supported simple path. For two consoles, Postgres is required.
