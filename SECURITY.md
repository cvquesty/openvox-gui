# Security

Which versions get fixes, how to report a vulnerability, and the habits that keep a console safe.

## Supported versions

Run the latest stable, **[v3.15.0](https://github.com/cvquesty/openvox-gui/releases/tag/v3.15.0)**. The table below matches the project's security policy as reviewed for this release.

| Version | Support |
| --- | --- |
| **3.15.x** stable (3.15.0) | Supported. All-in-one, dedicated console, and clustered |
| **3.14.x** stable (3.14.2) | Supported. Upgrade to 3.15.0 when you can |
| **3.12.x** and **3.10.x** | Upgrade to 3.15.0 when you can |
| 3.11 betas, 3.9 and older 3.x | Prefer 3.15.0 |
| Anything before 3.0 | End of life |

`main` (3.15.1-dev.5) is the development line. It is not a second stable.

## Reporting a vulnerability

Write to the people who maintain the project, in private, before you post publicly.

1. Open [Security advisories](https://github.com/cvquesty/openvox-gui/security/advisories) on the repository.
2. Choose **Report a vulnerability**.
3. Include the version, the component (backend, ovox, frontend, installer), how to reproduce the issue, and what an attacker gets.

If that form is unavailable, email questy@gmail.com with `SECURITY` in the subject. The published expectation is a response within two business days. Do not file a public GitHub issue for an unfixed vulnerability.

This policy covers the OpenVox GUI repository: the API, ovox, the installer and update scripts, the frontend, and the sample systemd and web server configs. It does not cover your control repo, or OpenVox Server, OpenVoxDB, and r10k themselves. Report those to their projects.

## How the project tests

Every push to `main` runs the CI workflow: Python tests, lint, the frontend typecheck and unit tests, shell syntax, the Bolt plugin tests, and a check that the version files match. A separate workflow audits Python and npm dependencies. On a checkout, `./scripts/run-ci-local.sh` is the closest local equivalent. Those scripts are for developers. They are listed in the [script reference](docs/SCRIPTS.md) so a console operator does not mistake them for install tools.

## Habits that matter on a console

- Put TLS in front of the GUI. Restrict who can open port 4567. See [firewall](docs/install/firewall.md) and [TLS](docs/install/ssl.md).
- Set a real `OPENVOX_GUI_SECRET_KEY` (`openssl rand -hex 32`) and use the same value on every console that shares the database.
- Keep a local admin account even when LDAP is on.
- Do not run `AUTH_BACKEND=none` where anyone else can connect. The process refuses that unless debug is on and the bind is not a wildcard.
- Leave the deploy webhook secret empty until you intend to use the webhook. Empty means HTTP 503.
- Upgrade from a reviewed tag. `sudo ./scripts/update_local.sh` after `git checkout v3.15.0` is the path. Read the notes first.
- The backup passphrase in `config/backup.conf` is not in the archive. Store a copy off the box.

## Service user

The GUI runs as `puppet` unless `SERVICE_USER` says otherwise. That user is not root. It is allowed, through `/etc/sudoers.d/openvox-gui-users`, to run a short list of commands: CA actions, r10k, Bolt wrappers, and the backup helper. `install.sh` and `deploy.sh` write that file and check it with `visudo`.

The rules do not require a TTY. If a site-wide sudo policy demands a TTY, deploy, Hiera lookup, and mirror sync fail with `sudo: sorry, you must have a tty`. Fix the policy for this drop-in, or keep the product file last in the sudoers include order, depending on how the host is managed. Do not give the service user `NOPASSWD: ALL`.

`scripts/ensure-sudoers.sh` rewrites the drop-in from the templates in the install tree. It needs `SERVICE_USER`, `INSTALL_DIR`, and `PUPPET_SERVER_HOST` in the environment. If `visudo` rejects the new file, the old file stays.

Uninstall removes this drop-in and does not touch the rest of `/etc/sudoers.d`.

## What not to put in a ticket

Passwords, the secret key, backup passphrases, agent private keys, and the raw text of `.env`. A version string, a timestamp, and twenty lines of journal with those values removed is enough to start.
