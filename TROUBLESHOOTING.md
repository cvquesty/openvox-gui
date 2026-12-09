# Troubleshooting

Start with five quick checks, then the failures people actually hit: login, the service, certificates, Bolt, backups, and the mirror.

Most "it is broken" reports are one of five things. Try them before you scroll.

```bash
sudo systemctl restart openvox-gui
sudo systemctl status openvox-gui
sudo journalctl -u openvox-gui -p err -n 50 --no-pager
```

Then hard-refresh the browser (Ctrl+F5, or Cmd+Shift+R). From the console, confirm OpenVoxDB answers on 8081 and the CA answers on 8140. Use your names, not these:

```bash
curl -kfsS --cert /etc/puppetlabs/puppet/ssl/certs/$(hostname -f).pem \
  --key /etc/puppetlabs/puppet/ssl/private_keys/$(hostname -f).pem \
  --cacert /etc/puppetlabs/puppet/ssl/certs/ca.pem \
  https://openvoxdb.example.com:8081/status/v1/services/puppetdb-status
```

If the service is up and the estate answers, jump to the section that matches the symptom.

## Can't reach the website

`systemctl status` should say `active (running)`. See what address it bound:

```bash
sudo ss -tlnp | grep -E '4567|uvicorn'
curl -fsS http://127.0.0.1:4567/health
```

`0.0.0.0:4567` is IPv4. `[::]:4567` is dual-stack, which is the default (`APP_HOST=::`). If loopback works and your laptop does not, open 4567/tcp (firewalld or ufw) or fix the proxy. The installer only opens that port when `CONFIGURE_FIREWALL=true`.

A certificate warning in the browser is normal when the GUI certificate is the agent certificate or a short-lived lab cert. For a name operators trust, put a real certificate on the proxy. See [TLS](docs/install/ssl.md).

## Login

Forgot the admin password:

```bash
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py passwd admin
```

"Invalid credentials" is usually the username, caps lock, or a user whose auth source is LDAP while you are typing the old local password. `manage_users.py list` shows who exists. For LDAP, read [roles and sign-in](docs/AUTHENTICATION.md). If one site of a pair accepts LDAP and the other does not, the secret keys or the database URLs do not match. Do not re-save LDAP on the broken side first.

The VIP logs you out or refreshes forever, but each console's own name works: both consoles need the same secret, the same `openvox_gui` database, the same version, and the VIP name in `OPENVOX_GUI_VIP_HOSTS`. Confirm with `curl -sk https://openvox.example.com:4567/api/auth/status` and look for `"access_mode": "vip"`.

## The installer stops

**`venv/bin/pip: No such file or directory`.** The first run on Debian or Ubuntu without `python3-venv` created a directory and then failed. Newer installers delete that incomplete tree. On a host that is already stuck:

```bash
sudo apt-get install -y python3-venv
sudo rm -rf /opt/openvox-gui/venv
sudo ./install.sh
```

**Python is too old.** The backend needs 3.11 or newer. On EL8 and EL9 the installer adds `python3.12` when `INSTALL_PYTHON=true` and the OS repos have it. If those repos are unreachable, install the package yourself and re-run. You can pin it with `PYTHON_BIN=/usr/bin/python3.12` in `install.conf`. An existing virtualenv built on 3.10 has to be removed so it is recreated.

**`project.version` / pep440.** Pre-release labels must be PEP 440 (`dev`, `a`, `b`, `rc`). The word `gamma` is not a version. The `VERSION` file must not contain it.

## The service will not start

Read the journal. The messages are specific.

**Port in use.** `ss` shows the other process. Change `APP_PORT` in `.env` and the `--port` on `ExecStart` in `openvox-gui.service`, then `systemctl daemon-reload` and restart. Open the new port.

**Secret key unset.** 3.15 refuses to start when `OPENVOX_GUI_SECRET_KEY` is the unset placeholder and debug is off. Generate a value with `openssl rand -hex 32`, put the same value on every console that shares the database, and restart. If this console used to start with the built-in default, encrypted settings will not decrypt. Type the LDAP bind password, vCenter password, and cluster secrets again. Do not enable debug on a shared console to skip the check.

**Permissions.** The tree should be owned by the service user (`puppet` unless you changed it). `.env` should be mode `0600`.

**Unknown keys on a very old build.** Current releases ignore `OPENVOX_GUI_*` keys they do not understand, so an older `.env` still starts. Builds before that behavior did not. Upgrade instead of commenting out keys you will need.

**It starts, then stops.** Check that the agent certificate files exist, and that the database file or Postgres URL is reachable. `/ready` is the check once the process stays up.

## Nodes and reports

No nodes, and OpenVoxDB has nodes: the console cannot query OpenVoxDB (certificate, hostname, port, or proxy), or every name is hidden by the fleet exclude list. A dedicated console must use the OpenVoxDB read VIP, not its own hostname.

The GUI count is lower than OpenVoxDB on purpose when the extra names are DNS round-robin records. It is a bug when a real agent is missing. Run `sudo /opt/openvox-gui/scripts/cluster-preflight.sh`. Do not hide a name whose first label is `ovcompilers`.

A node stays **Failed** after a good agent run when a newer report has not arrived, or when you are looking at a different OpenVoxDB than the agent reports to. Failed means the latest report failed. It does not mean the certificate is bad.

