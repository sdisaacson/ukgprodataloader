# tests/console/test_estimate_worker.py
"""Unit tests for the estimate worker's pagination math (no HTTP)."""
import json
import threading

import pendulum

from console import estimate_worker
from console.estimate_worker import (
    binary_search_last_page,
    build_report,
    last_page_from_links,
    total_from_last_page,
)


def link_for(page: int) -> dict:
    return {"last": {"url": f"https://x/payroll?per_Page=1000&page={page}&foo=bar"}}


def test_last_page_from_links_parses_page_param():
    assert last_page_from_links(link_for(7)) == 7


def test_last_page_from_links_absent_returns_none():
    assert last_page_from_links({}) is None                      # no rel=last
    assert last_page_from_links({"last": {"url": "https://x"}}) is None  # no page param
    assert last_page_from_links({"last": {"url": "https://x?page=abc"}}) is None


def test_total_from_last_page():
    assert total_from_last_page(312, 9) == 8 * 1000 + 312
    assert total_from_last_page(1000, 2) == 2000


def test_binary_search_short_single_page():
    fetch = make_pages([120])           # one partial page
    assert binary_search_last_page(fetch) == (1, 120)
    assert fetch.calls == [1]


def test_binary_search_partial_last():
    fetch = make_pages([1000, 1000, 120])
    assert binary_search_last_page(fetch) == (3, 120)


def test_binary_search_exact_multiple():
    fetch = make_pages([1000, 1000, 1000, 1000, 0])
    assert binary_search_last_page(fetch) == (4, 1000)


def test_binary_search_empty():
    fetch = make_pages([0])
    assert binary_search_last_page(fetch) == (0, 0)
    assert fetch.calls == [1]


def test_binary_search_deep_is_log_requests():
    fetch = make_pages([1000] * 500 + [0])   # 500 full pages
    pages, rows = binary_search_last_page(fetch)
    assert (pages, rows) == (500, 1000)
    assert len(fetch.calls) <= 21           # ~2·log2(500)+1, not 501


def make_pages(sizes: list[int]):
    """fetch_page(n) -> rows list of sizes[n-1]; records call order.

    Pages past the fixture read as empty, like a real endpoint past the end.
    """
    state = {"calls": []}

    def fetch(page: int) -> list:
        state["calls"].append(page)
        return [object()] * (sizes[page - 1] if page - 1 < len(sizes) else 0)

    fetch.calls = state["calls"]
    return fetch


# ---------------------------------------------------------------------------
# build_report: staged API walks over a duck-typed CountingClient
# ---------------------------------------------------------------------------


class FakeResponse:
    def __init__(self, payload, links=None):
        self._payload, self.links = payload, links or {}

    def json(self):
        return self._payload


class FakeClient:
    """Duck-typed CountingClient: canned link-pages, POST pages, GET responses."""

    def __init__(self):
        self.count = 0
        self._lock = threading.Lock()
        self.link_pages = {}  # (path, tuple(sorted(params.items()))) -> [page, ...]
        self.post_fn = lambda group, page: []  # (pay_group, page) -> rows
        self.get_fn = lambda path, params: FakeResponse([])  # -> FakeResponse

    def _bump(self):
        with self._lock:
            self.count += 1

    def paginate(self, path, params=None, paginator=None):
        key = (path, tuple(sorted((params or {}).items())))
        for page in self.link_pages.get(key, []):  # absent key: no pages
            self._bump()  # per page, matching CountingClient's contract
            yield page

    def post(self, path, json=None):
        self._bump()
        return FakeResponse(self.post_fn(json["payGroup"], json["page"]))

    def get(self, path, params=None):
        self._bump()
        return self.get_fn(path, params)


CAL_KEY = ("payroll/v1/paygroup-payperiods", (("page", 1), ("per_Page", 1000)))
START = pendulum.parse("2026-11-19T00:00:00.000Z")
END = pendulum.parse("2026-12-19T23:59:59.000Z")


