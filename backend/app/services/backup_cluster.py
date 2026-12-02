"""Clustered-console routing for ``/api/v1/backups``.

Each console writes archives to its own ``data/backups/system/``. That
directory is node-local: the archive holds that console's ``.env``, TLS
keys, and unit files, so it is only restorable on the console that made it.
Behind a load-balanced VIP, the create and the list can land on different
consoles. This module lets the console that serves a request merge the
other consoles' listings and send per-backup actions to the owning console.

Peers are the ``consoles`` FQDNs in ``cluster_config.json``. Requests to a
peer carry the caller's own ``Authorization`` / cookie (clustered consoles
share ``OPENVOX_GUI_SECRET_KEY`` and the ``openvox_gui`` database) and the
``X-OpenVox-Backup-Forwarded`` header, which makes the peer answer from its
own disk only. A forwarded request is never forwarded again.
"""
from __future__ import annotations

import asyncio
import logging
import os
import socket
import ssl
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

import httpx
from fastapi import Request

from ..config import settings
from .cluster_config import load_cluster_config

logger = logging.getLogger("openvox_gui.backup")

FORWARDED_HEADER = "x-openvox-backup-forwarded"
_PASS_HEADERS = ("authorization", "cookie", "x-openvox-reauth", "content-type")
LIST_TIMEOUT = httpx.Timeout(15.0, connect=5.0)
ACTION_TIMEOUT = httpx.Timeout(900.0, connect=5.0)


def _local_names() -> List[str]:
    names = []
    for getter in (socket.getfqdn, socket.gethostname):
        try:
            value = (getter() or "").strip().lower()
        except OSError:
            value = ""
        if value and value not in names:
            names.append(value)
    return names


def _consoles() -> List[str]:
    cfg = load_cluster_config()
    if cfg.get("deployment_mode") != "clustered":
        return []
    return [str(host).strip().lower() for host in cfg.get("consoles") or [] if str(host).strip()]


def self_node() -> str:
    """This console's name as listed in ``consoles``, else its FQDN."""
    override = (settings.console_name or "").strip().lower()
    if override:
        return override
    names = _local_names()
    consoles = _consoles()
    for name in names:
        if name in consoles:
            return name
    short = {name.split(".")[0] for name in names}
    matches = [host for host in consoles if host.split(".")[0] in short]
    if len(matches) == 1:
        return matches[0]
    return names[0] if names else "localhost"


def peer_nodes() -> List[str]:
    """Other consoles. Empty on single-host installs."""
    me = self_node()
    return [host for host in _consoles() if host != me]


def is_forwarded(request: Request) -> bool:
    return bool(request.headers.get(FORWARDED_HEADER))


def peer_base_url(node: str) -> str:
    """Base URL for a peer console. ``enc_api_urls`` wins when it names the host."""
    cfg = load_cluster_config()
    for url in cfg.get("enc_api_urls") or []:
        parts = urlsplit(url)
        if (parts.hostname or "").lower() == node:
            return f"{parts.scheme}://{parts.netloc}"
    scheme = "https" if settings.ssl_enabled else "http"
    return f"{scheme}://{node}:{settings.app_port}"


def _verify() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ca = settings.puppet_ssl_ca
    if ca and os.path.isfile(ca):
        try:
            ctx.load_verify_locations(cafile=ca)
        except (OSError, ssl.SSLError) as exc:
            logger.debug("backup peer TLS: puppet CA not loaded: %s", exc)
    return ctx


def _headers(request: Request) -> Dict[str, str]:
    out = {name: request.headers[name] for name in _PASS_HEADERS if name in request.headers}
    out[FORWARDED_HEADER] = self_node()
    return out


def make_client(timeout: httpx.Timeout) -> httpx.AsyncClient:
    return httpx.AsyncClient(verify=_verify(), timeout=timeout, trust_env=False)


async def peer_request(
    request: Request,
    node: str,
    method: str,
    path: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    json: Optional[Dict[str, Any]] = None,
    timeout: httpx.Timeout = ACTION_TIMEOUT,
) -> httpx.Response:
    url = peer_base_url(node) + path
    async with make_client(timeout) as client:
        return await client.request(method, url, params=params, json=json, headers=_headers(request))


async def open_peer_stream(request: Request, node: str, path: str) -> Tuple[httpx.AsyncClient, httpx.Response]:
    """Start a streamed GET. The caller closes the response and the client."""
    client = make_client(ACTION_TIMEOUT)
    try:
        upstream = await client.send(
            client.build_request("GET", peer_base_url(node) + path, headers=_headers(request)),
            stream=True,
        )
    except Exception:
        await client.aclose()
        raise
    return client, upstream


def peer_error(exc: Exception) -> str:
    if isinstance(exc, httpx.TimeoutException):
        return "timed out"
    if isinstance(exc, httpx.ConnectError):
        return "connection failed"
    return type(exc).__name__


async def _list_one(request: Request, node: str) -> Dict[str, Any]:
    try:
        resp = await peer_request(request, node, "GET", "/api/v1/backups", timeout=LIST_TIMEOUT)
    except Exception as exc:
        logger.warning("backup list: console %s unreachable: %s", node, peer_error(exc))
        return {"node": node, "ok": False, "error": peer_error(exc), "backups": []}
    if resp.status_code != 200:
        logger.warning("backup list: console %s returned HTTP %s", node, resp.status_code)
        return {"node": node, "ok": False, "error": f"HTTP {resp.status_code}", "backups": []}
    try:
        rows = list(resp.json().get("backups") or [])
    except Exception:
        return {"node": node, "ok": False, "error": "invalid response", "backups": []}
    for row in rows:
        row["node"] = row.get("node") or node
    return {"node": node, "ok": True, "error": None, "backups": rows}


async def list_peers(request: Request) -> List[Dict[str, Any]]:
    peers = peer_nodes()
    if not peers:
        return []
    return list(await asyncio.gather(*(_list_one(request, node) for node in peers)))
