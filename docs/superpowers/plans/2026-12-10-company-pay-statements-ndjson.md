# Company Pay Statements → One NDJSON File Per Page — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stage 2 (`company_pay_statements`) writes one newline-delimited JSON file per UKG API page, named so that lexical order equals request order, instead of one multi-GB dlt-consolidated file.

**Architecture:** Stage 2 stops running through `pipeline.run()`. It drives the same `RESTClient` + `JsonBodyPagePaginator` loop it uses today and writes each page itself, because dlt's filesystem layout placeholders are load-package level and cannot name one file per request. `load_all` gains a `DIRECT_STAGES` branch; `_consolidate_table` gains a guard so it never merges (and unlinks) the page files.

**Tech Stack:** Python 3.11+, dlt 1.33.0, pytest 9.2, sqlite3.

**Spec:** `docs/superpowers/specs/2026-12-10-company-pay-statements-ndjson-design.md`

## Global Constraints

- **Only `ukg_extract_pipeline_dashboard.py` may be modified** for pipeline behaviour. Never edit `ukg_extract_pipeline_dashboard_nb.py`; two tests pin the canonical module (`tests/test_dashboard_standalone.py:62-78`).
- **Preserve today's value types.** Top-level keys in `MONEY_FIELDS` serialize as JSON **strings** (`"5026.2"`, never `5026.20` — no padding, no normalization). Money nested inside arrays/objects stays **numeric**.
- **Write in place.** No staging directory, no completion marker. Previous page files are deleted before writing starts.
- **Reuse the directory formula** `_extract_root() / DATASET / table` verbatim (`:472`).
- **Serialize with `separators=(",", ":")` and `ensure_ascii=False`.**
- `decimalize_money` (`:181`) and `_flatten_for_file` (`:252`) stay **unchanged** — the CSV stages still need them.
- All tests run with `uv run pytest`.

## Review Focus

Inputs and failure modes the spec implies but that no single obvious test covers — each has its test in the task that owns the code:

1. A pay group whose row count is an exact multiple of `per_Page` — the paginator probes one page past the end and yields `[]`. Expect: no empty file, and no gap in the filename sequence. (Task 3)
2. A pay group name containing `/` or leading dots (`SAL/W`, `../../etc`) — expect the slug to remain exactly one path component inside the table directory. (Task 1)
3. A money value that is `null` or already a string — expect pass-through, not a crash and not a coerced string. (Task 1)
4. A rerun producing fewer pages than the previous run, and a pre-existing legacy `company_pay_statements.jsonl` — expect neither to survive. (Task 2)
5. `consolidate_all()` called directly rather than via `load_all` — expect stage 2 still skipped, or it concatenates the page files into one giant file **and unlinks the pages**. (Task 5)

---

### Task 1: Filename and row-shape helpers

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (add helpers in the stage-2 section, near `:313`)
- Test: `tests/test_company_pay_statements_files.py` (create)

**Interfaces:**
- Consumes: `MONEY_FIELDS` (`:102`) — already defined in the module.
- Produces:
  - `_pay_group_slug(pay_group: str) -> str`
  - `_page_filename(sequence: int, pay_group: str, page: int) -> str`
  - `_stringify_top_level_money(row: dict) -> dict`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_company_pay_statements_files.py
"""Stage 2 direct writer: filenames, money types by depth, filesystem safety."""

from pathlib import Path

import ukg_extract_pipeline_dashboard as m


def test_pay_group_slug_keeps_case_and_neutralises_path_characters():
    assert m._pay_group_slug("SALW") == "SALW"
    assert "/" not in m._pay_group_slug("SAL/W")
    # must stay exactly one path component, never "." or ".."
    for hostile in ("SAL/W", "../../etc", "..", "../..", ""):
        slug = m._pay_group_slug(hostile)
        assert Path(slug).name == slug
        assert slug not in {".", ".."}
        assert slug != ""


def test_page_filename_sorts_lexically_in_request_order():
    names = [
        m._page_filename(1, "SALW", 1),
        m._page_filename(2, "SALW", 2),
        m._page_filename(10, "RETAIL", 1),
    ]
    assert names[0] == "company_pay_statements.00001.SALW.p0001.jsonl"
    assert sorted(names) == names


