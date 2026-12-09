"""Bolt SSH private-key selection (preferred ED25519 key, id_bolt fallback)."""
from __future__ import annotations

from app import bolt_key
from app.config import Settings, bolt_private_key_path
from app.routers import bolt_runtime


def _touch(path):
    """Create an empty file. The resolver only checks that the file exists."""
    path.touch()
    return str(path)


def test_prefers_ed25519_key_when_present(tmp_path):
    _touch(tmp_path / "id_bolt")
    ed = _touch(tmp_path / "id_bolt_ed25519")
    assert bolt_key.resolve_bolt_private_key(bolt_dir=str(tmp_path), explicit="") == ed


def test_falls_back_to_id_bolt_when_ed25519_missing(tmp_path):
    _touch(tmp_path / "id_bolt")
    got = bolt_key.resolve_bolt_private_key(bolt_dir=str(tmp_path), explicit="")
    assert got == str(tmp_path / "id_bolt")


def test_falls_back_even_when_no_key_exists(tmp_path):
    got = bolt_key.resolve_bolt_private_key(bolt_dir=str(tmp_path), explicit="")
    assert got == str(tmp_path / "id_bolt")


def test_explicit_path_wins(tmp_path):
    _touch(tmp_path / "id_bolt_ed25519")
    got = bolt_key.resolve_bolt_private_key(
        bolt_dir=str(tmp_path), explicit="/somewhere/else/custom-bolt-file"
    )
    assert got == "/somewhere/else/custom-bolt-file"


def test_custom_names_and_env_override(tmp_path):
    custom = _touch(tmp_path / "id_custom")
    env = {
        "OPENVOX_GUI_BOLT_DIR": str(tmp_path),
        "OPENVOX_GUI_BOLT_PRIVATE_KEY_PREFERRED": "id_custom",
        "OPENVOX_GUI_BOLT_PRIVATE_KEY_FALLBACK": "id_old",
    }
    assert bolt_key.resolve_bolt_private_key(environ=env) == custom
    env["OPENVOX_GUI_BOLT_PRIVATE_KEY"] = "/etc/example/key"
    assert bolt_key.resolve_bolt_private_key(environ=env) == "/etc/example/key"


def test_settings_defaults_come_from_one_place():
    s = Settings()
    assert s.bolt_dir == bolt_key.DEFAULT_BOLT_DIR
    assert s.bolt_private_key_preferred == bolt_key.DEFAULT_BOLT_KEY_PREFERRED
    assert s.bolt_private_key_fallback == bolt_key.DEFAULT_BOLT_KEY_FALLBACK
    assert s.health_probe_path == bolt_key.DEFAULT_HEALTH_PATH


def test_settings_helper_uses_settings_values(tmp_path):
    ed = _touch(tmp_path / "id_bolt_ed25519")
    s = Settings(bolt_dir=str(tmp_path))
    assert bolt_private_key_path(s) == ed


def test_inventory_block_uses_resolved_key(tmp_path, monkeypatch):
    ed = _touch(tmp_path / "id_bolt_ed25519")
    monkeypatch.setattr("app.config.settings.bolt_dir", str(tmp_path))
    monkeypatch.setattr("app.config.settings.bolt_private_key", "")
    block = bolt_runtime._ssh_config_block(True)
    assert f"private-key: {ed}" in block
    assert "tty: true" in block


def test_estate_inventory_file_points_at_ed25519_then_fallback(tmp_path, monkeypatch):
    bolt_dir = tmp_path / "bolt"
    bolt_dir.mkdir()
    monkeypatch.setattr("app.config.settings.bolt_dir", str(bolt_dir))
    monkeypatch.setattr("app.config.settings.bolt_private_key", "")
    dest = tmp_path / "inv.yaml"

    bolt_runtime.write_estate_bolt_inventory(str(dest))
    assert f"private-key: {bolt_dir}/id_bolt\n" in dest.read_text()

    _touch(bolt_dir / "id_bolt_ed25519")
    bolt_runtime.write_estate_bolt_inventory(str(dest))
    text = dest.read_text()
    assert f"private-key: {bolt_dir}/id_bolt_ed25519\n" in text
    assert f"token_file: {bolt_dir}/.bolt_token" in text


def test_health_probe_scheme_follows_ssl_enabled():
    assert bolt_key.health_probe_url({"OPENVOX_GUI_SSL_ENABLED": "true"}) == (
        "https://127.0.0.1:4567/health"
    )
    assert bolt_key.health_probe_url({"OPENVOX_GUI_SSL_ENABLED": "false"}).startswith("http://")
    env = {"OPENVOX_GUI_SSL_ENABLED": "true", "OPENVOX_GUI_HEALTH_PROBE_SCHEME": "http"}
    assert bolt_key.health_probe_url(env).startswith("http://")


def test_gui_base_url_has_no_path():
    assert bolt_key.gui_base_url({"OPENVOX_GUI_SSL_ENABLED": "true"}) == "https://127.0.0.1:4567"
    env = {"OPENVOX_GUI_HEALTH_PROBE_URL": "http://example.invalid:9/up"}
    assert bolt_key.gui_base_url(env) == "http://example.invalid:9"


def test_health_probe_url_defaults_and_overrides():
    assert bolt_key.health_probe_url({}) == "http://127.0.0.1:4567/health"
    env = {
        "OPENVOX_GUI_APP_PORT": "8443",
        "OPENVOX_GUI_HEALTH_PROBE_HOST": "::1",
        "OPENVOX_GUI_HEALTH_PROBE_PATH": "ready",
    }
    assert bolt_key.health_probe_url(env) == "http://[::1]:8443/ready"
    env["OPENVOX_GUI_HEALTH_PROBE_URL"] = "http://example.invalid/up"
    assert bolt_key.health_probe_url(env) == "http://example.invalid/up"
