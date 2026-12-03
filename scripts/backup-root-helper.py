#!/usr/bin/env python3
"""Root-only backup/restore helper for allowlisted OpenVox paths.

Installed by install.sh, scripts/update_local.sh, and scripts/deploy.sh as
root:root mode 0750. The GUI service user runs it only through
``sudo -n <this-file>``. sudoers names the helper and no arguments; this
program checks every path.

File bytes move on stdout (``read``) or stdin (``write``). A passphrase,
key, or file body is never accepted as an argument and is never written to
stderr.

When this process is root it refuses to run unless the helper file itself
is root-owned, not a symlink, and not writable or accessible by other
users. ``sudo`` resets the environment, so a caller cannot point the
allowlist at another tree.

The GUI process cannot read this file. It checks paths with
``backend/app/services/backup_allowlist.py`` and does not import this
script. This program still enforces the allowlist on every invocation.
Keep the two copies in lockstep.
"""
from __future__ import annotations

import grp
import json
import os
import pwd
import re
import stat
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Sequence, TextIO, Tuple

MAX_BYTES = 64 * 1024 * 1024

EXIT_OK = 0
EXIT_DENIED = 2
EXIT_NOT_FOUND = 3
EXIT_IS_DIR = 4
EXIT_USAGE = 64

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

USAGE = """\
usage: backup-root-helper.py read PATH
       backup-root-helper.py list PATH
       backup-root-helper.py write PATH MODE OWNER

Read and write allowlisted root-owned backup paths. File bytes travel on
stdout (read) or stdin (write). Do not pass file contents or a passphrase
as arguments.
"""


class Denied(Exception):
    """The path, mode, or owner failed a fixed check.

    Messages name the rule. They do not include file contents.
    """


class IsDirectory(Exception):
    """``read`` was asked for a directory. The caller should ``list`` it."""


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
    prefix check. This does not look at the filesystem.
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


def _assert_real_parents(lexical: str, root: Path) -> None:
    logical = ""
    for part in [item for item in lexical.split("/") if item][:-1]:
        logical += "/" + part
        st = os.lstat(_fs(logical, root))
        if stat.S_ISLNK(st.st_mode):
            raise Denied("symlink is not allowlisted")
        if not stat.S_ISDIR(st.st_mode):
            raise Denied("path is not a directory")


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


def _mode_owner(st: os.stat_result) -> Tuple[str, str]:
    mode = format(stat.S_IMODE(st.st_mode) & 0o777, "04o")
    try:
        user = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        user = str(st.st_uid)
    try:
        group = grp.getgrgid(st.st_gid).gr_name
    except KeyError:
        group = str(st.st_gid)
    return mode, f"{user}:{group}"


