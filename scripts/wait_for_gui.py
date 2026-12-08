#!/usr/bin/env python3
"""Wait (bounded) until the OpenVox GUI answers its health endpoint.

Used as `ExecStartPre` by openvox-gui-backup.service and
openvox-gui-fleet-health.service. systemd's `After=openvox-gui.service`
only orders against the *start job*, and the GUI is `Type=simple`, so the
unit is "active" before uvicorn is listening. After a reboot the timers
could therefore run against a port nobody was listening on yet.

Exit 0 as soon as the endpoint answers with HTTP 2xx. Exit 1 after the
timeout so the unit fails with a clear message instead of hanging.

Configuration comes from the environment (the units load
`config/.env` via EnvironmentFile); defaults live in
`backend/app/bolt_key.py`:

  OPENVOX_GUI_HEALTH_PROBE_URL        full URL (overrides the parts below)
  OPENVOX_GUI_HEALTH_PROBE_SCHEME     default: https if OPENVOX_GUI_SSL_ENABLED, else http
  OPENVOX_GUI_HEALTH_PROBE_HOST       default 127.0.0.1
  OPENVOX_GUI_APP_PORT                default 4567
  OPENVOX_GUI_HEALTH_PROBE_PATH       default /health
  OPENVOX_GUI_HEALTH_WAIT_TIMEOUT_S   default 300
  OPENVOX_GUI_HEALTH_WAIT_INTERVAL_S  default 3
"""
from __future__ import annotations

import importlib.util
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable


def _load_defaults():
    """Import backend/app/bolt_key.py without importing the whole app."""
    here = Path(__file__).resolve().parent.parent
    path = here / "backend" / "app" / "bolt_key.py"
    spec = importlib.util.spec_from_file_location("openvox_gui_bolt_key", path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _float_env(mod, name: str, default: float) -> float:
    raw = os.environ.get(mod.ENV_PREFIX + name, "").strip()
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


def probe(url: str, timeout: float = 5.0) -> bool:
    """True when `url` answers with a 2xx. Proxies are bypassed on purpose."""
    # Liveness only: the GUI's certificate is issued for its FQDN, not the
    # loopback address, so certificate verification is skipped for this probe.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx)
    )
    try:
        with opener.open(url, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait(
    url: str,
    timeout_s: float,
    interval_s: float,
    *,
    probe_fn: Callable[[str], bool] = probe,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], float] = time.monotonic,
) -> bool:
    deadline = now() + timeout_s
    while True:
        if probe_fn(url):
            return True
        if now() >= deadline:
            return False
        sleep(interval_s)


def main() -> int:
    mod = _load_defaults()
    url = mod.health_probe_url()
    timeout_s = _float_env(mod, "HEALTH_WAIT_TIMEOUT_S", mod.DEFAULT_HEALTH_WAIT_TIMEOUT_S)
    interval_s = max(0.1, _float_env(mod, "HEALTH_WAIT_INTERVAL_S", mod.DEFAULT_HEALTH_WAIT_INTERVAL_S))
    if wait(url, timeout_s, interval_s):
        print(f"wait_for_gui: {url} is answering")
        return 0
    print(
        f"wait_for_gui: {url} did not answer within {timeout_s:g}s; giving up",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
