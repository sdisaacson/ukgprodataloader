# Console File-Size Units & Metrics Links Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Human-readable file sizes on the Extract Files page, scaled units on the 📊 metrics dashboard, and tenant-mode links from the dashboard to the Extract Files and tenant settings pages.

**Architecture:** One shared formatter (`format_bytes` in `console/extractfiles.py`) feeds both surfaces — as a Jinja filter for the files page, as a direct import in the marimo notebook. The notebook's header grows tenant links gated by a new `is_valid_slug` helper in `console/metricsdb.py` so standalone/invalid-slug mode renders no links.

**Tech Stack:** FastAPI + Jinja2 (console), marimo + pandas + plotly (notebook), pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-console-file-size-units-design.md`

## Global Constraints

- Units are 1024-based with SI labels (KB/MB/GB) — never MiB/KiB (spec: Approaches #4).
- `format_bytes`: integers for bytes (`512 B`, comma-grouped `1,023 B`), one decimal for KB and up (`5.0 MB`, `3.2 GB`), clamped at TB (`1,024.0 TB`).
- The stage summary table's `volume_mb` column stays numeric — do not humanize it (spec: Anti-goals).
- No changes to `metrics_logger.py` or the SQLite schema (spec: Non-goals).
- marimo cells are hand-edited: keep each cell's single return tuple in sync with names it defines, keep imports inside the cell that uses them, never share underscore-prefixed names across cells.
- Run all tests from the repo root with `uv run pytest`.
- Every commit message ends with `Co-Authored-By: Claude Code <noreply@anthropic.com>`.

## Review Focus

- Zero or empty volumes: a 0-byte file and an empty metrics DB must read `0 B`, never `0.0 KB` or `0.00 MB` — pinned by Task 1's `test_format_bytes_zero` and the Task 3 stat tile calling `format_bytes(total_bytes)` directly (pandas `sum()` of empty/all-null is `0.0`).
- Exact unit boundaries: 1024 → `1.0 KB` (not `1 KB`), 1024⁴ → `1.0 TB`, 1024⁵ clamps — pinned by Task 1's parametrized cases.
- Non-numeric-looking inputs that are numeric: pandas/numpy float64 sums and plain floats must format identically — pinned by Task 1's float case.
- Standalone or invalid `?tenant=`: the dashboard must render no tenant links (it isn't a tenant page) — pinned by Task 4's `is_valid_slug` tests and the empty-markdown fallback.
- Exact bytes stay recoverable from the files page: the hover `title` keeps the raw count — pinned by Task 2's `title="{size} bytes"` assertion.

---

### Task 1: `format_bytes` formatter

**Files:**
- Modify: `console/extractfiles.py`
- Test: `tests/console/test_extractfiles.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `format_bytes(n: int | float) -> str` in `console/extractfiles.py` — 1024-based, units `("B", "KB", "MB", "GB", "TB")`, `",.0f"` for B, `",.1f"` for the rest, clamped at TB. Tasks 2 (Jinja filter) and 3 (notebook stat tile) consume this exact name.

- [ ] **Step 1: Write the failing tests** — append to `tests/console/test_extractfiles.py` (extend its existing import line with `format_bytes`):

```python
@pytest.mark.parametrize("n, expected", [
    (0, "0 B"),
    (512, "512 B"),
    (1023, "1,023 B"),
    (1024, "1.0 KB"),
    (1536, "1.5 KB"),
    (5 * 1024**2, "5.0 MB"),
    (2.5 * 1024**2, "2.5 MB"),
    (int(3.2 * 1024**3), "3.2 GB"),
    (1024**4, "1.0 TB"),
    (1024**5, "1,024.0 TB"),  # clamps at TB
])
def test_format_bytes_scales_from_bytes(n, expected):
    assert format_bytes(n) == expected
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/console/test_extractfiles.py -v`
Expected: FAIL — `ImportError: cannot import name 'format_bytes'`

- [ ] **Step 3: Implement** at the end of `console/extractfiles.py`:

```python
_UNITS = ("B", "KB", "MB", "GB", "TB")


def format_bytes(n: int | float) -> str:
    """Human-readable size, 1024-based with SI labels: 512 B, 5.0 MB, 3.2 GB."""
    size = float(n)
    for unit in _UNITS:
        if size < 1024 or unit == "TB":
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.1f} {unit}"
        size /= 1024
```

- [ ] **Step 4: Run to verify pass**

Run: `uv run pytest tests/console/test_extractfiles.py -v`
Expected: PASS (all, including pre-existing tests)