def test_build_report_counts_everything():
    c = FakeClient()
    cal_rows = ([{"payGroup": "ALPHA", "payDate": "2026-12-01T00:00:00.000Z"},
                 {"payGroup": "BETA",  "payDate": "2026-01-15T00:00:00.000Z"},   # out of range
                 {"payGroup": "GAMMA", "payDate": "2026-12-15T00:00:00.000Z"}]
                + [{"payGroup": "ALPHA", "payDate": "2026-05-01T00:00:00.000Z"}])  # out of range
    c.link_pages[CAL_KEY] = [cal_rows]
    dates = ["2026-12-01T00:00:00.000Z", "2026-12-15T00:00:00.000Z"]  # in-range dates
    c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", dates[0]), ("per_Page", 1000)))] = [
        [{"employeeId": "E1"}, {"employeeId": "E2"}]]
    c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", dates[1]), ("per_Page", 1000)))] = [
        [{"employeeId": "E2"}, {"employeeId": "E3"}]]
    def post_fn(group, page):
        if group != "ALPHA":
            return []  # BETA/GAMMA have no statements in range
        return ([{"row": i} for i in range(1000)] if page <= 3
                else ([{"row": 0}] * 120 if page == 4 else []))

    c.post_fn = post_fn

    # deductions: d1 has rel=last -> page 2 (37 rows; page 1 is full per the
    # header math); d2 single page (last == page 1)
    def get_fn(path, params):
        if params["payDate"] == dates[0]:
            if params.get("page", 1) == 1:
                return FakeResponse([{"d": i} for i in range(1000)],
                                    links={"last": {"url": "https://x?per_Page=1000&page=2"}})
            return FakeResponse([{"d": i} for i in range(37)])
        return FakeResponse([{"d": i} for i in range(88)],
                            links={"last": {"url": "https://x?per_Page=1000&page=1"}})

    c.get_fn = get_fn

    report = build_report(c, START, END)

    assert report["api_requests"] == 11  # 1 cal + 5 stmt posts + 2 register + 3 deductions
    assert report["calendar"] == {"rows_total": 4, "pages": 1, "in_range_pay_dates": 2,
                                  "in_range_pay_groups": ["ALPHA", "GAMMA"],
                                  "all_pay_groups": ["ALPHA", "BETA", "GAMMA"]}
    assert report["pay_statements"]["groups"] == [{"pay_group": "ALPHA", "rows": 3120, "pages": 4}]
    assert report["pay_statements"]["empty_groups"] == ["BETA", "GAMMA"]
    assert report["pay_statements"]["rows_total"] == 3120
    assert report["pay_register"] == {"rows": 4, "pages": 2, "unique_employees": 3}
    assert report["payroll_deductions"] == {"rows": 1000 + 37 + 88}  # d1: full page 1 + 37 on last; d2: 88
    assert report["employee_files"] == {"minimum_rows": 3, "files": [
        "employee_employment_details", "employee_job_history_details",
        "employee_compensation_details", "person_details",
        "employee_demographic_details", "employee_education"]}
    assert report["start"] == "2026-11-19T00:00:00.000Z"
    assert report["end"] == "2026-12-19T23:59:59.000Z"
    assert report["generated_at"]


