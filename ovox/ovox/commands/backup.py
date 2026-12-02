"""``ovox backup`` and ``ovox restore``.

Online commands call ``/api/v1/backups``. ``verify`` and ``restore`` of a
local ``.ovbk`` file run on this host when the path exists, so a dead GUI
can still be checked and restored from the console.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

import typer
from rich.console import Console
from rich.table import Table

from ..client import OvoxAPIError, get_client

console = Console()

app = typer.Typer(
    help="Create, list, verify, and prune encrypted OpenVox GUI backups",
    no_args_is_help=True,
)


def _wants_json(ctx: typer.Context, json_output: bool) -> bool:
    if json_output:
        return True
    output = (ctx.obj or {}).get("output") if ctx else None
    return str(output or "").lower() == "json"


def _emit(payload: Any) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")


def _client(ctx: typer.Context):
    obj = ctx.obj or {}
    return get_client(
        base_url=obj.get("url"),
        token=obj.get("token"),
        verify_ssl=obj.get("verify_ssl", True),
    )


def _exit_code(exc: OvoxAPIError) -> int:
    detail = exc.detail
    code = ""
    if isinstance(detail, dict):
        code = str(detail.get("code") or "")
    elif isinstance(detail, str):
        try:
            parsed = json.loads(detail)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            code = str(parsed.get("code") or "")
    if code == "verify_failed":
        return 2
    if code in ("version_mismatch", "mode_mismatch"):
        return 3
    return 1


def _message(exc: OvoxAPIError) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message") or detail)
    return str(detail or exc)


def _fail(ctx: typer.Context, json_output: bool, message: str, code: int) -> None:
    if _wants_json(ctx, json_output):
        _emit({"ok": False, "error": message, "exit_code": code})
    else:
        console.print(f"[red]{message}[/red]")
    raise typer.Exit(code)


def _api_fail(ctx: typer.Context, json_output: bool, exc: OvoxAPIError) -> None:
    _fail(ctx, json_output, _message(exc), _exit_code(exc))


def _local_error_code(exc: BaseException) -> int:
    return int(getattr(exc, "exit_code", 1) or 1)


def _reauth() -> str:
    value = os.environ.get("OPENVOX_REAUTH", "")
    if value:
        return value
    return typer.prompt("Re-enter your password", hide_input=True)


def _local_service():
    """Import the backup service from the GUI checkout or /opt install."""
    candidates = []
    env_root = os.environ.get("OPENVOX_GUI_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root) / "backend")
    candidates.append(Path("/opt/openvox-gui/backend"))
    # Source checkout: ovox/ovox/commands/backup.py -> repo / backend
    candidates.append(Path(__file__).resolve().parents[3] / "backend")
    for candidate in candidates:
        text = str(candidate)
        if candidate.is_dir() and text not in sys.path:
            sys.path.insert(0, text)
    from app.services.backup import BackupService

    return BackupService()


def _is_archive_file(value: str) -> bool:
    path = Path(value)
    return path.is_file()


@app.command("create")
def create(
    ctx: typer.Context,
    scope: str = typer.Option("gui", "--scope", help="gui or estate"),
    label: str = typer.Option("", "--label", help="Short label stored in the manifest"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Create an encrypted backup via the GUI API."""
    client = _client(ctx)
    try:
        data = client.post("/api/v1/backups", json={"scope": scope, "label": label})
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if _wants_json(ctx, json_output):
        _emit(data)
        return
    console.print(f"[green]Created[/green] {data.get('id')} ({data.get('scope')}, {data.get('mode')})")
    for warning in data.get("warnings") or []:
        console.print(f"[yellow]warning[/yellow] {warning}")


