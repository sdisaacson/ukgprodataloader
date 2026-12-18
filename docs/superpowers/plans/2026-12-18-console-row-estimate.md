# Console Row-Estimate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An "Estimate rows" button on the tenant page that runs a read-only UKG API walk for the form's date range and a report page showing expected row counts per extract file.

**Architecture:** Two new modules mirroring the existing run machinery: `console/estimate.py` is the console-side job lifecycle (spawn subprocess, status file, guards — a stripped-down `runner.py`), and `console/estimate_worker.py` is the subprocess entry that imports the canonical pipeline module for endpoints/auth and walks the API with Link-header totals, last-page binary search, and full walks only where employee IDs force them. Routes and templates follow the existing redirect-after-post + `?error=` conventions.

**Tech Stack:** FastAPI + Jinja2 (existing console), dlt `RESTClient` + `HeaderLinkPaginator` (via the pipeline module), pytest + `fastapi.testclient` (existing test setup).

**Spec:** `docs/superpowers/specs/2026-12-18-console-row-estimate-design.md`

## Global Constraints

- `per_Page` is 500 on every request, matching the pipeline (`DEFAULT_PER_PAGE = 500` in the worker).
- Endpoint paths, auth, pagination semantics, and range handling come ONLY from `ukg_extract_pipeline_dashboard` imports (`_client`, `_range`, `_in_range`, `UKG_DATE_FMT`, `JsonBodyPagePaginator`) — never re-declared.
- New code never reads `*.secrets.toml`; tenant credentials resolve via `DLT_HOME=<tenant dir>` + `dlt.secrets`, exactly as `runner.start_run` does.
- The estimate writes only `estimate.json`, `estimate.status`, `estimate.log` in the tenant dir. It never writes extract files and never calls `regenerate_config`.
- Date handling is identical to a run: `runner._date_env(start_date, end_date)` (both → env; neither → last-30-UTC-days; one → `{}`, ValueError on malformed) and validation happens before any state change.
- States of `estimate.status`: `idle → estimating → done | failed`. Timestamps are UTC ISO strings. `reason` values: `app-restarted`.
- POSTs follow redirect-after-post with `?error=<reason>`; reasons: `already-estimating`, `run-active` (estimate refused), `estimate-active` (run refused), `invalid dates`.
- No new dependencies. Tests run with `uv run pytest tests/console/... -v`; all test files go in `tests/console/`. Run every command from the repo root.
- Commit messages match repo style (`feat:`, `test:`, `docs:`) and end with `Co-Authored-By: Claude Code <noreply@anthropic.com>`.

## Review Focus

1. **UKG omits `rel="last"` on a deductions page** — expect an exact walk fallback, not a crash or a wrong total. Pinned in Task 1 (`test_last_page_from_links_absent_returns_none`) and Task 2 (`test_deductions_without_last_link_walks`).
2. **Pay-statement total is an exact multiple of 500** — expect the exact total (e.g. 1,000 rows / 2 pages), achieved by the binary search's probe past the end. Pinned in Task 1 (`test_binary_search_exact_multiple`).
3. **Range holds zero in-range pay dates** — expect zeros for register/deductions and `minimum_rows: 0` for employee files, with a complete report and no error page. Pinned in Task 2 (`test_no_in_range_dates_yields_zeroes`).
4. **Console restarts mid-estimate** — expect the stale `estimating` marker with a dead pid to finalize as `failed`/`app-restarted` on next read, so the report page can't spin forever. Pinned in Task 4 (`test_stale_estimating_finalizes_failed`).
5. **The new pages must never echo credentials** — expect no secret value anywhere on the estimate pages. Pinned in Task 5 (`test_estimate_pages_never_contain_secrets`).

---

### Task 1: Worker pagination math (pure helpers)

**Files:**
- Create: `console/estimate_worker.py`
- Test: `tests/console/test_estimate_worker.py`

