# tests/test_dashboard_standalone.py
"""ukg_extract_pipeline_dashboard must stand alone (no ukg_pipeline dependency)."""

import re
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


def test_partner_id_header_required(monkeypatch):
    """Every request must carry partner-id: a missing PARTNER_ID is a config
    error that stops the run, never a silent header-less request."""
    import ukg_extract_pipeline_dashboard as m

    class _NoPartner:
        def __getitem__(self, key):
            if key == "PARTNER_ID":
                raise KeyError(key)
            return {"UKG_BASE_URL": "https://tenant.example.ultipro.com",
                    "UKG_API_KEY": "k", "UKG_CLIENT_ID": "c",
                    "UKG_USERNAME": "u", "UKG_PASSWORD": "p"}[key]

    monkeypatch.setattr(m.dlt, "secrets", _NoPartner())
    with pytest.raises(RuntimeError, match="PARTNER_ID"):
        m._client()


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


def test_request_hook_prints_one_line(capsys):
    """One line per response: method, path+query, status, elapsed ms — nothing else."""
    from datetime import timedelta

    import requests as rq

    from ukg_extract_pipeline_dashboard import _log_request_response

    req = rq.Request(
        method="GET",
        url="https://tenant.example.ultipro.com/payroll/v1/pay-register?payDate=2026-12-04&per_Page=500",
    ).prepare()
    resp = rq.Response()
    resp.status_code = 200
    resp.request = req
    resp.elapsed = timedelta(milliseconds=312)
    _log_request_response(resp)

    failing = rq.Response()
    failing.status_code = 429
    failing.request = req
    failing.elapsed = timedelta(milliseconds=88)
    _log_request_response(failing)

    assert capsys.readouterr().out == (
        "GET /payroll/v1/pay-register?payDate=2026-12-04&per_Page=500 -> 200 (312ms)\n"
        "GET /payroll/v1/pay-register?payDate=2026-12-04&per_Page=500 -> 429 (88ms)\n"
    )


def test_client_session_logs_every_request(monkeypatch):
    """The shared client's session carries the hook, so every stage logs."""
    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    client = _client()
    from ukg_extract_pipeline_dashboard import _log_request_response

    assert client.session.hooks["response"] == [_log_request_response]


def test_paginate_logs_one_line_per_request(monkeypatch, capsys):
    """Request-log lines must fire through dlt's paginate, not just direct calls.

    dlt's paginate attaches its own per-request response hook, and requests'
    merge_hooks lets request hooks REPLACE session hooks — so a session-level
    hook alone is silently dropped for every paginated request. The client
    must inject its hook per request, before dlt's raise-for-status handler.
    """
    from datetime import timedelta

    import requests as rq

    import ukg_extract_pipeline_dashboard as m

    class _PaginatedAdapter(rq.adapters.BaseAdapter):
        """Two pages via Link header, then stops."""

        def __init__(self):
            self.calls = 0

        def send(self, request, **kwargs):
            self.calls += 1
            resp = rq.Response()
            resp.status_code = 200
            resp.request = request
            resp.elapsed = timedelta(milliseconds=7)
            resp.headers["Content-Type"] = "application/json"
            if self.calls == 1:
                resp.headers["Link"] = (
                    '<https://tenant.example.ultipro.com/x?page=2>; rel="next"'
                )
            resp._content = b'[{"a": 1}]'
            return resp

        def close(self):
            pass

    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    client = m._client()
    adapter = _PaginatedAdapter()
    client.session.mount("https://", adapter)

    pages = list(client.paginate("x", params={"page": 1}, paginator=m.HeaderLinkPaginator()))

    assert len(pages) == 2
    assert adapter.calls == 2
    # Session.send overwrites elapsed with measured wall time, so on a local
    # fake adapter the ms value is ~0 — pin format and order, not the number
    out = capsys.readouterr().out
    assert re.fullmatch(
        r"GET /x\?page=1 -> 200 \(\d+ms\)\nGET /x\?page=2 -> 200 \(\d+ms\)\n",
        out,
    )


def test_fan_out_params_ask_for_per_page_1000(monkeypatch):
    """Per-date and per-employee GETs request PER_PAGE, never a literal."""
    import ukg_extract_pipeline_dashboard as m

    class _ParamClient:
        def __init__(self):
            self.params_seen = []

        def paginate(self, path, params=None, paginator=None):
            self.params_seen.append(dict(params))
            yield [{"employeeId": "E1"}]

    client = _ParamClient()
    monkeypatch.setattr(m, "_client", lambda: client)
    monkeypatch.setitem(m._CACHE, "pay_dates", ["2026-12-04T00:00:00.000Z"])
    monkeypatch.setitem(m._CACHE, "pay_register_ran", True)
    monkeypatch.setitem(m._CACHE, "employee_ids", {"E1"})

    list(m.pay_register())
    list(m.person_details())
    assert client.params_seen
    assert all(p["per_Page"] == m.PER_PAGE for p in client.params_seen)


def test_stage1_fetch_asks_for_per_page_1000(monkeypatch):
    """Stage-1's calendar fetch pins the literal page size (grep-gate backup)."""
    from dlt.common.pendulum import pendulum

    import ukg_extract_pipeline_dashboard as m

    class _ParamClient:
        def __init__(self):
            self.params_seen = []

        def paginate(self, path, params=None, paginator=None):
            self.params_seen.append(dict(params))
            yield [{"payGroup": "G1", "payDate": "2026-12-04T00:00:00.000Z"}]

    client = _ParamClient()
    monkeypatch.setattr(m, "_client", lambda: client)
    monkeypatch.setattr(
        m,
        "_range",
        lambda: (
            pendulum.parse("2026-11-19T00:00:00.000Z"),
            pendulum.parse("2026-12-19T23:59:59.000Z"),
        ),
    )
    # the resource writes the caches at the end; keep the module dict clean
    monkeypatch.setattr(m, "_CACHE", {})

    rows = list(m.paygroup_payperiods())
    assert rows
    assert client.params_seen
    assert all(p["per_Page"] == 1000 for p in client.params_seen)


