"""
OpenVox GUI - Main Application Entry Point

A web-based management GUI for OpenVox/Puppet infrastructure.
Provides:
1. Fleet status dashboard with monitoring visualizations
2. External Node Classifier (ENC) for Puppet agents
3. Configuration management for PuppetServer, PuppetDB, and this application
4. Code deployment via r10k integration
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from .utils.pkg_static import PackageStaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from . import __version__
from .config import settings
from .database import init_db
from .middleware.auth import AuthMiddleware
from .middleware.security import SecurityHeadersMiddleware, limiter
from .middleware.maintenance import MaintenanceMiddleware
from .routers import dashboard, nodes, reports, enc, config as config_router, performance
from .routers import bolt as bolt_router
from .routers import facts as facts_router
from .routers import pql as pql_router
from .routers import certificates as cert_router
from .routers import auth as auth_router
from .routers import deploy as deploy_router
from .routers import execution_history as execution_history_router
from .routers import installer as installer_router
from .routers import ssl_wizard as ssl_wizard_router
from .routers import logs as logs_router
from .routers import metrics as metrics_router
from .routers import infra as infra_router
from .routers import maintenance as maintenance_router
from .routers import provisioning as provisioning_router
from .routers import backups as backups_router
from .services.puppetdb import puppetdb_service
from .utils.exceptions import OpenVoxError

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager for startup and shutdown events.
    
    This async context manager handles the complete lifecycle of the FastAPI application:
    
    **Startup Phase:**
    1. Logs application name and version for debugging/troubleshooting
    2. Logs backend service endpoints (PuppetDB, PuppetServer) for verification
    3. Creates required directories (data_dir, log_dir) if they don't exist
    4. Initializes the SQLite database via init_db() which creates all tables
       including users, enc_nodes, enc_groups, execution_history, etc.
    5. Migrates any legacy htpasswd users to the database (one-time migration)
       when using local authentication backend
    
    **Shutdown Phase:**
    1. Closes the PuppetDB HTTP client connection pool gracefully
    2. Logs shutdown completion for audit trail
    
    This pattern ensures clean resource management and proper initialization
    order. The lifespan is tied to the FastAPI app instance and runs once
    per application start/stop cycle.
    """
    # Startup: Log configuration for operational visibility
    logger.info(f"Starting {settings.app_name} v{__version__}")
    logger.info(f"PuppetDB: {settings.puppetdb_host}:{settings.puppetdb_port}")
    logger.info(f"PuppetServer: {settings.puppet_server_host}:{settings.puppet_server_port}")

    # Ensure directories exist - critical for first-run initialization
    # data_dir stores SQLite database and preferences.json
    # log_dir stores application logs
    Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.log_dir).mkdir(parents=True, exist_ok=True)

    # Initialize database (creates all tables including active_sessions)
    # Uses SQLAlchemy async engine with aiosqlite for async SQLite access
    await init_db()
    logger.info("Database initialized")

    # Fail-safe / failback check for the classification store.
    # If enc_nodes is zero while we can see a healthy live fleet from PDB,
    # something bad happened (aggressive prune, lost DB, etc.).
    # Classifications are now persistent; nodes are not auto-removed from
    # the ENC by a normal puppet run on the server. Use explicit purge only.
    try:
        from .services.enc import HierarchicalENCService
        from .services.puppetdb import puppetdb_service
        import sqlite3
        from datetime import datetime

        db_path = Path(settings.database_url.replace("sqlite+aiosqlite:///", ""))
        if db_path.exists():
            with sqlite3.connect(str(db_path)) as conn:
                enc_count = conn.execute("SELECT count(*) FROM enc_nodes").fetchone()[0]
            live_count = len(await puppetdb_service.get_live_nodes())

            if enc_count == 0 and live_count > 0:
                logger.error(
                    "CRITICAL: enc_nodes=0 but live fleet has %d nodes. "
                    "Classification data appears lost. "
                    "Classified nodes are now kept persistently in the ENC until explicitly purged. "
                    "Run `ovox db-reseed` or review the Classification page. Check backups if needed.",
                    live_count,
                )

            # Proactive failback: if the DB looks suspiciously empty for classification
            # but we have a recent backup, note it prominently.
            backup_dir = Path(settings.data_dir) / "backups"
            if backup_dir.exists():
                recent_backups = sorted(backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]
                if recent_backups:
                    logger.info("Recent DB backups available: %s", [str(b.name) for b in recent_backups])

    except Exception as he:
        logger.warning("Startup ENC health check failed (non-fatal): %s", he)

    # Strong runtime guard for the dangerous "none" auth backend (GitHub #25)
    # This backend makes every request appear as an unauthenticated "admin" user.
    # It must never be active on anything resembling a production or network-exposed instance.
    if settings.auth_backend == "none":
        logger.warning(
            "⚠️  Authentication backend is 'none'. This disables all auth and grants full admin to EVERY request. "
            "This is ONLY for initial setup or local development on localhost. It is a critical misconfiguration risk in production."
        )
        if not settings.debug or settings.app_host in ("0.0.0.0", "::", "", "0.0.0.0:4567"):
            logger.critical(
                "SECURITY: Refusing to start with auth_backend='none' unless debug=True AND bound only to localhost. "
                "Set OPENVOX_GUI_AUTH_BACKEND=local (or ldap) for production. "
                "Use debug=true ONLY for local development on 127.0.0.1 or ::1."
            )
            import sys
            sys.exit(1)

    from .config import refuse_unset_secret_key
    if refuse_unset_secret_key(settings):
        logger.critical(
            "SECURITY: Refusing to start: OPENVOX_GUI_SECRET_KEY is unset or "
            "the built-in sentinel. It signs sessions and encrypts stored "
            "secrets. Set a random value in .env (installer generates one). "
            "Only debug=true may run without it."
        )
        import sys
        sys.exit(1)

    # Migrate legacy htpasswd users to database (one-time)
    # This ensures backward compatibility with pre-database authentication
    if settings.auth_backend == "local":
        from .middleware.auth_local import migrate_htpasswd_users
        await migrate_htpasswd_users()

    # Prune any token denylist rows whose original JWT expiry has
    # passed (3.3.5-29). Keeps the table small over time -- entries
    # past their expires_at serve no purpose because the JWT itself
    # is naturally invalid by then.
    try:
        from .middleware.auth_local import prune_expired_tokens
        n_pruned = await prune_expired_tokens()
        if n_pruned:
            logger.info(f"Pruned {n_pruned} expired token-denylist entries")
    except Exception as exc:
        logger.warning(f"Token denylist prune failed: {exc}")

    # Start the background collector for OpenVox Server Health metrics.
    # This makes the JVM / Catalog Route Mean / Total Req Mean charts have
    # history populated *before* a user visits the page (persistent collection).
    # Matches desired "no wait on entry" behavior like Run Performance.
    try:
        await metrics_router.start_ps_health_collector()
        await metrics_router.start_pdb_health_collector()
    except Exception as exc:
        logger.warning(f"Failed to start health background collectors: {exc}")

    # Serving-estate host metrics (/proc + sysstat/pidstat when present; agents excluded)
    try:
        await metrics_router.start_host_metrics_collector()
    except Exception as exc:
        logger.warning(f"Failed to start host metrics background collector: {exc}")

    # --- Maintenance Mode Stale State Handling (post-3.7 maintenance feature) ---
    # The maintenance flag (maintenance.json + .flag) is intentionally persistent
    # so deploy scripts can keep the GUI "down" during updates. However, this
    # caused a regression where plain `systemctl restart openvox-gui` (or auto-
    # restarts after crashes) would leave the service stuck returning 503s.
    #
    # On every clean backend startup we check: if maintenance is still marked
    # active, it is almost certainly stale (a previous deploy didn't finish its
    # trap cleanup, or someone did a manual restart). We auto-clear it so the
    # service comes back cleanly. Deploy scripts re-enable the flag early in
    # their run before the restart, so the window is protected during actual
    # deploys.
    try:
        from .utils.maintenance import is_maintenance_active, disable_maintenance, get_maintenance_info
        if is_maintenance_active():
            info = get_maintenance_info()
            logger.warning(
                "Maintenance mode was still enabled on backend startup. "
                "This typically means a previous deploy script did not complete "
                "or a manual restart occurred while the flag was present. "
                "Automatically clearing maintenance state so the service comes "
                "back cleanly."
            )
            if info.get("started_at"):
                logger.warning(f"Stale maintenance started at: {info['started_at']}")
            disable_maintenance()
    except Exception as exc:
        logger.error(f"Failed to check/clear stale maintenance state on startup: {exc}")

    yield  # Application runs here

    # Shutdown: Clean up resources
    await puppetdb_service.close()
    try:
        await metrics_router.stop_ps_health_collector()
        await metrics_router.stop_pdb_health_collector()
    except Exception:
        pass
    try:
        await metrics_router.stop_host_metrics_collector()
    except Exception:
        pass

    # Database durability: force WAL checkpoint on shutdown (P0 hardening).
    # Ensures all committed ENC/auth/history writes are in the main .db file
    # rather than only in the -wal sidecar. Complements the PRAGMAs set in init_db.
    try:
        from .database import checkpoint_database
        await checkpoint_database()
    except Exception:
        pass

    logger.info("Application shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Web-based management GUI for OpenVox/Puppet infrastructure",
    version=__version__,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Add rate limiter state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(OpenVoxError)
async def openvox_domain_error_handler(request: Request, exc: OpenVoxError):
    """Map domain exceptions (srdev2 A2) to HTTP without leaking stack traces."""
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=getattr(exc, "http_status", 500),
        content={"detail": exc.to_detail(), "code": getattr(exc, "code", "error")},
    )

