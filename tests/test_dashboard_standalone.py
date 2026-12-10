# tests/test_dashboard_standalone.py
"""ukg_extract_pipeline_dashboard must stand alone (no ukg_pipeline dependency)."""

import subprocess
import sys
from pathlib import Path

import pytest

from ukg_extract_pipeline_dashboard import _client

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_import_does_not_pull_ukg_pipeline():
    """Clean-room import: the dashboard module must not import ukg_pipeline."""
    code = (
        "import sys, ukg_extract_pipeline_dashboard; "
        "assert 'ukg_pipeline' not in sys.modules, "
        "'dashboard still imports ukg_pipeline'"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_env_base_url_wins(monkeypatch):
    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    assert "tenant.example.ultipro.com" in str(_client().base_url)


def test_missing_base_url_raises(monkeypatch):
    """No default tenant: _client() must demand UKG_BASE_URL."""
    import ukg_extract_pipeline_dashboard as m

    monkeypatch.setattr(m, "_secret_or_none", lambda key: None)
    with pytest.raises(RuntimeError, match="UKG_BASE_URL"):
        m._client()


def test_partner_id_header_sent(monkeypatch):
    """PARTNER_ID secret rides along as the partner-id tracking header."""
    monkeypatch.setenv("PARTNER_ID", "track-123")
    assert _client().headers["partner-id"] == "track-123"


def test_partner_id_header_absent_when_unset(monkeypatch):
    """Missing PARTNER_ID must not break requests (tracking-only header)."""
    import ukg_extract_pipeline_dashboard as m

    real = m._secret_or_none
    monkeypatch.setattr(
        m, "_secret_or_none", lambda key: None if key == "PARTNER_ID" else real(key)
    )
    assert "partner-id" not in _client().headers


def test_console_config_targets_canonical_pipeline():
    """console.config.PIPELINE_SCRIPT must name the dashboard module."""
    from console.config import PIPELINE_SCRIPT

    assert PIPELINE_SCRIPT.name == "ukg_extract_pipeline_dashboard.py"


def test_console_runner_default_targets_canonical_pipeline():
    """runner.py's inline default command must launch the dashboard module."""
    import inspect
    import re

    import console.runner as runner_mod

    match = re.search(r'repo_root / "([^"]+\.py)"', inspect.getsource(runner_mod))
    assert match, "runner default command not found"
    assert match.group(1) == "ukg_extract_pipeline_dashboard.py"
