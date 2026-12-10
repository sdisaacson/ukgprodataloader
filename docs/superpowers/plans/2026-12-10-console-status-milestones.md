# Console Status + Stage Milestones Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The tenant page drops its live log tail and instead proves a run is alive with structured status plus "N stages done · last: <stage> at <time>", read from the tenant's own metrics DB.

**Architecture:** New pure reader `read_milestones(tenant_dir, started)` in `console/runner.py` (alongside `read_status`/`log_tail`) that windows `job_metrics` rows by the run's `started` timestamp and returns count + last milestone. `tenant_page` passes it to the template; the template's `Log tail` section is deleted. No JS, no streaming, no pipeline-module coupling.

**Tech Stack:** Python 3.11+, FastAPI + Jinja2 (existing console), sqlite3, pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-console-status-milestones-design.md`

## Global Constraints

- **Branch:** implement on a new branch `console-milestones` off `main` (main currently holds the merged pay-statements work).
- **Only these files may change:** `console/runner.py`, `console/routes.py`, `console/templates/tenant.html`, and tests under `tests/console/` (plus this plan's spec/plan docs). `metrics_logger.py`, `metrics_dashboard.py`, and `ukg_extract_pipeline_dashboard.py` are read-only.
- **`runner.log_tail` stays** — only the template section and the route context key go.
- **`run.log` writing behaviour is unchanged**; the runner still truncates it at launch and appends the cancel marker.
- **Timestamps are never string-compared across writers.** Parse with `datetime.fromisoformat` and compare datetimes (metrics rows use `datetime.now(timezone.utc).isoformat()` / `pendulum.now("UTC").isoformat()`; `run.status.started` uses `datetime(..., timezone.utc).isoformat()` — same shape today, but parsing is the contract).
- **A missing/unreadable metrics DB renders no milestones — never an error.**
- **No new dependencies, no JavaScript.** The 5 s meta-refresh while running stays as-is.
- All tests run with `uv run pytest`.

## Review Focus

Inputs and failure modes the spec implies but that no single obvious test covers — each has its test in the task that owns the code:

1. A metrics row with a malformed `recorded_at` — expect: skipped, milestones still render. (Task 1)
2. A second run started on the same tenant — expect: only rows from the current run's window count; the previous run's stages disappear from the page. (Task 1)
3. A fresh tenant with no `pipeline_metrics.sqlite` at all — expect: page renders normally without a milestones line, no 500. (Task 2)
4. `started` is `None` (idle tenant, stale metrics DB present) — expect: no milestones. (Task 1)
5. One stage that wrote both an `extract` row and a `load_job:<stage>` row (the shape every stage produces — `record_pipeline_metrics(pipeline, info, stage_name=name)` at `ukg_extract_pipeline_dashboard.py:772`, and the direct stage's two rows share `stage_name`) — expect: counted once. (Task 1)

---

### Task 1: The milestone reader

**Files:**
- Modify: `console/runner.py` (add `read_milestones` near `read_status`/`log_tail`)
- Test: `tests/console/test_runner_milestones.py` (create)

**Interfaces:**
- Consumes: nothing new; reads the tenant dir's `pipeline_metrics.sqlite` written by `metrics_logger.save_metrics_to_sqlite` (import it in the test to create realistic fixtures).
- Produces: `read_milestones(tenant_dir: Path, started: str | None) -> dict | None` — `{"count": int, "last_stage": str, "last_at": str}` or `None`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_runner_milestones.py
"""read_milestones: windowing by run start, dedupe by stage, malformed-row tolerance."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from console.runner import read_milestones
from metrics_logger import save_metrics_to_sqlite

DB = "pipeline_metrics.sqlite"


def _row(stage: str, recorded_at: str) -> dict:
    """One full job_metrics row the way the pipeline writes them."""
    return {
        "recorded_at": recorded_at,
        "pipeline_name": "ukg_extracts_pipeline",
        "stage_name": stage,
        "load_id": "pkg-1",
        "step": "extract",
        "started_at": None,
        "finished_at": None,
        "duration_sec": 1.0,
        "has_exception": 0,
        "exception": None,
        "total_rows": 1,
        "job_count": 1,
        "job_id": None,
        "job_state": None,
        "file_size_bytes": None,
    }


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def test_no_db_returns_none(tmp_path):
    assert read_milestones(tmp_path, _iso(datetime.now(timezone.utc))) is None


def test_none_started_returns_none(tmp_path):
    save_metrics_to_sqlite([_row("paygroup_payperiods", _iso(datetime.now(timezone.utc)))],
                           db_path=str(tmp_path / DB))
    assert read_milestones(tmp_path, None) is None


def test_rows_before_window_are_excluded(tmp_path):
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite([_row("old_stage", _iso(now - timedelta(hours=2)))],
                           db_path=str(tmp_path / DB))
    assert read_milestones(tmp_path, _iso(now - timedelta(hours=1))) is None


def test_window_counts_distinct_stages_and_finds_last(tmp_path):
    now = datetime.now(timezone.utc)
    rows = [
        _row("paygroup_payperiods", _iso(now - timedelta(minutes=10))),
        # both row kinds of one stage share stage_name -> counted once
        {**_row("company_pay_statements", _iso(now - timedelta(minutes=5))), "step": "extract", "load_id": None},
        {**_row("company_pay_statements", _iso(now - timedelta(minutes=4, seconds=30))),
         "step": "load_job:company_pay_statements", "load_id": None},
        _row("pay_register", _iso(now - timedelta(minutes=1))),
    ]
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(hours=1)))
    assert m["count"] == 3
    assert m["last_stage"] == "pay_register"
    assert m["last_at"] == _iso(now - timedelta(minutes=1))


def test_second_run_window_hides_previous_run(tmp_path):
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite([_row("pay_register", _iso(now - timedelta(hours=3)))],
                           db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(minutes=5)))
    assert m is None


def test_malformed_recorded_at_is_skipped(tmp_path):
    now = datetime.now(timezone.utc)
    rows = [
        _row("paygroup_payperiods", _iso(now - timedelta(minutes=2))),
        _row("garbage_stage", "not-a-timestamp"),
    ]
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(hours=1)))
    assert m["count"] == 1
    assert m["last_stage"] == "paygroup_payperiods"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_runner_milestones.py -v`