# Compress large JSON responses (dashboard, metrics, inventory). minimum_size
# keeps tiny health/auth replies uncompressed. Starlette GZip is safe with
# reverse proxies (Apache/nginx) that already speak Accept-Encoding.
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Security headers middleware
app.add_middleware(SecurityHeadersMiddleware)

# Maintenance mode middleware — returns clean 503s instead of errors when the
# GUI has been intentionally placed into maintenance (via `ovox maintenance enable`
# or the /api/maintenance/enable endpoint). This runs early so most requests
# are short-circuited before hitting auth or business logic.
app.add_middleware(MaintenanceMiddleware)

# CORS middleware - restrictive in production
allowed_origins = []
if settings.debug:
    # Allow localhost origins for development
    allowed_origins = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
else:
    # In production, only allow same-origin (frontend served from same domain)
    # Add specific origins if needed for your deployment
    allowed_origins = []

if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-OpenVox-Reauth"],
    )

# Authentication middleware
app.add_middleware(AuthMiddleware, auth_backend=settings.auth_backend)

# Register API routers
app.include_router(auth_router.router)
app.include_router(dashboard.router)
app.include_router(nodes.router)
app.include_router(reports.router)
app.include_router(enc.router)
app.include_router(config_router.router)
app.include_router(performance.router)
app.include_router(deploy_router.router)
app.include_router(bolt_router.router)
app.include_router(pql_router.router)
app.include_router(cert_router.router)
app.include_router(facts_router.router)
app.include_router(execution_history_router.router)
app.include_router(installer_router.router)
app.include_router(ssl_wizard_router.router)
app.include_router(logs_router.router)
app.include_router(metrics_router.router)
app.include_router(infra_router.router)
app.include_router(maintenance_router.router)
app.include_router(provisioning_router.router)
app.include_router(backups_router.router)

