"""Allowlist, symlink, and atomic-write checks for the root backup helper.

The helper is stdlib-only. Tests call its functions with a temporary
filesystem root so they never touch the real /etc, /root, or sudoers.
"""
from __future__ import annotations

import grp
import importlib.util
import io
import os
import pwd
import secrets
import stat
import sys
from pathlib import Path

import pytest

# Runtime-generated stand-in for a key file (nothing is stored in git).
_KEY_BODY = secrets.token_hex(16).encode() + b"\n"

_HELPER_PATH = Path(__file__).resolve().parents[2] / "scripts" / "backup-root-helper.py"
_spec = importlib.util.spec_from_file_location("backup_root_helper_under_test", _HELPER_PATH)
helper = importlib.util.module_from_spec(_spec)
assert _spec is not None and _spec.loader is not None
_spec.loader.exec_module(helper)


def _owner() -> str:
    user = pwd.getpwuid(os.geteuid()).pw_name
    group = grp.getgrgid(os.getegid()).gr_name
    return f"{user}:{group}"


def _reject_fs(monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("denied path touched the filesystem")

    monkeypatch.setattr(helper.os, "lstat", boom)
    monkeypatch.setattr(helper.os, "open", boom)
    monkeypatch.setattr(helper.os, "readlink", boom)


def test_allowlist_accepts_tier_paths_and_rejects_the_rest():
    assert helper.is_allowlisted("/etc/letsencrypt/live/host.example/fullchain.pem")
    assert helper.is_allowlisted("/etc/letsencrypt/archive/host.example/privkey1.pem")
    assert helper.is_allowlisted("/etc/letsencrypt/live")
    assert helper.is_allowlisted("/etc/letsencrypt/archive")
    assert helper.is_allowlisted("/etc/puppetlabs/bolt/inventory.yaml")
    assert helper.is_allowlisted("/etc/puppetlabs/bolt/id_bolt")
    assert helper.is_allowlisted("/etc/puppetlabs/puppet/puppet.conf")
    assert helper.is_allowlisted("/etc/puppetlabs/puppet/ssl/private_keys/localhost.pem")
    assert helper.is_allowlisted("/etc/puppetlabs/puppetserver/ca/ca_key.pem")
    assert helper.is_allowlisted("/etc/puppetlabs/puppetserver/conf.d/webserver.conf")
    assert helper.is_allowlisted("/etc/puppetlabs/puppetdb/conf.d/database.ini")
    assert helper.is_allowlisted("/etc/puppetlabs/r10k/r10k.yaml")
    assert helper.is_allowlisted("/etc/systemd/system/openvox-gui.service")
    assert helper.is_allowlisted("/etc/systemd/system/openvox-gui.service.d/override.conf")
    assert helper.is_allowlisted("/etc/nginx/conf.d/openvox-gui.conf")
    assert helper.is_allowlisted("/etc/httpd/conf.d/openvox.conf")

    assert not helper.is_allowlisted("/etc/shadow")
    assert not helper.is_allowlisted("/etc/gshadow")
    assert not helper.is_allowlisted("/etc/sudoers")
    assert not helper.is_allowlisted("/etc/sudoers.d/openvox-gui-users")
    assert not helper.is_allowlisted("/root/.ssh/id_rsa")
    assert not helper.is_allowlisted("/root")
    assert not helper.is_allowlisted("/etc/systemd/system/puppet.service")
    assert not helper.is_allowlisted("/etc/nginx/conf.d/default.conf")
    assert not helper.is_allowlisted("/etc/nginx/nginx.conf")
    assert not helper.is_allowlisted("/etc/puppetlabs/code/environments/production")
    assert not helper.is_allowlisted("/opt/openvox-gui/config/.env")
    assert not helper.is_allowlisted("/etc/puppetlabs/bolt/backup.conf")
    assert not helper.is_allowlisted("/etc/puppetlabs/puppet/.credentials")
    assert not helper.is_allowlisted("/etc/letsencrypt/live/../../etc/shadow")
    assert not helper.is_allowlisted("etc/letsencrypt/live/host.example/cert.pem")
    assert not helper.is_allowlisted("/etc/letsencrypt/accounts/host/key")


def test_denied_paths_are_not_opened(monkeypatch):
    _reject_fs(monkeypatch)
    for path in (
        "/etc/shadow",
        "/etc/sudoers",
        "/etc/sudoers.d/openvox-gui-users",
        "/root/.ssh/id_rsa",
        "/etc/letsencrypt/live/../../etc/shadow",
        "/etc/puppetlabs/bolt/../puppet/puppet.conf",
        "/etc/puppetlabs/bolt/backup.conf",
        "/etc/puppetlabs/puppet/.credentials",
    ):
        with pytest.raises(helper.Denied):
            helper.read_allowlisted(path)
        with pytest.raises(helper.Denied):
            helper.write_allowlisted(path, b"x", "0600", "root:root")


def test_le_symlink_reads_archive_bytes_and_mode(tmp_path):
    archive = tmp_path / "etc" / "letsencrypt" / "archive" / "host.example"
    live = tmp_path / "etc" / "letsencrypt" / "live" / "host.example"
    archive.mkdir(parents=True)
    live.mkdir(parents=True)
    key = archive / "privkey1.pem"
    body = _KEY_BODY
    key.write_bytes(body)
    os.chmod(key, 0o600)
    link = live / "privkey.pem"
    link.symlink_to("../../archive/host.example/privkey1.pem")

    mode, owner, canonical, data = helper.read_allowlisted(
        "/etc/letsencrypt/live/host.example/privkey.pem", root=tmp_path
    )
    assert data == body
    assert canonical == "/etc/letsencrypt/archive/host.example/privkey1.pem"
    assert mode == "0600"
    assert owner == _owner()
    assert helper.le_archive_target(
        "/etc/letsencrypt/live/host.example/privkey.pem", root=tmp_path
    ) == canonical


def test_le_symlink_rejects_targets_outside_the_host_archive(tmp_path, monkeypatch):
    archive = tmp_path / "etc" / "letsencrypt" / "archive" / "host.example"
    other = tmp_path / "etc" / "letsencrypt" / "archive" / "other.example"
    live = tmp_path / "etc" / "letsencrypt" / "live" / "host.example"
    archive.mkdir(parents=True)
    other.mkdir(parents=True)
    live.mkdir(parents=True)
    outside = tmp_path / "outside"
    sentinel = b"do-not-read-sentinel"
    outside.write_bytes(sentinel)
    (other / "privkey1.pem").write_bytes(b"other-host\n")
    (live / "evil.pem").symlink_to(outside)
    (live / "shadow.pem").symlink_to("/etc/shadow")
    (live / "other.pem").symlink_to("../../archive/other.example/privkey1.pem")
    (live / "dotdot.pem").symlink_to("../../../../outside")
    (archive / "privkey1.pem").symlink_to(outside)
    (live / "chain.pem").symlink_to("../../archive/host.example/privkey1.pem")

    opened = []
    real_open = helper.os.open

    def spy(path, flags, *args, **kwargs):
        opened.append(os.fspath(path))
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(helper.os, "open", spy)
    for name in ("evil.pem", "shadow.pem", "other.pem", "dotdot.pem", "chain.pem"):
        with pytest.raises(helper.Denied) as caught:
            helper.read_allowlisted(f"/etc/letsencrypt/live/host.example/{name}", root=tmp_path)
        assert sentinel.decode() not in str(caught.value)
    assert opened == []
    assert outside.read_bytes() == sentinel


def test_regular_allowlisted_file_and_list_skips_excluded_names(tmp_path):
    bolt = tmp_path / "etc" / "puppetlabs" / "bolt"
    bolt.mkdir(parents=True)
    body = b"nodes: []\n"
    inventory = bolt / "inventory.yaml"
    inventory.write_bytes(body)
    os.chmod(inventory, 0o640)
    (bolt / "backup.conf").write_bytes(b"excluded\n")
    (bolt / ".credentials").write_bytes(b"excluded\n")

    mode, owner, canonical, data = helper.read_allowlisted(
        "/etc/puppetlabs/bolt/inventory.yaml", root=tmp_path
    )
    assert data == body
    assert canonical == "/etc/puppetlabs/bolt/inventory.yaml"
    assert mode == "0640"
    assert owner == _owner()
    assert helper.list_allowlisted("/etc/puppetlabs/bolt", root=tmp_path) == ["inventory.yaml"]
    with pytest.raises(helper.Denied):
        helper.read_allowlisted("/etc/puppetlabs/bolt/backup.conf", root=tmp_path)
    with pytest.raises(helper.IsDirectory):
        helper.read_allowlisted("/etc/puppetlabs/bolt", root=tmp_path)


def test_atomic_write_preserves_mode_and_refuses_symlinks(tmp_path):
    bolt = tmp_path / "etc" / "puppetlabs" / "bolt"
    bolt.mkdir(parents=True)
    owner = _owner()
    path = "/etc/puppetlabs/bolt/inventory.yaml"
    helper.write_allowlisted(path, b"one\n", "0640", owner, root=tmp_path)
    helper.write_allowlisted(path, b"two\n", "0640", owner, root=tmp_path)
    dest = bolt / "inventory.yaml"
    assert dest.read_bytes() == b"two\n"
    assert stat.S_IMODE(dest.stat().st_mode) == 0o640
    assert dest.stat().st_uid == os.geteuid()
    assert dest.stat().st_gid == os.getegid()
    assert list(bolt.glob(".ovbk-*")) == []

    outside = tmp_path / "kept"
    outside.write_bytes(b"kept\n")
    link = bolt / "alias.yaml"
    link.symlink_to(outside)
    with pytest.raises(helper.Denied, match="symlink"):
        helper.write_allowlisted("/etc/puppetlabs/bolt/alias.yaml", b"new\n", "0640", owner, root=tmp_path)
    assert outside.read_bytes() == b"kept\n"
    assert link.is_symlink()
    assert list(bolt.glob(".ovbk-*")) == []


def test_write_creates_allowlisted_parents_only(tmp_path):
    owner = _owner()
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(helper.Denied):
        helper.write_allowlisted(
            "/etc/letsencrypt/archive/host.example/privkey1.pem",
            b"x",
            "0600",
            owner,
            root=empty,
        )
    assert not (empty / "etc").exists()

    archive = tmp_path / "etc" / "letsencrypt" / "archive"
    archive.mkdir(parents=True)
    body = _KEY_BODY
    helper.write_allowlisted(
        "/etc/letsencrypt/archive/host.example/privkey1.pem",
        body,
        "0600",
        owner,
        root=tmp_path,
    )
    target = archive / "host.example" / "privkey1.pem"
    assert target.read_bytes() == body
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert stat.S_IMODE((archive / "host.example").stat().st_mode) == 0o700


def test_cli_read_of_shadow_prints_nothing(capsys):
    rc = helper.main(["read", "/etc/shadow"])
    captured = capsys.readouterr()
    assert rc != 0
    assert captured.out == ""


def test_cli_write_does_not_echo_the_body(monkeypatch, capsys):
    body = b"not-echoed-body-marker"
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(body)))
    rc = helper.main(["write", "/etc/shadow", "0600", "root:root"])
    captured = capsys.readouterr()
    assert rc != 0
    assert body.decode() not in captured.out
    assert body.decode() not in captured.err