def test_worker_count_reads_env(monkeypatch):
    import ukg_extract_pipeline_dashboard as m

    monkeypatch.delenv("UKG_EXTRACT_WORKERS", raising=False)
    assert m._worker_count() == 8
    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "3")
    assert m._worker_count() == 3
    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "junk")
    assert m._worker_count() == 8
    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "0")
    assert m._worker_count() == 1
    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "1000")
    assert m._worker_count() == 50


def test_map_concurrent_yields_in_submission_order():
    """Slow items first must still come back first: order is by input, not finish."""
    import time

    import ukg_extract_pipeline_dashboard as m

    def work(n):
        time.sleep(0.05 if n == 0 else 0.0)
        return n * 10

    assert list(m._map_concurrent(work, list(range(8)), max_workers=4)) == [
        n * 10 for n in range(8)
    ]


def test_map_concurrent_keeps_submission_bounded():
    """A slow head must not let the pool drain the whole input into memory.

    With bounded-ahead submission only ~2x workers items are ever submitted;
    submit-all starts every item while the consumer is still on the first,
    buffering finished results for the whole stage.
    """
    import time

    import ukg_extract_pipeline_dashboard as m

    started = []

    def work(n):
        started.append(n)
        time.sleep(0.3 if n == 0 else 0.0)
        return n

    gen = m._map_concurrent(work, list(range(10)), max_workers=2)
    assert next(gen) == 0
    # chunk = 2x workers = 4 submitted; nothing past the chunk starts while
    # the consumer sits on the slow head
    assert len(started) <= 4
    assert list(gen) == list(range(1, 10))
    assert len(started) == 10


def test_worker_exception_propagates_and_cancels():
    import ukg_extract_pipeline_dashboard as m

    started = []

    def work(n):
        started.append(n)
        if n == 0:
            raise RuntimeError("worker boom")
        return n

    try:
        list(m._map_concurrent(work, list(range(50)), max_workers=2))
        raised = False
    except RuntimeError as exc:
        raised = "worker boom" in str(exc)
    assert raised
    # bounded by the chunk (2x workers): work past the chunk is never submitted
    assert len(started) <= 4


def test_generator_close_cancels_queued_work():
    import time

    import ukg_extract_pipeline_dashboard as m

    started = []

    def work(n):
        started.append(n)
        time.sleep(0.02)
        return n

    gen = m._map_concurrent(work, list(range(100)), max_workers=2)
    next(gen)
    gen.close()
    # bounded by the chunk (2x workers); queued items were cancelled, not run
    assert len(started) <= 4


def test_per_date_requests_overlap(monkeypatch):
    """Two in-range dates must be in flight together (red on serial code)."""
    import threading

    import ukg_extract_pipeline_dashboard as m

    # pin the pool size so an ambient UKG_EXTRACT_WORKERS=1 can't serialise
    # this test into a guaranteed barrier timeout
    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "2")
    barrier = threading.Barrier(2, timeout=5)

    class _BlockingClient:
        def paginate(self, path, params=None, paginator=None):
            barrier.wait()  # releases only when two dates are in flight
            yield [{"employeeId": "E1"}]

    monkeypatch.setattr(m, "_client", lambda: _BlockingClient())
    monkeypatch.setitem(
        m._CACHE, "pay_dates",
        ["2026-12-04T00:00:00.000Z", "2026-12-11T00:00:00.000Z"],
    )
    assert len(list(m.pay_register())) == 2


def test_per_date_rows_yield_in_date_order(monkeypatch):
    """Rows stream grouped by input date order, not completion order."""
    import ukg_extract_pipeline_dashboard as m

    class _PageClient:
        def __init__(self):
            self.calls = []

        def paginate(self, path, params=None, paginator=None):
            self.calls.append(params["payDate"])
            yield [{"payDate": params["payDate"], "n": 1}]

    client = _PageClient()
    monkeypatch.setattr(m, "_client", lambda: client)
    dates = ["2026-12-04T00:00:00.000Z", "2026-12-11T00:00:00.000Z"]
    monkeypatch.setitem(m._CACHE, "pay_dates", dates)

    rows = list(m.pay_register())
    assert [r["payDate"] for r in rows] == dates
    # request-start order is racy across pool threads; only coverage is pinned
    assert sorted(client.calls) == sorted(dates)


def test_one_date_failing_propagates(monkeypatch):
    """A failing date's error escapes the fan-out un-swallowed.

    Targets `_per_pay_date` directly: dlt's resource wrapper re-raises
    everything raised inside a resource as ResourceExtractionError, so
    iterating pay_register() could never surface the bare RuntimeError
    this pin asserts on.
    """
    import ukg_extract_pipeline_dashboard as m

    class _BoomClient:
        def paginate(self, path, params=None, paginator=None):
            if params["payDate"].startswith("2026-12-11"):
                raise RuntimeError("register 500")
            yield [{"employeeId": "E1"}]

    monkeypatch.setattr(m, "_client", lambda: _BoomClient())
    monkeypatch.setitem(
        m._CACHE, "pay_dates",
        ["2026-12-04T00:00:00.000Z", "2026-12-11T00:00:00.000Z"],
    )
    try:
        list(m._per_pay_date("payroll/v1/pay-register"))
        raised = False
    except RuntimeError as exc:
        raised = "register 500" in str(exc)
    assert raised
