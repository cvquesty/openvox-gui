# Roles and sign-in

Four roles, local passwords, and what LDAP actually does. Directory groups do not pick the role.

People sign in to the console. The console decides what they are allowed to do. A directory server, if you use one, only checks the password.

![Sign-in flow](images/auth-flow.svg)

## The four roles

Set the role in **Settings → User Manager**, or with `scripts/manage_users.py`.

| Role | Can do |
| --- | --- |
| **admin** | Everything, including users, cluster settings, backups, and the secret key |
| **operator** | Deploy, orchestrate, sign certificates, install agents, provision virtual machines. Not user admin |
| **certops** | Read the console, plus revoke and clean agent certificates. Cannot sign |
| **viewer** | Dashboards, reports, and explorers. The sidebar hides Orchestration, Code Deployment, Agent Install, Provisioning, Hiera files, and both Settings pages |

Service tokens are a separate list, for OpenBolt and for scripts: `admin`, `operator`, `viewer`, `bolt`, `bolt-inventory-readonly`, and `service`. Create them with `ovox token generate`. The raw token is shown once. `chmod 600` the file.

## Local accounts

The installer creates `admin` with `AUTH_BACKEND=local`. Passwords are bcrypt hashes in the application database. Sessions are a JWT in an httpOnly cookie named `openvox_token`. Logging out clears the cookie and denylists that token.

```bash
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py add alex --role operator
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py list
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py passwd alex
sudo /opt/openvox-gui/venv/bin/python /opt/openvox-gui/scripts/manage_users.py remove alex
```

`add` defaults the role to `viewer`. Passwords are prompted. They are not command-line flags, which keeps them out of shell history.

The session floor is 4 hours (`OPENVOX_GUI_AUTH_SESSION_TIMEOUT`, default 14400). Shorter values are raised to 4 hours. The JWT lifetime defaults to 24 hours and is never below 4. It slides forward when less than a quarter of the lifetime remains.

`AUTH_BACKEND=none` only starts when debug is on and the process is not bound to a wildcard address. Do not use it on a console anyone else can reach.

## LDAP and Active Directory

Open **Settings → Application Configuration**, then the auth tab. Turn on LDAP only after **Test connection** succeeds. Test connects, binds with the service account, and checks that the user search base exists.

| What you set | Example |
| --- | --- |
| Server URL | `ldaps://ldap.example.com:636` |
| Bind DN | `cn=openvox-svc,ou=services,dc=example,dc=com` |
| User search base | `ou=people,dc=example,dc=com` |
| OpenLDAP filter | `(uid={username})` |
| Active Directory filter | `(sAMAccountName={username})` |

For Active Directory you can turn on UPN bind and set the domain, such as `corp.example.com`. A user `jsmith` then binds as `jsmith@corp.example.com`. The bind DN is optional in that mode. Prefer LDAPS or STARTTLS. If the directory certificate is private, give the console the CA file instead of turning verification off.

The bind password is encrypted in the database. The API never returns it. The service account needs to read users and nothing else. The GUI does not write to your directory.

### What happens at sign-in

1. A user marked `ldap` is checked against the directory.
2. A user marked `local` is checked against the bcrypt hash.
3. An unknown username, with LDAP enabled, is tried against the directory and created on success.
4. An unknown username, with LDAP off, fails.

A brand-new directory user gets the **default role**. The only defaults that stick are `viewer` and `certops`. Anything else is saved as `viewer`. Sign-in never promotes or demotes someone who already has an account. You change roles in User Manager after the first successful login.

### Directory groups are not roles

The form still has Admin Group, Operator Group, and Viewer Group. Those values are stored. **Sign-in does not read them.** A helper in the backend can map groups to roles, and the login path does not call it. Treat the boxes as unused until a release note says otherwise.

That is deliberate. The directory proves the password. It does not grant `admin` because someone is in a directory group.

Some older troubleshooting notes still say to fix a wrong role by editing the group filter. That advice does not match the login path. Set the role in User Manager.

### Keep a local admin

Always keep at least one local administrator, the installer `admin` account or another you create. If the directory is unreachable, local accounts still work. Switching a user from local to LDAP invalidates their local password. They use the directory password after that.

### Timeouts that are actually the proxy

The service runs as `puppet`. If `http_proxy` is set, a direct LDAP connection on port 389 can be sent at the proxy and sit there until it times out. Put the directory hostname, the domain, and your internal ranges in `OPENVOX_GUI_NO_PROXY`. The user search base also has to match the directory exactly. A base that is "close" fails even when `ldapsearch` with the real base succeeds.

Two consoles, and LDAP works on only one of them: compare `OPENVOX_GUI_SECRET_KEY` and `OPENVOX_GUI_DATABASE_URL`. They must match. A different key decrypts the bind password to empty.

## Two consoles, one name

When people use a load-balanced name, the browser hops between consoles. That used to reload the page on every blip and kick people out. Current consoles do not do that, if you configure them.

Both consoles need:

- The same `OPENVOX_GUI_SECRET_KEY`
- The same Postgres `openvox_gui` URL
- The VIP name in `OPENVOX_GUI_VIP_HOSTS`, or under **Settings → Cluster** as the console VIP

A request whose `Host` header matches that name is `access_mode=vip`. Polls slow down (default floor 45 seconds, `OPENVOX_GUI_VIP_POLL_FLOOR_MS`). A 401 does not hard-reload the page.

```bash
curl -sk https://openvox.example.com:4567/api/auth/status
```

You want `"access_mode": "vip"` on the VIP, and `"direct"` when you use one console's own name. Sticky sessions on the load balancer are still a good idea. They are not a substitute for the shared secret.

Direct URLs such as `https://console-a.example.com:4567` keep the faster polling. Use those when you are debugging one console. Use the VIP for everyone else.