def test_stringify_top_level_money_keeps_types_by_depth():
    row = {
        "grosswagescurrent": 5026.2,
        "payrate": 0.0,
        "pretax": False,
        "city": "Toronto",
        "accruals": [{"amountcurrent": 5.76}],
    }
    out = m._stringify_top_level_money(row)
    assert out["grosswagescurrent"] == "5026.2"
    assert out["payrate"] == "0.0"
    assert out["pretax"] is False
    assert out["city"] == "Toronto"
    # nested money must stay numeric, and the nesting must not be flattened
    assert isinstance(out["accruals"][0]["amountcurrent"], float)
    assert out["accruals"][0]["amountcurrent"] == 5.76


def test_stringify_top_level_money_passes_through_none_and_strings():
    row = {"grosswagesytd": None, "netpayytd": "1234.50"}
    out = m._stringify_top_level_money(row)
    assert out["grosswagesytd"] is None
    assert out["netpayytd"] == "1234.50"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v`
Expected: FAIL with `AttributeError: module 'ukg_extract_pipeline_dashboard' has no attribute '_pay_group_slug'`

- [ ] **Step 3: Implement the three helpers in `ukg_extract_pipeline_dashboard.py`**

`_pay_group_slug` — map every character outside `[A-Za-z0-9._-]` to `_`, then strip leading dots so the result can never be `.` or `..`, then fall back to `"_"` when nothing survives:

```python
_SLUG_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def _pay_group_slug(pay_group: str) -> str:
    slug = _SLUG_UNSAFE.sub("_", str(pay_group)).lstrip(".")
    return slug or "_"
```

`_page_filename(sequence: int, pay_group: str, page: int) -> str` — 5-digit zero-padded global sequence, then the slug, then the page number, fixed prefix `company_pay_statements.`, suffix `.jsonl`.

`_stringify_top_level_money(row: dict) -> dict` — return a new dict where a value becomes `str(v)` **only** when its key is in `MONEY_FIELDS` and `isinstance(v, (int, float))`; every other value (including nested dicts and lists) is passed through untouched. Add `import re` at the top of the module.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: filename and money-shape helpers for direct pay-statement pages"
```

---

### Task 2: Page writing and stale-file clearing

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (stage-2 section)
- Test: `tests/test_company_pay_statements_files.py` (append)

**Interfaces:**
- Consumes: nothing from Task 1.
- Produces:
  - `_write_page(table_dir: Path, filename: str, rows: list[dict]) -> int` — returns bytes written
  - `_clear_pay_statement_files(table_dir: Path) -> int` — returns the number of files removed

- [ ] **Step 1: Write the failing tests**

```python
def test_write_page_writes_compact_one_object_per_line(tmp_path):
    rows = [{"a": 1}, {"b": "x"}]
    name = "company_pay_statements.00001.SALW.p0001.jsonl"
    size = m._write_page(tmp_path, name, rows)
    written = tmp_path / name
    # compact separators, one JSON object per line, trailing newline
    assert written.read_text(encoding="utf-8") == '{"a":1}\n{"b":"x"}\n'
    assert size == written.stat().st_size


def test_clear_removes_pages_and_legacy_consolidated_file(tmp_path):
    page = tmp_path / "company_pay_statements.00001.SALW.p0001.jsonl"
    legacy = tmp_path / "company_pay_statements.jsonl"
    keep = tmp_path / "pay_register.csv"
    for path in (page, legacy, keep):
        path.write_text("x", encoding="utf-8")

    assert m._clear_pay_statement_files(tmp_path) == 2
    assert not page.exists()
    assert not legacy.exists()   # the glob alone would NOT match this name
    assert keep.exists()


def test_clear_tolerates_a_missing_directory(tmp_path):
    assert m._clear_pay_statement_files(tmp_path / "nope") == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v -k "write_page or clear"`
Expected: FAIL with `AttributeError: ... has no attribute '_write_page'`

- [ ] **Step 3: Implement both functions**

`_write_page` — open `table_dir / filename` for writing (`encoding="utf-8"`), write one `json.dumps(row, separators=(",", ":"), ensure_ascii=False)` plus `"\n"` per row, close, and return the file's size via `.stat().st_size`.

`_clear_pay_statement_files` — remove both `table_dir.glob("company_pay_statements.*.jsonl")` and the explicit `table_dir / "company_pay_statements.jsonl"` (the glob requires the extra `.`, so the legacy name is missed otherwise), returning the count removed. Return `0` when the directory does not exist.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v`
Expected: PASS (7 tests)

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: write pay-statement pages in place and clear stale files"
```

---

### Task 3: The direct stage runner

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (stage-2 section)
- Test: `tests/test_company_pay_statements_files.py` (append)

