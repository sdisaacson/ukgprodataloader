# Workspaces Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-tenant Workspaces pages: python-joined Arrow tables (`employees`, `pay_events`) plus every raw extract CSV as Perspective panel sources, with named panel layouts saved to the browser's localStorage.

**Architecture:** `console/joindata.py` builds and caches joined Arrow IPC tables under `<extracts_root>/<slug>/joined/`, refreshed when source CSVs change. Two guarded API endpoints list tables and serve joined-cache bytes (raw tables keep using the existing `/files/data`). A new React page shares one Perspective worker across `<perspective-viewer>` panels and persists layouts as `{name → {panels}}` in localStorage.

**Tech Stack:** pyarrow (already a dependency via dlt), FastAPI, React (no bundler stack, self-hosted perspective 5.12.0 assets), localStorage.

**Spec:** `docs/superpowers/specs/2026-12-24-workspaces-design.md`

## Global Constraints

- Every CSV read for joined tables uses all-string conversion (`pa.csv.ConvertOptions(column_types=…)`), same as `/files/data`.
- Both new endpoints carry `dependencies=[Depends(roles.guard_tenant)]`; the data endpoint serves only names in the exact allowlist (`employees`, `pay_events`) — never a path built from query input.
- Workspace layouts live only in localStorage (`workspaces:<slug>`); no server-side workspace storage.
- No new npm or Python dependencies.
- Column collisions in joins resolve by prefixing non-key columns with `<source>__`; key columns stay unprefixed.
- Run tests with `uv run pytest` from the project root; never bundle a `git commit` into the same Bash call as a test run.
- Commit messages end with `Co-Authored-By: Claude Code <noreply@anthropic.com>`.
- `docs/` is gitignored but tracked: use `git add -f docs/...` for files there.

## Review Focus

1. **Delivered/encrypted tenant** (raw CSVs gone after compress): the tables endpoint must return joined entries from cache and an empty raw list — a 200, never a 500. Pinned by Task 2's empty-extracts test and Task 1's missing-source test.
2. **Column collisions across joined sources** (`company_id` exists in many tables): every non-key column prefixed, so the built table has no duplicate field names. Pinned by Task 1's no-duplicate-fields test.
3. **Listing cost**: the tables endpoint must not parse full 200k-row CSVs for metadata — cols come from a header-line read only. Pinned by Task 2's cols test on a quoted-header CSV.
4. **Cache-serving allowlist**: `?table=../x`, `?table=raw:pay_register`, or any non-allowlisted name is a 404 and never touches the filesystem as a path. Pinned by Task 2's 404 tests.
5. **Corrupt localStorage must not whitescreen the page**: unparsable or wrong-shaped saved state falls back to an empty saved list with the page still usable. Pinned by Task 4's harness check with garbage in the key.

---

### Task 1: `console/joindata.py` — joined Arrow tables with cache

**Files:**
- Create: `console/joindata.py`
- Test: `tests/console/test_joindata.py`

**Interfaces:**
- Consumes: `pa` (pyarrow), `console.extractfiles` conventions (`<tables_dir>/<table>/<table>.csv`).
- Produces (Task 2 consumes these):
  - `EMPLOYEE_SOURCES: tuple[str, ...]` = `("person_details", "employee_employment_details", "employee_compensation_details", "employee_demographic_details", "employee_education", "employee_job_history_details")`
  - `JOINED_NAMES: tuple[str, ...]` = `("employees", "pay_events")`
  - `joined_dir(extracts_root, slug) -> Path` = `Path(extracts_root) / slug / "joined"`
  - `cache_path(extracts_root, slug, name) -> Path | None` — the cache file path for an allowlisted name, else `None`
  - `refresh(extracts_root, slug) -> list[dict]` — rebuilds missing/stale caches, returns one entry per built table: `{"name": str, "rows": int, "cols": int, "built_at": float, "stale": False}` (epoch mtime of the cache file)
  - internal builders `_read_csv(path) -> pa.Table`, `_build_employees(tables_dir) -> pa.Table | None`, `_build_pay_events(tables_dir) -> pa.Table | None`

- [ ] **Step 1: Write the failing tests**

`tests/console/test_joindata.py` seeds tiny CSVs under `tmp_path/"extracts"/"acme"/"data_extracts"/"ukg_extracts"/<table>/<table>.csv` and asserts:

