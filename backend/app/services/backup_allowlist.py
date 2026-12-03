"""In-process allowlist for root-owned backup paths.

``scripts/backup-root-helper.py`` is installed root:root mode 0750. The GUI
service user runs it with ``sudo -n`` and cannot read the file. This module
is the pure path check ``BackupService`` uses so it never opens or imports
that script. The helper enforces the same rules on its own when it runs.
Keep the two copies in lockstep.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import List, Optional, Tuple

# ``read`` of a directory. The helper prints this status and no file bytes.
EXIT_IS_DIR = 4

_DENY_NAMES = frozenset({"backup.conf", ".credentials"})
_TREE_ROOTS = (
    "/etc/letsencrypt/live",
    "/etc/letsencrypt/archive",
    "/etc/puppetlabs/bolt",
    "/etc/puppetlabs/puppet",
    "/etc/puppetlabs/puppetserver",
    "/etc/puppetlabs/puppetdb",
    "/etc/puppetlabs/r10k",
)
# Direct children whose names start with this prefix, plus files inside
# a matching directory (openvox-gui.service.d/override.conf).
_GLOB_DIRS = (
    ("/etc/systemd/system", "openvox"),
    ("/etc/nginx/conf.d", "openvox"),
    ("/etc/httpd/conf.d", "openvox"),
)
_LE_LIVE_FILE = re.compile(
    r"^/etc/letsencrypt/live/([A-Za-z0-9][A-Za-z0-9._-]{0,253})/([A-Za-z0-9._-]+)$"
)
_MODE_RE = re.compile(r"^0[0-7]{3}$")
_OWNER_PART = r"(?:[A-Za-z_][A-Za-z0-9._-]{0,31}|\d{1,10})"
_OWNER_RE = re.compile(rf"^{_OWNER_PART}:{_OWNER_PART}$")


class Denied(Exception):
    """The path, mode, or owner failed a fixed check.

    Messages name the rule. They do not include file contents.
    """


def _reject_component(part: str) -> None:
    if not part or len(part) > 255:
        raise Denied("path component is too long")
    if part in _DENY_NAMES:
        raise Denied("path is excluded")
    if any(ord(char) < 32 for char in part):
        raise Denied("path contains a control character")


def lexical_absolute(path: str) -> str:
    """Absolute path with empty and ``.`` segments removed.

    A ``..`` segment is rejected here. Symlink targets use
    ``normalize_lexical``, which is allowed to collapse ``..`` and is then
    checked against the allowlist.
    """
    if not isinstance(path, str) or not path.startswith("/"):
        raise Denied("path must be absolute")
    if "\x00" in path or "\\" in path or len(path) > 4096:
        raise Denied("path contains a forbidden character")
    parts: List[str] = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise Denied("path contains ..")
        _reject_component(part)
        parts.append(part)
    if not parts:
        raise Denied("path is not allowlisted")
    return "/" + "/".join(parts)


def normalize_lexical(path: str) -> str:
    """Collapse ``.`` and ``..`` in a symlink target without opening it."""
    if "\x00" in path or "\\" in path or len(path) > 4096:
        raise Denied("symlink target is outside the allowlist")
    parts: List[str] = []
    absolute = path.startswith("/")
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                raise Denied("symlink target is outside the allowlist")
            parts.pop()
            continue
        _reject_component(part)
        parts.append(part)
    if not absolute:
        raise Denied("symlink target is outside the allowlist")
    if not parts:
        raise Denied("symlink target is outside the allowlist")
    return "/" + "/".join(parts)


def _hard_denied(lexical: str) -> bool:
    if lexical == "/root" or lexical.startswith("/root/"):
        return True
    if (
        lexical == "/etc/sudoers"
        or lexical.startswith("/etc/sudoers/")
        or lexical.startswith("/etc/sudoers.")
    ):
        return True
    if lexical == "/etc/shadow" or lexical.startswith("/etc/shadow"):
        return True
    if lexical == "/etc/gshadow" or lexical.startswith("/etc/gshadow"):
        return True
    return False


def _prefix_allowed(lexical: str) -> bool:
    if _hard_denied(lexical):
        return False
    for root in _TREE_ROOTS:
        if lexical == root or lexical.startswith(root + "/"):
            return True
    for parent, prefix in _GLOB_DIRS:
        marker = parent + "/"
        if not lexical.startswith(marker):
            continue
        first = lexical[len(marker):].split("/", 1)[0]
        if first.startswith(prefix):
            return True
    return False


def is_allowlisted(path: str) -> bool:
    """True when the requested path is on the backup allowlist.

    ``..``, ``backup.conf``, and ``.credentials`` are rejected before the
    prefix check. This does not look at the filesystem and does not open
    the root helper script.
    """
    try:
        lexical = lexical_absolute(path)
    except Denied:
        return False
    return _prefix_allowed(lexical)


def validate_mode(mode: str) -> int:
    if not isinstance(mode, str) or _MODE_RE.fullmatch(mode) is None:
        raise Denied("mode is not an allowlisted file mode")
    return int(mode, 8)


def validate_owner(owner: str) -> str:
    if not isinstance(owner, str) or _OWNER_RE.fullmatch(owner) is None:
        raise Denied("owner is not an allowlisted account")
    return owner


def _fs(lexical: str, root: Path) -> str:
    return os.path.join(os.fspath(root), lexical.lstrip("/"))


def _symlink_target_lexical(link_lexical: str, raw: str) -> Optional[str]:
    """Archive path for a Let's Encrypt ``live/<host>/`` symlink, else None.

    The link text may contain ``..`` (certbot uses ``../../archive/<host>/``).
    The resolved path must be one regular file inside
    ``/etc/letsencrypt/archive/<same-host>/``.
    """
    match = _LE_LIVE_FILE.fullmatch(link_lexical)
    if match is None or not raw or "\x00" in raw or "\\" in raw:
        return None
    host = match.group(1)
    if raw.startswith("/"):
        joined = raw
    else:
        joined = link_lexical.rsplit("/", 1)[0] + "/" + raw
    try:
        target = normalize_lexical(joined)
    except Denied:
        return None
    prefix = f"/etc/letsencrypt/archive/{host}/"
    if not target.startswith(prefix):
        return None
    name = target[len(prefix):]
    if not name or "/" in name or name in (".", "..") or name in _DENY_NAMES:
        return None
    if not _prefix_allowed(target):
        return None
    return target


def le_archive_target(path: str, root: Path = Path("/")) -> Optional[str]:
    """Return the archive file a live symlink names, without reading it.

    None when ``path`` is not a ``live/<host>/`` symlink into that host's
    archive, or when the target is itself a symlink.
    """
    try:
        lexical = lexical_absolute(path)
    except Denied:
        return None
    if _LE_LIVE_FILE.fullmatch(lexical) is None:
        return None
    try:
        st = os.lstat(_fs(lexical, root))
        if not stat.S_ISLNK(st.st_mode):
            return None
        raw = os.readlink(_fs(lexical, root))
    except OSError:
        return None
    target = _symlink_target_lexical(lexical, raw)
    if target is None:
        return None
    try:
        target_st = os.lstat(_fs(target, root))
    except OSError:
        return None
    if stat.S_ISLNK(target_st.st_mode) or not stat.S_ISREG(target_st.st_mode):
        return None
    return target


def parse_read_payload(blob: bytes) -> Tuple[str, str, str, bytes]:
    """Split a ``read`` stdout into mode, owner, canonical path, and bytes."""
    if not isinstance(blob, bytes):
        raise Denied("helper response is invalid")
    newline = blob.find(b"\n")
    if newline < 0:
        raise Denied("helper response is invalid")
    try:
        header = blob[:newline].decode("utf-8")
    except UnicodeError as exc:
        raise Denied("helper response is invalid") from exc
    parts = header.split("\t")
    if len(parts) != 4 or parts[0] != "OVBK1":
        raise Denied("helper response is invalid")
    _kind, mode, owner, canonical = parts
    validate_mode(mode)
    validate_owner(owner)
    lexical = lexical_absolute(canonical)
    if lexical != canonical or not _prefix_allowed(lexical):
        raise Denied("helper returned a path outside the allowlist")
    return mode, owner, lexical, blob[newline + 1 :]
