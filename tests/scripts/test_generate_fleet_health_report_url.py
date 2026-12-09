"""Fleet-health generator talks to the GUI over the configured scheme."""
from __future__ import annotations

import generate_fleet_health_report as gen


def test_base_url_defaults_to_plain_http(monkeypatch):
    for name in (
        "OPENVOX_GUI_SSL_ENABLED",
        "OPENVOX_GUI_HEALTH_PROBE_URL",
        "OPENVOX_GUI_HEALTH_PROBE_SCHEME",
        "OPENVOX_GUI_HEALTH_PROBE_HOST",
        "OPENVOX_GUI_APP_PORT",
    ):
        monkeypatch.delenv(name, raising=False)
    assert gen._gui_base_url() == "http://127.0.0.1:4567"


def test_base_url_follows_ssl_and_port(monkeypatch):
    monkeypatch.delenv("OPENVOX_GUI_HEALTH_PROBE_URL", raising=False)
    monkeypatch.setenv("OPENVOX_GUI_SSL_ENABLED", "true")
    monkeypatch.setenv("OPENVOX_GUI_APP_PORT", "8443")
    assert gen._gui_base_url() == "https://127.0.0.1:8443"


def test_tls_verify_skipped_only_for_loopback():
    assert gen._client_verify("https://127.0.0.1:4567") is False
    assert gen._client_verify("https://[::1]:4567") is False
    assert gen._client_verify("https://console.example.invalid:4567") is True