Reports missing entirely: report processors run on the compilers (`reports = puppetdb`). A CA-only host does not send them.

## Certificates

Can't sign, all-in-one: the service user must be allowed to run `puppetserver ca` through sudo. See [the service user](SECURITY.md#service-user). `sudo puppetserver ca list --all` tells you whether the CA itself is fine.

Can't sign, dedicated console: `OPENVOX_GUI_PUPPET_CA_HOST` must be the CA VIP. The console has no local CA directory. It calls `/puppet-ca/v1/` with the agent certificate. Allow that certname in the CA `auth.conf`. A write goes to the promoted CA member. If the VIP answers as standby, the GUI falls back to Bolt to the member that holds the CSR.

New agents send their CSR to a compiler: the install script was rendered with the compiler as `CA_SERVER`. Set the CA host and redeploy so `/opt/openvox-pkgs/install.bash` is rewritten.

"Already has a signed certificate" and "no certificate request" in the CA log are noise from a retry, not a failed sign, when the certificate is already on the CA.

## Code, Hiera, and sudo

`sudo: sorry, you must have a tty` on deploy, Hiera lookup, or mirror sync means the sudoers rule requires a TTY. The GUI's sudoers drop-in does not. Something else on the host is demanding one, or the drop-in is missing. `visudo -cf /etc/sudoers.d/openvox-gui-users` checks the file the installer wrote.

Hiera files empty on a dedicated console: the control repo is on the compilers. The page reads the first code-deploy target over Bolt. An empty Bolt inventory means an empty page.

Stage or Activate returns 500: the compiler is missing r10k, `r10k.yaml`, `/home/bolt/.bolt/tmp`, or the `bolt` key. The upload avoids `/tmp` because `noexec` is common.

## OpenBolt

`Unknown plugin: 'openvox_enc'` means `/etc/puppetlabs/bolt/modules/openvox_enc` is missing. Current installs copy it. Repair with `sudo /opt/openvox-gui/scripts/install-openvox-enc-plugin.sh --require`.

Inventory empty: `sudo -u bolt bolt inventory show --project /etc/puppetlabs/bolt`. Then read [OpenBolt](docs/BOLT.md). A hand-edited `inventory.yaml` on a dedicated console should point at the plugin, not at a hostname list you forgot to update.

`puppet agent -t` from Orchestration fails on some nodes but SSH works: look for a stale agent lock on that node. Do not delete the lock while an agent is actually running.

Every result ends with "Failed to save result to `.rerun.json`": the command succeeded. The `bolt` user cannot write that file. The failure is bookkeeping, not the task.

## Backups

`pg_dump not found` or "older than the PostgreSQL server": install a client at the server's major version.

```bash
sudo /opt/openvox-gui/scripts/ensure-pg-client.sh
```

On EL10, AppStream's client can be older than a PostgreSQL 17 server. Use the PGDG `postgresql17` package, then re-run the check. Do this on every console.

A backup missing from the list behind the VIP: each console stores its own files. Both console names must be in the cluster config. A warning that names a console means that console did not answer on its GUI port.

## Provisioning builds sit on queued

`OPENVOX_GUI_PROVISIONING_RUNNER` defaults to `worker`. The web process does not clone the VM.

```bash
sudo systemctl enable --now openvox-gui-provisioner
sudo journalctl -u openvox-gui-provisioner -n 80 --no-pager
```

A connection error in that log is vCenter. The `.env` values are only a seed. The saved connection is on the Provisioning settings tab, and that tab is admin-only.

## The agent mirror

A few hundred bytes of HTML from the install URL means you did not get `install.bash`. Check the path `/packages/install.bash`.

Mirror size 0: the first sync has not run. Select distros, then Sync. A 404 on a specific package means that distro was not selected or the sync is incomplete. Selecting "only EL9" and still filling the disk means old trees were not pruned. A current sync deletes unselected trees. Read the [agent install](docs/INSTALLER.md) page before you change selections. The sync lock exits 2 when a sync is already running.

## ovox

`ovox: command not found`: the symlink is `/usr/local/bin/ovox` and the program is `/opt/openvox-gui/venv/bin/ovox`. Recreate the symlink as root if the program exists and the link does not. A version mismatch after an upgrade means the deploy did not finish. `ovox --version` and `/health` should match.

`Failed to fetch` is the URL, the token, or TLS. On the console the default URL is `https://localhost:4567`. `OPENVOX_URL` overrides it.

## Maintenance stuck

If the maintenance page is up and the service is healthy, the flag file was left behind (a `kill -9`, or a shell that never hit its trap):

```bash
ovox maintenance status
ovox maintenance disable --yes
```

If `ovox` cannot talk to the API, remove `/opt/openvox-gui/data/maintenance.flag` only after you have read `maintenance.json` and you are sure a deploy is not still running. Then reload the website.

## Getting help

Include the version from the sidebar or from `/health`, what you expected, and a short journal excerpt with passwords removed. `.env` contains secrets. Do not paste it whole.

- [GitHub issues](https://github.com/cvquesty/openvox-gui/issues) for bugs
- [Discussions](https://github.com/cvquesty/openvox-gui/discussions) for questions
- [support@ssconsultinggroup.net](mailto:support@ssconsultinggroup.net) for the support the project publishes

Security reports do not go in a public issue. Use the [security page](SECURITY.md).