def test_deductions_without_last_link_walks():
    c = FakeClient()
    d = "2026-12-01T00:00:00.000Z"
    c.link_pages[CAL_KEY] = [[{"payGroup": "ALPHA", "payDate": d}]]
    c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [
        [{"employeeId": "E1"}]]
    # deductions page 1 carries no rel=last -> walk fallback, 2 pages (1000 + 20)
    c.get_fn = lambda path, params: FakeResponse([], links={})
    c.link_pages[("payroll/v1/payroll-deductions-history", (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [
        [{"x": i} for i in range(1000)], [{"x": i} for i in range(20)]]

    report = build_report(c, START, END)

    assert report["payroll_deductions"] == {"rows": 1020}
    assert report["api_requests"] == 6  # 1 cal + 1 stmt probe (ALPHA empty) + 1 register + 1 ded GET + 2 ded walk


def test_no_in_range_dates_yields_zeroes():
    c = FakeClient()
    c.link_pages[CAL_KEY] = [[{"payGroup": "ZULU", "payDate": "2025-01-01T00:00:00.000Z"}]]

    report = build_report(c, START, END)

    assert report["calendar"]["in_range_pay_dates"] == 0
    assert report["pay_register"] == {"rows": 0, "pages": 0, "unique_employees": 0}
    assert report["payroll_deductions"] == {"rows": 0}
    assert report["employee_files"]["minimum_rows"] == 0
    # a run still queries every calendar group; ZULU comes back empty
    assert report["pay_statements"]["empty_groups"] == ["ZULU"]
    assert report["api_requests"] == 2  # 1 cal + 1 stmt probe


def test_employee_id_deduped_across_dates():
    c = FakeClient()
    d1, d2 = "2026-12-01T00:00:00.000Z", "2026-12-15T00:00:00.000Z"
    c.link_pages[CAL_KEY] = [[{"payGroup": "ALPHA", "payDate": d1},
                              {"payGroup": "ALPHA", "payDate": d2}]]
    for d in (d1, d2):
        c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [
            [{"employeeId": "E9"}]]
        c.link_pages[("payroll/v1/payroll-deductions-history", (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [
            []]
    c.get_fn = lambda path, params: FakeResponse([], links={})  # no rel=last -> walk (empty)

    report = build_report(c, START, END)

    assert report["pay_register"]["unique_employees"] == 1
    assert report["employee_files"]["minimum_rows"] == 1


def test_main_writes_report_atomically(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake_range = lambda: (pendulum.parse("2026-11-19T00:00:00.000Z"),
                          pendulum.parse("2026-12-19T23:59:59.000Z"))
    monkeypatch.setattr("ukg_extract_pipeline_dashboard._range", fake_range)
    monkeypatch.setattr("ukg_extract_pipeline_dashboard._client", lambda: object())
    monkeypatch.setattr(estimate_worker, "build_report",
                        lambda client, start, end: {"api_requests": 5, "marker": True})

    assert estimate_worker.main() == 0

    report = json.loads((tmp_path / "estimate.json").read_text())
    assert report == {"api_requests": 5, "marker": True,
                      "start_date": "2026-11-19", "end_date": "2026-12-19"}
    assert not list(tmp_path.glob("estimate.json.tmp"))


def test_statement_walks_overlap(monkeypatch):
    """Two groups must be posted concurrently (red on serial code)."""
    import threading

    monkeypatch.setenv("UKG_EXTRACT_WORKERS", "2")
    barrier = threading.Barrier(2, timeout=5)
    c = FakeClient()
    d = "2026-12-01T00:00:00.000Z"
    c.link_pages[CAL_KEY] = [[{"payGroup": "ALPHA", "payDate": d},
                              {"payGroup": "BETA", "payDate": d}]]

    def post_fn(group, page):
        if page == 1:
            barrier.wait()  # releases only when both groups post at once
            return [{"row": 1}]
        return []

    c.post_fn = post_fn
    report = build_report(c, START, END)
    assert sorted(g["pay_group"] for g in report["pay_statements"]["groups"]) == [
        "ALPHA", "BETA"
    ]


def test_api_requests_exact_under_concurrency():
    """Concurrent walks must not lose a single request count (hand-counted)."""
    c = FakeClient()
    d = "2026-12-01T00:00:00.000Z"
    c.link_pages[CAL_KEY] = [[{"payGroup": "ALPHA", "payDate": d},
                              {"payGroup": "BETA", "payDate": d}]]
    c.post_fn = lambda g, p: ([{"row": i} for i in range(100)] if p == 1 else [])
    c.link_pages[("payroll/v1/pay-register",
                  (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [
        [{"employeeId": "E1"}]]
    c.get_fn = lambda path, params: FakeResponse([], links={})
    # deductions: no rel=last -> one walked empty page
    c.link_pages[("payroll/v1/payroll-deductions-history",
                  (("page", 1), ("payDate", d), ("per_Page", 1000)))] = [[]]

    report = build_report(c, START, END)

    # 1 cal + 2 stmt posts (100 rows < page: search stops at memoized p1)
    # + 1 register + 1 deduction GET + 1 deduction walk page
    assert report["api_requests"] == 6
    assert report["pay_statements"]["rows_total"] == 200


def test_main_stamps_report_with_window(tmp_path, monkeypatch):
    """estimate.json records the window the estimate assumed, so a run can
    tell whether the totals apply to its own Start/Stop dates."""
    monkeypatch.chdir(tmp_path)
    import json

    import console.estimate_worker as worker
    import ukg_extract_pipeline_dashboard as dash
    from dlt.common.pendulum import pendulum

    monkeypatch.setattr(dash, "_range",
                        lambda: (pendulum.parse("2026-12-01T00:00:00.000Z"),
                                 pendulum.parse("2026-12-15T23:59:59.000Z")))
    monkeypatch.setattr(dash, "_client", lambda: None)
    monkeypatch.setattr(worker, "CountingClient", lambda client: client)
    monkeypatch.setattr(worker, "build_report",
                        lambda client, start, end: {"api_requests": 0})
    assert worker.main() == 0
    report = json.loads((tmp_path / "estimate.json").read_text())
    assert report["start_date"] == "2026-12-01"
    assert report["end_date"] == "2026-12-15"
