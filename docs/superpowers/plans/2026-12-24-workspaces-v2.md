# Workspaces v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Full-height perspective grid with a table drawer and in-browser client joins.

**Architecture:** The tables listing gains column names; both Arrow data endpoints gain a validated `rename` param so the browser can fetch join-ready sides; the page swaps the header select for a slide-in drawer, tiles live viewers full-height with a maximize toggle, and runs `worker.join` for client-join panels persisted as a new saved kind.

**Tech Stack:** FastAPI + pyarrow (rename_columns, IPC), React, perspective 5.12 self-hosted client.

**Spec:** docs/superpowers/specs/2026-12-24-workspaces-design.md (v2 section)

## Global Constraints

- Join types are exactly `inner` | `left` | `outer`; the key is one string column present in both sides under one name (client API constraint, verified).
- All CSV columns stay strings (DBA display contract) — renames must not touch types.
- `rename` parsing: pairs `old:new` split on `,`; reject empty names, duplicate targets, >4000 pairs, unknown source column → 400 `{"error": ...}`.
- localStorage shape: `workspaces:<slug>` → `{name → {panels: [...]}}`; corrupt input degrades to the valid subset, never a whitescreen.
- One broken table/panel never breaks the page or the listing.

## Review Focus

- A raw extract whose header has duplicate column names (pyarrow mangles to `a__1`) renamed via `rename=a:z` — expect: rename applies to the first `a`, others untouched, no 500.
- A saved `clientjoin` panel whose left/right table no longer exists in the listing — expect: the panel shows the load error, the rest of the workspace still loads.
- A join where BOTH sides are the same table with the same key — expect: every join fetch is rename-isolated, no worker-table name collision, result loads.
- A tenant whose joined caches were built by v1 (meta without version/columns) — expect: one silent rebuild, listing still serves with columns.
- localStorage `clientjoin` panels written by a hostile hand (`left: "x"`, `join_type: "DROP"`) — expect: dropped or reduced to valid panels, no whitescreen.

---

### Task 1: Columns in the listing + `rename` on both data endpoints

**Files:**
- Modify: `console/joindata.py` (meta v2 + columns, `_read_meta` version gate)
- Modify: `console/api.py:822-888` (listing `columns`, `rename` param both endpoints, `_parse_rename`)
- Test: `tests/console/test_joindata.py`, `tests/console/test_api_workspaces.py`

**Interfaces:**
- Consumes: existing `joindata._write_meta/_read_meta`, `cache_path`, `refresh`, `rebuild`; `api.py` `tenant_workspaces_tables_api`, `tenant_workspaces_data_api`, `tenant_file_data_api`.
- Produces: listing entries carry `columns: list[str]` (joined + raw); `GET …/workspaces/data?table=…&rename=a:b` and `GET …/files/data?file=…&rename=a:b` serve renamed Arrow; `_parse_rename(raw: str) -> dict[str, str]` raising `HTTPException(400)`.

- [ ] **Step 1: Write failing tests** — joindata: meta sidecar written with `v: 2` and `columns`; `_read_meta` returns None for a v1-style sidecar (no `v`) so refresh rebuilds. API: tables listing joined + raw entries have `columns` with the seeded header names; `/files/data?rename=employee_id:emp` returns Arrow whose first column is `emp` with values intact; malformed renames (`emp`, `:x`, `a:a,a:b`, >4000 pairs) → 400 `{"error": ...}`; `/workspaces/data?table=employees&rename=nope:x` → 400; valid rename on joined data returns renamed schema.
- [ ] **Step 2: Run to verify RED** — `uv run pytest tests/console/test_joindata.py tests/console/test_api_workspaces.py -x -q` fails on the new tests.
- [ ] **Step 3: Implement** — `_parse_rename` helper; apply in both endpoints via `table.rename_columns([renames.get(f.name, f.name) …])` before IPC write (raw) or after opening the validated cache bytes (joined: open → rename → re-serialize); meta v2.
- [ ] **Step 4: Run to verify GREEN** — same command passes; then full backend suite `uv run pytest tests/console -q`.
- [ ] **Step 5: Commit** — `feat: workspaces listing columns + rename param on arrow endpoints`.

