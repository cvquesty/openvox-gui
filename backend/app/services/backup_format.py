"""age-v1 passphrase archives for OpenVox GUI backups.

The on-disk blob is an age file (scrypt recipient, passphrase mode) whose
plaintext is a zstd-compressed tar. This module speaks the age v1 format
directly so a backup can be decrypted with the ``age`` CLI and so hosts
without the ``age`` binary can still create and restore archives.

The passphrase is an argument only. It is never written to disk, logged,
or placed in an archive member by this module.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import stat
import tarfile
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

FORMAT_VERSION = 1
SCRYPT_LABEL = b"age-encryption.org/v1/scrypt"
# age's built-in default. Tests may set OPENVOX_BACKUP_SCRYPT_LOGN lower.
DEFAULT_SCRYPT_LOG_N = 18
MAX_SCRYPT_LOG_N = 22
CHUNK_SIZE = 64 * 1024
_AEAD_NONCE = b"\x00" * 12

# Archive members we are willing to unpack. Anything else is rejected.
_ALLOWED_PREFIXES = ("files/", "db/", "estate/")


class BackupError(Exception):
    """Operation failed. CLI exit 1."""

    exit_code = 1


class BackupCryptoError(BackupError):
    """Passphrase rejected or the age payload did not authenticate. CLI exit 1."""

    exit_code = 1


class BackupVerifyError(BackupError):
    """Decrypted payload failed checksum or path checks. CLI exit 2."""

    exit_code = 2


class BackupCompatibilityError(BackupError):
    """Format, schema, or single/clustered mode is not restorable here. CLI exit 3."""

    exit_code = 3


def scrypt_log_n() -> int:
    raw = os.environ.get("OPENVOX_BACKUP_SCRYPT_LOGN", "").strip()
    if not raw:
        return DEFAULT_SCRYPT_LOG_N
    try:
        value = int(raw)
    except ValueError as exc:
        raise BackupError("OPENVOX_BACKUP_SCRYPT_LOGN must be an integer") from exc
    if value < 10 or value > MAX_SCRYPT_LOG_N:
        raise BackupError("OPENVOX_BACKUP_SCRYPT_LOGN is out of range")
    return value


def _b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    if any(ch in text for ch in "\n\r"):
        raise BackupCryptoError("decryption failed")
    pad = "=" * ((4 - len(text) % 4) % 4)
    try:
        return base64.b64decode(text + pad, validate=True)
    except Exception as exc:
        raise BackupCryptoError("decryption failed") from exc


def _hkdf(ikm: bytes, info: bytes, salt: Optional[bytes], length: int = 32) -> bytes:
    return HKDF(algorithm=SHA256(), length=length, salt=salt, info=info).derive(ikm)


def _inc_nonce(nonce: bytearray) -> None:
    """Increment the 11-byte STREAM counter. The last byte is the last-chunk flag."""
    for i in range(len(nonce) - 2, -1, -1):
        nonce[i] = (nonce[i] + 1) & 0xFF
        if nonce[i] != 0:
            return
    raise BackupCryptoError("decryption failed")


def _stream_encrypt(key: bytes, plaintext: bytes) -> bytes:
    aead = ChaCha20Poly1305(key)
    nonce = bytearray(12)
    out = bytearray()
    offset = 0
    while True:
        last = offset + CHUNK_SIZE >= len(plaintext)
        block = plaintext[offset:offset + CHUNK_SIZE]
        nonce[-1] = 1 if last else 0
        out += aead.encrypt(bytes(nonce), block, None)
        if last:
            return bytes(out)
        offset += CHUNK_SIZE
        _inc_nonce(nonce)


def _stream_decrypt(key: bytes, data: bytes) -> bytes:
    aead = ChaCha20Poly1305(key)
    nonce = bytearray(12)
    out = bytearray()
    offset = 0
    full = CHUNK_SIZE + 16
    if not data:
        raise BackupCryptoError("decryption failed")
    while offset < len(data):
        remaining = len(data) - offset
        if remaining < full:
            block = data[offset:]
            nonce[-1] = 1
            try:
                out += aead.decrypt(bytes(nonce), block, None)
            except Exception as exc:
                raise BackupCryptoError("decryption failed") from exc
            offset = len(data)
            break
        block = data[offset:offset + full]
        nonce[-1] = 0
        try:
            piece = aead.decrypt(bytes(nonce), block, None)
            last = False
        except Exception:
            nonce[-1] = 1
            try:
                piece = aead.decrypt(bytes(nonce), block, None)
            except Exception as exc:
                raise BackupCryptoError("decryption failed") from exc
            last = True
        out += piece
        offset += full
        if last:
            if offset != len(data):
                raise BackupCryptoError("decryption failed")
            break
        _inc_nonce(nonce)
    else:
        raise BackupCryptoError("decryption failed")
    return bytes(out)


def _wrap_body(body: bytes) -> str:
    raw = _b64encode(body)
    lines = [raw[i:i + 64] for i in range(0, len(raw), 64)]
    if raw and len(raw) % 64 == 0:
        lines.append("")
    return "\n".join(lines)


def _stanza_text(salt: bytes, log_n: int, wrapped: bytes) -> str:
    return f"-> scrypt {_b64encode(salt)} {log_n}\n{_wrap_body(wrapped)}\n"


def age_encrypt(plaintext: bytes, passphrase: str, log_n: Optional[int] = None) -> bytes:
    """Encrypt with the age v1 scrypt recipient. Passphrase must be non-empty."""
    if not passphrase:
        raise BackupCryptoError("decryption failed")
    log_n = DEFAULT_SCRYPT_LOG_N if log_n is None else log_n
    if log_n < 1 or log_n > MAX_SCRYPT_LOG_N:
        raise BackupError("scrypt work factor is out of range")
    file_key = os.urandom(16)
    salt = os.urandom(16)
    wrap_key = Scrypt(salt=SCRYPT_LABEL + salt, length=32, n=1 << log_n, r=8, p=1).derive(
        passphrase.encode("utf-8")
    )
    wrapped = ChaCha20Poly1305(wrap_key).encrypt(_AEAD_NONCE, file_key, None)
    unsigned = ("age-encryption.org/v1\n" + _stanza_text(salt, log_n, wrapped) + "---").encode("ascii")
    mac_key = _hkdf(file_key, b"header", salt=None)
    mac = hmac.new(mac_key, unsigned, hashlib.sha256).digest()
    header = unsigned + b" " + _b64encode(mac).encode("ascii") + b"\n"
    nonce = os.urandom(16)
    stream_key = _hkdf(file_key, b"payload", salt=nonce)
    return header + nonce + _stream_encrypt(stream_key, plaintext)


def _parse_stanza_body(lines: List[bytes], start: int) -> tuple[bytes, int]:
    body = bytearray()
    i = start
    while i < len(lines):
        line = lines[i]
        i += 1
        text = line.decode("ascii")
        if text == "":
            return bytes(body), i
        try:
            chunk = _b64decode(text)
        except BackupCryptoError as exc:
            raise BackupCryptoError("decryption failed") from exc
        if len(chunk) > 48:
            raise BackupCryptoError("decryption failed")
        body += chunk
        if len(chunk) < 48:
            return bytes(body), i
    raise BackupCryptoError("decryption failed")


def age_decrypt(blob: bytes, passphrase: str) -> bytes:
    """Decrypt an age v1 scrypt payload. Wrong passphrase raises BackupCryptoError."""
    if not passphrase:
        raise BackupCryptoError("decryption failed")
    if not blob.startswith(b"age-encryption.org/v1\n"):
        raise BackupCryptoError("decryption failed")
    # Header is ASCII; the payload after the MAC line is binary.
    try:
        header_end = blob.index(b"\n--- ")
    except ValueError as exc:
        raise BackupCryptoError("decryption failed") from exc
    mac_line_end = blob.find(b"\n", header_end + 1)
    if mac_line_end < 0:
        raise BackupCryptoError("decryption failed")
    header = blob[:mac_line_end + 1]
    payload = blob[mac_line_end + 1:]
    if len(payload) < 16:
        raise BackupCryptoError("decryption failed")
    text_lines = header.split(b"\n")
    # split keeps a trailing empty element because header ends with \n
    if text_lines and text_lines[-1] == b"":
        text_lines = text_lines[:-1]
    if not text_lines or text_lines[0] != b"age-encryption.org/v1":
        raise BackupCryptoError("decryption failed")
    if len(text_lines) < 3 or not text_lines[1].startswith(b"-> scrypt "):
        raise BackupCryptoError("decryption failed")
    footer = text_lines[-1]
    if not footer.startswith(b"--- "):
        raise BackupCryptoError("decryption failed")
    mac = _b64decode(footer[4:].decode("ascii"))
    if len(mac) != 32:
        raise BackupCryptoError("decryption failed")
    args = text_lines[1][3:].decode("ascii").split(" ")
    # "scrypt", salt, logN
    if len(args) != 3 or args[0] != "scrypt":
        raise BackupCryptoError("decryption failed")
    salt = _b64decode(args[1])
    if len(salt) != 16 or not args[2].isdigit():
        raise BackupCryptoError("decryption failed")
    log_n = int(args[2])
    if log_n < 1 or log_n > MAX_SCRYPT_LOG_N:
        raise BackupCryptoError("decryption failed")
    body, consumed = _parse_stanza_body(text_lines, 2)
    if consumed != len(text_lines) - 1:
        raise BackupCryptoError("decryption failed")
    try:
        wrap_key = Scrypt(salt=SCRYPT_LABEL + salt, length=32, n=1 << log_n, r=8, p=1).derive(
            passphrase.encode("utf-8")
        )
        file_key = ChaCha20Poly1305(wrap_key).decrypt(_AEAD_NONCE, body, None)
    except Exception as exc:
        raise BackupCryptoError("decryption failed") from exc
    if len(file_key) != 16:
        raise BackupCryptoError("decryption failed")
    unsigned = header[: header.rfind(b"--- ")] + b"---"
    mac_key = _hkdf(file_key, b"header", salt=None)
    expect = hmac.new(mac_key, unsigned, hashlib.sha256).digest()
    if not hmac.compare_digest(expect, mac):
        raise BackupCryptoError("decryption failed")
    nonce = payload[:16]
    stream_key = _hkdf(file_key, b"payload", salt=nonce)
    return _stream_decrypt(stream_key, payload[16:])


def zstd_compress(data: bytes) -> bytes:
    try:
        import zstandard as zstd
    except ImportError:
        return _zstd_cli(data, decompress=False)
    return zstd.ZstdCompressor(level=3).compress(data)


def zstd_decompress(data: bytes) -> bytes:
    try:
        import zstandard as zstd
    except ImportError:
        return _zstd_cli(data, decompress=True)
    try:
        return zstd.ZstdDecompressor().decompress(data)
    except Exception as exc:
        raise BackupVerifyError("archive payload is not zstd") from exc


def _zstd_cli(data: bytes, decompress: bool) -> bytes:
    import subprocess

    cmd = ["zstd", "-d", "-c", "-q"] if decompress else ["zstd", "-c", "-q", "-3"]
    try:
        proc = subprocess.run(cmd, input=data, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise BackupError("zstd is not available") from exc
    if proc.returncode != 0:
        raise BackupVerifyError("archive payload is not zstd")
    return proc.stdout


def validate_member_name(name: str) -> str:
    """Reject absolute paths, drive paths, and any ``..`` segment."""
    if not isinstance(name, str) or not name or name in (".", ".."):
        raise BackupVerifyError("archive member path is empty")
    if name.startswith("/") or name.startswith("\\") or "\\" in name or "\x00" in name:
        raise BackupVerifyError("archive member path is absolute")
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise BackupVerifyError("archive member path is unsafe")
    if name != "manifest.json" and not name.startswith(_ALLOWED_PREFIXES):
        raise BackupVerifyError("archive member path is unexpected")
    return name


def destination_for_member(name: str) -> Optional[str]:
    """Absolute restore path for a ``files/`` member, or None if it is not restored.

    ``manifest.json``, ``db/`` and ``estate/`` stay inside the archive. Only
    ``files/<absolute path without the leading slash>`` is written back.
    """
    validate_member_name(name)
    if not name.startswith("files/"):
        return None
    logical = "/" + name[len("files/"):]
    if logical != os.path.normpath(logical):
        raise BackupVerifyError("archive member path is unsafe")
    return logical


def _reject_excluded_destination(dest: str) -> None:
    norm = dest.replace("\\", "/")
    banned_suffixes = (
        "/config/backup.conf",
        "/config/.credentials",
    )
    if norm.endswith(banned_suffixes):
        raise BackupVerifyError("archive tries to restore an excluded file")
    parts = norm.split("/")
    if "backups" in parts and "data" in parts:
        # data/backups is the archive store. Restoring into it can clobber
        # the file currently being read.
        try:
            data_i = parts.index("data")
        except ValueError:
            data_i = -1
        if data_i >= 0 and data_i + 1 < len(parts) and parts[data_i + 1] == "backups":
            raise BackupVerifyError("archive tries to restore the backup store")


def assert_safe_destination(dest: str) -> None:
    """Refuse symlink parents and excluded paths before any write."""
    _reject_excluded_destination(dest)
    current = "/"
    for part in dest.strip("/").split("/"):
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise BackupVerifyError("archive destination is a symlink")


@dataclass
class MemberBytes:
    name: str
    data: bytes
    mode: str = "0644"
    owner: str = "0:0"


def pack_tar_zst(members: Iterable[MemberBytes]) -> bytes:
    """Build a tar.zst of regular files. Symlink members cannot be represented."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:") as tar:
        for member in members:
            validate_member_name(member.name)
            info = tarfile.TarInfo(name=member.name)
            info.size = len(member.data)
            info.mode = int(member.mode, 8) if isinstance(member.mode, str) else int(member.mode)
            info.type = tarfile.REGTYPE
            info.uname, _, info.gname = (member.owner.partition(":")[0], ":", member.owner.partition(":")[2])
            tar.addfile(info, io.BytesIO(member.data))
    return zstd_compress(buf.getvalue())