Expected: FAIL with `ImportError: cannot import name 'read_milestones'`

- [ ] **Step 3: Implement `read_milestones` in `console/runner.py`**

Signature: `def read_milestones(tenant_dir: Path, started: str | None) -> dict | None:`

Algorithm (the one non-obvious bit — window comparison happens in Python on parsed datetimes, never as a SQL string compare):

```python
def read_milestones(tenant_dir: Path, started: str | None) -> dict | None:
    """Stages completed since `started`, from the tenant's metrics DB; None when unknown."""
    if started is None:
        return None
    try:
        start_dt = datetime.fromisoformat(started)
    except ValueError:
        return None
    try:
        conn = sqlite3.connect(Path(tenant_dir) / "pipeline_metrics.sqlite", timeout=5.0)
    except sqlite3.Error:
        return None
    try:
        rows = conn.execute("SELECT DISTINCT stage_name, recorded_at FROM job_metrics").fetchall()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    seen: dict[str, datetime] = {}
    for stage, recorded_at in rows:
        if not stage:
            continue
        try:
            at = datetime.fromisoformat(recorded_at)
        except (TypeError, ValueError):
            continue
        if at >= start_dt and (stage not in seen or at > seen[stage]):
            seen[stage] = at
    if not seen:
        return None
    last_stage, last_at = max(seen.items(), key=lambda kv: kv[1])
    return {"count": len(seen), "last_stage": last_stage, "last_at": last_at.isoformat()}
```

