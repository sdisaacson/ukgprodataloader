# tests/console/conftest.py
"""Shared seams for console tests.

Estimate backfill: finalizing a run now spawns the estimate worker (a real
subprocess that would replay UKG API calls). In tests it never spawns — every
test sees a recording no-op, and tests that care introspect the recorded
kwargs instead of waiting on a real worker.
"""

import pytest

from console import estimate


@pytest.fixture(autouse=True)
def estimate_backfill_recorder(monkeypatch):
    calls: list[dict] = []

    def _record(**kwargs):
        calls.append(kwargs)
        return estimate.EstStatus(state="estimating")

    monkeypatch.setattr(estimate, "start_estimate", _record)
    monkeypatch.setattr(estimate, "has_window_report", lambda *a, **k: False)
    return calls
