# How it fits together

One API, two clients, and the OpenVox services the console calls.

OpenVox GUI is a FastAPI service with two clients: the website (React) and `ovox` (a thin Python command). There is no second, secret API. If the website can do a job and `ovox` has no command for it yet, the job lives in the website. The [command reference](CLI.md) lists the gaps on purpose.

![Architecture](images/architecture.svg)

![How a click becomes an API call](images/request-flow.svg)

## What sits where

| Piece | Role |
| --- | --- |
| Browser | The console UI. Session cookie is httpOnly. Themes are light, dark, and robots |
| ovox | Noun-verb commands. Same roles, same API. Version matches the GUI |
| uvicorn on port 4567 | The process systemd starts. Default bind is `::` (dual-stack) |
| Application database | SQLite file, or PostgreSQL database `openvox_gui`. Never the `puppetdb` database |
| CA, compilers, OpenVoxDB | Called with this host's agent certificate |
| OpenBolt | SSH from the console, as the `bolt` user, using targets from the ENC |

The service user is `puppet` unless you changed `SERVICE_USER`. Logs go to the journal first (`journalctl -u openvox-gui`). Files under `/opt/openvox-gui/logs` are the second place to look.

## Two deployment modes

**Single** means the GUI is on the OpenVox Server. It can use local CA tools, the local code directory, and a local OpenVoxDB. This is the all-in-one path.

**Clustered** means one or more dedicated consoles. A console is not a compiler. It does not keep a CA directory or a control-repo checkout. It reaches compilers and the CA over HTTPS, and it runs r10k on the compilers through OpenBolt. You turn this on under **Settings → Application Configuration → Cluster** after the pieces exist. Leaving the mode on single hides the multi-host controls, which is what you want until you need them.

Both modes are drawn on the [install overview](../INSTALL.md).

## The live fleet

The node list is not "every certificate." It is the active nodes in OpenVoxDB, minus DNS names that are not computers.

A name such as `ovca.example.com` or `ovdb.example.com` is often a round-robin DNS record. Hide those. A name whose first label is `ovcompilers` is a real virtual machine (the HAProxy front end, with an agent). The GUI will not hide that name. If you can SSH to it and run the agent, it is a node.

A node marked **Failed** has a failed report in OpenVoxDB. That does not mean the certificate is bad.

## How classification reaches an agent

![ENC merge order](images/enc-merge.svg)

The compiler runs `enc.py` once per catalog. That script calls the console (`OPENVOX_GUI_API_BASE`, default `https://localhost:4567` on an all-in-one box). The console deep-merges Common, then environment, then group, then the node. Later layers win.

On a dedicated console, `enc.py` is installed on the compilers, not left only on the console. The compilers must be able to reach the console on port 4567. The walkthrough is in the [dedicated console](install/dedicated-console.md) guide.

## Maintenance is a flag file

During an upgrade the scripts create `/opt/openvox-gui/data/maintenance.flag`. While that file exists, the API answers 503 for ordinary calls, and a static page can be served by Apache even if the Python process is down. `ovox maintenance enable` writes the same flag plus a message. `deploy.sh` raises it for you and clears it on the way out, including when the script fails. A `kill -9` can skip that cleanup. If the maintenance page sticks, see [troubleshooting](../TROUBLESHOOTING.md#maintenance-stuck).

## On disk

```
/opt/openvox-gui/
  backend/            FastAPI application
  frontend/dist/      built website
  ovox/               CLI, same version as the GUI
  venv/bin/ovox       the program /usr/local/bin/ovox points at
  config/.env         the only production config file
  data/               SQLite, cluster JSON, backups, maintenance flag
  scripts/            helpers the service and you both run
```

`/etc/puppetlabs/bolt/` is the OpenBolt project: keys, inventory, and the token file. It is not inside the install directory, and uninstall does not remove it.
