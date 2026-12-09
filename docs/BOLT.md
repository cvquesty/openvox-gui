# OpenBolt on the console

OpenVox GUI runs orchestration through **OpenBolt** (the open-source Bolt the OpenVox project ships). The website page is **Infrastructure → Orchestration**. The same work can be done from a shell on the console with the `bolt` command.

You need the **admin** or **operator** role. Viewers do not see the page.

## What gets installed

`install.sh` turns this on when `CONFIGURE_BOLT=true`, which is the default even though `install.conf.example` does not mention the key.

| Piece | Where it lands |
| --- | --- |
| OpenBolt package | The console (the `openbolt` package, when the installer can find it) |
| `bolt` user | Local account that owns SSH keys |
| Project | `/etc/puppetlabs/bolt` |
| Private key | `/etc/puppetlabs/bolt/id_bolt`, or `id_bolt_ed25519` when that file exists |
| Inventory plugin | `/etc/puppetlabs/bolt/modules/openvox_enc` (`root:bolt`) |
| Plugin source | `/opt/openvox-gui/bolt-plugin` |

All-in-one installs use a **local** transport for this host plus the ENC plugin for everyone else (`scripts/apply-singleton-bolt-layout.sh`).

A dedicated console uses SSH as `bolt` (`scripts/enable-console-orchestration.sh` and `scripts/fix-console-bolt-inventory.sh`). Targets must authorize that key. The usual profile name in a control repo is `profiles::base::bolt_user`.

## The inventory plugin

`openvox_enc` asks the GUI for targets. You classify nodes in **Classification & Code → Classification**. Bolt reads them live. You do not keep a second list of hostnames.

The plugin calls `GET /api/enc/inventory/bolt`. From the console's own loopback that route accepts a local call. From anywhere else it needs a service token.

```bash
ovox token generate --user bolt --name "bolt inventory" --expires 0 --role bolt
sudo chown bolt:bolt /etc/puppetlabs/bolt/.bolt_token
sudo chmod 600 /etc/puppetlabs/bolt/.bolt_token
```

A typical stanza (the installer writes one for you):

```yaml
groups:
  - name: enc
    targets:
      - _plugin: openvox_enc
        api_url: "https://console.example.com:4567"
        token_file: /etc/puppetlabs/bolt/.bolt_token
        transport: ssh
```

| Parameter | Default | Meaning |
| --- | --- | --- |
| `api_url` | `https://localhost:4567` | This console. |
| `token_file` | `/etc/puppetlabs/bolt/.bolt_token` | File containing the raw token. Prefer this over pasting `api_token`. |
| `api_token` | none | Raw token. Easy to leak into logs. Use `token_file`. |
| `group` | all groups | Limit to one ENC group name. |
| `transport` | `ssh` | Transport stamped on each target. |
| `ssl_verify` | `false` | The plugin does not check the GUI certificate unless you set this to true. On a production console, set it true once the GUI certificate is one the `bolt` user trusts. |
| `run_as` | unset | Optional user on the target. Leave unset. The Orchestration page adds `sudo` when you ask it to. |
| `run_as_command` | unset | Only used together with `run_as`. |

Check that it resolves:

```bash
sudo -u bolt bolt inventory show --project /etc/puppetlabs/bolt
```

You should see certnames from the classifier, not an authentication error. A 401 means the token file is missing, empty, or owned by the wrong user.

Plugin source and its unit tests: [bolt-plugin/README.md](../bolt-plugin/README.md).

```bash
bolt-plugin/bin/run-tests
bolt-plugin/bin/run-tests --ruby /opt/puppetlabs/puppet/bin/ruby
```

## Run something

From the website: **Infrastructure → Orchestration**. Pick a command, a task, or a plan. Targets can be an ENC group. One click, one run. The result stays in the execution history.

From the shell, on the console:

```bash
sudo -u bolt bolt command run uptime --targets webservers --project /etc/puppetlabs/bolt
sudo -u bolt bolt task run package --targets web01.example.com name=vim action=status --project /etc/puppetlabs/bolt
sudo -u bolt bolt plan run facts --targets web01.example.com --project /etc/puppetlabs/bolt
```

