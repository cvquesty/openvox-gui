# Check the install

Confirm the service, the health URL, the version, the first login, and the extra checks a clustered console needs.

The installer can exit 0 and still leave you with a console that cannot see the estate. These checks take a minute. Do them before you announce the URL.

## The service

```bash
sudo systemctl status openvox-gui
sudo journalctl -u openvox-gui -n 50 --no-pager
```

You want `active (running)`. If it is `failed`, the journal usually says why. The two common ones on a fresh 3.15 install are a port already taken, and `OPENVOX_GUI_SECRET_KEY` still unset while debug is off. Fixes are in [troubleshooting](../../TROUBLESHOOTING.md#the-service-will-not-start).

## Health and readiness

```bash
curl -fsS http://127.0.0.1:4567/health
curl -fsS http://127.0.0.1:4567/ready
ovox --version
```

`/health` looks like `{"status":"ok","version":"3.15.0"}` when you installed that tag. `/ready` also checks the application database. If you enabled TLS on the GUI port, use `https://` and the right port. `ovox --version` should match the version in that JSON and, once you can log in, the footer of the website.

From another machine, replace the loopback address with the console name. If loopback works and the other machine does not, it is the firewall or the bind address (`APP_HOST`), not the application.

## First login

- URL: `https://console.example.com:4567` (or `http://` if SSL is off)
- Username: `admin`, unless you set `ADMIN_USERNAME`
- Password: what you set, or the contents of `/opt/openvox-gui/config/.credentials`

Change the password under user settings, or:

```bash
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py passwd admin
```

Then delete `.credentials`. It is excluded from backups on purpose, and it should not remain on disk.

Open the dashboard. The node count should look like OpenVoxDB, not like every certificate the CA has ever signed. DNS round-robin names should be absent. HAProxy `ovcompilers` VMs should be present. If the count is nonsense, run `sudo /opt/openvox-gui/scripts/cluster-preflight.sh` before you start hiding names by hand.

## Clustered consoles

```bash
sudo /opt/openvox-gui/scripts/estate-health-check.sh
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
sudo /opt/openvox-gui/scripts/ensure-pg-client.sh --check
```

Estate health is mostly read-only. It includes the preflight checks and looks at the Bolt user and the ENC plugin. Known hosts matter the first time OpenBolt connects to a node. The Postgres client check matters the first time you take a backup.

On each compiler, confirm `enc.py` is installed and `OPENVOX_GUI_API_BASE` points at a console this compiler can reach. A wrong URL classifies every node as an empty `production` environment and still exits 0, so compiles "work" and the catalog is wrong. Check the compiler logs.

## Bolt, if you turned it on

```bash
sudo -u bolt bolt inventory show --project /etc/puppetlabs/bolt
```

You should see certnames from the classifier, not an authentication error. A 401 means the token file is missing, empty, or owned by the wrong user. The [OpenBolt page](../BOLT.md) has the token command.

## When it is not fine

Do not reinstall as the first move. [Troubleshooting](../../TROUBLESHOOTING.md) starts with the five checks that fix most installs. If you do need to remove it, [uninstall](uninstall.md) tells you what gets deleted.