- `test_employees_outer_join_prefixed_columns` — seed `person_details` (`employee_id,first_name`: `E1,Ann`) and `employee_employment_details` (`employee_id,company_id`: `E1,C1` plus `E2,C2` with no person row): result has 2 rows (outer join), one `employee_id` column, `person__first_name` and `employment__company_id` columns, and no duplicate field names.
- `test_pay_events_multiplies_per_deduction` — seed `pay_register` (`employee_id,pay_date,check_amount`: `E1,2026-01-15,100` / `E2,2026-01-15,200`) and `payroll_deductions_history` (`employee_id,pay_date,benefit_amount`: `E1,2026-01-15,10` / `E1,2026-01-15,20`): result has 3 rows (E1 × 2, E2 × 1 with null `deductions__benefit_amount`), columns prefixed `register__` / `deductions__`.
- `test_all_columns_are_strings` — every field type of both built tables is `pa.string()`.
- `test_missing_sources_are_skipped` — only `person_details` seeded: `employees` still builds with `person__`-prefixed columns and matching row count.
- `test_no_sources_builds_nothing` — nothing seeded: `refresh` returns `[]` and `joined_dir` holds no `.arrow` files.
- `test_cache_written_and_reused_until_source_changes` — after a first `refresh`, a second `refresh` without source changes leaves the cache file's `st_mtime` unchanged; after `os.utime` on a source CSV (newer mtime), `refresh` rebuilds (cache mtime changes) and reports `stale: False` in the returned entry.
- `test_cache_path_allowlist` — `cache_path(root, "acme", "employees")` is under `joined_dir`; `cache_path(root, "acme", "../x")`, `("raw:pay_register")`, and `("pay_register")` each return `None`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/console/test_joindata.py -x -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'console.joindata'`

- [ ] **Step 3: Implement `console/joindata.py`**

Body notes the signature and tests leave open:

- `_read_csv`: header schema read via `pa.csv.read_csv(path)`, then re-read with `ConvertOptions(column_types={name: pa.string()})` (mirror `console/api.py` `/files/data`).
- `_prefix(table, source, key_columns)`: rename every non-key field to `f"{source}__{name}"`.
- `_build_employees`: read each existing source (missing dir/file → skip); sequentially `left.join(right, keys="employee_id", join_type="full outer")`; first source `person_details` when present, others in `EMPLOYEE_SOURCES` order; sort by `employee_id`.
- `_build_pay_events`: register ⋈ deductions on `["employee_id", "pay_date"]`, `join_type="full outer"`; keys unprefixed.
- Cache write: `pa.ipc.new_file` to `<name>.arrow.tmp` then `os.replace` (atomic).
- `refresh`: for each name in `JOINED_NAMES`, rebuild when cache missing or `max(source mtimes) > cache mtime`; read back rows/cols via `pa.ipc.open_file` (sum batch `num_rows`, `len(schema)`); entries carry `built_at=cache st_mtime`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/console/test_joindata.py -x -q`
Expected: PASS (all listed tests)

- [ ] **Step 5: Commit**

```bash
git add console/joindata.py tests/console/test_joindata.py
git commit -m "feat: joindata builds cached joined arrow tables per tenant"
```

### Task 2: workspaces endpoints

**Files:**
- Modify: `console/api.py` (append after the `/files/data` route)
- Test: `tests/console/test_api_workspaces.py`

**Interfaces:**
- Consumes: Task 1's `joindata.refresh`, `joindata.cache_path`, `joindata.JOINED_NAMES`; `extractfiles.discover_files`, `extractfiles.extract_tables_dir`, `extractfiles.read_row_counts`; the `app`/`client` fixture pattern from `tests/console/test_api_files.py`.
- Produces:
  - `GET /api/tenants/{slug}/workspaces/tables` → `{"tables": [entry, …]}`; joined entries from `refresh` gain `"kind": "joined"`; raw entries are `{"name": <table dir name>, "kind": "raw", "rel": <table>/<file>, "rows": int | None, "cols": int, "built_at": None, "stale": None}` — rows from `read_row_counts(tables_dir)["files"][rel]` when present, cols from the header line.
  - `GET /api/tenants/{slug}/workspaces/data?table=…` → Arrow IPC bytes, `media_type="application/vnd.apache.arrow.file"` (copy the `files/data` response block); 404 `{"error": "unknown table"}` for any non-allowlisted name.
  - module helper `_csv_columns(path) -> list[str]` — header line only, via `csv.reader` on the first row (no full parse), `[]` on unreadable.

- [ ] **Step 1: Write the failing tests**

`tests/console/test_api_workspaces.py` reuses the fixture pattern from `test_api_files.py` (`app`, `client`, `create_retail`, `_use_extracts_root`) and asserts:

- `test_tables_lists_joined_and_raw` — seed `person_details` (with `employee_id` column) and a plain `pay_register` CSV: response lists one `kind: "joined"` entry named `employees` and one `kind: "raw"` entry with `rel == "pay_register/pay_register.csv"` and `cols` matching the seeded header width.
- `test_tables_empty_extracts_is_200_empty` — no extracts seeded: `{"tables": []}`.
- `test_tables_cols_from_quoted_header` — seed a CSV whose header has a quoted field containing a comma: `cols` counts the parsed header fields, not commas.
- `test_data_serves_joined_arrow` — `GET …/workspaces/data?table=employees` is 200, media type `application/vnd.apache.arrow.file`, and `pa.ipc.open_file` reads back the seeded person row.
- `test_data_unknown_table_is_404` — `?table=nonexistent`, `?table=../x`, and `?table=raw:pay_register` are each 404 with `{"error": "unknown table"}`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/console/test_api_workspaces.py -x -q`
Expected: FAIL with 404s (routes do not exist)

- [ ] **Step 3: Implement the two routes and `_csv_columns` in `console/api.py`**

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/console/test_api_workspaces.py -x -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add console/api.py tests/console/test_api_workspaces.py
git commit -m "feat: workspaces tables and joined-data endpoints"
```