**Interfaces:**
- Consumes: `_pay_group_slug`, `_page_filename`, `_stringify_top_level_money` (Task 1); `_write_page`, `_clear_pay_statement_files` (Task 2); existing `_CACHE` (`:58`), `_client()` (`:217`), `_range()` (`:206`), `_extract_root()` (`:460`), `DATASET` (`:457`), `JsonBodyPagePaginator` (`:66`).
- Produces: `_run_company_pay_statements(*, progress: bool = False) -> dict` returning `{"pages": int, "rows": int, "bytes": int}`.

- [ ] **Step 1: Write the failing tests**

```python
class _FakeClient:
    """Yields pre-canned pages per pay group; records the bodies it was given."""

    def __init__(self, pages_by_group):
        self.pages_by_group = pages_by_group
        self.bodies = []

    def paginate(self, path, *, method, json, paginator):
        self.bodies.append(json)
        yield from self.pages_by_group[json["payGroup"]]


def _stage_two_env(monkeypatch, tmp_path, pages_by_group, pay_groups=("SALW",)):
    """Point the runner at tmp_path and a fake client; return (client, table_dir)."""
    client = _FakeClient(pages_by_group)
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: client)
    monkeypatch.setattr(m._CACHE, "pay_groups", list(pay_groups), raising=False)
    monkeypatch.setitem(m._CACHE, "pay_groups", list(pay_groups))
    return client, tmp_path / "ukg_extracts" / "company_pay_statements"


def test_run_writes_one_file_per_page(tmp_path, monkeypatch):
    _, table_dir = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}], [{"grosswagescurrent": 2.5}]]},
    )
    summary = m._run_company_pay_statements()

    assert sorted(p.name for p in table_dir.glob("*.jsonl")) == [
        "company_pay_statements.00001.SALW.p0001.jsonl",
        "company_pay_statements.00002.SALW.p0002.jsonl",
    ]
    assert summary["pages"] == 2
    assert summary["rows"] == 2
    assert summary["bytes"] == sum(p.stat().st_size for p in table_dir.glob("*.jsonl"))


def test_trailing_empty_page_writes_no_file_and_leaves_no_gap(tmp_path, monkeypatch):
    """An exact multiple of per_Page makes the paginator probe an empty page."""
    _, table_dir = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}], []], "RETAIL": [[{"grosswagescurrent": 9.5}]]},
        pay_groups=("SALW", "RETAIL"),
    )
    summary = m._run_company_pay_statements()

    # the empty page produced no file, and RETAIL continued the sequence unbroken
    assert sorted(p.name for p in table_dir.glob("*.jsonl")) == [
        "company_pay_statements.00001.SALW.p0001.jsonl",
        "company_pay_statements.00002.RETAIL.p0001.jsonl",
    ]
    assert summary["pages"] == 2


def test_missing_pay_groups_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setitem(m._CACHE, "pay_groups", None)
    with pytest.raises(RuntimeError, match="paygroup_payperiods"):
        m._run_company_pay_statements()


def test_api_failure_propagates(tmp_path, monkeypatch):
    class _Boom(_FakeClient):
        def paginate(self, path, *, method, json, paginator):
            raise RuntimeError("upstream 500")
            yield  # pragma: no cover

    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: _Boom({}))
    monkeypatch.setitem(m._CACHE, "pay_groups", ["SALW"])
    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_company_pay_statements()
```

Add `import pytest` and `import ukg_extract_pipeline_dashboard as m` to the test module's imports.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v -k run or missing or failure`
Expected: FAIL with `AttributeError: ... has no attribute '_run_company_pay_statements'`

- [ ] **Step 3: Implement `_run_company_pay_statements`**

Read `_CACHE.get("pay_groups")` and raise `RuntimeError("run stage paygroup_payperiods first")` when it is `None` (same message as `:323`). Build `table_dir = _extract_root() / DATASET / "company_pay_statements"`, call `_clear_pay_statement_files(table_dir)`, then `mkdir(parents=True, exist_ok=True)`.

For each pay group, POST to `"payroll/v1/companies/pay-statements"` with the same body as today (`:327-334`) and the same `JsonBodyPagePaginator()`, and for each yielded page: apply `_stringify_top_level_money` to every row; **if the page is empty, skip it without touching the sequence counter**; otherwise increment the global sequence, write `_page_filename(sequence, pay_group, page_number)` via `_write_page`, and accumulate rows and bytes. When `progress` is true, print the pay group, page number, row count, and bytes for each page written.

