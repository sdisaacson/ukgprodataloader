# Extract Throughput Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every UKG API pull requests 1000 rows per page, and all fan-out loops (pay groups, pay dates, employees) run on a bounded thread pool — cutting a trace-shape run from ~175s to ~85–90s.

**Architecture:** A module-level `_map_concurrent(fn, items, max_workers)` on a `ThreadPoolExecutor` yields results in submission order and re-raises the first worker exception; the shared RESTClient session (auth, backoff, request-log hook) is used from worker threads. per_Page=1000 lands first and is verified against the tenant (clamp gate) before any concurrency lands.

**Tech Stack:** `concurrent.futures.ThreadPoolExecutor`, dlt 1.33 RESTClient (session shared across threads), pytest with canned fake clients — no real HTTP in unit tests.

**Spec:** `docs/superpowers/specs/2026-12-18-extract-throughput-design.md`

## Global Constraints

- Never log secrets; the per-request log line format is unchanged.
- `UKG_EXTRACT_WORKERS` env knob, default 8; invalid parse → 8; values < 1 → 1. Practical ceiling 50 (dlt's `HTTPAdapter(pool_maxsize=50)`); do not mount adapters.
- Same rows per table, same consolidation, deterministic per-stage row order; `_CACHE` population stays on the main thread.
- No changes under `console/` except `console/estimate_worker.py`.
- Landing order is fixed: Task 1 (per_Page) → Task 2 (live clamp gate, needs the user's go) → Tasks 3–6 (concurrency) → Task 7 (live canary gate).
- Run tests with `uv run pytest` from the repo root; the canonical module `ukg_extract_pipeline_dashboard.py` is the only pipeline file to edit.

## Review Focus

1. **pay-statements POST clamp → silent data loss** — if the API serves short pages at 1000 instead of erroring, the body paginator stops at the first short page. Expect the live probe (Task 2) to show a 1000-row request returning more rows than a 500-row request, and stage-1 totals to match the 3,871,256-row baseline.
2. **A worker exception must fail the stage, not pass partially** — pinned in Task 4 (`test_one_group_failing_fails_the_run`) and Task 5 (`test_one_date_failing_propagates`).
3. **Determinism under concurrency** — submission-order yields must give identical filenames, counters, and report bytes across runs — pinned in Task 3 (`test_map_concurrent_yields_in_submission_order`), Task 4 (`test_concurrent_run_is_deterministic`), Task 6 (`test_build_report_counts_everything` unchanged and green).
4. **Thread-unsafe request counters** — `CountingClient.count += 1` loses increments under threads; `api_requests` in estimate.json must stay exact — pinned in Task 6 (`test_api_requests_exact_under_concurrency`).
5. **Abandoned generator must not hang the pool** — a consumer breaking out of `_map_concurrent` early must cancel queued work and close promptly — pinned in Task 3 (`test_generator_close_cancels_queued_work`).

---

### Task 1: per_Page 500 → 1000 everywhere

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (5 request sites + new constant)
- Modify: `console/estimate_worker.py:21` (`DEFAULT_PER_PAGE`)
- Modify: `tests/console/test_estimate_worker.py` (param keys + page-size fixtures)
- Modify: `tests/test_company_pay_statements_files.py` (add body-size pin)
- Modify: `tests/test_dashboard_standalone.py` (add fan-out params pin)

**Interfaces:**
- Produces: `PER_PAGE: int = 1000` module constant in `ukg_extract_pipeline_dashboard.py`; `DEFAULT_PER_PAGE: int = 1000` in `console/estimate_worker.py`. Later tasks read `m.PER_PAGE`; no one hardcodes 1000.

- [ ] **Step 1: Write the failing tests**

In `tests/test_company_pay_statements_files.py`, append:

```python
def test_request_bodies_ask_for_per_page_1000(tmp_path, monkeypatch):
    client, _ = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}]]},
    )
    m._run_company_pay_statements()
    assert all(b["per_Page"] == 1000 for b in client.bodies)
```

In `tests/test_dashboard_standalone.py`, append:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py::test_request_bodies_ask_for_per_page_1000 tests/test_dashboard_standalone.py::test_fan_out_params_ask_for_per_page_1000 -v`
Expected: FAIL (bodies/params carry 500)

- [ ] **Step 3: Make the change**

- In `ukg_extract_pipeline_dashboard.py`: add `PER_PAGE = 1000` next to `UKG_DATE_FMT`; replace the five `500` literals with `PER_PAGE` — stage 1 fetch (`paygroup-payperiods`), stage 2 resource body, stage 2 direct-runner body, `_per_pay_date`, `_per_employee`.
- In `console/estimate_worker.py`: `DEFAULT_PER_PAGE = 1000`.
- In `tests/console/test_estimate_worker.py`: every canned params key and URL gains `per_Page` 1000 (`CAL_KEY`, register and deductions keys, `link_for`); page-size fixtures sized for the new page (`test_total_from_last_page` → `8 * 1000 + 312`; `make_pages` fixtures `[500, ...]` → `[1000, ...]` and the exact-multiple/deep cases likewise). `test_build_report_counts_everything`'s `api_requests == 11` and all row counts stay identical.

- [ ] **Step 4: Run the full suite to verify green**

Run: `grep -rn "per_Page.*500\|500.*per_Page" --include="*.py" ukg_extract_pipeline_dashboard.py console/ tests/` → expect only the canned URL string in `test_request_hook_prints_one_line`.
Run: `uv run pytest -q` → expect all pass.

- [ ] **Step 5: Commit**

```bash
git add -f docs/superpowers/specs/2026-12-18-extract-throughput-design.md \
           docs/superpowers/plans/2026-12-18-extract-throughput.md
git commit -m "docs: extract-throughput design and plan

Co-Authored-By: Claude Code <noreply@anthropic.com>"
git add ukg_extract_pipeline_dashboard.py console/estimate_worker.py tests/
git commit -m "feat: request 1000 rows per page from all UKG endpoints

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

(`docs/` is gitignored; the force-add matches how earlier specs landed.)

---

### Task 2: GATE — live clamp verification (operator, needs user go-ahead)

**Files:**
- Create (throwaway, system temp dir): `/tmp/probe_statements.py`

This task runs the real tenant pipeline. **Ask the user before running anything live.** No code lands after Task 1 until this gate passes.

- [ ] **Step 1: Probe the pay-statements POST at 1000 vs 500**

Write to `/tmp/probe_statements.py`:

```python
import os
from ukg_extract_pipeline_dashboard import _client

body = {
    "startDate": os.environ["START_DATE"],
    "endDate": os.environ["END_DATE"],
    "payGroup": os.environ["PROBE_PAY_GROUP"],
    "page": 1,
    "pagesCount": 1,
}
client = _client()
r500 = client.post("payroll/v1/companies/pay-statements", json={**body, "per_Page": 500}).json()
r1000 = client.post("payroll/v1/companies/pay-statements", json={**body, "per_Page": 1000}).json()
print(f"500-page: {len(r500)} rows; 1000-page: {len(r1000)} rows")
assert len(r1000) >= len(r500), "CLAMP: 1000-page returned fewer rows than 500-page"
if len(r500) == 500 and len(r1000) == 500:
    raise SystemExit("CLAMP LIKELY: 1000-page returned exactly 500 — do not proceed")
print("probe OK")
```

Pick `PROBE_PAY_GROUP` from a group with >500 statements (a prior `estimate.json` `pay_statements.groups` entry), and the trace's window for the dates. Run:

```bash
DLT_HOME=console/tenants/<tenant-slug> PYTHONPATH=. \
START_DATE=<trace start> END_DATE=<trace end> PROBE_PAY_GROUP=<group> \
uv run python /tmp/probe_statements.py
```

Expected output ends with `probe OK`. `CLAMP`/`CLAMP LIKELY` → **stop**; revert Task 1 (`git revert`) and report to the user.

- [ ] **Step 2: Confirm stage-1 totals against the serial baseline**

Run the full pipeline for the trace's window (same env as above, minus `PROBE_*`, plus `PYTHONPATH=.`), then:

```bash
uv run python -c "
import sqlite3
conn = sqlite3.connect('console/tenants/<tenant-slug>/pipeline_metrics.sqlite')
row = conn.execute(
    \"SELECT total_rows FROM job_metrics WHERE stage_name='paygroup_payperiods' \"
    \"AND step='normalize' ORDER BY recorded_at DESC LIMIT 1\").fetchone()
print('paygroup_payperiods rows:', row[0])
assert row[0] == 3871256, f'row drift vs serial baseline: {row[0]}'
print('totals OK')
"
```

Expected: `totals OK`. Any drift → **stop**, revert Task 1, report. (Link-paginated endpoints are clamp-safe by construction — `HeaderLinkPaginator` follows `rel="next"` regardless of page size — so this total plus the POST probe covers every request the bump touched.)

- [ ] **Step 3: Record the baseline and proceed**

Note the run's per-stage durations (`run`/`extract`/`normalize` rows in the metrics DB) — Task 7 compares against them.

---

### Task 3: `_worker_count()` + `_map_concurrent()`

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (new helpers near `_fetch_all`)
- Modify: `tests/test_dashboard_standalone.py` (append)

**Interfaces:**
- Consumes: nothing new.
- Produces:
  - `_worker_count() -> int` — `int(os.environ.get("UKG_EXTRACT_WORKERS", "8"))`; `ValueError` → 8; result < 1 → 1.
  - `_map_concurrent(fn: Callable[[Any], Any], items: Sequence[Any], max_workers: int | None = None) -> Iterator[Any]` — submits `fn(item)` for all items to a `ThreadPoolExecutor(max_workers=…)`, yields results **in submission order**; the first worker exception re-raises after cancelling every not-yet-started future; a consumer abandoning the generator cancels the rest and closes promptly. `max_workers=None` → `_worker_count()`; always clamped to `max(1, min(workers, len(items)))`.

- [ ] **Step 1: Write the failing tests**

```python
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
    assert len(started) <= 3  # the two in flight plus at most one queued race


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
    assert len(started) <= 4  # queued items were cancelled, not run
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_dashboard_standalone.py -k "worker_count or map_concurrent or generator_close" -v`
Expected: FAIL with `AttributeError` (helpers missing)

- [ ] **Step 3: Implement the helpers**

Module level, near `_fetch_all`, import `ThreadPoolExecutor` from `concurrent.futures` at the top. `_map_concurrent` body: build the executor in a `with` block, `futures = [pool.submit(fn, item) for item in items]`, iterate `for future in futures: yield future.result()`; wrap the loop in `try/except BaseException:` → cancel every future (`f.cancel()`) → `raise`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_dashboard_standalone.py -q` → expect all pass.

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_dashboard_standalone.py
git commit -m "feat: bounded thread-pool map helper for UKG fan-outs

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: Concurrent stage-2 runner (group-index filenames)

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (`_page_filename`, `_run_company_pay_statements`)
- Modify: `tests/test_company_pay_statements_files.py`

**Interfaces:**
- Consumes: `_map_concurrent`, `_worker_count`, `PER_PAGE` (Task 1/3).
- Produces:
  - `_page_filename(group_index: int, pay_group: str, page: int) -> str` — `company_pay_statements.{group_index:05d}.{slug}.p{page:04d}.jsonl`, `group_index` is the 1-based position in `sorted(pay_groups)`.
  - `_run_group_pages(client, start_s, end_s, table_dir, group_index, pay_group, progress: bool = False) -> dict` — worker fn: paginates one pay group (its own pages serial), writes each page file itself, returns `{"pay_group", "group_index", "pages", "rows", "bytes"}`; empty probe pages write nothing. `progress` is accepted and ignored for per-page lines.
  - `_run_company_pay_statements(*, progress: bool = False) -> dict` — unchanged signature and return shape; per-group done lines print from summaries in submission order (same format as today).

- [ ] **Step 1: Update the filename tests to the new scheme, and add concurrency tests**

In `tests/test_company_pay_statements_files.py`:

- `test_page_filename_sorts_lexically_in_request_order` becomes:

```python
def test_page_filename_sorts_lexically_in_request_order():
    names = [
        m._page_filename(1, "SALW", 1),
        m._page_filename(1, "SALW", 2),
        m._page_filename(2, "RETAIL", 1),
    ]
    assert names[0] == "company_pay_statements.00001.SALW.p0001.jsonl"
    assert sorted(names) == names  # group order, then page order
```

- `test_run_writes_one_file_per_page`: second page's expected name becomes `company_pay_statements.00001.SALW.p0002.jsonl`.
- Append:

```python
def test_concurrent_run_is_deterministic(tmp_path, monkeypatch):
    """Two runs over the same data produce byte-identical filenames and counters."""
    pages = {
        "SALW": [[{"grosswagescurrent": 1.5}], [{"grosswagescurrent": 2.5}]],
        "RETAIL": [[{"grosswagescurrent": 9.5}]],
    }

    def once():
        client, table_dir = _stage_two_env(
            monkeypatch, tmp_path, pages, pay_groups=("RETAIL", "SALW")
        )
        summary = m._run_company_pay_statements()
        return summary, sorted(p.name for p in table_dir.glob("*.jsonl"))

    first = once()
    second = once()
    assert first == second
    assert first[0]["pages"] == 3 and first[0]["rows"] == 3


def test_one_group_failing_fails_the_run(tmp_path, monkeypatch):
    class _HalfBoom(_FakeClient):
        def paginate(self, path, *, method, json, paginator):
            if json["payGroup"] == "RETAIL":
                raise RuntimeError("upstream 500")
            yield from self.pages_by_group[json["payGroup"]]

    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: _HalfBoom({"SALW": [[{"a": 1}]]}))
    monkeypatch.setitem(m._CACHE, "pay_groups", ["RETAIL", "SALW"])
    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_company_pay_statements()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -q`
Expected: FAIL (filenames still carry the global sequence; runner still serial per the old code — the new tests fail on names/behavior)

- [ ] **Step 3: Implement**

Change `_page_filename`'s first parameter to `group_index` (docstring: 1-based position in sorted groups). Rewrite `_run_company_pay_statements`: build `sorted(pay_groups)`; define the worker closure capturing `(client, start_s, end_s, table_dir)` and taking `(group_index, pay_group)`, calling `_run_group_pages`; `summaries = list(_map_concurrent(worker, list(enumerate(sorted_groups, start=1))))`; aggregate `pages/rows/bytes` from the summaries; print each per-group done line from its summary in order; return the same totals dict. `_run_group_pages` keeps the empty-probe semantics (no file, no counter effect beyond `page_number`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_company_pay_statements_files.py tests/test_dashboard_standalone.py -q` → expect all pass (including pre-existing runner tests — single-group names unchanged except the p0002 case).

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: stage-2 pay statements fan out per pay group on the pool

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: Concurrent per-date and per-employee fan-outs

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (`_per_pay_date`, `_per_employee`)
- Modify: `tests/test_dashboard_standalone.py` (append)

**Interfaces:**
- Consumes: `_map_concurrent`, `PER_PAGE`, `_fetch_all` (unchanged signature).
- Produces: unchanged generator signatures — `_per_pay_date(path: str)` and `_per_employee(path: str, id_param: str)` yield processed rows in input order (dates as given; employees in `sorted(employee_ids)` order). Worker fn per item: `list(_fetch_all(client, path, {param: item, "per_Page": PER_PAGE}))`.

- [ ] **Step 1: Write the failing tests**

```python
def test_per_date_requests_overlap(monkeypatch):
    """Two in-range dates must be in flight together (red on serial code)."""
    import threading

    import ukg_extract_pipeline_dashboard as m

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
    assert client.calls == dates


def test_one_date_failing_propagates(monkeypatch):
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
        list(m.pay_register())
        raised = False
    except RuntimeError as exc:
        raised = "register 500" in str(exc)
    assert raised
```

- [ ] **Step 2: Run tests to verify the right ones fail**

Run: `uv run pytest tests/test_dashboard_standalone.py -k "per_date" -v`
Expected: `test_per_date_requests_overlap` FAIL (`BrokenBarrierError` — serial code never has two dates in flight); `test_per_date_rows_yield_in_date_order` and `test_one_date_failing_propagates` PASS (they pin post-change behavior; Task 3's tests pin the helper).

- [ ] **Step 3: Implement**

`_per_pay_date`: `client = _client()` once; `rows_for = lambda pay_date: list(_fetch_all(client, path, {"payDate": pay_date, "per_Page": PER_PAGE}))`; `for item_rows in _map_concurrent(rows_for, dates): yield from item_rows`. `_per_employee`: same shape over `sorted(employee_ids)` with `{id_param: employee_id, "per_Page": PER_PAGE}`; keep the empty-ids early return and its print.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_dashboard_standalone.py tests/test_employee_stages_empty_register.py -q` → expect all pass.

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_dashboard_standalone.py
git commit -m "feat: per-date and per-employee stages fan out on the pool

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: Concurrent estimate worker with exact request counting

**Files:**
- Modify: `console/estimate_worker.py` (`CountingClient`, `build_report` stages 2–4)
- Modify: `tests/console/test_estimate_worker.py` (thread-safe fakes + exact-count test)

**Interfaces:**
- Consumes: `_map_concurrent` (imported from `ukg_extract_pipeline_dashboard`), `DEFAULT_PER_PAGE = 1000` (Task 1).
- Produces: `CountingClient` with a lock-guarded counter (`_bump()` method); `build_report(client, start, end)` — unchanged signature and report shape. Worker fns return data only (per-date: `(pages, rows, [employee_ids])` for the register, `int` row count for deductions; per group for stage 2: the group's `{"pay_group", "rows", "pages"}` or empty-marker); all set/list assembly happens on the main thread in submission order.

- [ ] **Step 1: Update the fake clients and add the exact-count test**

In `tests/console/test_estimate_worker.py`: `FakeClient.count` increments go through a `threading.Lock` (same change `CountingClient` gets). Append:

```python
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
```

- [ ] **Step 2: Run tests to verify the right ones fail**

Run: `uv run pytest tests/console/test_estimate_worker.py -k "overlap or exact" -v`
Expected: `test_statement_walks_overlap` FAIL (`BrokenBarrierError` — `build_report` is still serial); `test_api_requests_exact_under_concurrency` PASS (it pins exactness, not concurrency).

- [ ] **Step 3: Implement**

`CountingClient`: add `self._lock = threading.Lock()` and `_bump(self)`; each of `paginate`/`get`/`post` calls `_bump()` instead of `self.count += 1`. `build_report`: import `_map_concurrent` from `ukg_extract_pipeline_dashboard`; stage 2 maps a per-group worker (first POST + `binary_search_last_page(_statement_fetch(...))`) over `sorted_groups`, returning per-group dicts or an empty marker; main thread splits `stmt_groups`/`stmt_empty` in order and prints the same summary line. Stages 3/4 map per-date workers over `sorted_dates`; register workers return `(pages, rows, [eids])` lists; main thread folds into `employee_ids`, `reg_rows`, `reg_pages` and prints the same lines.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/ -q` → expect all pass, including `test_build_report_counts_everything` with its exact `api_requests == 11`.

- [ ] **Step 5: Commit**

```bash
git add console/estimate_worker.py tests/console/test_estimate_worker.py
git commit -m "feat: estimate walks fan out per group and per date

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: Final suite + GATE — live concurrent canary (operator, needs user go-ahead)

**Files:** none (verification only)

- [ ] **Step 1: Full suite**

Run: `uv run pytest -q` → expect all pass.

- [ ] **Step 2: Live canary at default workers**

With the user's go-ahead, run the full pipeline once via the console (default window or the trace window). Then read the tenant's `run.log`:

```bash
grep -c "\-> 429 " console/tenants/<tenant-slug>/run.log
```

Expected: 429 count near zero (single digits); any sustained 429 storm → lower `UKG_EXTRACT_WORKERS` (env, no code change) and re-run.

- [ ] **Step 3: Compare against the Task 2 baseline and report**

Per-stage durations from the metrics DB vs Task 2's serial baseline; row totals must equal the baseline (3,871,256 for the calendar at the trace window). Report the before/after table to the user and record the outcome in the spec's Expected-effect section if it deviates.

- [ ] **Step 4: Commit any doc touch-ups** (only if Step 3 changed the spec's expected-effect numbers; `docs/` is gitignored)

```bash
git commit -m "docs: extract-throughput re-measure results

Co-Authored-By: Claude Code <noreply@anthropic.com>" -- docs/superpowers/specs/2026-12-18-extract-throughput-design.md
```