def test_cli_usage(capsys):
    assert helper.main(["--help"]) == 0
    assert "stdin" in capsys.readouterr().out
    assert helper.main(["write"]) == helper.EXIT_USAGE
    assert helper.main(["nope", "/etc/puppetlabs/bolt/inventory.yaml"]) == helper.EXIT_USAGE


def _accepts(fn, value, denied) -> bool:
    try:
        fn(value)
    except denied:
        return False
    return True


def test_service_allowlist_matches_the_helper(tmp_path):
    """The in-process allowlist and the root helper accept the same paths."""
    from app.services import backup_allowlist as service

    assert service.EXIT_IS_DIR == helper.EXIT_IS_DIR
    samples = (
        "/etc/letsencrypt/live/host.example/fullchain.pem",
        "/etc/letsencrypt/archive/host.example/privkey1.pem",
        "/etc/letsencrypt/live",
        "/etc/letsencrypt/archive",
        "/etc/puppetlabs/bolt/inventory.yaml",
        "/etc/puppetlabs/bolt/id_bolt",
        "/etc/puppetlabs/puppet/puppet.conf",
        "/etc/puppetlabs/puppet/ssl/private_keys/localhost.pem",
        "/etc/puppetlabs/puppetserver/ca/ca_key.pem",
        "/etc/puppetlabs/puppetserver/conf.d/webserver.conf",
        "/etc/puppetlabs/puppetdb/conf.d/database.ini",
        "/etc/puppetlabs/r10k/r10k.yaml",
        "/etc/systemd/system/openvox-gui.service",
        "/etc/systemd/system/openvox-gui.service.d/override.conf",
        "/etc/nginx/conf.d/openvox-gui.conf",
        "/etc/httpd/conf.d/openvox.conf",
        "/etc/shadow",
        "/etc/gshadow",
        "/etc/sudoers",
        "/etc/sudoers.d/openvox-gui-users",
        "/root/.ssh/id_rsa",
        "/root",
        "/etc/systemd/system/puppet.service",
        "/etc/nginx/conf.d/default.conf",
        "/etc/nginx/nginx.conf",
        "/etc/puppetlabs/code/environments/production",
        "/opt/openvox-gui/config/.env",
        "/etc/puppetlabs/bolt/backup.conf",
        "/etc/puppetlabs/puppet/.credentials",
        "/etc/letsencrypt/live/../../etc/shadow",
        "etc/letsencrypt/live/host.example/cert.pem",
        "/etc/letsencrypt/accounts/host/key",
        "/etc/letsencrypt/live/host.example/../../archive/host.example/privkey1.pem",
    )
    for path in samples:
        assert service.is_allowlisted(path) is helper.is_allowlisted(path), path

    for mode in ("0600", "0640", "0644", "0755", "644", "0o600", "", "1600"):
        service_ok = _accepts(service.validate_mode, mode, service.Denied)
        helper_ok = _accepts(helper.validate_mode, mode, helper.Denied)
        assert service_ok is helper_ok, mode
    for owner in ("root:root", "puppet:bolt", "0:0", "root", "not a user", ""):
        assert _accepts(service.validate_owner, owner, service.Denied) is _accepts(
            helper.validate_owner, owner, helper.Denied
        ), owner

    good = b"OVBK1\t0600\troot:root\t/etc/letsencrypt/archive/host.example/privkey1.pem\n" + _KEY_BODY
    assert service.parse_read_payload(good) == helper.parse_read_payload(good)
    hostile = b"OVBK1\t0600\troot:root\t/etc/shadow\nshadow-body-marker\n"
    assert _accepts(service.parse_read_payload, hostile, service.Denied) is False
    assert _accepts(helper.parse_read_payload, hostile, helper.Denied) is False

    archive = tmp_path / "etc" / "letsencrypt" / "archive" / "host.example"
    live = tmp_path / "etc" / "letsencrypt" / "live" / "host.example"
    archive.mkdir(parents=True)
    live.mkdir(parents=True)
    key = archive / "privkey1.pem"
    key.write_bytes(_KEY_BODY)
    link = "/etc/letsencrypt/live/host.example/privkey.pem"
    (live / "privkey.pem").symlink_to("../../archive/host.example/privkey1.pem")
    assert service.le_archive_target(link, root=tmp_path) == helper.le_archive_target(link, root=tmp_path)


def test_parse_read_payload_rejects_paths_outside_the_allowlist():
    payload = b"OVBK1\t0600\troot:root\t/etc/shadow\nshadow-body-marker\n"
    with pytest.raises(helper.Denied):
        helper.parse_read_payload(payload)
    good = b"OVBK1\t0600\troot:root\t/etc/letsencrypt/archive/host.example/privkey1.pem\n" + _KEY_BODY
    mode, owner, canonical, data = helper.parse_read_payload(good)
    assert mode == "0600"
    assert owner == "root:root"
    assert canonical.endswith("privkey1.pem")
    assert data == _KEY_BODY
