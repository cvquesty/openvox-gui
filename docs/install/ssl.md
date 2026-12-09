# TLS certificates

The agent certificate the console uses outbound, and the certificate browsers see. They are different files.

Two certificates get talked about as if they were one. They are not.

| Certificate | Who trusts it | Where it lives |
| --- | --- | --- |
| Agent certificate | Your OpenVox CA | `/etc/puppetlabs/puppet/ssl/certs/<fqdn>.pem` and the matching private key |
| GUI listener certificate | People using a browser, and `ovox` | Either a proxy on 443, or `SSL_CERT_PATH` / `SSL_KEY_PATH` when `SSL_ENABLED=true` |

The agent certificate is how the console proves itself to the CA, the compilers, and OpenVoxDB. The GUI certificate is how your browser decides the console is the host you typed.

## Outbound: the agent certificate

On all-in-one, this is the server's own agent certificate. On a dedicated console, it is the console's agent certificate, signed by the estate CA. The installer writes:

- `OPENVOX_GUI_PUPPET_SSL_CERT`
- `OPENVOX_GUI_PUPPET_SSL_KEY`
- `OPENVOX_GUI_PUPPET_SSL_CA`

Defaults in code point at `localhost.pem`. The installer uses `certs/$(hostname -f).pem` instead, which is what you want. The service user has to read the key. Mode `0640` and a group the service user belongs to is the usual fix. Do not copy the key into the home directory of a person.

`ovox` on the console itself normally verifies TLS with `/etc/puppetlabs/puppet/ssl/certs/ca.pem`. From a laptop, either trust that CA or understand what `--no-verify` turns off. Prefer trusting the CA.

## Inbound: what the browser sees

The default install is HTTP on port 4567. That is fine on a trusted network while you are testing. For anything operators use daily, terminate TLS.

**Proxy (the usual production choice).** Leave `SSL_ENABLED=false`. Listen on 443 in Apache or nginx and proxy to the GUI. Forward the `Host` header. The maintenance page can live in Apache too, so operators see a real page when the Python process is restarting. See [maintenance](../../UPDATE.md#maintenance-page).

A minimal nginx shape, with names you replace:

```
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name openvox.example.com;

    ssl_certificate     /etc/pki/tls/certs/openvox.example.com.pem;
    ssl_certificate_key /etc/pki/tls/private/openvox.example.com.key;

    location / {
        proxy_pass http://127.0.0.1:4567;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

If the proxy is the only door, you can bind the GUI to localhost (`APP_HOST=127.0.0.1`, or `::1`). Do that in both `.env` and the systemd unit, then reload systemd. Compilers that classify through `enc.py` must still be able to reach whatever address you put in `OPENVOX_GUI_API_BASE`. Localhost-only breaks compilers on other machines. In that case bind the GUI on the network and firewall it so only operators and compilers can connect.

**uvicorn TLS.** Set `SSL_ENABLED=true` and point `SSL_CERT_PATH` and `SSL_KEY_PATH` at a certificate and key the service user can read. The interactive installer can do this with the agent certificate. Browsers will warn unless that certificate is one they already trust. `SSL_CA_CERTS` is optional, for client certificates on the GUI port. Most sites do not need that.

The SSL wizard under **Settings → Application Configuration** can help with an organization certificate, Let's Encrypt, or the agent certificate paths. Let's Encrypt on a console that is not reachable from the public internet will not complete. Use a certificate your organization already issues.

## Encrypted settings are not TLS

`OPENVOX_GUI_SECRET_KEY` signs session cookies and encrypts secrets at rest (LDAP bind password, vCenter password, cluster secrets). It is not a TLS key. Generate it with `openssl rand -hex 32`. Every console that shares the database must have the same value. Losing it means those secrets cannot be decrypted. You type them again. You do not "recover" them from the database.

## Agent install and CA trust

The one-line agent installer can fetch the CA and install it into the new host's trust store, so later package updates do not need an insecure flag. On a clustered estate, `--ca-server` must be the CA VIP, never a compiler. The GUI tries hard not to bake a compiler name into that script. If `grep '^CA_SERVER=' /opt/openvox-pkgs/install.bash` shows a compiler, fix `OPENVOX_GUI_PUPPET_CA_HOST` and redeploy. The page for that workflow is [agent install](../INSTALLER.md).