def _read_regular(lexical: str, root: Path) -> Tuple[str, str, str, bytes]:
    if not _prefix_allowed(lexical):
        raise Denied("path is not allowlisted")
    _assert_real_parents(lexical, root)
    fs = _fs(lexical, root)
    st = os.lstat(fs)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise Denied("path is not a regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(fs, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise Denied("path is not a regular file")
        chunks: List[bytes] = []
        total = 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > MAX_BYTES:
                raise Denied("file is too large")
            chunks.append(block)
    finally:
        os.close(fd)
    mode, owner = _mode_owner(info)
    return mode, owner, lexical, b"".join(chunks)


def read_allowlisted(path: str, root: Path = Path("/")) -> Tuple[str, str, str, bytes]:
    """Return ``(mode, owner, canonical path, bytes)`` for an allowlisted file.

    A Let's Encrypt ``live/<host>/`` symlink is followed only when its
    target is a regular file in ``/etc/letsencrypt/archive/<host>/``. The
    canonical path in the result is that archive file.
    """
    lexical = lexical_absolute(path)
    if not _prefix_allowed(lexical):
        raise Denied("path is not allowlisted")
    _assert_real_parents(lexical, root)
    fs = _fs(lexical, root)
    try:
        st = os.lstat(fs)
    except FileNotFoundError:
        raise
    if stat.S_ISDIR(st.st_mode):
        raise IsDirectory(lexical)
    if stat.S_ISLNK(st.st_mode):
        target = _symlink_target_lexical(lexical, os.readlink(fs))
        if target is None:
            raise Denied("symlink target is outside the allowlist")
        target_st = os.lstat(_fs(target, root))
        if stat.S_ISLNK(target_st.st_mode) or not stat.S_ISREG(target_st.st_mode):
            raise Denied("symlink target is outside the allowlist")
        return _read_regular(target, root)
    if not stat.S_ISREG(st.st_mode):
        raise Denied("path is not a regular file")
    return _read_regular(lexical, root)


def list_allowlisted(path: str, root: Path = Path("/")) -> List[str]:
    """Basenames inside an allowlisted directory. Symlinks are not followed."""
    lexical = lexical_absolute(path)
    if not _prefix_allowed(lexical):
        raise Denied("path is not allowlisted")
    _assert_real_parents(lexical, root)
    fs = _fs(lexical, root)
    st = os.lstat(fs)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise Denied("path is not a directory")
    names: List[str] = []
    with os.scandir(fs) as scan:
        for entry in scan:
            name = entry.name
            if not name or name in (".", "..") or "/" in name or "\x00" in name:
                continue
            if name in _DENY_NAMES:
                continue
            try:
                child = lexical_absolute(lexical + "/" + name)
            except Denied:
                continue
            if _prefix_allowed(child):
                names.append(name)
    names.sort()
    return names


def _resolve_ids(owner: str) -> Tuple[int, int]:
    validate_owner(owner)
    user, _, group = owner.partition(":")
    try:
        uid = int(user) if user.isdigit() else pwd.getpwnam(user).pw_uid
        gid = int(group) if group.isdigit() else grp.getgrnam(group).gr_gid
    except KeyError as exc:
        raise Denied("owner is unknown") from exc
    return uid, gid


def _fchown_requested(fd: int, uid: int, gid: int) -> None:
    try:
        os.fchown(fd, uid, gid)
    except PermissionError:
        if os.geteuid() == 0 or uid != os.geteuid() or gid != os.getegid():
            raise


def _ensure_parent(lexical: str, root: Path) -> None:
    parts = [item for item in lexical.split("/") if item][:-1]
    logical = ""
    for part in parts:
        logical += "/" + part
        fs = _fs(logical, root)
        if os.path.lexists(fs):
            st = os.lstat(fs)
            if stat.S_ISLNK(st.st_mode):
                raise Denied("symlink is not allowlisted")
            if not stat.S_ISDIR(st.st_mode):
                raise Denied("path is not a directory")
            continue
        if not _prefix_allowed(logical):
            raise Denied("parent directory is not allowlisted")
        dir_mode = 0o700 if logical.startswith("/etc/letsencrypt/") else 0o755
        os.mkdir(fs, dir_mode)


def write_allowlisted(
    path: str,
    data: bytes,
    mode: str,
    owner: str,
    root: Path = Path("/"),
) -> None:
    """Atomically replace an allowlisted regular file. Symlinks are refused."""
    if not isinstance(data, bytes):
        raise Denied("write body must be bytes")
    if len(data) > MAX_BYTES:
        raise Denied("file is too large")
    lexical = lexical_absolute(path)
    if not _prefix_allowed(lexical):
        raise Denied("path is not allowlisted")
    mode_int = validate_mode(mode)
    uid, gid = _resolve_ids(owner)
    _ensure_parent(lexical, root)
    _assert_real_parents(lexical, root)
    parent_fs = _fs(lexical.rsplit("/", 1)[0], root)
    dest_fs = _fs(lexical, root)
    try:
        current = os.lstat(dest_fs)
    except FileNotFoundError:
        current = None
    else:
        if stat.S_ISLNK(current.st_mode):
            raise Denied("destination is a symlink")
        if not stat.S_ISREG(current.st_mode):
            raise Denied("destination is not a regular file")
    fd, tmp_name = tempfile.mkstemp(prefix=".ovbk-", dir=parent_fs)
    tmp_path: Optional[str] = tmp_name
    try:
        os.write(fd, data)
        os.fsync(fd)
        os.fchmod(fd, mode_int)
        _fchown_requested(fd, uid, gid)
        os.close(fd)
        fd = -1
        try:
            again = os.lstat(dest_fs)
        except FileNotFoundError:
            again = None
        if again is not None and (stat.S_ISLNK(again.st_mode) or not stat.S_ISREG(again.st_mode)):
            raise Denied("destination is a symlink")
        os.replace(tmp_path, dest_fs)
        tmp_path = None
        dirfd = os.open(parent_fs, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        if fd >= 0:
            os.close(fd)
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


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


def _read_stream(stream: TextIO) -> bytes:
    chunks: List[bytes] = []
    total = 0
    while True:
        block = stream.read(1024 * 1024)
        if not block:
            break
        if isinstance(block, str):
            raise Denied("write body must be bytes")
        total += len(block)
        if total > MAX_BYTES:
            raise Denied("file is too large")
        chunks.append(block)
    return b"".join(chunks)


def _assert_invoked_safely() -> None:
    """Root may run only a root-owned, non-symlink, non-world-accessible file."""
    if os.path.islink(__file__):
        raise Denied("helper must not be a symlink")
    st = os.lstat(__file__)
    if st.st_uid != 0:
        raise Denied("helper must be owned by root")
    mode = stat.S_IMODE(st.st_mode)
    if mode & 0o022:
        raise Denied("helper must not be writable by group or other")
    if mode & 0o007:
        raise Denied("helper must not be accessible to other users")


def _args_too_long(args: Sequence[str]) -> bool:
    return any(len(arg) > 4096 for arg in args)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return EXIT_OK if argv and argv[0] in ("-h", "--help") else EXIT_USAGE
    if os.geteuid() == 0:
        try:
            _assert_invoked_safely()
        except Denied as exc:
            sys.stderr.write(f"backup-root-helper: {exc}\n")
            return EXIT_DENIED
    command = argv[0]
    args = argv[1:]
    if _args_too_long(args):
        sys.stderr.write("backup-root-helper: argument is too long\n")
        return EXIT_DENIED
    try:
        if command == "read":
            if len(args) != 1:
                sys.stderr.write(USAGE)
                return EXIT_USAGE
            mode, owner, canonical, data = read_allowlisted(args[0])
            header = f"OVBK1\t{mode}\t{owner}\t{canonical}\n".encode("utf-8")
            sys.stdout.buffer.write(header)
            sys.stdout.buffer.write(data)
            return EXIT_OK
        if command == "list":
            if len(args) != 1:
                sys.stderr.write(USAGE)
                return EXIT_USAGE
            names = list_allowlisted(args[0])
            sys.stdout.write(json.dumps(names) + "\n")
            return EXIT_OK
        if command == "write":
            if len(args) != 3:
                sys.stderr.write(USAGE)
                return EXIT_USAGE
            # Drain stdin after the shape check so a denied path does not
            # raise SIGPIPE in the caller, and never copy the body to stderr.
            data = _read_stream(sys.stdin.buffer)
            write_allowlisted(args[0], data, args[1], args[2])
            return EXIT_OK
        sys.stderr.write(USAGE)
        return EXIT_USAGE
    except Denied as exc:
        sys.stderr.write(f"backup-root-helper: {exc}\n")
        return EXIT_DENIED
    except IsDirectory:
        sys.stderr.write("backup-root-helper: path is a directory\n")
        return EXIT_IS_DIR
    except FileNotFoundError:
        sys.stderr.write("backup-root-helper: not found\n")
        return EXIT_NOT_FOUND
    except OSError:
        sys.stderr.write("backup-root-helper: cannot access path\n")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(EXIT_OK)
