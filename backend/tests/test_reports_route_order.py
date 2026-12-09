"""Fixed-path report routes must not be shadowed by /{report_hash}."""
from __future__ import annotations

from app.routers import reports


def _index(path: str) -> int:
    paths = [getattr(r, "path", "") for r in reports.router.routes]
    return paths.index(path)


def test_fleet_health_snapshot_registered_before_hash_catch_all():
    assert _index("/api/reports/fleet-health-snapshot") < _index("/api/reports/{report_hash}")


def test_inventory_registered_before_hash_catch_all():
    assert _index("/api/reports/inventory") < _index("/api/reports/{report_hash}")