**Interfaces:**
- Consumes: nothing yet (new module, stdlib only).
- Produces (used by Tasks 2–3):
  - `DEFAULT_PER_PAGE: int = 500`
  - `last_page_from_links(links: dict) -> int | None` — `links` is a requests-style parsed Link dict (`{"last": {"url": "…?page=7"}}`); returns the `page` query param of the `last` entry as int, or `None` when absent/malformed/unparsable.
  - `total_from_last_page(rows_on_last: int, last_page: int, per_page: int = DEFAULT_PER_PAGE) -> int` — `(last_page - 1) * per_page + rows_on_last`.
  - `binary_search_last_page(fetch_page: Callable[[int], list], per_page: int = DEFAULT_PER_PAGE) -> tuple[int, int]` — returns `(pages, rows_on_last)`; `fetch_page(n)` returns the row list for page n (counted externally by the caller's closure). Pages 1..pages-1 are full (`== per_page`), page `pages` is partial-or-full, everything past it is empty.

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_estimate_worker.py
"""Unit tests for the estimate worker's pagination math (no HTTP)."""
from urllib.parse import quote

from console.estimate_worker import (
    binary_search_last_page,
    last_page_from_links,
    total_from_last_page,
)


def link_for(page: int) -> dict:
    return {"last": {"url": f"https://x/payroll?per_Page=500&page={page}&foo=bar"}}


def test_last_page_from_links_parses_page_param():
    assert last_page_from_links(link_for(7)) == 7


def test_last_page_from_links_absent_returns_none():
    assert last_page_from_links({}) is None                      # no rel=last
    assert last_page_from_links({"last": {"url": "https://x"}}) is None  # no page param
    assert last_page_from_links({"last": {"url": "https://x?page=abc"}}) is None


def test_total_from_last_page():
    assert total_from_last_page(312, 9) == 8 * 500 + 312
    assert total_from_last_page(500, 2) == 1000


def test_binary_search_short_single_page():
    fetch = make_pages([120])           # one partial page
    assert binary_search_last_page(fetch) == (1, 120)
    assert fetch.calls == [1]


def test_binary_search_partial_last():
    fetch = make_pages([500, 500, 120])
    assert binary_search_last_page(fetch) == (3, 120)


def test_binary_search_exact_multiple():
    fetch = make_pages([500, 500, 500, 500, 0])
    assert binary_search_last_page(fetch) == (4, 500)


def test_binary_search_empty():
    fetch = make_pages([0])
    assert binary_search_last_page(fetch) == (0, 0)
    assert fetch.calls == [1]


def test_binary_search_deep_is_log_requests():
    fetch = make_pages([500] * 500 + [0])   # 500 full pages
    pages, rows = binary_search_last_page(fetch)
    assert (pages, rows) == (500, 500)
    assert len(fetch.calls) <= 21           # ~2·log2(500)+1, not 501


def make_pages(sizes: list[int]):
    """fetch_page(n) -> rows list of sizes[n-1]; records call order."""
    state = {"calls": []}

    def fetch(page: int) -> list:
        state["calls"].append(page)
        return [object()] * sizes[page - 1]

    fetch.calls = state["calls"]
    return fetch
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_estimate_worker.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'console.estimate_worker'`

- [ ] **Step 3: Implement the helpers in `console/estimate_worker.py`**

Module docstring: """Row-estimate worker: read-only UKG API walk → estimate.json. Spawned by console/estimate.py; run via `python -m console.estimate_worker` with cwd + DLT_HOME = tenant dir."""

`last_page_from_links`: read `links.get("last", {}).get("url")`; `urllib.parse.parse_qs(urlparse(url).query).get("page")`; `int(...)` — any absence/ValueError → `None`.

`binary_search_last_page` — the one non-obvious algorithm; predicate is monotone (full → partial-or-empty):

```python
first = fetch_page(1)
if not first:
    return 0, 0
if len(first) < per_page:
    return 1, len(first)
lo, hi = 1, 2                     # lo is full
probe = fetch_page(hi)
while len(probe) == per_page:     # exponential doubling
    lo, hi = hi, hi * 2
    probe = fetch_page(hi)
if probe:                         # partial non-empty page IS the last page
    return hi, len(probe)
while hi - lo > 1:                # hi is empty; bisect for last full page
    mid = (lo + hi) // 2
    rows = fetch_page(mid)
    if not rows:
        hi = mid
    elif len(rows) < per_page:
        return mid, len(rows)     # partial page found during bisection
    else:
        lo = mid
return lo, per_page
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_estimate_worker.py -v`
Expected: PASS (9 tests)

- [ ] **Step 5: Commit**

```bash
git add console/estimate_worker.py tests/console/test_estimate_worker.py
git commit -m "feat: estimate worker pagination math (Link totals + last-page binary search)

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: Worker report build (`build_report`)

**Files:**
- Modify: `console/estimate_worker.py`
- Test: `tests/console/test_estimate_worker.py` (extend)

**Interfaces:**
- Consumes: Task 1 helpers; dlt's `HeaderLinkPaginator` (`from dlt.sources.helpers.rest_client.paginators import HeaderLinkPaginator`).
- Produces:
  - `class CountingClient` — wraps a dlt `RESTClient`, exposes `paginate(path, params=None, paginator=None)` (yields page lists, +1 per page), `get(path, params=None)` → response with `.links`/`.json()` (+1), `post(path, json=None)` → response with `.json()` (+1), and `count: int`. Tests duck-type this surface with fakes.
  - `build_report(client, start, end) -> dict` — `start`/`end` are pendulum datetimes; returns the report dict (shape below, exact key names pinned — Tasks 3 and 5 read them).

Report dict shape (pinned):

```python
{
    "generated_at": "<UTC ISO>",
    "start": "<UKG_DATE_FMT>", "end": "<UKG_DATE_FMT>",
    "api_requests": int,
    "calendar": {"rows_total": int, "pages": int,
                 "in_range_pay_dates": int,
                 "in_range_pay_groups": [str],   # sorted, distinct payGroup over in-range rows
                 "all_pay_groups": [str]},       # sorted, distinct payGroup over ALL rows (what a run fans out on)
    "pay_statements": {"groups": [{"pay_group": str, "rows": int, "pages": int}],  # only groups with rows
                       "empty_groups": [str], "rows_total": int},
    "pay_register": {"rows": int, "pages": int, "unique_employees": int},
    "payroll_deductions": {"rows": int},
    "employee_files": {"minimum_rows": int,
                       "files": ["employee_employment_details", "employee_job_history_details",
                                  "employee_compensation_details", "person_details"]},
}
```

Stage methods (exact endpoints/params, mirroring the pipeline):
1. Calendar: `client.paginate("payroll/v1/paygroup-payperiods", params={"per_Page": 500, "page": 1}, paginator=HeaderLinkPaginator())` — count pages/rows; `payGroup`/`payDate` aggregation with `_in_range` (import from `ukg_extract_pipeline_dashboard`).
2. Pay statements: for each group in `all_pay_groups` — `client.post("payroll/v1/companies/pay-statements", json={"startDate": start.strftime(UKG_DATE_FMT), "endDate": end.strftime(UKG_DATE_FMT), "payGroup": g, "page": 1, "per_Page": 500, "pagesCount": 1})`, then `binary_search_last_page` with a `fetch_page` closure that re-POSTs with `"page": n`. The closure **memoizes page 1** from the initial POST so the binary search's internal `fetch_page(1)` costs no extra request; a group whose page 1 is empty short-circuits straight to `empty_groups` without calling the binary search.
3. Pay register: per in-range pay date — `client.paginate("payroll/v1/pay-register", params={"payDate": d, "per_Page": 500, "page": 1}, paginator=HeaderLinkPaginator())`; count rows/pages, collect `employeeId` into a set.
4. Deductions: per in-range pay date — `client.get("payroll/v1/payroll-deductions-history", {"payDate": d, "per_Page": 500, "page": 1})`; `last_page_from_links` → `None` means walk fallback via paginate (exact); `last == 1` means page 1's own row count (no refetch); otherwise GET the last page and apply `total_from_last_page`.
5. Employee files: no requests; `minimum_rows = len(unique_employees)`.

`build_report` prints one line per stage (`estimate: calendar N pages, N rows…` etc., `flush=True`) — these land in `estimate.log` for post-mortems.

- [ ] **Step 1: Write the failing tests** (append to `tests/console/test_estimate_worker.py`)

```python
class FakeResponse:
    def __init__(self, payload, links=None):
        self._payload, self.links = payload, links or {}
    def json(self):
        return self._payload


class FakeClient:
    """Duck-typed CountingClient: canned link-pages, POST pages, GET responses."""
    def __init__(self):
        self.count = 0
        self.link_pages = {}   # (path, tuple(sorted(params.items()))) -> [page, ...]
        self.post_fn = lambda group, page: []   # (pay_group, page) -> rows
        self.get_fn = lambda path, params: FakeResponse([])  # -> FakeResponse
    def paginate(self, path, params=None, paginator=None):
        self.count += 1
        key = (path, tuple(sorted((params or {}).items())))
        yield from self.link_pages[key]
    def post(self, path, json=None):
        self.count += 1
        return FakeResponse(self.post_fn(json["payGroup"], json["page"]))
    def get(self, path, params=None):
        self.count += 1
        return self.get_fn(path, params)


def test_build_report_counts_everything():
    start = pendulum.parse("2026-11-19T00:00:00.000Z")
    end = pendulum.parse("2026-12-19T23:59:59.000Z")
    c = FakeClient()
    cal_rows = ([{"payGroup": "ALPHA", "payDate": "2026-12-01T00:00:00.000Z"},
                 {"payGroup": "BETA",  "payDate": "2026-01-15T00:00:00.000Z"},   # out of range
                 {"payGroup": "GAMMA", "payDate": "2026-12-15T00:00:00.000Z"}]
                + [{"payGroup": "ALPHA", "payDate": "2026-05-01T00:00:00.000Z"}])  # out of range
    c.link_pages[("payroll/v1/paygroup-payperiods",
                  (("page", 1), ("per_Page", 500)))] = [cal_rows]           # 1 page (not 500/page-sized; fine)
    dates = ["2026-12-01T00:00:00.000Z", "2026-12-15T00:00:00.000Z"]        # in-range dates
    c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", dates[0]), ("per_Page", 500)))] = [
        [{"employeeId": "E1"}, {"employeeId": "E2"}]]
    c.link_pages[("payroll/v1/pay-register", (("page", 1), ("payDate", dates[1]), ("per_Page", 500)))] = [
        [{"employeeId": "E2"}, {"employeeId": "E3"}]]
    c.post_fn = lambda group, page: ([{"row": i} for i in range(500)] if page <= 3
                                     else ([{"row": 0}] * 120 if page == 4 else []))
    # deductions: d1 has rel=last -> page 2 (37 rows); d2 single page (last == page 1)
    def get_fn(path, params):
        if params["payDate"] == dates[0]:
            if params.get("page", 1) == 1:
                return FakeResponse([], links={"last": {"url": "https://x?per_Page=500&page=2"}})
            return FakeResponse([{"d": i} for i in range(37)])
        return FakeResponse([{"d": i} for i in range(88)],
                            links={"last": {"url": "https://x?per_Page=500&page=1"}})
    c.get_fn = get_fn

    report = build_report(c, start, end)

    assert report["api_requests"] == 11            # 1 cal + 5 stmt posts + 2 register + 3 deductions
    assert report["calendar"] == {"rows_total": 4, "pages": 1, "in_range_pay_dates": 2,
                                  "in_range_pay_groups": ["ALPHA", "GAMMA"],
                                  "all_pay_groups": ["ALPHA", "BETA", "GAMMA"]}
    assert report["pay_statements"]["groups"] == [{"pay_group": "ALPHA", "rows": 1620, "pages": 4}]
    assert report["pay_statements"]["empty_groups"] == ["BETA", "GAMMA"]
    assert report["pay_statements"]["rows_total"] == 1620
    assert report["pay_register"] == {"rows": 4, "pages": 2, "unique_employees": 3}
    assert report["payroll_deductions"] == {"rows": 37 + 88}
    assert report["employee_files"] == {"minimum_rows": 3, "files": [
        "employee_employment_details", "employee_job_history_details",
        "employee_compensation_details", "person_details"]}
    assert report["start"] == "2026-11-19T00:00:00.000Z"
    assert report["generated_at"]
```

Compute `api_requests` by hand and pin the exact integer (calendar paginate 1; statements ALPHA 3 POSTs — pages 1, 2, 4 — + BETA 1 + GAMMA 1; register 2; deductions d1 2 GETs + d2 1 GET = 11).

Also add:

```python
def test_deductions_without_last_link_walks():
    # d with no rel=last: fallback paginate of 2 pages (2 requests), exact rows 500+20
    ...

def test_no_in_range_dates_yields_zeroes():
    # calendar only out-of-range rows: register/deductions loops never run,
    # pay_register {"rows": 0, "pages": 0, "unique_employees": 0},
    # payroll_deductions {"rows": 0}, employee_files minimum_rows 0
    ...

def test_employee_id_deduped_across_dates():
    # same employeeId on two dates -> unique_employees counts it once (covered above; keep as explicit pin)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_estimate_worker.py -v`
Expected: FAIL — `ImportError: cannot import name 'build_report'`

- [ ] **Step 3: Implement `CountingClient` and `build_report` in `console/estimate_worker.py`**

Signatures as pinned above. `build_report` never filters statement groups by range (a run queries every calendar group; the body's dates do the filtering — out-of-range groups simply come back empty and land in `empty_groups`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_estimate_worker.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add console/estimate_worker.py tests/console/test_estimate_worker.py
git commit -m "feat: estimate worker builds the per-file report from staged API walks

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: Worker entry point (`main`)

**Files:**
- Modify: `console/estimate_worker.py`
- Test: `tests/console/test_estimate_worker.py` (extend)

**Interfaces:**
- Consumes: `build_report`, `CountingClient` (Tasks 1–2); `ukg_extract_pipeline_dashboard._client` / `._range` (imported inside `main` so tests can monkeypatch them).
- Produces: `main() -> int` and `_write_report(path: Path, report: dict) -> None` (atomic: write `str(path) + ".tmp"`, then `os.replace`). Module runs via `python -m console.estimate_worker`; writes `estimate.json` into the current working directory; prints one summary line (`estimate done: N api requests -> estimate.json`); returns 0.

- [ ] **Step 1: Write the failing test** (append)

```python
def test_main_writes_report_atomically(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake_range = lambda: (pendulum.parse("2026-11-19T00:00:00.000Z"),
                          pendulum.parse("2026-12-19T23:59:59.000Z"))
    monkeypatch.setattr("ukg_extract_pipeline_dashboard._range", fake_range)
    ...  # see note
```

Note to implementer: `main` must do its dashboard imports inside the function body (`from ukg_extract_pipeline_dashboard import _client, _range`), which makes both patchable. In the test, `monkeypatch.setattr("ukg_extract_pipeline_dashboard._client", lambda: object())` and `monkeypatch.setattr(console.estimate_worker, "build_report", lambda client, start, end: {"api_requests": 5, "marker": True})`; call `console.estimate_worker.main()`; assert `estimate.json` exists in `tmp_path`, parses as JSON, holds the marker, no `.tmp` file remains, and `main()` returns 0.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/console/test_estimate_worker.py::test_main_writes_report_atomically -v`
Expected: FAIL — `AttributeError: ... has no attribute 'main'`

- [ ] **Step 3: Implement `main` in `console/estimate_worker.py`**

`def main() -> int:` per the Interfaces block. `if __name__ == "__main__": sys.exit(main())` at module end.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/console/test_estimate_worker.py -v`
Expected: PASS (all)

- [ ] **Step 5: Commit**

```bash
git add console/estimate_worker.py tests/console/test_estimate_worker.py
git commit -m "feat: estimate worker entry writes estimate.json atomically

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: Estimate job lifecycle (`console/estimate.py`)

**Files:**
- Create: `console/estimate.py`
- Modify: `console/runner.py` (start_run guard)
- Test: `tests/console/test_estimate_job.py` (create)
- Test helper: reuse `tests/console/stub_pipeline.py`

**Interfaces:**
- Consumes: `console.runner` (`effective_status`, `_date_env`, `RunError`, `read_status`); Task 3's worker module name.
- Produces (used by Task 5):
  - `ESTIMATE_STATUS_FILE = "estimate.status"`, `REPORT_FILE = "estimate.json"`, `LOG_FILE = "estimate.log"`
  - `class EstError(Exception)` — `.reason` ∈ {"already-estimating", "run-active"} (mirrors `RunError`)
  - `@dataclass EstStatus` — fields `state, pid, started, ended, exit_code, reason` + `to_dict()/from_dict()` (mirror `RunStatus`)
  - `read_status(tenant_dir) -> EstStatus` (missing/unparsable → idle), `write_status(tenant_dir, status)`
  - `effective_status(tenant_dir) -> EstStatus` — `estimating` with dead/absent pid finalizes and persists `failed`/`app-restarted` (mirror `runner.effective_status`)
  - `read_report(tenant_dir) -> dict | None` — missing/corrupt `estimate.json` → `None`, never raises
  - `log_tail(tenant_dir, max_bytes=8000) -> str` for `estimate.log` (mirror `runner.log_tail`)
  - `DEFAULT_CMD: list[str] | None = None` (test seam, like `runner`), `ESTIMATES: dict`, `EST_LOCK`
  - `start_estimate(*, tenants_root, slug, repo_root, venv_python, start_date=None, end_date=None, cmd=None) -> EstStatus`
- Modify `runner.start_run`: inside the `START_LOCK` block, after the already-running check — lazy import (`from console.estimate import effective_status as _estimate_status`; lazy because `estimate.py` imports `runner` at module top) and `raise RunError("estimate-active", f"an estimate is running for {slug}")` when its state is `estimating`.

`start_estimate` order (mirrors `start_run`): under `EST_LOCK` → refuse `already-estimating` → refuse `run-active` (via `runner.effective_status(tenant_dir).state == "running"`) → `date_env = runner._date_env(start_date, end_date)` (validates before any state change) → write `estimating` status → spawn `cmd or DEFAULT_CMD or [str(venv_python), "-m", "console.estimate_worker"]` with `cwd=tenant_dir`, `env = os.environ | {"DLT_HOME": str(tenant_dir), "PYTHONPATH": str(repo_root)} | date_env`, stdout+stderr → `estimate.log` (truncated), `start_new_session=True` → rewrite status with pid → register `ESTIMATES[slug]` → start a daemon watcher thread that polls `popen.poll()`, finalizes `done` (rc 0) / `failed` otherwise, and pops `ESTIMATES`. No cancel path (spec non-goal).

- [ ] **Step 1: Write the failing tests** (`tests/console/test_estimate_job.py`, modeled on `tests/console/test_runner_start.py`: `tmp_tenant` fixture via `registry.create_tenant`, `wait_for_state`, stub command `[sys.executable, STUB]` with `STUB_SLEEP` env)

```python
def test_start_reaches_done(tmp_tenant, monkeypatch): ...          # stub sleep 0.2; done, exit_code 0, estimate.log written
def test_dates_reach_env(tmp_tenant, monkeypatch): ...             # start/end 2025-11-07/2025-12-07; estimate.log holds
                                                                   # "2025-11-07T00:00:00.000Z" and "2025-12-07T23:59:59.000Z"
def test_double_start_refused(tmp_tenant, monkeypatch): ...        # EstError reason "already-estimating"
def test_refused_while_run_active(tmp_tenant, monkeypatch): ...    # runner.start_run (stub sleep 30) first, then
                                                                   # start_estimate -> EstError "run-active"; kill run after
def test_start_run_refused_while_estimating(tmp_tenant, ...): ...  # start_estimate (stub sleep 30) first, then
                                                                   # runner.start_run -> RunError reason "estimate-active"
def test_invalid_dates_change_nothing(tmp_tenant): ...             # start_date="2026/12/08" -> ValueError; state stays
                                                                   # "idle"; no estimate.log
def test_failing_stub_marks_failed(tmp_tenant, monkeypatch): ...   # STUB_EXIT=3 -> failed, exit_code 3
def test_stale_estimating_finalizes_failed(tmp_tenant): ...        # hand-write estimate.status {"state": "estimating",
                                                                   # "pid": 99999, "started": ...}; effective_status ->
                                                                   # failed/app-restarted, and the file now says failed
def test_read_report_tolerates_missing_and_corrupt(tmp_tenant): ...  # None for both; valid json -> dict
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_estimate_job.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'console.estimate'`

- [ ] **Step 3: Implement `console/estimate.py` and the `runner.start_run` guard**

Per the Interfaces block; mirror `runner.py` structure closely (docstring: """Estimate job lifecycle: guards, status, subprocess launch, finalization — the read-only sibling of runner.py.""").

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_estimate_job.py tests/console/test_runner_start.py -v`
Expected: PASS (new tests + no runner regressions)

- [ ] **Step 5: Commit**

```bash
git add console/estimate.py console/runner.py tests/console/test_estimate_job.py
git commit -m "feat: estimate job lifecycle with run/estimate mutual exclusion

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: Routes and templates

**Files:**
- Modify: `console/routes.py` (add two routes)
- Modify: `console/templates/tenant.html` (estimate button)
- Create: `console/templates/estimate.html` (report page)
- Test: `tests/console/test_routes_estimate.py` (create)

**Interfaces:**
- Consumes: Task 4's `estimate` module surface; existing `_tenant_or_404`, `_redirect`, `_templates`, `appsettings`, `config` in `routes.py`.
- Produces:
  - `POST /tenants/{slug}/estimate` — form fields `start_date`/`end_date` (both optional, same semantics as `/run`); `_tenant_or_404` first; `estimate.start_estimate(...)`; `EstError` → `_redirect(f"/tenants/{slug}", e.reason)`; `ValueError` → `_redirect(f"/tenants/{slug}", "invalid dates")`; success → `_redirect(f"/tenants/{slug}/estimate")`.
  - `GET /tenants/{slug}/estimate` — `_tenant_or_404`; context `{"tenant", "status": estimate.effective_status(tenant_dir), "report": estimate.read_report(tenant_dir), "error": error}` → `estimate.html`.
  - `tenant.html` run form gains, between the End date label and the Run button: `<button type="submit" class="secondary" formaction="/tenants/{{ tenant.slug }}/estimate">Estimate rows</button>` — one shared form, two submit buttons (`formaction` routes the estimate POST; both routes read the same `start_date`/`end_date` fields). (Spec said "a second form"; a single form with `formaction` delivers the same behavior — dates prefilled, button in the requested spot — without duplicate date inputs.)
  - `estimate.html` — extends `base.html`; `<title>` "Row estimate · <tenant>"; meta-refresh 5s while `status.state == "estimating"`; back link to `/tenants/{{ tenant.slug }}`; when `report`: the formatted report — tenant, range, `status.state` chip, one row per file in stage order with expected counts (thousands separators via `{{ "{:,}".format(...) }}`), the in-range pay-group list, per-group jsonl lines, employee files as `≥ {{ "{:,}".format(report.employee_files.minimum_rows) }}` with the note "minimum: one row per unique employee" (job history: "usually more — one row per job event"), footer `API requests used {{ "{:,}".format(report.api_requests) }} · generated {{ report.generated_at }}`; when estimating without report: "Estimating… this page refreshes every 5 seconds."; otherwise "No estimate yet. Start one from the tenant page."

- [ ] **Step 1: Write the failing tests** (`tests/console/test_routes_estimate.py`, reusing the `test_routes_flow.py` fixture pattern — `CONSOLE_PASSWORD`, `create_app(tenants_root, settings_file)`, login, `monkeypatch.setattr(estimate, "DEFAULT_CMD", [sys.executable, STUB])`, a `kill_all_estimates` teardown mirroring `kill_all_runs`)

```python
def test_button_sits_between_end_date_and_run(client):
    page = client.get("/tenants/retail-department").text
    assert page.index('name="end_date"') < page.index("Estimate rows") < page.index(">Run</button>")
    assert f'formaction="/tenants/retail-department/estimate"' in page

def test_estimate_post_starts_and_redirects_to_report(client, tmp_path): ...
    # stub sleep 30; POST /estimate data={} -> 302 to /tenants/retail-department/estimate, no error=;
    # estimate.read_status(tdir).state == "estimating"

def test_report_page_states(client, tmp_path):
    # estimating: GET page -> 200, "Estimating", "http-equiv=\"refresh\"" present
    # done: write canned estimate.json (small dict from Task 2 shape) -> page shows
    #   "paygroup_payperiod.csv", "pay_register", "≥", "API requests used", a pay group name,
    #   the generated_at string; and back link "/tenants/retail-department"
    # idle no report: "No estimate yet"

def test_double_estimate_and_run_refusals(client, monkeypatch):
    # estimate running -> POST /estimate again: 302 with error=already-estimating;
    # POST /run while estimating: 302 with error=estimate-active

def test_refused_while_run_active(client, monkeypatch):
    # run (stub sleep 30) -> POST /estimate: 302 with error=run-active

def test_invalid_dates_redirect(client, tmp_path):
    # POST /estimate start_date="2026/12/08" end_date="2026-12-08" -> error=invalid dates variant
    # (assert "error=invalid" in location); state stays idle

def test_unknown_slug_404(client, tmp_path):
    # GET/POST /tenants/nope/estimate -> 404; no tenant dir created

def test_estimate_pages_never_contain_secrets(client, tmp_path):
    # write canned report; GET /tenants/retail-department/estimate -> no "SEKRIT-" in body
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_routes_estimate.py -v`
Expected: FAIL — 404s / assertion errors (routes and template don't exist)

- [ ] **Step 3: Implement the routes and templates**

Per the Interfaces block. Keep route bodies in the established style of `tenant_run`/`tenant_page`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_routes_estimate.py tests/console/test_routes_flow.py -v`
Expected: PASS (new + no regressions)

- [ ] **Step 5: Commit**

```bash
git add console/routes.py console/templates/tenant.html console/templates/estimate.html tests/console/test_routes_estimate.py
git commit -m "feat: console estimate button and report page

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: Docs and full-suite verification

**Files:**
- Modify: `docs/console-api.md`
- Modify: `docs/superpowers/specs/2026-12-18-console-row-estimate-design.md` (status line only)

- [ ] **Step 1: Update `docs/console-api.md`**

Add the two routes to the table (`POST /tenants/{slug}/estimate`, `GET /tenants/{slug}/estimate`); a `### POST /tenants/{slug}/estimate` section (date semantics identical to `/run`; success → `302 /tenants/{slug}/estimate`; errors `?error=` ∈ `already-estimating`, `run-active`, `invalid dates`); a `### GET /tenants/{slug}/estimate` section (auto-refresh while estimating; last report from `estimate.json`); a state-machine note for `estimate.status` (`idle → estimating → done | failed`, restart-safety ruling) and the mutual-exclusion rule (`estimate-active` / `run-active`). Bump the "Last verified against `main`" line.

- [ ] **Step 2: Flip the spec status**

`docs/superpowers/specs/2026-12-18-console-row-estimate-design.md` line 4: `**Status:** proposed` → `**Status:** approved 2026-12-18`.

- [ ] **Step 3: Run the full test suite**

Run: `uv run pytest -q`
Expected: all tests PASS, none skipped unexpectedly.

- [ ] **Step 4: Commit**

```bash
git add docs/console-api.md docs/superpowers/specs/2026-12-18-console-row-estimate-design.md
git commit -m "docs: console row-estimate routes and estimate.status contract

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Notes for the implementer

- The worker imports `ukg_extract_pipeline_dashboard` — importing it is safe without `config.toml` (dlt config is only touched by `_extract_root`, which the worker never calls). Tenant secrets resolve from `<tenant dir>/.dlt/secrets.toml` via `DLT_HOME`; `START_DATE`/`END_DATE` come from the environment, exactly as in runs.
- If `dlt.secrets` ever fails to resolve in the worker without a `config.toml`, the fallback is to add `extracts_root` to `start_estimate` and call `console.dltconfig.regenerate_config` before spawn — do this only if a test proves the need.
- A pay-statement total is exact under the assumption that statement pages are stable during the ~seconds between probes; the report's `generated_at` states when it was taken.