`webservers` in that example is an ENC group name, not a hostname you typed into YAML.

**Run OpenVox** on a single node is the button on that node's detail page. It runs the agent. Exit code **2** means the agent applied changes and succeeded. Exit code 0 means nothing changed. Anything else is a failure.

Privileged commands: the page can prefix `sudo`. On the targets, the `bolt` user needs a sudoers rule that does not demand a TTY (CIS defaults often do). The shape of that rule, and how to tighten it later, is [SUDOERS.md](SUDOERS.md).

## Which private key

The inventory is regenerated from settings, not from a key path you typed once.

1. `OPENVOX_GUI_BOLT_PRIVATE_KEY`, if you set a full path.
2. Otherwise `$OPENVOX_GUI_BOLT_DIR/id_bolt_ed25519` when that file exists.
3. Otherwise `$OPENVOX_GUI_BOLT_DIR/id_bolt`, which `install.sh` creates.

Defaults and the one-liner the scripts use live in `backend/app/bolt_key.py`:

```bash
python3 /opt/openvox-gui/backend/app/bolt_key.py key
```

To move a console to ED25519: create `id_bolt_ed25519` as `root:bolt` mode `0640`, put the public half on the hosts, and leave `id_bolt` until every host trusts the new key. Backups include both. The table of variables is in [INSTALL.md](../INSTALL.md#bolt-ssh-key) and [CONFIGURATION.md](CONFIGURATION.md).

## Known hosts

The first SSH to a new node fails if host-key checking is on and the key is unknown. After the fleet exists:

```bash
sudo /opt/openvox-gui/scripts/seed-bolt-known-hosts.sh
```

That appends `ssh-keyscan` results to `/home/bolt/.ssh/known_hosts`. Re-run it when you add a batch of nodes. It needs the `bolt` user and a working OpenVoxDB certificate on this host.

## Code deploy uses Bolt too

On a clustered console, **Classification & Code → Code Deployment** does not run r10k locally. It uploads `scripts/r10k-stage-activate.sh` and runs it as root on each compiler, over Bolt. The upload lands in `/home/bolt/.bolt/tmp` because many sites mount `/tmp` with `noexec`.

Compilers need that directory, r10k, and an `r10k.yaml`. First-time setup is `scripts/bootstrap-compiler.sh`, usually with `bolt script run`. Details are in [INSTALL.md](../INSTALL.md#what-a-separate-console-needs) and [SCRIPTS.md](SCRIPTS.md).

## When Bolt is the wrong tool

| Job | Use |
| --- | --- |
| Sign a certificate | **Infrastructure → Certificate Authority**, or `ovox certs sign` |
| Classify a node | **Classification & Code → Classification** |
| Install the agent on a new VM you are building in vCenter | **Infrastructure → Provisioning** |
| Install the agent by hand | **Infrastructure → Agent Install** |

There is no `ovox bolt` command. The CLI for OpenBolt is `bolt` itself.

## If inventory is empty or wrong

1. `ovox whoami` on the console, then `sudo -u bolt bolt inventory show --project /etc/puppetlabs/bolt`.
2. Read `/etc/puppetlabs/bolt/inventory.yaml`. A dedicated console should point at `openvox_enc`, not a hand-written host list you forgot to update.
3. Rebuild the console stanza (this **overwrites** the file, after a timestamped backup):

   ```bash
   sudo /opt/openvox-gui/scripts/fix-console-bolt-inventory.sh
   ```

   All-in-one layout instead:

   ```bash
   sudo /opt/openvox-gui/scripts/apply-singleton-bolt-layout.sh
   ```

4. Confirm the service user can `sudo` the Bolt wrappers. [SUDOERS.md](SUDOERS.md).
5. On a new console that skipped Bolt during install:

   ```bash
   sudo /opt/openvox-gui/scripts/enable-console-orchestration.sh
   sudo /opt/openvox-gui/scripts/install-openvox-enc-plugin.sh --require
   ```