- [ ] **Step 5: Commit**

```bash
git add console/extractfiles.py tests/console/test_extractfiles.py
git commit -m "feat: shared human-readable byte formatter

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: Files page renders human-readable sizes

**Files:**
- Modify: `console/app.py:72` (right after `templates = Jinja2Templates(...)`) and its import at `console/app.py:14`
- Modify: `console/templates/files.html:18`
- Test: `tests/console/test_console_files.py`

**Interfaces:**
- Consumes: `format_bytes` (Task 1), registered under the Jinja filter name `filesize`.
- Produces: files page `<td>` cells showing e.g. `2.5 KB` with `title="{raw} bytes"`.

- [ ] **Step 1: Write the failing test** — append to `tests/console/test_console_files.py`:

```python
def test_files_page_sizes_are_human_readable(seeded_client):
    from console.extractfiles import format_bytes

    tables = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    f = tables / "paygroup_payperiods" / "paygroup_payperiods.csv"
    f.write_text("a,b\n1,2\n" + "pad," + "x" * 2556 + "\n")  # 2569 bytes -> "2.5 KB"
    page = seeded_client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert format_bytes(f.stat().st_size) in page.text
    assert f'title="{f.stat().st_size} bytes"' in page.text
    assert ">8 B<" in page.text  # the 8-byte jsonl page file
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/console/test_console_files.py::test_files_page_sizes_are_human_readable -v`
Expected: FAIL — page shows raw `2569`, no `title=` attribute, no `8 B`

- [ ] **Step 3: Register the filter and use it.** In `console/app.py`, extend the import to `from console import auth, config, extractfiles, routes`, and directly after line 72's `templates = Jinja2Templates(directory=config.TEMPLATES_DIR)` add:

```python
    templates.env.filters["filesize"] = extractfiles.format_bytes
```

In `console/templates/files.html` replace line 18 (`<td>{{ f.size }}</td>`) with:

```html
    <td title="{{ f.size }} bytes">{{ f.size|filesize }}</td>
```

- [ ] **Step 4: Run to verify pass**

Run: `uv run pytest tests/console/test_console_files.py -v`
Expected: PASS (all, including the pre-existing files-page tests)

- [ ] **Step 5: Commit**

```bash
git add console/app.py console/templates/files.html tests/console/test_console_files.py
git commit -m "feat: human-readable sizes on extract files page

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: Notebook stat tile auto-scales; chart moves to MB

**Files:**
- Modify: `metrics_dashboard.py` — stats cell (`def _(df, mo):`, lines ~134-182) and chart cell (`def _(job_df, mo, px, step_df):`, lines ~275-323)
- Test (create): `tests/test_metrics_dashboard.py`

**Interfaces:**
- Consumes: `format_bytes` (Task 1) — imported inside the stats cell.
- Produces: nothing consumed by later tasks.

- [ ] **Step 1: Write the failing smoke test** — the notebook has no cell harness (cells only run inside marimo), so pin only that the module still parses and defines an app:

```python
"""metrics_dashboard.py is a marimo notebook: cell bodies only run in the
marimo runtime, so the import smoke-test is what catches edit-time breaks."""

def test_notebook_imports_and_defines_app():
    import metrics_dashboard

    assert metrics_dashboard.app is not None
```

- [ ] **Step 2: Run to verify it passes before editing** (baseline)

Run: `uv run pytest tests/test_metrics_dashboard.py -v`
Expected: PASS — this is the baseline the Task 3/4 edits must keep green

- [ ] **Step 3: Edit the stats cell** in `metrics_dashboard.py`:
  - Add `from console.extractfiles import format_bytes` with the cell's imports.
  - Delete `total_mb = total_bytes / (1024 * 1024) if total_bytes else 0.0` — `format_bytes(0.0)` already answers `"0 B"`, so the guard is redundant.
  - Change the stat from `mo.stat(value=f"{total_mb:,.2f} MB", label="Total Loaded Volume", bordered=True)` to `mo.stat(value=format_bytes(total_bytes), label="Total Loaded Volume", bordered=True)`.
  - Update the cell's return tuple: replace `total_mb` with `format_bytes` (the cell now defines it via the import).

- [ ] **Step 4: Edit the chart cell**: rename the column and axis to MB —