@app.command("list")
def list_backups(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """List backups from the GUI API."""
    client = _client(ctx)
    try:
        data = client.get("/api/v1/backups")
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if _wants_json(ctx, json_output):
        _emit(data)
        return
    rows = data.get("backups", data if isinstance(data, list) else [])
    table = Table(title="Backups")
    table.add_column("ID")
    table.add_column("Scope")
    table.add_column("Mode")
    table.add_column("Created")
    table.add_column("Label")
    table.add_column("Console")
    for row in rows:
        table.add_row(
            str(row.get("id") or ""),
            str(row.get("scope") or ""),
            str(row.get("mode") or ""),
            str(row.get("created_at") or ""),
            str(row.get("label") or ""),
            str(row.get("node") or ""),
        )
    console.print(table)
    for node in data.get("nodes") or []:
        if not node.get("ok"):
            console.print(f"[yellow]warning[/yellow] console {node.get('node')} not listed: {node.get('error')}")


@app.command("show")
def show(
    ctx: typer.Context,
    backup_id: str = typer.Argument(..., help="Backup id"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Show one backup manifest."""
    client = _client(ctx)
    try:
        data = client.get(f"/api/v1/backups/{backup_id}")
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if _wants_json(ctx, json_output):
        _emit(data)
        return
    console.print(f"[bold]{data.get('id', backup_id)}[/bold]")
    for key in ("scope", "mode", "gui_version", "alembic_revision", "created_at", "created_by", "label", "hostname"):
        if key in data:
            console.print(f"  {key}: {data.get(key)}")
    entries = data.get("entries") or []
    console.print(f"  entries: {len(entries)}")
    for warning in data.get("warnings") or []:
        console.print(f"[yellow]warning[/yellow] {warning}")


@app.command("download")
def download(
    ctx: typer.Context,
    backup_id: str = typer.Argument(..., help="Backup id"),
    output: Optional[str] = typer.Option(None, "--output", help="Write the .ovbk archive to this path"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Download an archive. Requires a fresh password."""
    client = _client(ctx)
    password = _reauth()
    dest = Path(output) if output else Path(f"{backup_id}.ovbk")
    try:
        blob = client.get(
            f"/api/v1/backups/{backup_id}/download",
            headers={"X-OpenVox-Reauth": password},
            expect_json=False,
        )
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if not isinstance(blob, (bytes, bytearray)):
        _fail(ctx, json_output, "download did not return an archive", 1)
        return
    dest.write_bytes(blob)
    os.chmod(dest, 0o600)
    payload = {"ok": True, "id": backup_id, "path": str(dest), "bytes": len(blob)}
    if _wants_json(ctx, json_output):
        _emit(payload)
        return
    console.print(f"[green]Wrote[/green] {dest} ({len(blob)} bytes)")


@app.command("verify")
def verify(
    ctx: typer.Context,
    target: str = typer.Argument(..., help="Backup id or path to an .ovbk file"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Decrypt and checksum a backup. A local file is verified on this host."""
    if _is_archive_file(target):
        _verify_local(ctx, json_output, Path(target))
        return
    client = _client(ctx)
    try:
        data = client.post(f"/api/v1/backups/{target}/verify")
    except OvoxAPIError as exc:
        if exc.status_code == 0:
            _fail(ctx, json_output, _message(exc), 1)
            return
        _api_fail(ctx, json_output, exc)
        return
    if _wants_json(ctx, json_output):
        _emit(data)
        return
    console.print(f"[green]Verified[/green] {target}")


def _verify_local(ctx: typer.Context, json_output: bool, path: Path) -> None:
    try:
        result = _local_service().verify_file(path)
    except Exception as exc:
        code = _local_error_code(exc)
        # A local verify that cannot decrypt is a failed verify.
        if code == 1 and exc.__class__.__name__ == "BackupCryptoError":
            code = 2
        _fail(ctx, json_output, str(exc) or exc.__class__.__name__, code)
        return
    if _wants_json(ctx, json_output):
        _emit({"ok": True, "id": result.get("id"), "manifest": result.get("manifest")})
        return
    console.print(f"[green]Verified[/green] {path}")


@app.command("prune")
def prune(
    ctx: typer.Context,
    keep: int = typer.Option(5, "--keep", help="How many newest backups to keep"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Keep the newest backups and delete the rest. Uses the API when it is up."""
    if keep < 1:
        _fail(ctx, json_output, "keep must be at least 1", 1)
        return
    client = _client(ctx)
    try:
        data = client.get("/api/v1/backups")
    except OvoxAPIError as exc:
        if exc.status_code != 0:
            _api_fail(ctx, json_output, exc)
            return
        _prune_local(ctx, json_output, keep)
        return
    rows = list(data.get("backups") or [])
    # Clustered lists merge every console. Retention is per console, so a
    # timer on one console never trims another console's archives.
    by_node: dict = {}
    for row in rows:
        by_node.setdefault(row.get("node") or "", []).append(row)
    victims = []
    for node_rows in by_node.values():
        node_rows.sort(key=lambda row: (row.get("created_at") or "", row.get("id") or ""))
        victims.extend(node_rows[: max(len(node_rows) - keep, 0)])
    removed = []
    for row in victims:
        backup_id = row.get("id")
        params = {"node": row["node"]} if row.get("node") else None
        try:
            client.delete(f"/api/v1/backups/{backup_id}", params=params)
        except OvoxAPIError as exc:
            _api_fail(ctx, json_output, exc)
            return
        removed.append(backup_id)
    payload = {"ok": True, "kept": keep, "removed": removed, "remaining": len(rows) - len(removed)}
    if _wants_json(ctx, json_output):
        _emit(payload)
        return
    console.print(f"Kept {keep}. Removed {len(removed)}.")


def _prune_local(ctx: typer.Context, json_output: bool, keep: int) -> None:
    try:
        result = _local_service().prune(keep=keep)
    except Exception as exc:
        _fail(ctx, json_output, str(exc) or exc.__class__.__name__, _local_error_code(exc))
        return
    result["ok"] = True
    if _wants_json(ctx, json_output):
        _emit(result)
        return
    console.print(f"Kept {result.get('kept')}. Removed {len(result.get('removed') or [])}.")


def restore(
    ctx: typer.Context,
    target: str = typer.Argument(..., help="Backup id or path to an .ovbk file"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview the restore and print a confirm token"),
    yes: bool = typer.Option(False, "--yes", help="Apply the restore without an extra prompt"),
    json_output: bool = typer.Option(False, "--json", help="Print JSON"),
):
    """Restore a backup. A real restore uses the confirm token from a dry run."""
    if _is_archive_file(target):
        _restore_local(ctx, Path(target), dry_run, yes, json_output)
        return
    _restore_online(ctx, target, dry_run, yes, json_output)


def _restore_online(ctx: typer.Context, backup_id: str, dry_run: bool, yes: bool, json_output: bool) -> None:
    client = _client(ctx)
    password = _reauth()
    headers = {"X-OpenVox-Reauth": password}
    try:
        preview = client.post(
            f"/api/v1/backups/{backup_id}/restore",
            json={"dry_run": True},
            headers=headers,
        )
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if dry_run:
        if _wants_json(ctx, json_output):
            _emit(preview)
            return
        _print_plan(preview.get("plan") or {})
        console.print("Dry run only. Re-run with --yes to apply.")
        return
    if not yes and not typer.confirm("Replace GUI files and the database with this backup?", default=False):
        _fail(ctx, json_output, "restore cancelled", 1)
        return
    token = preview.get("confirm_token")
    try:
        applied = client.post(
            f"/api/v1/backups/{backup_id}/restore",
            json={"dry_run": False, "confirm_token": token},
            headers=headers,
        )
    except OvoxAPIError as exc:
        _api_fail(ctx, json_output, exc)
        return
    if _wants_json(ctx, json_output):
        _emit(applied)
        return
    console.print(f"[green]Restored[/green] {backup_id}")
    if applied.get("pre_restore_id"):
        console.print(f"Pre-restore backup: {applied['pre_restore_id']}")


def _restore_local(ctx: typer.Context, path: Path, dry_run: bool, yes: bool, json_output: bool) -> None:
    service = _local_service()
    try:
        preview = service.restore(file_path=path, dry_run=True)
    except Exception as exc:
        _fail(ctx, json_output, str(exc) or exc.__class__.__name__, _local_error_code(exc))
        return
    if dry_run:
        if _wants_json(ctx, json_output):
            _emit(preview)
            return
        _print_plan(preview.get("plan") or {})
        console.print("Dry run only. Re-run with --yes to apply.")
        return
    if not yes and not typer.confirm("Replace GUI files and the database with this backup?", default=False):
        _fail(ctx, json_output, "restore cancelled", 1)
        return
    try:
        applied = service.restore(file_path=path, dry_run=False, confirm_token=preview.get("confirm_token"))
    except Exception as exc:
        _fail(ctx, json_output, str(exc) or exc.__class__.__name__, _local_error_code(exc))
        return
    if _wants_json(ctx, json_output):
        _emit(applied)
        return
    console.print(f"[green]Restored[/green] {path}")


def _print_plan(plan: dict) -> None:
    console.print(f"Scope {plan.get('scope')} mode {plan.get('mode')}")
    console.print(f"GUI {plan.get('gui_version')} schema {plan.get('alembic_revision')}")
    console.print(f"Files {plan.get('file_count')} database {plan.get('database')}")
