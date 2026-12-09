# OpenBolt

Orchestration from the console. How targets are chosen, which SSH key is used, and when Bolt is the wrong tool.

OpenVox GUI runs orchestration through **OpenBolt**, the Bolt the OpenVox project ships. The page is **Infrastructure → Orchestration**. You can do the same work from a shell on the console with the `bolt` command. There is no `ovox bolt` command. The CLI for OpenBolt is `bolt`.

You need **admin** or **operator**. Viewers do not see the page.

## What install adds

`CONFIGURE_BOLT=true` is the default, even though `install.conf.example` never mentions it.

| Piece | Where it lands |
| --- | --- |
| OpenBolt package | On the console, when the installer can find the `openbolt` package |
| `bolt` user | Owns the SSH key |
| Project | `/etc/puppetlabs/bolt` |
| Private key | `id_bolt`, or `id_bolt_ed25519` when that file exists |
| Inventory plugin | `/etc/puppetlabs/bolt/modules/openvox_enc` |
| Plugin source | `/opt/openvox-gui/bolt-plugin` |

All-in-one uses a local transport for this host and the ENC plugin for everyone else. A dedicated console uses SSH as `bolt`. Targets must authorize that key. The usual profile in a control repo is `profiles::base::bolt_user`.

On the current development line the GUI prefers `id_bolt_ed25519` when that file exists (owner `root:bolt`, mode `0640`), and otherwise uses `id_bolt`, which `install.sh` creates. Keep the old key until every host trusts the new one. Backups include both. An explicit path in `OPENVOX_GUI_BOLT_PRIVATE_KEY` wins over both.

```bash
python3 /opt/openvox-gui/backend/app/bolt_key.py key
```

That prints the path the next run will use.

## Targets come from the ENC

You do not keep a second list of hostnames. Classify nodes under **Classification**, and the `openvox_enc` plugin asks the GUI for them.

From the console's own loopback that route accepts a local call. From anywhere else it needs a token:

```bash
ovox token generate --user bolt --name "bolt inventory" --expires 0 --role bolt
sudo chown bolt:bolt /etc/puppetlabs/bolt/.bolt_token
sudo chmod 600 /etc/puppetlabs/bolt/.bolt_token
```

Do not use `scripts/generate_bolt_token.py` for this. It prints a token and does not register it, so OpenBolt will reject it.

A typical stanza, which the installer writes for you:

```yaml
groups:
  - name: enc
    targets:
      - _plugin: openvox_enc
        api_url: "https://console.example.com:4567"
        token_file: /etc/puppetlabs/bolt/.bolt_token
        transport: ssh
```

`ssl_verify` defaults to false in the plugin. On a production console, set it true once the `bolt` user trusts the GUI certificate. Prefer `token_file` over pasting `api_token` into the YAML.

Check it:

```bash
sudo -u bolt bolt inventory show --project /etc/puppetlabs/bolt
```

Certnames from the classifier mean it worked. A 401 means the token file is missing, empty, or owned by the wrong user.

## Run something

From the website, pick a command, a task, or a plan. Targets can be an ENC group. One click is one run. If a result tab makes it look like the command ran three times, you are on a build from before that fix. Upgrade, and confirm you only see one execution in the history.

From the shell, on the console, `webservers` here is an ENC group name:

```bash
sudo -u bolt bolt command run uptime --targets webservers --project /etc/puppetlabs/bolt
```

**Run OpenVox** on a single node is the button on that node's page. Exit code 2 is a successful apply with changes. Exit code 0 is a successful apply with no changes.

Privileged commands can be prefixed with `sudo` from the page. On the targets, the `bolt` user needs a sudoers rule that does not demand a TTY. Hardened images often demand one, and the symptom is `sudo: sorry, you must have a tty`.

## Known hosts

The first SSH to a new node fails when host-key checking is on and the key is unknown.

```bash
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
```

That appends `ssh-keyscan` results to `/home/bolt/.ssh/known_hosts`. Run it again when you add a batch of nodes. An old line for a rebuilt host stays until you remove it.

## Code deploy uses Bolt too

On a clustered console, code deployment does not run r10k locally. It uploads `scripts/r10k-stage-activate.sh` and runs it as root on each compiler. The upload lands in `/home/bolt/.bolt/tmp` because `/tmp` is often mounted `noexec`. Compilers need that directory, r10k, and an `r10k.yaml`.

## When the inventory is wrong

`fix-console-bolt-inventory.sh` rewrites the inventory for a dedicated console, after a timestamped backup. `apply-singleton-bolt-layout.sh` does the all-in-one layout. Both overwrite the file. Read them in the [script reference](SCRIPTS.md) before you run them on a console where someone hand-edited the YAML.

`Unknown plugin: 'openvox_enc'` means the module directory is empty. A current installer copies `bolt-plugin` into the install tree and installs the module as `root:bolt`. Repair without a reinstall:

```bash
sudo /opt/openvox-gui/scripts/install-openvox-enc-plugin.sh --require
```

## When Bolt is the wrong tool

| Job | Use |
| --- | --- |
| Sign a certificate | Certificate Authority, or `ovox certs sign` |
| Classify a node | Classification |
| Build a VMware guest and enroll it | Provisioning |
| Install the agent by hand | Agent Install |