Return `{"pages": pages_written, "rows": rows_written, "bytes": bytes_written}`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v`
Expected: PASS (11 tests)

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: run company pay statements as a direct per-page writer"
```

---

### Task 4: Metric rows for a direct stage

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (stage-2 section)
- Test: `tests/test_company_pay_statements_files.py` (append)

**Interfaces:**
- Consumes: the summary dict from `_run_company_pay_statements` (Task 3); `save_metrics_to_sqlite` from `metrics_logger`.
- Produces: `_pay_statement_metric_rows(summary: dict, *, duration_sec: float, failed: bool = False, exception: str | None = None) -> list[dict]` — exactly two rows keyed for `metrics_logger.save_metrics_to_sqlite`.

- [ ] **Step 1: Write the failing tests**

```python
def test_metric_rows_satisfy_dashboard_aggregations():
    rows = m._pay_statement_metric_rows(
        {"pages": 3, "rows": 1500, "bytes": 4096}, duration_sec=12.5
    )
    assert {r["step"] for r in rows} == {"extract", "load_job:company_pay_statements"}
    # the dashboard sums total_rows only for step == "extract" ...
    assert sum(r["total_rows"] or 0 for r in rows if r["step"] == "extract") == 1500
    # ... and bytes only for steps starting with "load_job:"
    assert sum(
        r["file_size_bytes"] or 0 for r in rows if r["step"].startswith("load_job:")
    ) == 4096
    # a per-stage load_id would inflate df["load_id"].nunique()
    assert all(r["load_id"] is None for r in rows)
    assert all(r["stage_name"] == "company_pay_statements" for r in rows)


def test_metric_rows_are_bindable_by_sqlite(tmp_path):
    from metrics_logger import save_metrics_to_sqlite

    rows = m._pay_statement_metric_rows(
        {"pages": 1, "rows": 2, "bytes": 3}, duration_sec=1.0
    )
    # a partial dict raises sqlite3.ProgrammingError; this must not
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / "m.sqlite"))
    assert (tmp_path / "m.sqlite").exists()


def test_metric_rows_flag_failure():
    rows = m._pay_statement_metric_rows(
        {"pages": 1, "rows": 2, "bytes": 3},
        duration_sec=1.0,
        failed=True,
        exception="upstream 500",
    )
    assert all(r["has_exception"] == 1 for r in rows)
    assert any(r["exception"] == "upstream 500" for r in rows)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v -k metric_rows`
Expected: FAIL with `AttributeError: ... has no attribute '_pay_statement_metric_rows'`

- [ ] **Step 3: Implement `_pay_statement_metric_rows`**

Return two dicts carrying **all fifteen** `job_metrics` columns (`metrics_logger.py:73-92`): `recorded_at` (UTC ISO), `pipeline_name="ukg_extracts_pipeline"`, `stage_name="company_pay_statements"`, `load_id=None`, `started_at`/`finished_at` (`None` is acceptable; set them only if the runner reports them), `duration_sec`, `has_exception` (`1` when `failed`), `exception`, `job_id=None`, `job_state`.

Row one: `step="extract"`, `total_rows=summary["rows"]`, `job_count=summary["pages"]`, `file_size_bytes=None`.
Row two: `step="load_job:company_pay_statements"`, `job_state="loaded"`, `file_size_bytes=summary["bytes"]`, `total_rows=None`, `job_count=summary["pages"]`.

Add `save_metrics_to_sqlite` to the module's `metrics_logger` import at `:51`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v`
Expected: PASS (14 tests)

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: record metrics for the direct pay-statements stage"
```

---

### Task 5: Wire into `load_all`, guard consolidation, update the docstring

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` — `DIRECT_STAGES`/`_run_direct_stage` near `:509`, `load_all` (`:537-572`), `_consolidate_table` (`:466`), module docstring (`:6`, `:14`)
- Test: `tests/test_company_pay_statements_files.py` (append)

