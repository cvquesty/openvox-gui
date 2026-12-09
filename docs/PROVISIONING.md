# Provisioning

Infrastructure to Provisioning clones a VMware template, boots it, installs the agent, and signs the certificate only if the challenge matches.

**Infrastructure → Provisioning** shipped in stable **3.15.0**. It is the VMware half of what used to be a separate tool. Bare metal is not in this release. The old `/vmbuilder` URL redirects here. The shell equivalent is `ovox vm`.

You need **admin** or **operator** to build. Settings (the vCenter connection, guest defaults) are **admin** only. certops and viewer get a read-only notice, and the API returns 403.

## What a build does

1. You type the hostname, the address, the netmask or prefix, the gateway, and DNS. The GUI does not allocate the address. Your IPAM still does that. The VM name is the FQDN, and vCenter limits that name to 80 characters.
2. You pick placement from live vCenter inventory: datacenter, cluster or host, resource pool, folder, datastore, a port group per NIC, and a template. The default template prefix is `ovbuilder-`.
3. The console clones the template and powers it on. Cloud-init data in `guestinfo` sets the hostname and the addresses on first boot.
4. First boot runs this console's `install.bash`, the same script as [Agent Install](INSTALLER.md), with the certname pinned to the FQDN.
5. With **Sign this node's certificate request** on (the default), the GUI signs the CSR only after the per-build challenge matches. Otherwise the request waits on the Certificate Authority page.
6. After the first report hits OpenVoxDB, optional ENC environment and groups are applied.

The Builds tab shows each step. A build that stops part way ends as `partial`: the VM exists, and you finish by hand.

## Before the first build

- Every VLAN the new guest lands on must reach this console on **4567/tcp** (the install script and the mirror) and the compiler VIP and the CA on **8140/tcp**.
- The console must reach vCenter on **443**.
- Templates need VMware Tools (open-vm-tools) and cloud-init with the VMware datasource.
- `pyvmomi` is in the GUI's Python requirements, so a normal install already has it. The page says so when it is missing.
- One vCenter service account is shared. The password is encrypted in the database with `OPENVOX_GUI_SECRET_KEY`. It is never sent back to the browser. The account needs permission to clone the template, place the VM, change CPU, memory, and disks, power on, and assign the network and datastore.

You can seed a connection from `.env` before the first save. Prefer the Settings tab after that, so the password is the encrypted one:

```bash
OPENVOX_GUI_VCENTER_HOST=vcenter.example.com
OPENVOX_GUI_VCENTER_USER=svc-openvox@vsphere.local
OPENVOX_GUI_VCENTER_PASSWORD=<placeholder>
OPENVOX_GUI_VCENTER_VERIFY_SSL=true
```

Verification is on by default. Turn it off only for a lab vCenter with a certificate you do not want to trust. `OPENVOX_GUI_PROVISIONING_FAKE=true` uses an in-memory provider for tests. Leave it false on a real console. The variable name is `PROVISIONING_FAKE`. An older name, `VMBUILDER_FAKE`, is not what the code reads.

## The challenge, and why auto-sign is picky

Auto-sign does not trust the certname alone.

1. The build generates a random token and puts it only in the guest payload, as a CSR challenge attribute.
2. The job stores the hash of the token. The token is not logged, not returned by the API, and not shown in the cloud-init preview.
3. When a CSR appears, the GUI signs it only if the name matches and the challenge hash matches. A missing or wrong challenge is rejected. The build ends `partial`.
4. Console, compiler, CA, and OpenVoxDB names are never signed by this path.
5. After the CSR is handled, the GUI clears the guest userdata in vCenter so the token is not left in the VM's advanced settings.

## If the build sits on queued

The default runner is `worker`, which means `openvox-gui-provisioner.service` does the work. The web process does not clone the VM itself. A queued build almost always means that unit is not running:

```bash
sudo systemctl enable --now openvox-gui-provisioner
sudo journalctl -u openvox-gui-provisioner -n 80 --no-pager
```

A connection error in that log is vCenter (host, user, or TLS), not a stuck queue. `OPENVOX_GUI_PROVISIONING_RUNNER=inline` builds inside the web process instead. Leave the default unless you have a reason.

Caps, if you need them: `OPENVOX_GUI_PROVISIONING_MAX_PARALLEL` (default 2), `OPENVOX_GUI_PROVISIONING_MAX_ACTIVE_PER_USER` (3), and `OPENVOX_GUI_PROVISIONING_MAX_ACTIVE_TOTAL` (10).

## From the shell

`ovox vm build` takes the same facts as the form. `--preview` prints the plan and does not create a VM. `--wait` exits 1 if the build fails. Bad input exits 2. Destroy requires `--confirm` with the certname, and it is admin.

```bash
ovox vm connections
ovox vm build web01.example.com --ip 192.0.2.50 --netmask 24 \
  --gateway 192.0.2.1 --dns 192.0.2.10 --preset web --wait
```

`192.0.2.0/24` is the documentation address range. Use your own. The full flag list is in the [ovox reference](CLI.md#vm).

Clustered consoles share connections and presets through the shared `openvox_gui` database, which is another reason both consoles need the same secret key.