def unpack_tar_zst(blob: bytes) -> Dict[str, bytes]:
    """Unpack tar.zst into memory. Rejects symlinks, hard links, and unsafe names."""
    try:
        raw = zstd_decompress(blob)
    except BackupVerifyError:
        raise
    except Exception as exc:
        raise BackupVerifyError("archive payload is not tar.zst") from exc
    out: Dict[str, bytes] = {}
    try:
        tar = tarfile.open(fileobj=io.BytesIO(raw), mode="r:")
    except Exception as exc:
        raise BackupVerifyError("archive payload is not tar.zst") from exc
    with tar:
        for info in tar.getmembers():
            name = info.name
            validate_member_name(name)
            if info.issym() or info.islnk():
                raise BackupVerifyError("archive contains a symlink")
            if info.isdev() or info.isfifo():
                raise BackupVerifyError("archive contains a special file")
            if info.isdir():
                continue
            if not info.isreg():
                raise BackupVerifyError("archive contains a non-regular file")
            extracted = tar.extractfile(info)
            if extracted is None:
                raise BackupVerifyError("archive member is unreadable")
            out[name] = extracted.read()
    return out


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_mode_owner(path: os.PathLike) -> tuple[str, str]:
    st = os.lstat(path)
    mode = format(stat.S_IMODE(st.st_mode), "04o")
    # four digits with a leading zero: 0644 -> "0644" via format is "0644" only
    # if we use an octal format that includes the leading zero. format(..., "04o")
    # of 0o644 is "0644". Good.
    try:
        import grp
        import pwd

        user = pwd.getpwuid(st.st_uid).pw_name
        group = grp.getgrgid(st.st_gid).gr_name
    except Exception:
        user = str(st.st_uid)
        group = str(st.st_gid)
    return mode, f"{user}:{group}"


def seal_members(members: Mapping[str, bytes], passphrase: str, modes: Optional[Mapping[str, tuple[str, str]]] = None) -> bytes:
    """Pack and age-encrypt an explicit member map. Used by tests that craft bad archives."""
    modes = modes or {}
    packed = [
        MemberBytes(
            name=name,
            data=data,
            mode=(modes.get(name) or ("0644", "0:0"))[0],
            owner=(modes.get(name) or ("0644", "0:0"))[1],
        )
        for name, data in members.items()
    ]
    return age_encrypt(pack_tar_zst(packed), passphrase, log_n=scrypt_log_n())
