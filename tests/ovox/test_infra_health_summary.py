"""ovox infra health: CA summary counts HA standbys separately from failures."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ovox"))

from ovox.commands.infra import _ca_summary  # noqa: E402


def test_ca_summary_counts_standby():
    summary = {"ca_active": 2, "ca_standby": 2, "ca_failed": 0, "ca_healthy": 4, "ca_total": 4}
    assert _ca_summary(summary) == "ca 2 active, 2 standby, 0 failed"


def test_ca_summary_older_server():
    assert _ca_summary({"ca_healthy": 2, "ca_total": 4}) == "ca 2/4"