Add `import sqlite3` to `console/runner.py`'s stdlib imports (its existing imports do not include it).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_runner_milestones.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add console/runner.py tests/console/test_runner_milestones.py
git commit -m "feat: read per-run stage milestones from a tenant's metrics DB"
```

---

### Task 2: Wire milestones into the tenant page, drop the log tail

**Files:**
- Modify: `console/routes.py` (`tenant_page`, ~lines 120-141)
- Modify: `console/templates/tenant.html` (status block and `Log tail` section)
- Test: `tests/console/test_routes_flow.py` (extend — reuse its existing `client`/tenant fixtures)

**Interfaces:**
- Consumes: `read_milestones(tenant_dir, started)` (Task 1); `runner.effective_status` (existing).
- Produces: template context key `milestones` (`dict | None`). The context key `log` is gone.

- [ ] **Step 1: Write the failing tests**

Add to the file's imports: `import json`, `from datetime import datetime, timedelta, timezone`,
and `from metrics_logger import save_metrics_to_sqlite`. The file already provides the `client`
fixture and a `create_retail(client)` helper that creates tenant `retail-department`; reuse both.
Append these tests, with `_row` copied verbatim from Task 1's test module (move nothing — just
duplicate the small helper; the two test files are independent):

```python
def test_tenant_page_shows_milestones_and_not_log_tail(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite(
        [
            _row("paygroup_payperiods", (now - timedelta(minutes=10)).isoformat()),
            _row("pay_register", (now - timedelta(minutes=2)).isoformat()),
        ],
        db_path=str(tdir / "pipeline_metrics.sqlite"),
    )
    # a finished run keeps its `started`, so milestones must stay frozen on the page
    (tdir / "run.status").write_text(json.dumps({
        "state": "done", "pid": 99999, "started": (now - timedelta(hours=1)).isoformat(),
        "ended": now.isoformat(), "exit_code": 0, "reason": None,
    }), encoding="utf-8")

    page = client.get("/tenants/retail-department")

    assert page.status_code == 200
    assert "2 stages done" in page.text
    assert "pay_register" in page.text
    assert "Log tail" not in page.text


def test_tenant_page_without_metrics_db_renders(client):
    create_retail(client)

    page = client.get("/tenants/retail-department")

    assert page.status_code == 200
    assert "stages done" not in page.text
    assert "Log tail" not in page.text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_routes_flow.py -v -k milestones`
Expected: FAIL — the first test cannot find "2 stages done" (no `milestones` in context), and
"Log tail" is still present.

- [ ] **Step 3: Implement the route and template changes**

`console/routes.py` `tenant_page`: delete the `"log": runner.log_tail(tenant_dir)` context entry;
add `"milestones": runner.read_milestones(tenant_dir, status.started)` where `status` is the
`effective_status` result already computed for the context.

`console/templates/tenant.html`:

- Delete the whole block:
  ```html
  <h2>Log tail</h2>
  <pre class="log">{{ log }}</pre>
  ```
- Directly under the status `<p>` block, add:
  ```html
  {% if milestones %}
  <p>{{ milestones.count }} stages done · last: {{ milestones.last_stage }} at {{ milestones.last_at }}</p>
  {% endif %}
  ```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_routes_flow.py -v`
Expected: PASS — the two new tests plus every pre-existing flow test.

- [ ] **Step 5: Run the full suite**

Run: `uv run pytest -q`
Expected: PASS — everything green, including `tests/test_dashboard_standalone.py` and the
runner tests (which still exercise `log_tail` directly; it remains exported).

- [ ] **Step 6: Commit**

```bash
git add console/routes.py console/templates/tenant.html tests/console/test_routes_flow.py
git commit -m "feat: tenant page shows stage milestones instead of the log tail"
```

---

## Notes for the executor

- The `pipeline_metrics.sqlite` in a tenant dir is created lazily by the pipeline child process
  (`save_metrics_to_sqlite`'s default relative path + the runner's `cwd=<tenant dir>`); a tenant
  that has never finished a stage has none — that is the Review Focus #3 case, not an error path.
- `stage_name` is already the plain stage name on both row kinds (`record_pipeline_metrics`
  passes `stage_name=name`; the direct stage's two rows share it), so no `load_job:` prefix
  stripping is needed anywhere.
- Do not touch the uncommitted `metrics_dashboard.py` changes in the working tree; they belong
  to separate work and must not be staged by any task's `git add`.