# Serve React frontend static files
frontend_dist = Path(__file__).parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")

# Serve the local OpenVox package mirror at /packages/*.
#
# This is the FastAPI-side fallback for the puppetserver static-content
# mount that install.sh adds to /etc/puppetlabs/puppetserver/conf.d/.
# Most agents will hit the puppetserver mount on port 8140 (because
# that's the standard agent port, already permitted through firewalls);
# this mount on the openvox-gui port (4567 by default) lets operators
# verify the layout via the browser and gives agents a working URL even
# if the puppetserver mount hasn't been configured yet.
#
# The directory may legitimately not exist yet (first install before
# the initial sync runs), in which case we simply skip mounting and
# /packages/* falls through to the SPA 404 handler.
_pkg_repo_dir = Path(os.environ.get("OPENVOX_GUI_PKG_REPO_DIR", "/opt/openvox-pkgs"))


def _live_install_script(name: str) -> PlainTextResponse:
    """Serve install.bash / install.ps1 with today's default version.

    Agents curl /packages/install.bash (static tree). That file is
    rendered at GUI deploy time and stays on OpenVox 8 until the next
    deploy. Live-render so --version is not required for latest.
    """
    from .routers.installer import _load_install_script, _render_template

    media = "text/x-shellscript" if name.endswith(".bash") else "text/plain"
    return PlainTextResponse(
        content=_render_template(_load_install_script(name)),
        media_type=media,
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@app.get("/packages/install.bash")
async def packages_install_bash():
    return _live_install_script("install.bash")


@app.get("/packages/install.ps1")
async def packages_install_ps1():
    return _live_install_script("install.ps1")


if _pkg_repo_dir.exists():
    # Autoindex directories so install.bash can scrape pool/ for .debs.
    # Starlette html=True only serves index.html — it does not list files —
    # which made GET /packages/apt/pool/.../openvox-agent/ a 404 even when
    # the .debs were on disk. Individual files still stream as before.
    app.mount(
        "/packages",
        PackageStaticFiles(directory=str(_pkg_repo_dir), html=False),
        name="packages",
    )


@app.get("/health")
async def health_check():
    """Liveness — process is up. Do not use this as readiness."""
    return {"status": "ok", "version": __version__}


@app.get("/ready")
@app.get("/api/ready")
async def ready_check():
    """Readiness — app DB answers. 503 if the store is down."""
    from fastapi.responses import JSONResponse
    from .database import engine
    from sqlalchemy import text
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ok", "ready": True, "version": __version__}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "ready": False, "error": str(e)[:200]},
        )


