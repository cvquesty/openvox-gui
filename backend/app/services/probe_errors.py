"""
Plain-language text for HTTP probe failures in the cluster health pane.

httpx reports a closed port as ``All connection attempts failed`` and a DNS
failure as ``[Errno -2] Name or service not known``. Operators read these in
Settings → Services and in ``ovox infra health``, so each probe keeps the raw
text in ``error_raw`` and shows the sentence from :func:`describe_probe_error`.
"""
from __future__ import annotations

import ssl
from typing import Iterator, Optional

import httpx

_DNS_MARKERS = (
    "name or service not known",
    "nodename nor servname",
    "temporary failure in name resolution",
    "no address associated with hostname",
    "getaddrinfo failed",
    "name resolution",
)
_TLS_MARKERS = ("ssl", "certificate", "tls", "handshake")
_REFUSED_MARKERS = ("connection refused", "all connection attempts failed", "errno 111")
_UNREACHABLE_MARKERS = ("no route to host", "network is unreachable", "host is unreachable")


def _chain(exc: BaseException) -> Iterator[BaseException]:
    """The exception, its causes, and the members of any exception group among them."""
    seen = set()
    stack = [exc]
    while stack:
        cur = stack.pop(0)
        if cur is None or id(cur) in seen:
            continue
        seen.add(id(cur))
        yield cur
        group = getattr(cur, "exceptions", None)
        if isinstance(group, (list, tuple)):
            stack.extend(e for e in group if isinstance(e, BaseException))
        stack.append(cur.__cause__ or cur.__context__)


def _seconds(value: Optional[float]) -> str:
    if value is None:
        return "the time limit"
    return f"{value:g}s"


def _timeout_for(exc: BaseException, timeout: Optional[httpx.Timeout]) -> Optional[float]:
    if timeout is None:
        return None
    if isinstance(exc, httpx.ConnectTimeout):
        return timeout.connect
    if isinstance(exc, httpx.WriteTimeout):
        return timeout.write
    if isinstance(exc, httpx.PoolTimeout):
        return timeout.pool
    return timeout.read


def _tls_reason(exc: BaseException) -> str:
    for e in _chain(exc):
        if isinstance(e, ssl.SSLCertVerificationError) and e.verify_message:
            return e.verify_message
        if isinstance(e, ssl.SSLError) and e.reason:
            return str(e.reason).replace("_", " ").lower()
    text = str(exc).strip()
    return text[:200] if text else type(exc).__name__


def describe_probe_error(
    exc: BaseException,
    port: Optional[int] = None,
    timeout: Optional[httpx.Timeout] = None,
) -> str:
    """One sentence an operator can act on, for an exception raised by an HTTP probe."""
    port_txt = f"Port {port}" if port else "Port"
    if isinstance(exc, httpx.TimeoutException):
        secs = _seconds(_timeout_for(exc, timeout))
        return f"No response within {secs} (timeout, possible firewall)"

    texts = " | ".join(str(e) for e in _chain(exc)).lower()
    if any(isinstance(e, ssl.SSLError) for e in _chain(exc)):
        return f"TLS/certificate error: {_tls_reason(exc)}"
    if any(m in texts for m in _DNS_MARKERS):
        return "Hostname did not resolve"
    if any(isinstance(e, ConnectionRefusedError) for e in _chain(exc)):
        return f"{port_txt} closed (connection refused)"
    if any(m in texts for m in _UNREACHABLE_MARKERS):
        return "Host unreachable (no network route)"
    if any(m in texts for m in _REFUSED_MARKERS):
        return f"{port_txt} closed (connection refused)"
    if any(m in texts for m in _TLS_MARKERS):
        return f"TLS/certificate error: {_tls_reason(exc)}"
    if any(isinstance(e, TimeoutError) for e in _chain(exc)):
        return f"No response within {_seconds(None)} (timeout, possible firewall)"
    raw = str(exc).strip()
    return raw[:300] if raw else type(exc).__name__