```python
        job_plot_df["file_size_mb"] = job_plot_df["file_size_bytes"] / (1024 * 1024)

        fig_jobs = px.bar(
            job_plot_df.sort_values("recorded_at"),
            x="recorded_at",
            y="file_size_mb",
            color="table_name",
            title="Load Job File Sizes Over Time (MB)",
            labels={
                "file_size_mb": "File Size (MB)",
                "recorded_at": "Recorded At",
                "table_name": "Table",
            },
        )
```

(the `else: fig_jobs = px.scatter(title="No load_job rows recorded yet")` branch and the cell's return tuple stay untouched)

- [ ] **Step 5: Run smoke test to verify pass**

Run: `uv run pytest tests/test_metrics_dashboard.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add metrics_dashboard.py tests/test_metrics_dashboard.py
git commit -m "feat: metrics dashboard auto-scales volume stat, chart in MB

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: Tenant-mode links in the dashboard header

**Files:**
- Modify: `console/metricsdb.py` (new `is_valid_slug`; `resolve_metrics_db` refactored to use it)
- Modify: `metrics_dashboard.py` — first cell (`def _(mo, sqlite3):`, lines ~19-39)
- Test: `tests/console/test_metricsdb.py`

**Interfaces:**
- Consumes: nothing from Tasks 1-3.
- Produces: `is_valid_slug(slug: object) -> bool` in `console/metricsdb.py` — `isinstance(slug, str) and bool(_SLUG_RE.match(slug))`; true when `resolve_metrics_db` would return the tenant DB path.

- [ ] **Step 1: Write the failing tests** — append to `tests/console/test_metricsdb.py` (extend its existing import):

```python
@pytest.mark.parametrize("slug, expected", [
    ("retail-department", True),
    ("a", True),
    ("", False),
    ("Nope!!", False),
    ("-x", False),
    ("x-", False),
    (None, False),
    (123, False),
])
def test_is_valid_slug_mirrors_resolver(slug, expected):
    from console.metricsdb import is_valid_slug, resolve_metrics_db

    tenant_db = resolve_metrics_db("retail-department")
    resolves_to_tenant = resolve_metrics_db(slug) == tenant_db
    assert is_valid_slug(slug) is expected
    assert is_valid_slug(slug) is resolves_to_tenant  # the two never disagree
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/console/test_metricsdb.py -v`
Expected: FAIL — `ImportError: cannot import name 'is_valid_slug'`

- [ ] **Step 3: Implement** in `console/metricsdb.py` — add above `resolve_metrics_db` and refactor the resolver to use it (one source of truth):

```python
def is_valid_slug(slug: object) -> bool:
    """True when a slug resolves to a tenant DB path, not the default DB."""
    return isinstance(slug, str) and bool(_SLUG_RE.match(slug))
```

(`resolve_metrics_db`'s `if isinstance(slug, str) and _SLUG_RE.match(slug):` becomes `if is_valid_slug(slug):`)

- [ ] **Step 4: Run to verify pass**

Run: `uv run pytest tests/console/test_metricsdb.py -v`
Expected: PASS

- [ ] **Step 5: Wire the links** into the notebook's first cell. Extend its import to `from console.metricsdb import is_valid_slug, resolve_metrics_db`, bind `slug` exactly as today, and replace the `mo.hstack(...)` block with:

```python
    tenant_nav = (
        mo.md(
            f"[📁 Extract Files](/tenants/{slug}/files) · [⚙️ Tenant settings](/tenants/{slug})"
        )
        if is_valid_slug(slug)
        else mo.md("")
    )

    mo.hstack(
        [mo.md("# 📊 `dlt` Pipeline Observability Dashboard"), tenant_nav, refresh_btn],
        justify="space-between",
        align="center",
    )
```

Add `tenant_nav` to the cell's return tuple (after `refresh_btn`). Nothing else in the cell changes — the missing-DB `mo.stop` above it already prevents links for tenants with no metrics yet.

- [ ] **Step 6: Run the full suite**

Run: `uv run pytest tests/ -v`
Expected: PASS — every task green together

- [ ] **Step 7: Commit**

```bash
git add console/metricsdb.py metrics_dashboard.py tests/console/test_metricsdb.py
git commit -m "feat: dashboard header links to extract files and tenant settings

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Post-implementation visual check (manual, not a task gate)

With the console running, log in and open `/metrics?tenant=<slug>`: header shows the two links next to the refresh button, "Total Loaded Volume" reads like `3.2 GB`, chart title says MB; open the tenant's Extract Files page: sizes read like `2.5 KB` and hovering a size shows the exact byte count. Standalone mode (no `?tenant=`) shows no links.