### Task 2: Full-height grid, maximize, file drawer

**Files:**
- Modify: `frontend/src/pages/Workspaces.jsx` (layout, Panel max toggle, drawer replaces header select)

**Interfaces:**
- Consumes: Task 1 listing (`columns` unused here), existing `ensureTable`, `loadClient`.
- Produces: page shell `<header>` + `<div className="ws-area">` flex column filling the viewport; `Panel` props gain `max`, `onMax`; drawer component in-file with props `{open, onClose, onPick, joined, raw, onNewJoin}`; `addPanel(descriptor)` replaces the select's `onChange`.

- [ ] **Step 1: Write failing harness test** (frontend/harness, CDP markers `H-*`): page loads with tables fixture; drawer button opens the drawer; clicking a table entry adds a panel that mounts a viewer; ⛶ maximizes (only that panel's card visible, area-height style) and ⤡ restores; Esc closes the drawer; saved workspace still loads panels.
- [ ] **Step 2: Run to verify RED** — harness shows missing drawer markers.
- [ ] **Step 3: Implement** — flex-col 100vh shell; area overflow auto; drawer fixed right with transform transition; Panel: `max` state renders alone with `height: "100%"`, others `display:none`; replace `<select>` with drawer button + component; keep save/load/delete header controls.
- [ ] **Step 4: Verify GREEN** — harness markers all pass; `npm run build` clean.
- [ ] **Step 5: Commit** — `feat: workspaces full-height grid, maximize, table drawer`.

### Task 3: Join builder + client-join panels

**Files:**
- Modify: `frontend/src/pages/Workspaces.jsx` (builder form in drawer, `ensureTable` clientjoin branch, sanitizeSaved, tableKey)
- Test: `tests/console/test_api_workspaces.py` (rename param already covers server side; UI covered by harness)

**Interfaces:**
- Consumes: Task 1 `rename` + `columns`; `worker.join(left, right, key, {join_type})`.
- Produces: descriptor `{kind: "clientjoin", left, right, key, keyRight?, join_type}` (left/right are full table descriptors); `tableKey` returns a deterministic string for it; `ensureTable` recursively ensures renamed sides (`renames` computed by `joinRenames(left, right, key, keyRight)`), joins, caches the result under that key; `sanitizeSaved` accepts clientjoin with valid nested descriptors, string key, join_type in the three; label `A ⟕ B`.

- [ ] **Step 1: Write failing harness tests** (`H-JOIN-*`): open drawer → "new join…" → pick left/right/key/type → apply → panel mounts on the joined result (row count marker matches expectation); saved roundtrip: reload page with a saved clientjoin panel → re-executes; hostile clientjoin payload dropped by sanitize.
- [ ] **Step 2: Run to verify RED.**
- [ ] **Step 3: Implement** — builder state + form; rename computation (colliding non-key columns → `<label>__name` on both sides, `keyRight` renamed to `key`); join execution + result caching; sanitize extension.
- [ ] **Step 4: Verify GREEN** — harness + `npm run build` clean; backend suite untouched.
- [ ] **Step 5: Commit** — `feat: client-side join builder for workspaces`.

### Task 4: Real-data verification + full suites

**Files:** none (verification only)

- [ ] **Step 1:** `uv run pytest tests/console -q` green.
- [ ] **Step 2:** Rebuild dev stack image with the new frontend; against real testtenant data: drawer lists joined + raw with badges; open `employees`; client-join `employee_education ⋈ employee_compensation_details` on `employee_id` (rename prefixes verified in the panel column list); maximize/restore; save + reload the workspace.
- [ ] **Step 3:** Commit any fixes found; final review per executing-plans.
