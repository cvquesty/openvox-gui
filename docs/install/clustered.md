# Clustered and multi-site

Two consoles, compiler and CA VIPs, and one shared Postgres database named openvox_gui.

Clustered mode is for an estate that already has compilers behind a load balancer, a CA VIP, and OpenVoxDB behind its own VIP. OpenVox GUI can then run as two consoles, one per site if you want, sharing a single application database. The GUI does not create that estate. It operates one you have already designed.

Most sites never need this. The all-in-one install is the default for a reason.

![Clustered topology](../images/topology-cluster.svg)

## What "shared" has to mean

On top of everything in the [dedicated console](dedicated-console.md) guide:

- The same `OPENVOX_GUI_SECRET_KEY` on every console. Generate it with `openssl rand -hex 32`. Store it like a password.
- The same `OPENVOX_GUI_DATABASE_URL`, pointing at PostgreSQL database **`openvox_gui`**.
- `OPENVOX_GUI_VIP_HOSTS` set to the name operators type in the browser, so a session survives a failover. You can also set this under **Settings → Cluster** as the console VIP.
- The same GUI version on every console. Mixing versions behind one name is a good way to get confusing sessions.

If the secret keys differ, LDAP bind passwords and other encrypted settings decrypt on one site and come back empty on the other. Do not "Save LDAP" on the broken console first. That writes ciphertext the healthy console cannot read. Fix the key, then re-enter the secret.

## Two databases

There are two PostgreSQL databases in a serious estate, and they are not copies of each other.

| Database | Who it belongs to | What happens if you confuse them |
| --- | --- | --- |
| `puppetdb` | OpenVoxDB | Reports, facts, catalogs. The GUI reads this over the OpenVoxDB API. Do not point `OPENVOX_GUI_DATABASE_URL` here |
| `openvox_gui` | The console | Users, sessions, ENC, encrypted settings, provisioning. Creating this does not copy `puppetdb` |

Each database can have its own replication mesh (Spock, in the layouts this project documents). The installer can create `openvox_gui` when `OPENVOX_GUI_DB_BACKEND=postgresql`, using `scripts/bootstrap-openvox-gui-db.sh`. The `--spock` flag on that script builds the **GUI** mesh. It does not fix the OpenVoxDB mesh.

On every OpenVoxDB member, once, run `scripts/ensure-puppetdb-spock.sh` so Spock apply on database `puppetdb` does not crash on PostgreSQL 17 origin functions. That script is not the GUI database.

`install.sh` runs `scripts/cluster-preflight.sh` after it writes `.env`. Re-run it whenever the GUI node count disagrees with OpenVoxDB. It is read-only. It checks that you did not pin the OpenVoxDB VIP in `/etc/hosts`, and it looks at node counts per address.

## Install each console

Repeat the dedicated-console install on each console host. Use one secret and one database URL. Example shape (passwords belong in the environment, not in git):

```bash
PUPPET_SERVER_HOST="compilers.example.com"
PUPPET_CA_HOST="ca.example.com"
PUPPETDB_HOST="openvoxdb.example.com"
CONFIGURE_ENC="false"
OPENVOX_GUI_DB_BACKEND="postgresql"
OPENVOX_GUI_DB_ADMIN_DSN="postgresql://postgres:<placeholder>@db.example.com:5432/postgres"
OPENVOX_GUI_DB_APP_PASSWORD="<placeholder>"
AUTH_BACKEND="local"
```

After the first console has created the database, the second console should use the same application URL. You do not create a second `openvox_gui` database and hope they sync by magic. Either both consoles share one Postgres service, or you build a real mesh and then point both URLs at it.

Set the secret in `.env` on both, the same hex string:

```bash
OPENVOX_GUI_SECRET_KEY=<placeholder>
OPENVOX_GUI_VIP_HOSTS=openvox.example.com
OPENVOX_GUI_DATABASE_URL=postgresql+asyncpg://openvox_gui:<placeholder>@db.example.com:5432/openvox_gui
```

The service refuses to start if the secret is still unset, unless `OPENVOX_GUI_DEBUG=true`. Do not turn debug on to skip the check.

## Tell the GUI the estate is clustered

Operate as a single console until the compilers, the database, and the CA are healthy. Then, on either console:

1. Open **Settings → Application Configuration → Cluster**.
2. Set deployment mode to **Clustered**.
3. Enter compiler FQDNs, OpenVoxDB node FQDNs, CA member FQDNs, and the CA VIP.
4. Enter the console FQDNs and the public VIP name operators use.
5. Save. You can seed ENC groups for compilers and OpenVoxDB hosts at the same time.

Member health uses each host's own name, not only the VIP. The VIP answers "can I reach the service?" The FQDN answers "is this member healthy?"

**Settings → Services** shows this console's units and, when `pcs` or Bolt to a CA node is available, a readable Pacemaker, Corosync, and DRBD snapshot. The GUI reports that status. It does not configure the cluster for you.

## Code moves in two steps

On one compiler, **Deploy now** runs r10k there. Across many compilers, code should not go live on one of them minutes before the others.

- **Stage** runs r10k into a staging directory on each deploy target.
- **Activate** promotes that tree to the live code directory so the compilers flip together.

OpenBolt uploads `scripts/r10k-stage-activate.sh` to `/home/bolt/.bolt/tmp` on each compiler and runs it as root. The temp directory is not `/tmp`, because many sites mount `/tmp` with `noexec`. Compilers need that directory, r10k, an `r10k.yaml`, and SSH as `bolt`.

## Names that look like VIPs

Two different things get called a VIP.

**DNS round-robin** (`ca.example.com`, `openvoxdb.example.com`) is not a computer. Put those names in the CA VIP list or the fleet-exclude list. They must not show up as nodes.

**The compiler load balancer** (`ovcompilers.site-a.example.com`) is a real VM: an operating system, HAProxy, and an agent. Agents in that site use it as their server. Classify it as the load balancer, not as a catalog compiler. Do not hide a name whose first label is `ovcompilers`. The GUI refuses to.

Rule of thumb: if you can SSH to it and run the agent, it is a node. If you cannot, hide the DNS name.

## After install

On each console:

```bash
sudo systemctl status openvox-gui
curl -fsS http://127.0.0.1:4567/health
sudo /opt/openvox-gui/scripts/estate-health-check.sh
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
sudo /opt/openvox-gui/scripts/ensure-pg-client.sh --check
```

Postgres consoles need a `pg_dump` at least as new as the server, or backups fail later. The check above only reports. Drop `--check` when you want it to install a client package.

Sessions behind the VIP are a separate topic, covered under [roles and sign-in](../AUTHENTICATION.md#two-consoles-one-name). The short version: same secret, same database, VIP hostnames declared, and both consoles on the same version. Confirm with:

```bash
curl -sk https://openvox.example.com:4567/api/auth/status
```

You want `"access_mode": "vip"` when you used the VIP name.

## When to ask for design help

Extra-large and multi-site estates mix capacity, fencing, certificate names on VIPs, and database promotion. The GUI makes day-2 work safer after that design is solid. It does not replace the design.

S & S Consulting Group takes that kind of review. The public contacts already used for this project are [ssconsultinggroup.net](https://ssconsultinggroup.net) and [info@ssconsultinggroup.net](mailto:info@ssconsultinggroup.net). Support for the software itself is [support@ssconsultinggroup.net](mailto:support@ssconsultinggroup.net).