def _console_identity() -> dict:
    """FQDN + primary IPv4 for the footer 'which console am I on?' marker.

    ``ipaddress`` mirrors Facter's classic fact (default outbound IPv4), not
    every interface. Falls back to gethostbyname / empty string.
    """
    import socket
    import subprocess

    hostname = ""
    try:
        hostname = socket.getfqdn() or socket.gethostname() or ""
    except OSError:
        hostname = ""

    ipaddress = ""
    # Prefer facter when present (same value ops expect).
    for cmd in (
        ["/opt/puppetlabs/bin/facter", "networking.ip"],
        ["/opt/puppetlabs/bin/facter", "ipaddress"],
        ["facter", "networking.ip"],
        ["facter", "ipaddress"],
    ):
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3,
            )
            val = (proc.stdout or "").strip()
            if proc.returncode == 0 and val and val.lower() not in ("", "nil", "null"):
                ipaddress = val.splitlines()[0].strip()
                break
        except (OSError, subprocess.TimeoutExpired):
            continue

    if not ipaddress:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("8.8.8.8", 80))
                ipaddress = s.getsockname()[0]
            finally:
                s.close()
        except OSError:
            try:
                if hostname:
                    ipaddress = socket.gethostbyname(hostname)
            except OSError:
                ipaddress = ""

    return {"hostname": hostname, "ipaddress": ipaddress}


@app.get("/api/version")
async def get_version():
    """Public endpoint: app version + this console's hostname/IP (footer marker)."""
    ident = _console_identity()
    return {
        "version": __version__,
        "hostname": ident["hostname"],
        "ipaddress": ident["ipaddress"],
    }


