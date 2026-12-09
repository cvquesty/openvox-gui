# LDAP / Active Directory Authentication Guide

**OpenVox GUI Version:** see root `VERSION` (behavior below matches **3.15.0**).

This guide explains how to configure OpenVox GUI to authenticate users against an LDAP directory server (OpenLDAP, 389 Directory Server, Red Hat Directory Server, or Microsoft Active Directory). Open **Settings → Application Configuration** (the page title is **Settings**) and the **Auth Settings** tab. Sessions use httpOnly JWT cookies (see [VIP_SESSIONS.md](VIP_SESSIONS.md) for multi-console).

## Table of Contents

1. [Overview](#overview)
2. [How It Works](#how-it-works)
3. [Quick Setup](#quick-setup)
4. [Configuration Reference](#configuration-reference)
5. [Directory Server Presets](#directory-server-presets)
6. [Per-User Authentication Source](#per-user-authentication-source)
7. [Group fields on the form](#group-fields-on-the-form)
8. [Active Directory Specifics](#active-directory-specifics)
9. [Testing Your Configuration](#testing-your-configuration)
10. [Troubleshooting LDAP](#troubleshooting-ldap)
11. [Security Considerations](#security-considerations)

---

## Overview

OpenVox GUI supports **split authentication** — a hybrid model where:

- **Credentials** (username + password) are validated against your LDAP directory
- **Roles** (Admin, Operator, Certops, Viewer) are managed locally in the OpenVox GUI database
- **Local accounts** continue to work alongside LDAP for service accounts and break-glass access
- **Each user** can be individually configured to authenticate via LDAP or local password

This means you can use your organization's existing directory for login while retaining full control over what each user is allowed to do in OpenVox GUI.

## How It Works

### Login Flow

When a user logs in, OpenVox GUI checks the user's configured authentication source:

1. **User is set to `ldap`** → Validate credentials against the LDAP server
2. **User is set to `local`** → Validate credentials against the local password hash
3. **Unknown user + LDAP enabled** → Try LDAP (auto-provisions on success)
4. **Unknown user + LDAP disabled** → Try local (fails if not found)

### Auto-Provisioning

When a new user authenticates via LDAP for the first time:

1. OpenVox GUI creates a local user record automatically
2. The role is the configured **default role**, and only `viewer` or `certops` are accepted. Anything else is saved as `viewer`. LDAP group names are not consulted.
3. The local password hash is set to a placeholder — the user always authenticates via LDAP
4. Administrators change the role later in **User Manager**. Sign-in never promotes or demotes an existing user.

---

## Quick Setup

### Step 1: Navigate to Auth Settings

1. Log in as an administrator
2. Go to **Settings** → **Auth Settings** tab
3. You'll see the **LDAP / Active Directory** configuration panel

### Step 2: Choose a Preset

Click one of the **Quick Presets** to pre-fill settings for your directory type:

| Preset | Best For |
|--------|----------|
| **OpenLDAP** | OpenLDAP, slapd |
| **389 DS / Red Hat DS** | 389 Directory Server, Red Hat Directory Server, Fedora DS |
| **Active Directory** | Microsoft Active Directory |

### Step 3: Configure Connection

Fill in your LDAP server details:

- **Server URL**: `ldap://your-ldap-server:389` or `ldaps://your-ldap-server:636`
- **Bind DN**: Service account DN (e.g., `cn=openvox-svc,ou=services,dc=example,dc=com`)
- **Bind Password**: Service account password
- **User Base DN**: Where user accounts live (e.g., `ou=people,dc=example,dc=com`)

### Step 4: Test the Connection

Click **Test Connection** to verify connectivity. The test will:

- Connect to the LDAP server
- Bind with the service account
- Verify the User Base DN exists
- Verify the Group Base DN exists (if configured)

### Step 5: Enable and Save

Toggle the **Enabled** switch and click **Save LDAP Configuration**.

### Step 6: Create Users

Go to **Settings** → **User Manager** and create users with **LDAP / Active Directory** as the authentication source. These users will log in with their LDAP credentials.

---

## Configuration Reference

### Connection Settings

| Setting | Description | Example |
|---------|-------------|---------|
| **Server URL** | LDAP server address. Use `ldaps://` for SSL. | `ldap://ldap.example.com:389` |
| **Timeout** | Connection timeout in seconds | `10` |
| **Use SSL (LDAPS)** | Connect over SSL on port 636 | Off |
| **Use STARTTLS** | Upgrade plain connection to TLS | Off |
| **Verify SSL Certificate** | Require valid SSL cert (disable for self-signed) | On |
| **CA Certificate Path** | Path to CA cert file for SSL verification | `/etc/ssl/certs/ldap-ca.pem` |

### Bind Credentials

| Setting | Description | Example |
|---------|-------------|---------|
| **Bind DN** | Service account used to search for users | `cn=admin,dc=example,dc=com` |
| **Bind Password** | Password for the bind account | *(masked)* |

> **Note**: For Active Directory with UPN mode, the Bind DN is optional — users bind directly with `user@domain`.

### User Search Settings

| Setting | Description | Default |
|---------|-------------|---------|
| **User Base DN** | Where to search for user accounts | `dc=example,dc=com` |
| **User Search Filter** | Filter to find users. `{username}` is replaced with the login name | `(uid={username})` |
| **Username Attribute** | LDAP attribute containing the username | `uid` |
| **Email Attribute** | LDAP attribute containing email address | `mail` |
| **Display Name Attribute** | LDAP attribute containing display name | `cn` |

### Group fields (stored, not used at sign-in)

These boxes are saved with the LDAP configuration. Sign-in does not search groups and does not assign a role from them. **Default Role** is the role every new LDAP user receives (`viewer`, or `certops` if you set that). Change a person's role in **User Manager**.

| Setting | Description | Default |
|---------|-------------|---------|
| **Group Base DN** | Stored. Not read at login. | *(empty)* |
| **Group Search Filter** | Stored. Not read at login. | `(objectClass=groupOfNames)` |
| **Group Member Attribute** | Stored. Not read at login. | `member` |
| **Group Name Attribute** | Stored. Not read at login. | `cn` |
| **Admin Group** | Stored. Does not grant admin. | *(empty)* |
| **Operator Group** | Stored. Does not grant operator. | *(empty)* |
| **Viewer Group** | Stored. Does not grant viewer. | *(empty)* |
| **Default Role** | Role for every new LDAP account | `viewer` |

---

## Directory Server Presets

### OpenLDAP

```
User Search Filter:    (uid={username})
Username Attribute:    uid
Group Search Filter:   (objectClass=groupOfNames)
Group Member Attr:     member
AD UPN Mode:           Off
```

### 389 Directory Server / Red Hat DS

```
User Search Filter:    (uid={username})
Username Attribute:    uid
Group Search Filter:   (objectClass=groupOfUniqueNames)
Group Member Attr:     uniqueMember
AD UPN Mode:           Off
```

### Microsoft Active Directory

```
User Search Filter:    (sAMAccountName={username})
Username Attribute:    sAMAccountName
Display Name Attr:     displayName
Group Search Filter:   (objectClass=group)
Group Member Attr:     member
AD UPN Mode:           On
AD Domain:             corp.example.com
```

---

## Per-User Authentication Source

Each user in OpenVox GUI has an **authentication source** that determines how they log in:

| Source | Behavior |
|--------|----------|
| **LDAP** | Credentials validated against the LDAP directory. No local password stored. |
| **Local** | Credentials validated against a locally stored bcrypt password hash. |

### Setting Auth Source When Creating Users

In the **User Manager** tab, the **Add User** form includes an **Authentication Source** selector:

- **LDAP / Active Directory** (default): The user authenticates with their directory credentials. No password needs to be entered in the form.
- **Local**: A password must be provided and is stored locally.

### Changing Auth Source for Existing Users

Click the ⇌ (switch) icon in the user table's **Actions** column to change a user's authentication source.

> **Warning**: Switching a user from **local** to **LDAP** will invalidate their local password. They will need to use their LDAP credentials going forward.

---

## Group fields on the form

The Auth Settings form still has **Admin Group**, **Operator Group**, and **Viewer Group**. Those values are stored with the LDAP configuration. **Sign-in does not read them.** A new account gets the default role (`viewer` or `certops`). An existing account keeps the role you set in User Manager.

That is deliberate in the login path: LDAP proves the password, and the console does not grant `admin` or `operator` because someone is in a directory group. If you need operators, create them (or promote them) in User Manager after the first successful login.

The helper `resolve_role_from_groups()` exists in the backend and is not called by login. Treat the group boxes as unused until a release note says otherwise.

---

## Active Directory Specifics

### UPN Bind Mode

Active Directory supports **User Principal Name (UPN)** authentication, where users bind as `username@domain` rather than with a full Distinguished Name (DN).

To enable:
1. Toggle **Use AD User Principal Name (UPN) for bind**
2. Enter your **AD Domain** (e.g., `corp.example.com`)

With UPN mode enabled, a user `jsmith` will bind as `jsmith@corp.example.com`.

### Common AD Configuration

```
Server URL:            ldaps://dc01.corp.example.com:636
Use SSL:               On
Bind DN:               CN=openvox-svc,OU=Service Accounts,DC=corp,DC=example,DC=com
User Base DN:          DC=corp,DC=example,DC=com
User Search Filter:    (sAMAccountName={username})
Username Attribute:    sAMAccountName
Display Name Attr:     displayName
Group Base DN:         OU=Groups,DC=corp,DC=example,DC=com
Group Search Filter:   (objectClass=group)
Group Member Attr:     member
AD UPN Mode:           On
AD Domain:             corp.example.com
```

---

## Testing Your Configuration

### Using the Built-In Test

The **Test Connection** button on the Auth Settings page will:

1. ✅ Connect to the LDAP server
2. ✅ Authenticate with the bind credentials
3. ✅ Verify the User Base DN is accessible
4. ✅ Verify the Group Base DN is accessible (if configured)

### Manual Testing with ldapsearch

If you need to debug outside the UI:

```bash
# Example for ODS-style directory (adjust host/base/DN to your environment)
ldapsearch -H ldap://ldap.example.com:389 \
  -D "uid=service-agent,cn=users,dc=ods,dc=example,dc=com" \
  -W -b "dc=ods,dc=example,dc=com" "(uid=testuser)" uid mail displayName
```

The **User Base DN** must exactly match the directory's structure (e.g. include `dc=ods,...` if present). Mismatches often cause timeouts in the app even when ldapsearch succeeds with a different base.

---



## Troubleshooting LDAP

### Connection Timeout

- The app runs as the `puppet` user (see the systemd service). When `http_proxy`/`https_proxy` are configured, LDAP connections (direct TCP on port 389) can be inadvertently routed through the proxy.
  - Ensure `no_proxy` (or `OPENVOX_GUI_NO_PROXY`) includes your LDAP hostname, domain, and internal IP ranges.
  - The default `no_proxy` was expanded to cover common corporate/internal patterns.
- The **User Base DN** must exactly match the directory structure (e.g. include intermediate DCs like `dc=ods,...` if present). Mismatches are a common cause of timeouts.
- Verify **Server URL** exactly matches your working ldapsearch `-H` value.
- Increase `connection_timeout` (now defaults to 30s).
- Check logs (`journalctl -u openvox-gui`) for the exact parameters used.

### Connection Refused

- Verify the LDAP server is running and accepting connections
- Check firewall rules (port 389 for LDAP, 636 for LDAPS)
- Verify the server URL is correct (hostname, port, protocol)

### Bind Failed

- Verify the Bind DN and password are correct
- Check that the service account has search permissions
- For AD: ensure the account is not locked or expired
- **Two consoles, LDAP works on one site only:** both hosts **must** share `OPENVOX_GUI_SECRET_KEY` and `OPENVOX_GUI_DATABASE_URL` (`openvox_gui` DB, not `puppetdb`). Bind passwords are Fernet-encrypted from that key. A different key decrypts to empty → `LDAP service account bind failed`. Compare `.env` on both consoles. Do **not** Save LDAP settings on the broken console first (writes ciphertext the other cannot read). See [CLUSTERED_SHARED_DB.txt](CLUSTERED_SHARED_DB.txt).

### User Not Found

- Verify the User Base DN is correct
- Check the User Search Filter — try `(uid={username})` for OpenLDAP or `(sAMAccountName={username})` for AD
- Ensure the user exists in the directory under the specified base DN

### SSL Certificate Errors

- For self-signed certificates, disable **Verify SSL Certificate** or provide the CA cert path
- Ensure the server's certificate is valid and not expired
- Check that the hostname in the certificate matches the server URL

### Users Auto-Provisioned with Wrong Role

Sign-in does not read LDAP groups, so the group search filter cannot fix this.

1. Open **Settings → User Manager**.
2. Set the role on that account (admin, operator, certops, or viewer).
3. For the next new account, set **Default Role** on the Auth Settings tab. Only `viewer` and `certops` are accepted. Anything else is stored as `viewer`.

An existing account keeps its role across later logins.

---

## Security Considerations

### Service Account Permissions

The LDAP bind account should have **minimal permissions**:
- Read access to user entries (so the console can find the person who typed the password)
- **No write access** — OpenVox GUI never modifies the LDAP directory

Group search rights are not required. Login does not use them to pick a role.

### Password Handling

- LDAP bind passwords are stored encrypted in the local database
- Bind passwords are **never exposed** via the API (the UI shows only whether a password is set)
- User passwords are validated against LDAP in real-time — they are never stored locally
- When a user is switched from local to LDAP, their local password hash is invalidated

### Local Break-Glass Access

Always maintain at least one local administrator account (like the default `admin` account) as a break-glass mechanism. If the LDAP server becomes unreachable, local accounts can still authenticate.

### Network Security

- Use **LDAPS** (port 636) or **STARTTLS** for encrypted connections to your directory
- If using self-signed certificates, provide the CA certificate path rather than disabling verification
- The `ldap3` Python library used by OpenVox GUI is a pure-Python implementation with no system dependencies
---

<div align="center">

<sub>This document was created with the assistance of AI (Grok, xAI). All technical content has been reviewed and verified by human contributors.</sub>

</div>