### Task 3: shared Perspective loader, Workspaces page, route, link

**Files:**
- Create: `frontend/src/perspective.js`
- Modify: `frontend/src/pages/Viewer.jsx` (loader moves out; imports from the new module)
- Create: `frontend/src/pages/Workspaces.jsx`
- Modify: `frontend/src/App.jsx` (route `<Route path="/tenants/:slug/workspaces" element={<Workspaces />} />`)
- Modify: `frontend/src/pages/Tenant.jsx` (link to it beside the files link)

**Interfaces:**
- Consumes: Task 2's endpoints; `apiFetch`/`apiFetchRaw` from `frontend/src/api.js`.
- Produces: `frontend/src/perspective.js` exporting `loadScript(src) -> Promise`, `loadStylesheet(href)`, `loadClient() -> Promise<module>` (the exact code moved from `Viewer.jsx` lines 10–49).

- [ ] **Step 1: Create `frontend/src/perspective.js` and slim `Viewer.jsx` to import from it** — `Viewer.jsx` keeps its meta/data fetch and viewer wiring; delete its local `loadScript`/`loadStylesheet`/`loadClient`/`clientPromise`.

- [ ] **Step 2: Create `frontend/src/pages/Workspaces.jsx`**

Body the signatures leave open:

- State: `tables` (`null` until fetched), `panels` (array of `{id, table: {name, kind, rel}}`), `saved` (parsed `localStorage["workspaces:<slug>"]`, `{}` fallback).
- `ensureTable(table)`: lazily fetch bytes — joined names hit `/api/tenants/${slug}/workspaces/data?table=<name>`, raw hits `/api/tenants/${slug}/files/data?file=<rel>` — then `worker.table(buffer, {name})` on one shared worker; cache named tables in a ref map.
- Panel: `<perspective-viewer>` per panel; on mount `viewer.load(table)` then `viewer.restore(config)` when rendering a saved workspace; plugin bar picks grid vs chart; remove button; narrow/wide toggle (grid-column span).
- Header: table picker (two groups: Joined tables, Raw extracts), Save (prompts for a name, stores `{panels: [{table, config}]}` with each `config = await viewer.save()`), workspace list with Load/Delete.
- All `localStorage` reads wrapped in try/catch: unparsable or wrong-shaped data → `{}` (Review Focus 5).

- [ ] **Step 3: Wire route in `App.jsx` and add the tenant-page link**

- [ ] **Step 4: Build to verify it compiles**

Run: `cd frontend && npm run build`
Expected: build completes with no errors

- [ ] **Step 5: Commit**

```bash
git add frontend/src/perspective.js frontend/src/pages/Viewer.jsx frontend/src/pages/Workspaces.jsx frontend/src/App.jsx frontend/src/pages/Tenant.jsx
git commit -m "feat: workspaces page with saved panel layouts"
```

### Task 4: harness verification, full suite, image rebuild

**Files:**
- Create (throwaway, deleted after): `frontend/harness/` (vite harness page for Workspaces, as done for Metrics)

**Interfaces:**
- Consumes: Tasks 1–3.

- [ ] **Step 1: Harness-verify the page** — vite dev server + generated HTML that monkeypatches `window.fetch` to serve real payloads (tables JSON computed offline via `joindata.refresh` on seeded CSVs; Arrow bytes via `pa.ipc.new_file`) and imports the real `Workspaces.jsx`; headless chrome (pinned chromium_headless_shell-1260) screenshot plus `--enable-logging=stderr` console capture. The harness script, after load, drives: add an `employees` panel, click Save with a scripted name, then reads `localStorage["workspaces:<slug>"]` back and logs `HARNESS-PASS` only if the saved JSON contains the panel config; also pre-seed the localStorage key with garbage `{` and confirm the page still renders (Review Focus 5). Expected: screenshot shows the panel grid with data, stderr contains `HARNESS-PASS`, no `Uncaught` errors.

- [ ] **Step 2: Full suite**

Run: `uv run pytest -q`
Expected: all pass (372 + new tests)

- [ ] **Step 3: Rebuild the dev stack** — `podman compose -f dev-compose.yaml build backend frontend`, then `up -d` with `ADMIN_USER_IDS=user_3NjxfUATaUMmYsyUySznPGpNMCb` inline; after the backend-only recreate, `podman compose -f dev-compose.yaml restart frontend`; smoke-test `curl -s localhost:8000/api/tenants/testtenant/workspaces/tables` (expects JSON with joined entries once testtenant extracts exist; 401 without auth is acceptable for smoke).

- [ ] **Step 4: Delete the harness, commit any stragglers**

```bash
rm -rf frontend/harness
git add -A
git commit -m "chore: workspaces verified in harness"
```