**Interfaces:**
- Consumes: `_run_company_pay_statements`, `_pay_statement_metric_rows` (Tasks 3–4); `save_metrics_to_sqlite`.
- Produces: `DIRECT_STAGES: frozenset[str]`, `DIRECT_STAGE_FUNCS: dict[str, Callable[..., dict]]`, `_run_direct_stage(name: str, *, progress: bool = False, db_path: str = "pipeline_metrics.sqlite") -> None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_consolidate_skips_pay_statements_and_keeps_the_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    table_dir = tmp_path / "ukg_extracts" / "company_pay_statements"
    table_dir.mkdir(parents=True)
    pages = [
        table_dir / "company_pay_statements.00001.SALW.p0001.jsonl",
        table_dir / "company_pay_statements.00002.SALW.p0002.jsonl",
    ]
    for page in pages:
        page.write_text('{"a":1}\n', encoding="utf-8")

    m.consolidate_all(stages=["company_pay_statements"])

    # not merged into one file, and critically not unlinked
    assert sorted(p.name for p in table_dir.glob("*")) == sorted(p.name for p in pages)


def test_load_all_dispatches_stage_two_without_pipeline_run(monkeypatch):
    seen = {}

    def fake_runner(*, progress=False):
        seen["progress"] = progress
        return {"pages": 2, "rows": 10, "bytes": 100}

    monkeypatch.setitem(m.DIRECT_STAGE_FUNCS, "company_pay_statements", fake_runner)
    monkeypatch.setattr(m.dlt, "pipeline", lambda **kwargs: object())
    monkeypatch.setattr(
        m, "save_metrics_to_sqlite", lambda rows, db_path=None: seen.setdefault("rows", rows)
    )

    m.load_all(stages=["company_pay_statements"])

    assert seen["progress"] is False
    assert seen["rows"]  # metrics were recorded for the direct stage


def test_direct_stage_records_failure_metrics_and_reraises(monkeypatch):
    seen = {}

    def boom(*, progress=False):
        raise RuntimeError("upstream 500")

    monkeypatch.setitem(m.DIRECT_STAGE_FUNCS, "company_pay_statements", boom)
    monkeypatch.setattr(
        m, "save_metrics_to_sqlite", lambda rows, db_path=None: seen.setdefault("rows", rows)
    )

    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_direct_stage("company_pay_statements")
    assert any(r["has_exception"] == 1 for r in seen["rows"])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_company_pay_statements_files.py -v -k "consolidate or load_all or direct_stage"`
Expected: FAIL with `AttributeError: ... has no attribute 'DIRECT_STAGE_FUNCS'`

- [ ] **Step 3: Implement the wiring**

- `DIRECT_STAGES = frozenset({"company_pay_statements"})` and `DIRECT_STAGE_FUNCS = {"company_pay_statements": _run_company_pay_statements}`.
- `_run_direct_stage` — time the call with `pendulum.now("UTC")` (already imported at `:44`), call the stage function, then on success call `save_metrics_to_sqlite(_pay_statement_metric_rows(summary, duration_sec=elapsed))`; on exception call the same builder with `failed=True, exception=str(exc)`, then re-raise.
- `_consolidate_table` — add an early `return` when `table in DIRECT_STAGES`, so both `load_all` (`:570`) and `consolidate_all()` (`:502-506`) are covered by the one guard.
- `load_all` — inside the stage loop, branch before creating `info`: when `name in DIRECT_STAGES`, call `_run_direct_stage(name, progress=progress)` and `continue`, so neither `pipeline.run()` nor the `finally: record_pipeline_metrics(...)` (`:567-572`) nor `print(info)` (`:569`) touches a direct stage.
- Module docstring — line `:6` becomes `2. company_pay_statements  one POST per pay group -> one NDJSON file per page`, and line `:14` becomes `Files land under {bucket_url}/ukg_extracts/ (see .dlt/config.toml); company_pay_statements writes one file per API page`.

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: PASS — the new tests plus every pre-existing test, notably `tests/test_dashboard_standalone.py` (which pins the canonical module path).

- [ ] **Step 5: Commit**

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_company_pay_statements_files.py
git commit -m "feat: dispatch stage 2 through the direct per-page writer"
```

---

## Notes for the executor

- `.dlt/config.toml` currently points `bucket_url` at `file:///home/sisaacson/Projects/ukgprodataloader/ukg_extracts`, so `_extract_root()` already ends in `/ukg_extracts` and the table directory resolves to `.../ukg_extracts/ukg_extracts/company_pay_statements`. That is where the current dlt output lands too — the path is unchanged by this work. Tests monkeypatch `_extract_root`, so they are independent of it.
- `datachecks/validate_paydates_and_paygroups.py` takes a single JSONL file and recurses into nested structures. With real nesting it will now inspect fields it previously could not see inside escaped strings. Re-run it against a new page file after the first real run rather than assuming it still passes; adapting it to a directory/glob is optional follow-up, not part of this plan.
- A cancelled or failed run leaves a truncated set of page files with the previous set already deleted, and nothing marks a run complete. That is the approved behaviour, not a defect to fix in this plan.
