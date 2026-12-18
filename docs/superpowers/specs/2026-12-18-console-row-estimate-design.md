# Console: row-estimate button and report page

**Date:** 2026-12-18
**Status:** approved 2026-12-18

## Intent

Before committing to a run, the operator wants to know what it will produce: how many rows
each extract file will hold for a given start/end range. The tenant page gets an
**Estimate rows** button between the End date field and Run. Clicking it queries the UKG API
read-only (no files written) using the form's dates and the tenant's own credentials, and a
report page shows the expected row counts per extract file, in pipeline stage order.

**Goal:** click → report page with auto-refresh → formatted per-file report; last report
stays viewable with its generated timestamp. The estimate's request count stays in the
hundreds at most, using Link-header totals and last-page binary search instead of full
page-throughs wherever the numbers allow it.

**Non-goals:** no sampling/extrapolation (the API-derived numbers are exact; employee files
are reported as a minimum by design); no estimate cancellation (v1); no artificial
rate-limiting delay; no changes to what a Run does; no changes to `metrics_dashboard.py`.

**Anti-goals:** hammering the API alongside an active run for the same tenant — estimates
and runs are mutually exclusive per tenant; writing any extract files.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| (a) Synchronous POST renders the report inline | Simple, but 1–3 min of a hung-feeling POST; closing the tab kills it | Rejected |
| **(b) Background worker + report page auto-refresh** | Matches the existing run pattern (subprocess + status + meta-refresh); survives a closed tab; report persists | **Chosen** |
| (c) Full page-through everywhere | Exact everywhere, but the jsonl stage alone can cost hundreds of requests and the employee stage 4 × N | Rejected |
| (d) Binary-search the last non-empty page for the jsonl stage | ~10 requests per pay group instead of hundreds; exact while data is stable | **Chosen** for stage 2 |
| (e) Sample employees and extrapolate | Cheap but approximate; user chose the honest "minimum N" instead | Rejected |

## Design

- **Button and page** — `tenant.html` gains a second form in the Run row (`class="secondary"`,
  date fields prefilled like Run's) posting to `POST /tenants/{slug}/estimate`, which starts
  the worker and redirects to `GET /tenants/{slug}/estimate`. That report page meta-refreshes
  every 5 s while estimating (same mechanism as the run status) and renders the report when
  done. Refusals redirect back with the existing `error=` banner mechanism.
- **Worker** — spawned like a run: `[venv_python, "-m", "console.estimate"]` with
  `cwd=<tenant dir>`, `DLT_HOME=<tenant dir>` (tenant secrets resolve via dlt.secrets — the
  console never reads secret files), `PYTHONPATH=<repo root>`, and `START_DATE`/`END_DATE`
  built by the same `_date_env` semantics as a run (both, computed 30-day defaults, or
  neither). A module-level `DEFAULT_CMD` seam mirrors `runner.py` for tests. One estimate at
  a time per tenant; refused while that tenant's run is active, and `start_run` refuses while
  an estimate is active.
- **Estimation reuses the pipeline's own definitions** — the worker imports
  `ukg_extract_pipeline_dashboard` (canonical module) for endpoints, `per_Page=500`,
  `JsonBodyPagePaginator`, and the range/secret conventions, so the estimate cannot drift
  from what a run would actually request. Per stage:
  1. **paygroup-payperiods** — full Link-header walk (the calendar is small at 500/page).
     Counts total rows; collects distinct pay groups overall (these are exactly the groups a
     run fans out on — the calendar pull is not date-filtered) plus, over in-range rows only,
     the in-range pay-date count and the in-range pay-group list the report leads with.
  2. **company-pay-statements** (the `.jsonl` pages) — per pay group the run will query:
     POST page 1, then binary-search the last non-empty page (probing one page past the end
     so an exact 500-multiple is handled). Total = (last − 1) × 500 + rows on the last page.
  3. **pay-register** — walked fully (all pages, every in-range pay date): its rows yield the
     unique `employeeId` set that stages 6–9's minimum depends on. Its row count is therefore
     exact, a bonus over header math.
  4. **payroll-deductions-history** — pure Link-header math per in-range pay date: page 1 →
     `rel="last"` → fetch the last page; total = (pages − 1) × 500 + last-page rows. Falls
     back to walking `rel="next"` if UKG omits `rel="last"`.
  5. **Employee files (employment, job history, compensation, person)** — no requests.
     Each reports **"≥ N rows"** where N = unique employee IDs from stage 3's walk
     (one GET per employee per endpoint in a real run, ≥ 1 row each; job history usually more).
- **Report** — persisted as structured JSON in the tenant dir (`estimate.json`) so the page
  can render the last report anytime; a missing file renders the idle/progress state, never
  an error. Content, in stage order: tenant, range, generated-at, total API requests used;
  `paygroup_payperiod.csv` total rows (labeled "full calendar pull, not date-filtered") +
  in-range pay dates + in-range pay-group list; per-group jsonl rows/pages for groups with
  activity (groups with none collapsed to one "0 rows expected" line); `pay_register.csv`
  exact rows; `payroll_deductions.csv` Link-derived total; the four employee files as
  "≥ N (minimum: one row per unique employee)".
- **Status/restart safety** — an estimate marker in the tenant dir mirrors `run.status`
  conventions; a stale "estimating" marker whose pid is gone reads as failed/app-restarted
  (same ruling as `runner.effective_status`).

## What is left to the builder

- Template styling for the report (table layout, the ≥ formatting) within the existing
  console look; exact status-file naming.
- Test placement: unit tests for the binary search and Link-header parsing against fake
  responses; route-flow tests with a stubbed worker command (the `DEFAULT_CMD` pattern) in
  `tests/console/`; whether the estimate counts against the tenant concurrency cap
  (design call: no — one read-only worker, mutually exclusive with the tenant's own run).
- Whether the report also renders a plain-text/markdown copy alongside the page (v1: no).
