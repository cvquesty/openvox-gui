"""Admin backup API. ``ovox backup`` and Settings → Backup are clients of this router.

Restore and download require a fresh password in the ``X-OpenVox-Reauth``
header. The header is never logged. Every call is audited.

Archives live on the console that created them. On clustered installs the
list merges every console in ``cluster_config.json`` and per-backup actions
run on the owning console (see ``services/backup_cluster.py``).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from ..dependencies import require_role
from ..services import backup_cluster as cluster
from ..services.backup import BackupService
from ..services.backup_format import (
    BackupCompatibilityError,
    BackupCryptoError,
    BackupError,
    BackupVerifyError,
)
from ..utils.audit import audit_event

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/backups", tags=["backups"])
_ADMIN = require_role("admin")
_REAUTH_HEADER = "x-openvox-reauth"


class CreateBackupRequest(BaseModel):
    scope: str = "gui"
    label: str = ""


class RestoreRequest(BaseModel):
    dry_run: bool = False
    confirm_token: str | None = None


class PolicyRequest(BaseModel):
    retention: int = Field(default=5, ge=1, le=100)
    schedule: str = "nightly"


def build_service() -> BackupService:
    return BackupService()


def _http(exc: Exception, *, verify: bool = False) -> HTTPException:
    if isinstance(exc, BackupCryptoError):
        code = "verify_failed" if verify else "decrypt_failed"
        return HTTPException(status_code=400, detail={"code": code, "message": "decryption failed"})
    if isinstance(exc, BackupCompatibilityError):
        text = str(exc)
        code = "mode_mismatch" if "mode" in text else "version_mismatch"
        return HTTPException(status_code=409, detail={"code": code, "message": text})
    if isinstance(exc, BackupVerifyError):
        return HTTPException(status_code=400, detail={"code": "verify_failed", "message": str(exc)})
    if isinstance(exc, BackupError):
        status = 404 if "not found" in str(exc) and "not found on" not in str(exc) else 400
        return HTTPException(status_code=status, detail={"code": "error", "message": str(exc)})
    logger.exception("backup request failed")
    return HTTPException(status_code=500, detail={"code": "error", "message": "backup failed"})


async def _reauth(request: Request, user: str) -> None:
    """Fresh password check. The password is not logged and not stored."""
    from ..config import settings

    password = request.headers.get(_REAUTH_HEADER, "")
    if not password:
        raise HTTPException(status_code=401, detail="Fresh authentication required")
    if settings.auth_backend == "none":
        return
    ok = False
    if settings.auth_backend == "local":
        from ..middleware.auth_local import verify_password

        ok = await verify_password(user, password)
    elif settings.auth_backend == "ldap":
        from ..middleware.auth_ldap import get_ldap_config, ldap_authenticate_user

        cfg = await get_ldap_config()
        if cfg is not None and cfg.enabled:
            ok = ldap_authenticate_user(cfg, user, password) is not None
    if not ok:
        raise HTTPException(status_code=401, detail="Fresh authentication failed")


def _audit(action: str, user: str, target: str | None, ok: bool, detail: str | None = None) -> None:
    audit_event(action, user=user, targets=target, success=ok, detail=detail)


def _tag(rows: List[Dict[str, Any]], node: str) -> List[Dict[str, Any]]:
    for row in rows:
        row["node"] = node
    return rows


def _path(backup_id: str, suffix: str = "") -> str:
    return f"/api/v1/backups/{quote(backup_id, safe='')}{suffix}"


async def _owner(request: Request, backup_id: str, node: Optional[str]) -> Optional[str]:
    """The peer console that holds ``backup_id``, or None to serve it here."""
    if cluster.is_forwarded(request):
        return None
    peers = cluster.peer_nodes()
    if not peers:
        return None
    if node:
        wanted = node.strip().lower()
        if wanted == cluster.self_node():
            return None
        if wanted in peers:
            return wanted
        raise HTTPException(
            status_code=404,
            detail={"code": "unknown_console", "message": f"console {node} is not in cluster_config consoles"},
        )
    try:
        build_service().archive_path(backup_id)
        return None
    except BackupError:
        pass
    for result in await cluster.list_peers(request):
        if any(row.get("id") == backup_id for row in result["backups"]):
            return result["node"]
    return None


async def _forward(
    request: Request,
    node: str,
    method: str,
    path: str,
    *,
    user: str,
    action: str,
    target: str,
    json: Optional[Dict[str, Any]] = None,
) -> JSONResponse:
    try:
        resp = await cluster.peer_request(request, node, method, path, json=json)
    except Exception as exc:
        reason = cluster.peer_error(exc)
        _audit(action, user, target, False, detail=f"console={node} {reason}")
        raise HTTPException(
            status_code=502,
            detail={"code": "peer_unreachable", "message": f"console {node} is unreachable ({reason})"},
        ) from exc
    _audit(action, user, target, resp.status_code < 400, detail=f"forwarded console={node} status={resp.status_code}")
    try:
        body = resp.json()
    except ValueError:
        body = {"detail": {"code": "error", "message": f"console {node} returned HTTP {resp.status_code}"}}
    return JSONResponse(status_code=resp.status_code, content=body)


@router.get("/policy")
async def get_policy(user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        policy = await run_in_threadpool(service.get_policy)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_policy_read", user, None, False)
        raise _http(exc) from exc
    _audit("backup_policy_read", user, None, True)
    return policy


@router.put("/policy")
async def put_policy(body: PolicyRequest, request: Request, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        policy = await run_in_threadpool(service.set_policy, body.retention, body.schedule)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_policy_write", user, None, False, detail=str(exc))
        raise _http(exc) from exc
    _audit("backup_policy_write", user, None, True, detail=f"retention={policy['retention']}")
    if cluster.is_forwarded(request):
        return policy
    # Retention is applied per console, so every console gets the same policy.
    nodes = [{"node": cluster.self_node(), "ok": True, "error": None}]
    for node in cluster.peer_nodes():
        try:
            resp = await cluster.peer_request(
                request, node, "PUT", "/api/v1/backups/policy", json=body.model_dump(), timeout=cluster.LIST_TIMEOUT
            )
            ok = resp.status_code == 200
            error = None if ok else f"HTTP {resp.status_code}"
        except Exception as exc:
            ok, error = False, cluster.peer_error(exc)
        nodes.append({"node": node, "ok": ok, "error": error})
    return {**policy, "nodes": nodes}


@router.get("")
async def list_backups(request: Request, user: str = Depends(_ADMIN)):
    service = build_service()
    me = cluster.self_node()
    try:
        backups = await run_in_threadpool(service.list_backups)
        policy = await run_in_threadpool(service.get_policy)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_list", user, None, False)
        raise _http(exc) from exc
    _tag(backups, me)
    nodes = [{"node": me, "self": True, "ok": True, "error": None, "count": len(backups)}]
    clustered = False
    if not cluster.is_forwarded(request):
        peers = await cluster.list_peers(request)
        clustered = bool(peers)
        seen = {(row["node"], row["id"]) for row in backups}
        for result in peers:
            # A console that cannot tell which "consoles" entry it is reaches
            # itself as a peer; its rows carry the same node name.
            for row in result["backups"]:
                key = (row.get("node"), row.get("id"))
                if key not in seen:
                    seen.add(key)
                    backups.append(row)
            nodes.append({
                "node": result["node"],
                "self": False,
                "ok": result["ok"],
                "error": result["error"],
                "count": len(result["backups"]),
            })
        backups.sort(key=lambda row: (row.get("created_at") or "", row.get("id") or ""))
    _audit("backup_list", user, None, True, detail=f"count={len(backups)}")
    return {"backups": backups, "policy": policy, "node": me, "clustered": clustered, "nodes": nodes}


@router.post("")
async def create_backup(body: CreateBackupRequest, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        created = await run_in_threadpool(
            service.create, scope=body.scope, label=body.label, created_by=user
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_create", user, body.scope, False, detail=str(exc)[:300] or type(exc).__name__)
        raise _http(exc) from exc
    created["node"] = cluster.self_node()
    _audit("backup_create", user, created["id"], True, detail=f"scope={created['scope']}")
    return created


@router.get("/{backup_id}")
async def show_backup(
    backup_id: str, request: Request, node: Optional[str] = Query(None), user: str = Depends(_ADMIN)
):
    owner = await _owner(request, backup_id, node)
    if owner:
        return await _forward(request, owner, "GET", _path(backup_id), user=user, action="backup_show", target=backup_id)
    service = build_service()
    try:
        manifest = await run_in_threadpool(service.show, backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_show", user, backup_id, False, detail=type(exc).__name__)
        raise _http(exc) from exc
    manifest["node"] = cluster.self_node()
    _audit("backup_show", user, backup_id, True)
    return manifest


@router.get("/{backup_id}/download")
async def download_backup(
    backup_id: str, request: Request, node: Optional[str] = Query(None), user: str = Depends(_ADMIN)
):
    await _reauth(request, user)
    owner = await _owner(request, backup_id, node)
    if owner:
        try:
            client, upstream = await cluster.open_peer_stream(request, owner, _path(backup_id, "/download"))
        except Exception as exc:
            reason = cluster.peer_error(exc)
            _audit("backup_download", user, backup_id, False, detail=f"console={owner} {reason}")
            raise HTTPException(
                status_code=502,
                detail={"code": "peer_unreachable", "message": f"console {owner} is unreachable ({reason})"},
            ) from exc
        if upstream.status_code != 200:
            content = await upstream.aread()
            await upstream.aclose()
            await client.aclose()
            _audit("backup_download", user, backup_id, False, detail=f"console={owner} status={upstream.status_code}")
            return Response(
                content=content,
                status_code=upstream.status_code,
                media_type=upstream.headers.get("content-type", "application/json"),
            )

        async def _close() -> None:
            await upstream.aclose()
            await client.aclose()

        _audit("backup_download", user, backup_id, True, detail=f"forwarded console={owner}")
        return StreamingResponse(
            upstream.aiter_raw(),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{backup_id}.ovbk"'},
            background=BackgroundTask(_close),
        )
    service = build_service()
    try:
        path = service.archive_path(backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_download", user, backup_id, False)
        raise _http(exc) from exc
    _audit("backup_download", user, backup_id, True)
    return FileResponse(path, filename=f"{backup_id}.ovbk", media_type="application/octet-stream")


@router.post("/{backup_id}/verify")
async def verify_backup(
    backup_id: str, request: Request, node: Optional[str] = Query(None), user: str = Depends(_ADMIN)
):
    owner = await _owner(request, backup_id, node)
    if owner:
        return await _forward(
            request, owner, "POST", _path(backup_id, "/verify"), user=user, action="backup_verify", target=backup_id
        )
    service = build_service()
    try:
        result = await run_in_threadpool(service.verify, backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_verify", user, backup_id, False, detail=type(exc).__name__)
        raise _http(exc, verify=True) from exc
    _audit("backup_verify", user, backup_id, True)
    return {"ok": True, "id": result["id"]}


@router.post("/{backup_id}/restore")
async def restore_backup(
    backup_id: str,
    body: RestoreRequest,
    request: Request,
    node: Optional[str] = Query(None),
    user: str = Depends(_ADMIN),
):
    await _reauth(request, user)
    owner = await _owner(request, backup_id, node)
    if owner:
        # The archive holds the owning console's files, so it restores there.
        return await _forward(
            request, owner, "POST", _path(backup_id, "/restore"),
            user=user, action="backup_restore", target=backup_id, json=body.model_dump(),
        )
    service = build_service()
    try:
        result = await run_in_threadpool(
            service.restore,
            backup_id=backup_id,
            dry_run=body.dry_run,
            confirm_token=body.confirm_token,
            created_by=user,
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_restore", user, backup_id, False, detail=type(exc).__name__)
        raise _http(exc) from exc
    action = "dry_run" if body.dry_run else "applied"
    _audit("backup_restore", user, backup_id, True, detail=action)
    if body.dry_run:
        return result
    # The confirm token must not be echoed back after it has been consumed.
    return {
        "ok": True,
        "id": result.get("id"),
        "pre_restore_id": result.get("pre_restore_id"),
        "restart_scheduled": result.get("restart_scheduled"),
        "plan": result.get("plan"),
    }


@router.delete("/{backup_id}")
async def delete_backup(
    backup_id: str, request: Request, node: Optional[str] = Query(None), user: str = Depends(_ADMIN)
):
    owner = await _owner(request, backup_id, node)
    if owner:
        return await _forward(request, owner, "DELETE", _path(backup_id), user=user, action="backup_delete", target=backup_id)
    service = build_service()
    try:
        await run_in_threadpool(service.delete, backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_delete", user, backup_id, False)
        raise _http(exc) from exc
    _audit("backup_delete", user, backup_id, True)
    return {"ok": True, "id": backup_id}
