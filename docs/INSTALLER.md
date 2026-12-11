# Agent install and the package mirror

A local mirror of OpenVox agent packages and a one-line bootstrap, served where agents can already connect.

**Infrastructure → Agent Install** is how a new host joins without a scavenger hunt. The console (or the OpenVox Server, all-in-one) keeps a mirror of agent packages and serves a script that installs the agent, points it at your compiler and CA, and starts it.

This has been in the product since 3.6. The shape operators see now is the one in 3.14 and 3.15: OpenVox 8 and 9, and unselected distro trees are deleted so the mirror cannot fill the disk by accident.

## Why it lives on port 8140

Agents can already reach 8140. Many networks do not allow those same hosts to reach the public internet. Serving the mirror on 8140, and also on the GUI port, means the new host only needs a path it already has.

```bash
curl -fsS "https://openvox.example.com:8140/packages/install.bash" | sudo bash
```

On a clustered estate the script's server is the compiler VIP and the CA is the CA VIP. Do not point `--ca-server` at a compiler. Compilers do not sign certificates. If the rendered script names a compiler as the CA, set `OPENVOX_GUI_PUPPET_CA_HOST` to the CA VIP and run the update again so `install.bash` is rewritten.

The GUI port serves the same files, which is what a dedicated console uses when puppetserver is not installed locally:

```bash
curl -fsS "https://console.example.com:4567/packages/install.bash" | sudo bash -s -- \
  --server compilers.example.com \
  --ca-server ca.example.com \
  --pkg-repo-url "https://console.example.com:4567/packages"
```

Windows uses `install.ps1` from an elevated PowerShell, with `-Server`, `-CaServer`, `-PkgRepoUrl`, and `-OpenVoxVersion`.

## What got installed

| Piece | Where |
| --- | --- |
| Mirror root | `/opt/openvox-pkgs` (`PKG_REPO_DIR`) |
| Sync script | `/opt/openvox-gui/scripts/sync-openvox-repo.sh` |
| Nightly timer | `openvox-repo-sync.timer`, about 02:30, with jitter |
| Port 8140 mount | A puppetserver `conf.d` snippet, when `INSTALL_PUPPETSERVER_MOUNT=true` |
| Scripts | `install.bash` and `install.ps1` in the mirror root |

The first sync is the large one. EL9 and EL10, yum only, OpenVox 8 and 9, is on the order of 9 GB. A full apt pool is larger. Later syncs are incremental. Leave `RUN_INITIAL_SYNC=false` at install time and use **Sync** on the page, or the timer, once you have selected distros.

## Choosing what to mirror

On the Mirror tab, pick the families you run. The choice is stored in `/opt/openvox-pkgs/.mirror-selections.json`. Unchecked trees are removed, including apt `pool/` files. That prune is intentional.

Transport:

| Setting | Use it when |
| --- | --- |
| HTTPS | The default. Uses the public Vox Pupuli hosts and the GUI proxy settings |
| rsync only | You can reach `rsync.voxpupuli.org` directly. This path does not use the HTTP proxy |
| rsync, then HTTPS | Try rsync, fall back to HTTPS |

**Sync now** and the nightly timer both honor that choice. A sync that finds the lock already held exits **2**. Wait, or see who is holding it, instead of starting a second copy.

The page's first paint loads the one-liner only. Disk usage and package counts wait until you open the Mirror tab, so the page stays quick when the mirror is large.

## Limit who can fetch the script

Two optional controls:

- `OPENVOX_GUI_BOOTSTRAP_TOKEN` — when set, the install-script routes require this token.
- `OPENVOX_GUI_INSTALLER_IP_ALLOWLIST` — CIDRs allowed to fetch the scripts. A file at `/opt/openvox-gui/etc/installer-ip-allowlist.txt` is the other place the same idea lives.

Empty means the script is reachable by anyone who can open the port. On a network where 8140 is already exposed to every agent, that matches how agents work. On a console that faces a wider network, set one of these.

## When the mirror misbehaves

A one-liner that returns a few hundred bytes of HTML is not the script. You hit the wrong URL or a login page. The script is under `/packages/install.bash`.

`bash: --server: invalid option` means the flags were parsed by bash instead of by the script. Pipe into `sudo bash -s --` and put the flags after that.

A 404 on a package after repo setup usually means the mirror selection does not include that distro, or the sync has not finished. Mirror size 0 and "last sync: never" means you still need the first sync.

`sudo: sorry, you must have a tty` on **Sync now** is the service user's sudoers, not the mirror. The [security page](../SECURITY.md#service-user) describes that policy. The product sudoers file is installed without a TTY requirement for the commands the GUI runs.

The long flag list for the sync script is in the [script reference](SCRIPTS.md#scriptssync-openvox-reposh).
