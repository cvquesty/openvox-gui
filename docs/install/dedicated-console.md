# Dedicated console

Put OpenVox GUI on its own node. It needs an agent certificate, the CA API, and hostnames that are not this machine.

A dedicated console is a normal `install.sh` target that is **not** the compiler and **not** the CA. It is an OpenVox agent inside the environment. The GUI reaches the estate with that agent's certificate, and it runs OpenBolt over SSH when it needs to touch a compiler.

Do not install `openvox-server` or `puppetserver` on this machine. Leave the code directory empty. r10k runs on the compilers.

![Dedicated console](../images/topology-dedicated.svg)

## What has to be true first

1. Install the OpenVox agent on the future console. Point it at your compiler and your CA the same way every other agent is pointed.
2. Sign its certificate on the CA. Confirm the files exist:

```bash
hostname -f
sudo ls -l /etc/puppetlabs/puppet/ssl/certs/$(hostname -f).pem
sudo ls -l /etc/puppetlabs/puppet/ssl/private_keys/$(hostname -f).pem
sudo ls -l /etc/puppetlabs/puppet/ssl/certs/ca.pem
```

1. The service user (`puppet` by default) must be able to read the private key. If the key is root-only, the GUI cannot call the CA or OpenVoxDB and the failure looks like a network problem.
2. Allow this console's certname in the CA `auth.conf` rules you care about (certificate status) and in OpenVoxDB. Insights charts also need the console's name allowed on Jolokia `/metrics` and `/status` on the compilers and OpenVoxDB. Those rules live on those machines, not in the GUI.

A host with no certificate material under the agent SSL directory is not a supported console. There is no "GUI only, on a laptop" install.

## Hostnames in the answer file

The installer's defaults set the compiler and OpenVoxDB hostnames to **this** machine (`hostname -f`). On a console that default is wrong. Set them yourself.

| Key | Set it to | Not this |
| --- | --- | --- |
| `PUPPET_SERVER_HOST` | The compiler VIP | The console's own name |
| `PUPPET_CA_HOST` | The CA VIP | A compiler, or this console |
| `PUPPETDB_HOST` | The OpenVoxDB read VIP | A guess |
| `CONFIGURE_ENC` | `false` on the console | `auto` will not find a local puppetserver, but say false so the intent is obvious |
| `OPENVOX_GUI_DB_BACKEND` | `postgresql` if this console should outlive one disk | SQLite works for a lab console. It will not follow you to a second site |

`PUPPET_CA_HOST` empty means "use `PUPPET_SERVER_HOST`". That is correct all-in-one and wrong here. Compilers have the CA turned off, so a CA hostname that is actually a compiler will not sign anything.

## Firewall

From the console:

| To | Port | Why |
| --- | --- | --- |
| CA VIP | 8140/tcp | List, sign, revoke, clean |
| Compiler VIP and each compiler | 8140/tcp | Environments, classes, status |
| OpenVoxDB | 8081/tcp | Nodes, reports, facts |
| Compilers and agents | 22/tcp | OpenBolt |
| Postgres, if it is not local | 5432/tcp | The `openvox_gui` database |

Toward the console:

- Operators need 4567/tcp, or 443/tcp if a proxy terminates TLS.
- Compilers need 4567/tcp so `enc.py` can classify.
- New agents that install from this console's mirror need 4567/tcp, or 8140/tcp if you also publish `/packages` on a compiler.

The picture is on the [firewall page](firewall.md).

## TLS, two different certificates

Calls from the console to the CA, the compilers, and OpenVoxDB use the **agent** certificate (`PUPPET_SSL_CERT`, `PUPPET_SSL_KEY`, `PUPPET_SSL_CA`). The installer records those paths from the files on this host.

The certificate a browser trusts is a separate choice: a proxy certificate on 443, or `SSL_ENABLED` on the GUI port. Do not confuse the two. The [TLS page](ssl.md) walks through both.

## Install

