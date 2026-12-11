# Console file-size units & metrics dashboard links — design

Date: 2026-12-10
Status: approved (short design, small change)

## Intent and why

The Extract Files page prints raw byte counts with no unit, and the 📊 `dlt`
Pipeline Observability Dashboard mislabels scale: "Total Loaded Volume" always
says MB (a 3 GB volume renders as "3,072.00 MB") and the per-job size chart
plots in KB, so multi-MB files produce axis numbers like 51,200. The dashboard
is also a dead end — no links back to the tenant's files or settings pages.
This change makes every displayed size human-readable and connects the
dashboard to the per-tenant pages it summarizes.

## Goals

- Extract Files page sizes read like `5.0 MB`; exact byte count on hover.
- Dashboard "Total Loaded Volume" stat auto-scales (e.g. `3.2 GB`).
- Dashboard per-job size chart switches from KB to MB.
- Dashboard header links, in tenant mode, to `/tenants/{slug}/files`
  (Extract Files) and `/tenants/{slug}` (main tenant settings page).

## Non-goals

- No changes to metrics recording (`metrics_logger.py`) or the SQLite schema.
- No relabeling to MiB/KiB.
- No change to the numeric `volume_mb` column in the stage summary table.
- No links in standalone mode (no `?tenant=` param): there is no tenant to
  point at.

## Anti-goals

- Humanizing values where sorting matters: the stage summary table stays
  numeric so it stays sortable.

## Constraints

- `metrics_dashboard.py` is a marimo notebook mounted at `/metrics` by
  `console/app.py`; it already imports `console.metricsdb`, so importing
  another `console` module is consistent with how it runs embedded.
- The Extract Files page is Jinja (`console/templates/files.html`).
- Existing tests guard the console (`tests/console/`) and the standalone
  dashboard (`tests/test_dashboard_standalone.py`).

## Approaches considered

1. **Shared formatter, format at render (picked).** One `format_bytes()` in
   `console/extractfiles.py`; registered as a Jinja filter for the files page,
   called directly by the notebook for the stat tile. One source of truth,
   presentation stays in the template/notebook layer.
2. **Precompute display strings in `discover_files()`.** Rejected: mixes
   presentation into file discovery, breaks the existing shape/tests of its
   returned dicts, and bakes in one format for all consumers.
3. **Fixed MB everywhere (no auto-scale).** Rejected: GB-scale volumes still
   read as four-digit MB — the exact complaint this change fixes.
4. **Binary labels (MiB/KiB).** Rejected: pedantically correct but
   inconsistent with the app's existing MB labels; Windows-Explorer convention
   (1024-based divisor, SI label) kept everywhere.

Chart unit choice: MB over KB because extract files are MB-scale and the stat
tile and stage table already speak MB.

## Decisions (user-approved)

- Units are 1024-based with SI labels (KB/MB/GB), one decimal, auto unit
  B → TB (e.g. `512 B`, `5.0 MB`, `3.2 GB`).
- Links render only when the dashboard is opened with `?tenant=<slug>`.
- The stage summary table's `volume_mb` column stays numeric.

## Left to the builder

- Exact placement of the header links inside the notebook's title hstack.
- Jinja filter name and registration point in `console/app.py`.
- Whether the exact byte count rides in a `title` attribute (chosen) or a
  `<small>` suffix.
- Test placement and fixtures (extend `tests/console/`).
