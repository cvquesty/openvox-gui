"""Local bcrypt hashing — must work with bcrypt 5 (no passlib)."""
from __future__ import annotations

import secrets
from pathlib import Path

from app.middleware.auth_local import (
    _hash_password,
    _parse_htpasswd,
    _verify_password_hash,
)


def test_hash_and_verify_round_trip():
    pw = secrets.token_hex(8)
    hashed = _hash_password(pw)
    assert hashed.startswith("$2")
    assert _verify_password_hash(pw, hashed)
    assert not _verify_password_hash(pw + "x", hashed)


def test_verify_rejects_junk():
    assert not _verify_password_hash("x", "junk")
    assert not _verify_password_hash("x", "")


def test_long_password_is_truncated_not_raised():
    long = "a" * 200
    hashed = _hash_password(long)
    assert _verify_password_hash(long, hashed)


def test_parse_htpasswd(tmp_path: Path):
    p = tmp_path / "htpasswd"
    h_admin = secrets.token_hex(8)
    h_viewer = secrets.token_hex(8)
    p.write_text(f"# comment\nadmin:{h_admin}\nviewer:{h_viewer}\n\n", encoding="utf-8")
    assert _parse_htpasswd(p) == {"admin": h_admin, "viewer": h_viewer}
