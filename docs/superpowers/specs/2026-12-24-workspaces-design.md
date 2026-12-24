# Workspaces — design note (approved 2026-12-24)

## Intent and why

The console's extracts are nine flat UKG tables. Most analysis needs them joined:
six employee tables all carry `employee_id`, and the two pay tables share
(`employee_id`, `pay_date`). Today a user can only view one CSV at a time in the
file viewer. Workspaces let a user combine the joined views (or any single raw
table) into panel layouts inside Perspective, and save those layouts.

## Decisions the user made

- **Private, saved to the browser.** Workspaces persist in `localStorage`
  (`workspaces:<tenant-slug>`), not on the server. Tradeoff accepted: they live
  in one browser profile — another machine or cleared site data starts fresh.
- **Raw tables as panel sources** (added at approval): every extracted CSV is
  pickable alongside the joined tables.

## Approaches considered

- **A. Panel-based Workspaces page over python-joined Arrow tables (chosen).**
  Python builds wide joined tables once per extract state; the page arranges
  perspective-viewer panels over shared tables. Reuses the self-hosted
  perspective 5.12 stack and the existing Arrow-over-HTTP pattern.
- **B. Flat export** — one giant CSV/Arrow the user downloads. No in-app
  workspaces; dropped.
- **C. Official `@perspective-dev/workspace` component** — only published for
  perspective 4.5.2; the console self-hosts 5.12.0. Version mismatch; dropped.

## Design

### Joined tables (`console/joindata.py`, pyarrow)

- `employees` — outer join of `person_details`,
  `employee_employment_details`, `employee_compensation_details`,
  `employee_demographic_details`, `employee_education`,
  `employee_job_history_details` on `employee_id`. One row per employee:
  sources that ship several records per employee (education holds one row
  per degree, job_history one per job event) are deduplicated to the first
  record in file order before joining — full detail stays available in the
  raw tables. *(Amended after review: without dedupe the join fanned out
  ~29x on real data.)*
- `pay_events` — `pay_register` joined with `payroll_deductions_history` on
  (`employee_id`, `pay_date`). Rows multiply where an employee has several
  deduction codes in a period; the UI labels it
  "register + deductions (one row per employee/pay-date/deduction)".
- Column collisions (e.g. `company_id` in many sources) are resolved by
  prefixing every non-key column with its source: `person__first_name`,
  `register__check_amount`, `deductions__benefit_amount`. Keys stay unprefixed.
- All CSV columns read as strings (the DBA display contract, same as
  `/files/data`).
- Missing or malformed source tables are skipped (join what exists); no
  sources → no table. One broken table never breaks the listing.
- Cached as Arrow IPC at `<extracts_root>/<slug>/joined/<name>.arrow`, plus
  a sidecar `.meta.json` (rows, cols, source signature): the listing reads
  the sidecar, never the cache; a rebuild triggers when the source-file set
  or any mtime changes; after delivery (raw CSVs deleted) the cache keeps
  serving. *(Amended after review.)* The data endpoint refreshes before
  serving, validates the bytes, and force-rebuilds a corrupt cache.

### Endpoints (`console/api.py`, both behind `roles.guard_tenant`)

- `GET /api/tenants/{slug}/workspaces/tables` — refreshes joined caches, then
  lists `{name, kind: "joined"|"raw", rows, cols, built_at, stale, rel}`.
  Raw entries reuse `extractfiles.discover_files`; rows from the row-counts
  manifest when present; cols from a header-line read (no full-CSV parse).
- `GET /api/tenants/{slug}/workspaces/data?table=…` — Arrow IPC bytes for
  `employees` / `pay_events` from cache (exact allowlist — no path building
  from user input). Raw tables are served by the existing
  `/api/tenants/{slug}/files/data?file=<rel>`; the page picks the endpoint.
- Delivery note: after compress+delivery raw CSVs are gone — raw entries
  disappear (consistent with the Files page) and joined tables keep serving
  from cache.

### Page (`frontend/src/pages/Workspaces.jsx`, route `/tenants/:slug/workspaces`)

- Shared perspective worker; one named `worker.table` per selected table,
  loaded lazily and cached.
- Panels: `<perspective-viewer>` each (grid or chart via the plugin bar);
  add/remove; per-panel narrow/wide toggle in a 2-column grid.
- Perspective loader (`loadScript`/`loadClient`) extracted from Viewer.jsx
  into a shared module both pages import.
- Save/Load/Delete named workspaces in `localStorage` under
  `workspaces:<slug>`: `{name → {panels: [{table, config: viewer.save()}]}}`.
  JSON parse wrapped and every entry shape-checked on read — corrupt or
  hostile storage degrades to the valid subset, never a whitescreen.
  Saving refuses (with a notice) while a panel is still initializing.

## Non-goals (v1)

Server-side sharing of workspaces; custom user-defined joins; drag-resize
panels; editing joined-table definitions.

## Left to the builder

Exact test fixtures, endpoint error codes beyond the obvious (404 unknown
table, 401/404 guard behavior), copy in the empty states, panel default view
(grid).
