# Uninstall

What install.sh --uninstall deletes, what it leaves behind, and the copy you should make first.

Uninstall is one command, and it asks you to confirm even if you also passed `-y`:

```bash
cd /path/to/openvox-gui
sudo ./install.sh --uninstall
```

Type `y` when asked. Declining exits 0 and changes nothing.

There is no `--keep-data` flag. If you might want the ENC, local users, or cluster settings again, copy them first:

```bash
sudo cp -a /opt/openvox-gui/data /var/tmp/openvox-gui-data
sudo cp -a /opt/openvox-gui/config/.env /var/tmp/openvox-gui.env
```

`.env` contains the secret key. Treat that copy like a password.

## What goes away

- The install tree, default `/opt/openvox-gui`, including `data/` if you did not move it
- The `ovox` symlink at `/usr/local/bin/ovox`
- The `openvox-gui` and `openvox-gui-provisioner` systemd units
- The product sudoers drop-in, `/etc/sudoers.d/openvox-gui-users` (and the older filenames this installer used to write)

## What stays

- The `bolt` user, the Bolt project under `/etc/puppetlabs/bolt`, and the SSH keys
- `/opt/openvox-pkgs` and the package-mirror timer, if you do not remove those yourself
- PostgreSQL, including database `openvox_gui` and database `puppetdb`
- Firewall rules the installer opened
- A puppetserver `/packages` mount config
- The agent certificate on this host
- Your git clone, if it lives outside `INSTALL_DIR`

That split is deliberate. Uninstall removes the GUI. It does not tear down the OpenVox estate, and it does not try to guess which extra files you still want.

## Afterward

```bash
systemctl status openvox-gui
```

The unit should be gone. If you reinstall later on the same host, a leftover virtualenv is not your problem (the tree was removed), but a half-removed Postgres role can be. Read the bootstrap script's help before you point it at a database that already exists. The [script reference](../SCRIPTS.md#scriptsbootstrap-openvox-gui-dbsh) says what that script creates.
