# Using the console

Every sidebar group, what each page is for, and who is allowed to touch it.

The sidebar is the product. Groups are Overview, Infrastructure, Classification & Code, Data, Explore, Insights, and Settings. The command palette (Ctrl+K, or Cmd+K on a Mac) jumps between them. The theme control cycles light, dark, and robots. Older notes called the first two Formal and Casual. The maintenance HTML files still use those filenames. The header tooltip is the name that is current.

A viewer does not see Orchestration, Code Deployment, Agent Install, Provisioning, Hiera files, or Settings. That is the role, not a broken install.

## Overview

**Dashboard** is the fleet summary: unchanged, changed, failed, unreported, plus a needs-attention list (failed, unreported, or last report older than 24 hours). Counts come from OpenVoxDB. Behind a VIP the polls slow down so two consoles do not fight the browser. Export is the full list, not just the rows on screen.

**Nodes** is that same live fleet as a table, with filters and export. Open a row for facts, recent reports, and a host-health glance from the last agent facts.

**Run OpenVox** on the node page runs the agent through OpenBolt. Exit code **0** means nothing changed. Exit code **2** means changes applied and the run succeeded. Anything else is a failure. Purge is separate and is limited by role.

**Reports** browses reports by status, certname, and time. The detail page shows resources, events, logs, and timings. A report hash can be a prefix. On two consoles, lookup can see the peer.

## Infrastructure

**Certificate Authority** lists pending requests and the signed inventory. All-in-one uses local `puppetserver ca`. A dedicated console uses the CA HTTP API on `OPENVOX_GUI_PUPPET_CA_HOST`, which must be the CA VIP. Sign, revoke, and clean look for the request on the CA members and write to the promoted node, not to a standby VIP. certops can revoke and clean. Signing needs admin or operator. Trusted facts (`pp_role` and friends) are visible from the certificate extensions.

**Orchestration** is OpenBolt: a command, a task, or a plan, aimed at nodes or at an ENC group. One click is one run. History is kept. Viewers do not get the page. The [OpenBolt guide](BOLT.md) is the longer version.

**Agent Install** is the local package mirror and the one-line bootstrap. [Agent install](INSTALLER.md).

**Provisioning** clones a VMware template and enrolls the guest. It shipped in 3.15.0. [Provisioning](PROVISIONING.md). The old `/vmbuilder` path redirects here.

**Certificate Audit** compares the CA's signed set with OpenVoxDB and finds orphans. It is for cleanup, not for the daily sign queue.

## Classification and code

**Classification** is the ENC. Layers merge in order: Common, environment, group, node. Later layers win.

![ENC merge](images/enc-merge.svg)

Compilers call the console. The classify endpoint is for the compiler's `enc.py`, not for a person's browser session. Node groups load even if compiler environment discovery is slow, so a group you just saved is not wiped by a stale refresh. Clustered estates get infrastructure groups you can seed for compilers and OpenVoxDB hosts.

**Code Deployment** runs r10k. On one server that is local. On a clustered estate, **Deploy now** runs on each compiler over Bolt, and **Stage** then **Activate** flip them together. An optional deploy webhook requires an HMAC secret. Empty secret means the webhook returns 503, which is the safe default. Do not enable it and leave the secret blank.

## Data

**Hiera Data Files** is read-only. All-in-one reads the local code directory. A dedicated console reads the live code directory on the first deploy target, over Bolt. The stock Hiera file on the console is unused.

**Hiera Lookup** runs `puppet lookup --explain`. All-in-one runs it here. A dedicated console runs it on a compiler, and the facts come from this console's OpenVoxDB when you pick a node.

## Explore

**PQL** is an ad-hoc query box against OpenVoxDB, with examples and history. `ovox pql` is the same query from a shell. Admin and operator can run it.

**Fact Explorer** and **Resource Explorer** search facts and catalog resources. **Package Inventory** is the fleet view of packages. Filters can be scoped to an ENC group.

## Insights

**Monitoring** is the wallboard: pin the charts you want in a shared time window.

The catalog under **Insights** includes fleet compliance, run performance, a change timeline, fact distribution, the classification tree, a catalog graph, OpenVox Server health, OpenVoxDB health, host health, node health, a heatmap, environments, and class coverage.

Only **Host Health** time series are stored on the console disk (`data/host_metrics/`). Server and database health history live in memory and in the browser. Compliance charts come from OpenVoxDB reports. If server or database charts are blank, the console's certificate is probably missing from that host's metrics rules. Allow the console certname on Jolokia and on `/status`, on each compiler and each OpenVoxDB node.

**Inventory** is a fact-rich table of the same live fleet as Nodes. It is not a Bolt inventory listing.

**Log Viewer** tails the journal or log files for the GUI, the agent, OpenVox Server, OpenVoxDB, and syslog. On a clustered estate you pick CA versus compilers. The same VIP poll floor applies.

## Settings

**OpenVox Configuration** edits the config files that exist on **this** host. A dedicated console has the agent `puppet.conf` and not the compiler's files. The page warns you when the next agent run can overwrite an unmanaged file.

**Application Configuration** is the console itself: the application name, users, LDAP, cluster topology, services, and the link to the SSL wizard. The application name is what the header and the login page show. The screenshots on the home page use one lab's name. Yours will differ.

Cluster topology is stored in `/opt/openvox-gui/data/cluster_config.json`. The secret key and the database URL are in `.env`. Both are covered in the [configuration reference](CONFIGURATION.md).

## Things that look missing on purpose

- There is no Puppetfile manager in the sidebar. It was removed before 3.15.0.
- There is no bare-metal provisioner. VMware is the provider that ships.
- `ovox` does not deploy code, run Bolt, edit the ENC, or manage users. Those are website features, except users, which `manage_users.py` can do from the shell.
- There is no air-gapped installer that vendors PyPI and npm.
