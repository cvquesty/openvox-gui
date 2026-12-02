"""GET /api/insights/compliance must keep census lists when trends exist.

Trend rows store compliant as an int. Assigning that int back onto the
census list made len(compliant) raise TypeError once reports were present.
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

from app.routers import metrics as metrics_mod
from app.services.puppetdb import puppetdb_service

NODES = [
    {
        "certname": "web01.example.com",
        "latest_report_status": "unchanged",
        "pdb_latest_report_status": "unchanged",
        "latest_report_corrective_change": False,
        "report_environment": "production",
        "report_timestamp": "2026-12-02T12:00:00Z",
    },
    {
        "certname": "db01.example.com",
        "latest_report_status": "changed",
        "pdb_latest_report_status": "changed",
        "latest_report_corrective_change": True,
        "report_environment": "production",
        "report_timestamp": "2026-12-02T12:00:00Z",
    },
]

REPORTS = [
    {
        "certname": "web01.example.com",
        "status": "unchanged",
        "noop": False,
        "corrective_change": False,
        "receive_time": "2026-12-02T12:00:00.000Z",
    },
]


def test_compliance_census_stays_a_list_when_trends_have_counts(monkeypatch):
    metrics_mod._cache.clear()
    metrics_mod._cache_ts.clear()
    monkeypatch.setattr(puppetdb_service, "get_live_nodes", AsyncMock(return_value=list(NODES)))
    monkeypatch.setattr(puppetdb_service, "get_nodes", AsyncMock(return_value=list(NODES)))
    monkeypatch.setattr(puppetdb_service, "get_reports_lean", AsyncMock(return_value=list(REPORTS)))
    try:
        result = asyncio.run(
            metrics_mod.get_compliance(
                hours=24,
                scope="all",
                location=None,
                certname_re=None,
                certnames=None,
                _user="tester",
            )
        )
    finally:
        metrics_mod._cache.clear()
        metrics_mod._cache_ts.clear()

    assert result["total"] == 2
    assert result["compliant"] == 1
    assert result["drifted"] == 1
    assert isinstance(result["nodes"]["compliant"], list)
    assert isinstance(result["nodes"]["drifted"], list)
    assert result["nodes"]["compliant"][0]["certname"] == "web01.example.com"
    assert result["nodes"]["drifted"][0]["certname"] == "db01.example.com"
    assert result["trend"]
    assert all(isinstance(row["compliant"], int) for row in result["trend"])
    assert result["trend"][-1]["compliant"] == 1
    assert result["trend"][-1]["drifted"] == 1
