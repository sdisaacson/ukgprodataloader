# Console file viewer (Perspective WASM grid) — short design

**Date:** 2026-12-10
**Status:** approved 2026-12-18 (user reconfirmed per-file scope; implementation shipped earlier)

## Intent

Let the operator browse **completed extract data** — the per-stage CSVs and the pay-statement
`.jsonl` page files — in a real data grid: sorting, filtering, pivoting, right in the console,
per tenant. Perspective's WASM viewer (`@perspective-dev/viewer` 5.12.0) renders it; the
console's job is only to list files and feed Arrow bytes.

## Decisions

- **Client-side viewer, no perspective-python.** The browser viewer needs zero Python. Arrow
  conversion uses pyarrow (already a dependency). Ruled out: server-side virtual tables and
  non-Perspective tables. **Correction (final review):** the design-time claim that
  perspective-python "ships cp311 wheels only" was stale — 5.12.0 publishes cp311-**abi3**
  wheels that install on 3.14. The client-side choice stands anyway (the browser element still
  requires the client+server JS/WASM assets, which the server package doesn't provide), but the
  server mode is not blocked by Python version if ever revisited.
- **Viewer wiring (learned in the fix pass):** the pinned 5.x element's `load()` takes a
  Perspective `Table`, not raw bytes — the page builds one via
  `@perspective-dev/client`'s `perspective.worker()` + `worker.table(arrowBytes)`, so the fetch
  script pulls **four** packages (viewer, viewer-datagrid, client, server), and the page follows
  the vendor README's no-bundler sequence (side-effect imports + `themes.css`).
- **Forward-compat note:** `load(table)` remains functional in 5.12.0 (verified in the
  operator's browser — grid renders and loads fast) and the pinned assets contain no
  deprecation warning (byte-checked). When a future perspective release warns, the upgrade is:
  name the table — `worker.table(bytes, "extract")` (supported in 5.12.0) — then
  `viewer.load(worker)` + `viewer.restore({ table: "extract" })`.
- **Scope — "just completed data":** per tenant, only `*.csv` directly under each table dir and
  the `company_pay_statements/*.jsonl` page files. `_dlt_*` and `init` are never listed or
  served.
- **Routes** (all inside the auth-gated router; no ASGI mounts, so no extra gate work):
  - `GET /tenants/{slug}/files` — page listing files grouped by table, with sizes; pay-statement
    page filenames already sort into request order (that was this morning's design).
  - `GET /tenants/{slug}/files/data?file=<name>` → Arrow IPC bytes. Strict safety: tenant via
    registry (404 unknown), resolved path must stay inside the tenant's extract dir (containment
    check), and only allowed extensions/patterns serve.
  - `GET /files-static/{name}` — the viewer's JS/WASM/CSS assets from a pinned, build-time
    downloaded directory (containment-checked like above; auth-gated too).
- **Assets self-hosted:** the Dockerfile downloads pinned npm tarballs (`@perspective-dev/viewer`
  + `@perspective-dev/viewer-datagrid`, 5.12.0, ~3 MB total) and extracts their `dist/cdn/`
  bundles to `console/static/perspective/`; `scripts/fetch_perspective_assets.sh` does the same
  for host runs. No CDN at runtime, nothing vendor-blobbed into git.
- **Viewer page:** minimal standalone page — `<perspective-viewer>` + datagrid plugin, fetch the
  Arrow bytes same-origin (session cookie rides along), `viewer.load(arrow)`.

## Accepted limitations (stated, not hidden)

- One file in the grid at a time; the browser holds the whole file. Page files (≤ ~500 rows) and
  stage CSVs (MBs) are trivial; a merged multi-GB table is out of scope (per-page is the unit).
- NDJSON rows contain nested structs (accruals/deductions/earnings arrays); Perspective's
  engine aborts on ragged list columns (differing lengths per row), so the data endpoint
  **stringifies nested list/struct columns to JSON text** before shipping Arrow — top-level
  fields stay proper columns, nested values stay readable and lossless. (Built as the fix pass
  follow-up after the first real jsonl view hit the zip-abort; a pandas
  `read_json(lines=True)` flatten is the alternative if column-per-field views are ever
  wanted.)
- CSV money columns arrive as strings and display as strings (types are the DBAs' contract).
- Row counts are not shown in the listing (needs a full scan); the viewer shows them on load.

## Non-goals / anti-goals

No editing or deleting of extracts; no dlt metadata exposure; no path traversal — a file id that
escapes the tenant's extract dir must 404, never serve; nothing authenticated-less.

## Left to the builder

Exact Arrow reader options (pyarrow.csv/json), the page's small JS, cache headers for the static
assets, and test placement (`tests/console/` route tests incl. traversal-attempt cases).
