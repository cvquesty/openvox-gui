# LDAP and Active Directory

Sign-in, roles, LDAP, and Active Directory are documented in [Authentication](AUTHENTICATION.md).

That page matches the public docs. The short version, so older links still land somewhere useful:

- LDAP checks the password. It does not assign a role from directory groups.
- A new LDAP user gets the default role, and only `viewer` or `certops` are accepted.
- Change a person's role in **Settings → User Manager**.
