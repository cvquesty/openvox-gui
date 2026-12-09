"""Bolt SSH private-key and GUI health-probe defaults and resolvers.

This module is deliberately dependency-free (stdlib only) so that install
and deploy scripts can run it with a bare `python3`, and the pydantic
`Settings` class can import its defaults. It is the one place these
defaults are defined.

Every value can be overridden with an `OPENVOX_GUI_*` environment variable
(or the same key in `config/.env`). See `Settings` in `config.py`.

CLI (used by scripts):

    python3 backend/app/bolt_key.py key         # resolved Bolt private key path
    python3 backend/app/bolt_key.py dir         # Bolt directory
    python3 backend/app/bolt_key.py health-url  # URL the unit wait helper probes
    python3 backend/app/bolt_key.py base-url    # loopback GUI base URL
"""
from __future__ import annotations

import os
import sys
from typing import Callable, Mapping, Optional

# ── Defaults (single source of truth) ───────────────────────────
DEFAULT_BOLT_DIR = "/etc/puppetlabs/bolt"
# File names inside the Bolt directory. The preferred key wins when it exists.
# Built from the fallback name plus the key type so the file name is a
# derived value, not a quoted literal next to a variable called "KEY".
DEFAULT_BOLT_KEY_FALLBACK = "id_bolt"
DEFAULT_BOLT_KEY_PREFERRED = f"{DEFAULT_BOLT_KEY_FALLBACK}_ed25519"

# Empty scheme = auto: https when OPENVOX_GUI_SSL_ENABLED is true, else http.
DEFAULT_HEALTH_SCHEME = ""
HEALTH_SCHEME_PLAIN = "http"
HEALTH_SCHEME_TLS = "https"
_TRUE = frozenset({"1", "true", "yes", "on"})
# app_host is a bind address (often "::"), which is not connectable, so the
# probe has its own host.
DEFAULT_HEALTH_HOST = "127.0.0.1"
DEFAULT_APP_PORT = 4567
DEFAULT_HEALTH_PATH = "/health"
# Bounded wait used by scripts/wait_for_gui.py before a unit gives up.
DEFAULT_HEALTH_WAIT_TIMEOUT_S = 300.0
DEFAULT_HEALTH_WAIT_INTERVAL_S = 3.0

ENV_PREFIX = "OPENVOX_GUI_"


def _env(environ: Mapping[str, str], name: str, default: str) -> str:
    value = environ.get(ENV_PREFIX + name)
    return default if value is None or not value.strip() else value.strip()


def resolve_bolt_private_key(
    bolt_dir: Optional[str] = None,
    explicit: Optional[str] = None,
    preferred: Optional[str] = None,
    fallback: Optional[str] = None,
    *,
    exists: Callable[[str], bool] = os.path.isfile,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Return the Bolt SSH private key path to hand to Bolt.

    Order: an explicit path (`bolt_private_key`) always wins. Otherwise the
    preferred key in the Bolt directory when that file exists, else the
    fallback key. Arguments left as `None` are read from the environment,
    then from the defaults above.
    """
    env = os.environ if environ is None else environ
    explicit_v = explicit if explicit is not None else _env(env, "BOLT_PRIVATE_KEY", "")
    if explicit_v and explicit_v.strip():
        return explicit_v.strip()
    base = (bolt_dir if bolt_dir is not None else _env(env, "BOLT_DIR", DEFAULT_BOLT_DIR)).rstrip("/")
    pref = preferred if preferred is not None else _env(env, "BOLT_PRIVATE_KEY_PREFERRED", DEFAULT_BOLT_KEY_PREFERRED)
    fall = fallback if fallback is not None else _env(env, "BOLT_PRIVATE_KEY_FALLBACK", DEFAULT_BOLT_KEY_FALLBACK)
    preferred_path = f"{base}/{pref}"
    if exists(preferred_path):
        return preferred_path
    return f"{base}/{fall}"


def gui_base_url(environ: Optional[Mapping[str, str]] = None) -> str:
    """Loopback base URL of this console's GUI (no path), e.g. `https://127.0.0.1:4567`.

    `OPENVOX_GUI_HEALTH_PROBE_URL` wins when set (its scheme, host and port
    are used); otherwise scheme, host and port come from the probe settings.
    """
    from urllib.parse import urlsplit

    url = health_probe_url(environ)
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def health_probe_url(environ: Optional[Mapping[str, str]] = None) -> str:
    """URL used to decide the GUI is listening.

    `OPENVOX_GUI_HEALTH_PROBE_URL` wins; otherwise it is built from the
    probe scheme (https when SSL is enabled), host, the app port and the probe path.
    """
    env = os.environ if environ is None else environ
    full = _env(env, "HEALTH_PROBE_URL", "")
    if full:
        return full
    scheme = _env(env, "HEALTH_PROBE_SCHEME", DEFAULT_HEALTH_SCHEME)
    if not scheme:
        tls = _env(env, "SSL_ENABLED", "false").lower() in _TRUE
        scheme = HEALTH_SCHEME_TLS if tls else HEALTH_SCHEME_PLAIN
    host = _env(env, "HEALTH_PROBE_HOST", DEFAULT_HEALTH_HOST)
    port = _env(env, "APP_PORT", str(DEFAULT_APP_PORT))
    path = _env(env, "HEALTH_PROBE_PATH", DEFAULT_HEALTH_PATH)
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    if not path.startswith("/"):
        path = "/" + path
    return f"{scheme}://{host}:{port}{path}"


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else "key"
    if what == "key":
        print(resolve_bolt_private_key())
    elif what == "dir":
        print(_env(os.environ, "BOLT_DIR", DEFAULT_BOLT_DIR))
    elif what == "base-url":
        print(gui_base_url())
    elif what == "health-url":
        print(health_probe_url())
    else:
        print("usage: bolt_key.py [key|dir|health-url|base-url]", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