@app.get("/metrics")
async def prometheus_metrics():
    """
    Prometheus-style ops metrics (srsysarch1 actionable #9).

    Unauthenticated by design for scraper access (same class as /health).
    Allowed through maintenance middleware allowlist. Exposes control-plane
    signals: maintenance state, deploy-in-progress, SQLite row counts (best
    effort), package mirror last-sync age, app version info.
    """
    from fastapi.responses import PlainTextResponse
    from .utils.maintenance import get_maintenance_info, is_deploy_in_progress
    from .database import async_session
    from sqlalchemy import text

    lines: list[str] = []
    lines.append("# HELP openvox_gui_info Static labels for this GUI instance")
    lines.append("# TYPE openvox_gui_info gauge")
    ver = __version__.replace('"', "")
    lines.append(f'openvox_gui_info{{version="{ver}"}} 1')

    try:
        info = get_maintenance_info()
        maint = 1 if info.get("enabled") else 0
    except Exception:
        maint = 0
    lines.append("# HELP openvox_gui_maintenance_enabled 1 if maintenance mode is active")
    lines.append("# TYPE openvox_gui_maintenance_enabled gauge")
    lines.append(f"openvox_gui_maintenance_enabled {maint}")

    try:
        deploy_ip = 1 if is_deploy_in_progress() else 0
    except Exception:
        deploy_ip = 0
    lines.append("# HELP openvox_gui_deploy_in_progress 1 if deploy.pid is live")
    lines.append("# TYPE openvox_gui_deploy_in_progress gauge")
    lines.append(f"openvox_gui_deploy_in_progress {deploy_ip}")

    # Package mirror last-sync age (seconds); -1 if unknown
    sync_age = -1
    for candidate in (
        Path("/opt/openvox-gui/data/.last-sync"),
        Path("/opt/openvox-pkgs/.last-sync"),
        Path("/opt/openvox-gui/data/last-sync"),
    ):
        try:
            if candidate.exists():
                import time as _time
                sync_age = int(_time.time() - candidate.stat().st_mtime)
                break
        except Exception:
            pass
    lines.append("# HELP openvox_gui_package_mirror_sync_age_seconds Seconds since last package mirror sync marker")
    lines.append("# TYPE openvox_gui_package_mirror_sync_age_seconds gauge")
    lines.append(f"openvox_gui_package_mirror_sync_age_seconds {sync_age}")

    # SQLite table row counts (best effort; may be 0 on failure)
    for table in ("users", "execution_history", "enc_nodes", "enc_groups", "api_tokens"):
        count = -1
        try:
            async with async_session() as session:
                result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = int(result.scalar() or 0)
        except Exception:
            count = -1
        lines.append(f"# HELP openvox_gui_sqlite_rows_{table} Row count for {table}")
        lines.append(f"# TYPE openvox_gui_sqlite_rows_{table} gauge")
        lines.append(f"openvox_gui_sqlite_rows_{table} {count}")

    # PS health ring size if collector is running
    try:
        ring_len = len(getattr(metrics_router, "_ps_health_ring", []) or [])
    except Exception:
        ring_len = 0
    lines.append("# HELP openvox_gui_ps_health_ring_samples In-memory Puppet Server health ring buffer length")
    lines.append("# TYPE openvox_gui_ps_health_ring_samples gauge")
    lines.append(f"openvox_gui_ps_health_ring_samples {ring_len}")

    # Best-effort active CommandExecutionService jobs (process-local; not multi-worker)
    try:
        from .services.command_execution import get_active_job_count
        active_jobs = get_active_job_count()
    except Exception:
        active_jobs = 0
    lines.append("# HELP openvox_gui_active_heavy_jobs In-process CommandExecutionService jobs currently running")
    lines.append("# TYPE openvox_gui_active_heavy_jobs gauge")
    lines.append(f"openvox_gui_active_heavy_jobs {active_jobs}")

    body = "\n".join(lines) + "\n"
    return PlainTextResponse(content=body, media_type="text/plain; version=0.0.4; charset=utf-8")


@app.api_route("/{full_path:path}", methods=["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH"])
async def serve_spa(request: Request, full_path: str):
    """Serve static files from dist root, or fall back to React SPA.

    API paths that reach this handler are genuine 404s — no matching
    API route was found. Return a proper JSON 404 instead of serving
    the SPA shell (which would confuse API clients with a 200 HTML
    response for GET, or a misleading 405 for other methods).
    """
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail=f"API endpoint not found: /{full_path}")
    if request.method not in ("GET", "HEAD"):
        raise HTTPException(status_code=405, detail="Method Not Allowed")
    # Serve static files (e.g. openvox-logo.svg) directly from dist
    if full_path:
        static_file = (frontend_dist / full_path).resolve()
        # Ensure the resolved path is still within frontend_dist (prevent traversal)
        if static_file.is_file() and str(static_file).startswith(str(frontend_dist.resolve())):
            # Set cache headers based on file type
            headers = {}
            if full_path.startswith("assets/"):
                # Versioned assets can be cached for a long time
                headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                # Other static files get shorter cache
                headers["Cache-Control"] = "public, max-age=3600"
            return FileResponse(str(static_file), headers=headers)
    # Fall back to SPA index.html (no-cache so browser always gets latest chunk references)
    index_file = frontend_dist / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    return {"message": f"OpenVox GUI API is running. Frontend not built yet. Visit /api/docs for API documentation."}
