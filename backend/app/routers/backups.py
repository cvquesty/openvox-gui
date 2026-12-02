"""Admin backup API. ``ovox backup`` and Settings → Backup are clients of this router.

Restore and download require a fresh password in the ``X-OpenVox-Reauth``
header. The header is never logged. Every call is audited.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..dependencies import require_role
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
        status = 404 if "not found" in str(exc) else 400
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


@router.get("/policy")
async def get_policy(user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        policy = service.get_policy()
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_policy_read", user, None, False)
        raise _http(exc) from exc
    _audit("backup_policy_read", user, None, True)
    return policy


@router.put("/policy")
async def put_policy(body: PolicyRequest, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        policy = service.set_policy(body.retention, body.schedule)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_policy_write", user, None, False, detail=str(exc))
        raise _http(exc) from exc
    _audit("backup_policy_write", user, None, True, detail=f"retention={policy['retention']}")
    return policy


@router.get("")
async def list_backups(user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        backups = service.list_backups()
        policy = service.get_policy()
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_list", user, None, False)
        raise _http(exc) from exc
    _audit("backup_list", user, None, True, detail=f"count={len(backups)}")
    return {"backups": backups, "policy": policy}


@router.post("")
async def create_backup(body: CreateBackupRequest, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        created = service.create(scope=body.scope, label=body.label, created_by=user)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_create", user, body.scope, False, detail=type(exc).__name__)
        raise _http(exc) from exc
    _audit("backup_create", user, created["id"], True, detail=f"scope={created['scope']}")
    return created


@router.get("/{backup_id}")
async def show_backup(backup_id: str, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        manifest = service.show(backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_show", user, backup_id, False, detail=type(exc).__name__)
        raise _http(exc) from exc
    _audit("backup_show", user, backup_id, True)
    return manifest


@router.get("/{backup_id}/download")
async def download_backup(backup_id: str, request: Request, user: str = Depends(_ADMIN)):
    await _reauth(request, user)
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
async def verify_backup(backup_id: str, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        result = service.verify(backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_verify", user, backup_id, False, detail=type(exc).__name__)
        raise _http(exc, verify=True) from exc
    _audit("backup_verify", user, backup_id, True)
    return {"ok": True, "id": result["id"]}


@router.post("/{backup_id}/restore")
async def restore_backup(backup_id: str, body: RestoreRequest, request: Request, user: str = Depends(_ADMIN)):
    await _reauth(request, user)
    service = build_service()
    try:
        result = service.restore(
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
async def delete_backup(backup_id: str, user: str = Depends(_ADMIN)):
    service = build_service()
    try:
        service.delete(backup_id)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        _audit("backup_delete", user, backup_id, False)
        raise _http(exc) from exc
    _audit("backup_delete", user, backup_id, True)
    return {"ok": True, "id": backup_id}