Clone the stable tag on the console, then use an answer file. Interactive defaults will aim the GUI at itself.

```bash
git clone --branch v3.15.0 --depth 1 https://github.com/cvquesty/openvox-gui.git
cd openvox-gui
cp install.conf.example install.conf
```

Edit `install.conf` on this host only. Do not commit it. Set at least:

```bash
PUPPET_SERVER_HOST="compilers.example.com"
PUPPET_CA_HOST="ca.example.com"
PUPPETDB_HOST="openvoxdb.example.com"
CONFIGURE_ENC="false"
AUTH_BACKEND="local"
# SQLite, unless you are heading for a second console:
OPENVOX_GUI_DB_BACKEND="sqlite"
```

If you do want Postgres now, keep `OPENVOX_GUI_DB_BACKEND=postgresql` and set `OPENVOX_GUI_DB_ADMIN_DSN` plus `OPENVOX_GUI_DB_APP_PASSWORD`. Put the password in the environment if you can (`sudo -E`), not in a file that gets copied around. The admin DSN is used once to create the role and the database `openvox_gui`. It is not the application URL the service keeps, and it must not point at the `puppetdb` database.

```bash
sudo ./install.sh -c install.conf
```

OpenBolt is on by default (`CONFIGURE_BOLT=true`) even though the example file does not mention the key. The installer creates a `bolt` user, a key at `/etc/puppetlabs/bolt/id_bolt`, and the `openvox_enc` inventory plugin. Agents and compilers you want to orchestrate must authorize that public key. The usual class name in a control repo is `profiles::base::bolt_user`.

## Teach the compilers to ask this console

`CONFIGURE_ENC=false` skips wiring `external_nodes` on the console, because there is no puppetserver here. Each compiler needs `enc.py` and a URL for this console:

On the compiler, as root, the script's own flags are:

```bash
sudo ./scripts/bootstrap-compiler-enc.sh \
  --api-base https://console.example.com:4567
```

From the console, once `bolt@` can log in, push the compiler prep script with OpenBolt (`bolt script run` of `scripts/bootstrap-compiler.sh`, `--run-as root`). That script can chain to the ENC script. Use the real compiler names. If you have two consoles later, the API base can be a comma-separated list. The first HTTP 200 wins. Compilers must reach that URL on port 4567.

First-time compiler prep for r10k (git, the r10k gem, a config directory, the Bolt temp directory) is `scripts/bootstrap-compiler.sh`. The script will not invent a control-repo URL. Copy a working `r10k.yaml` yourself. Flags and exit codes are in the [script reference](../SCRIPTS.md).

## What still lives only on the console

- The agent certificate, the Bolt project, `/opt/openvox-gui/data/`, and the optional package mirror.
- **Settings → OpenVox Configuration** edits files on this host. That means the agent `puppet.conf`. Compiler and OpenVoxDB config stay on those machines.
- **Data → Hiera Data Files** is a read-only Bolt view of the live code directory on the first deploy target. The stock Hiera file on the console is unused. Leave the control repo on the compilers.
- Host Health samples `/proc` on the console. Other serving hosts are sampled over Bolt.

`ovox infra tune` and `ovox infra settings set` are refused while deployment mode is clustered, because a local write would change only the GUI host. You can still read remote files with `ovox infra settings show`.

## Check

```bash
sudo systemctl status openvox-gui
curl -fsS http://127.0.0.1:4567/health
ovox --version
sudo /opt/openvox-gui/scripts/estate-health-check.sh
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
```

Sign in, change the admin password, and delete `.credentials`. Open **Infrastructure → Certificate Authority** and confirm the pending list comes from the CA VIP, not from a missing local CA directory. If that page is empty or errors, the usual causes are `PUPPET_CA_HOST`, the agent CA bundle, or a proxy that swallowed port 8140. See [troubleshooting](../../TROUBLESHOOTING.md#certificates).

When a second console joins, you are in [clustered](clustered.md) territory. Do that on purpose. Sharing SQLite across two hosts is not the design.
