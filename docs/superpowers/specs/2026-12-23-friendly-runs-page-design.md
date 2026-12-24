# Friendly Runs Page — Design (approach A: log parsing only)

## Intent

Console users do not know or care about dlt. They care about: the Start and
Stop dates of a run, when the job started and completed, and — while it runs —
what each stage is doing right now with a percent-of-completion where one can
be honestly computed. Company Pay Statements must read like every other stage
as closely as the log allows.

## Approach

Approach A, chosen over instrumenting the pipeline: **no changes to
`ukg_extract_pipeline_dashboard.py`**. The console derives everything from
artifacts that already exist, plus one new artifact it owns:

1. `run.status` (exists) — state, started, ended, exit code, and the run's
   resolved `start_date`/`end_date`. Current run only.
2. `run.log` (exists, parsed per poll) — `=== stage: <name> -> <fmt>` markers
   give the current stage; `METHOD path -> status (ms)` request lines count
   completed requests per stage. Employee-stage request URLs carry
   `employeeId=…`, so the first completed employee stage yields the exact
   distinct-employee total for every later employee stage.
3. `pipeline_metrics.sqlite` (exists) — per-stage started/finished/duration/
   rows/exception for stages recorded since the run started: completed stages
   show real numbers.
4. `estimate.json` (exists, per tenant) — estimated totals (calendar pages,
   statement pages, register/deduction request count, employee request count).
   Used for percent **only when the estimate's window matches the run's
   window**; otherwise the stage shows an honest indeterminate counter.
5. `runs.jsonl` (NEW, console-owned) — the runner appends one compact record
   per finished run (started, ended, state, exit_code, start_date,
   end_date). Run history with the dates users care about.

## Percent rules

- Pay calendar: paginated single sequence — pages-fetched counter; percent vs
  estimate when windows match, else indeterminate.
- Pay statements: pages fetched vs estimate pages (window-matched) else
  indeterminate; groups are invisible in the log (POST bodies aren't logged),
  so pages are the finest honest unit.
- Register / deductions: requests vs estimate in-range dates (window-matched)
  else indeterminate.
- First employee stage: distinct employeeIds so far — counts up, indeterminate.
- Later employee stages: distinct so far / first stage's total — **exact**.
- Between the last request line and a stage's metrics row dlt is saving
  files; the log cannot distinguish that, so when requests-done reaches a
  known total the label flips to "writing files" (percent continues from the
  estimate when available, else indeterminate).

## API

`GET /tenants/{slug}/runs` → `{current, history}`: current merges
`effective_status` + live log progress + metrics stage rows since
`started` + estimate totals (window-gated); history reads `runs.jsonl` with
per-stage detail clustered from the metrics DB within each run's window.

## Frontend

`Metrics.jsx` replaced with a real page (no iframe, no dlt jargon; the old
dashboard stays in the repo but is not embedded): a Runs list — Start date,
Stop date, Started, Completed, Duration, Outcome chip — with the current run
on top, polling every 2 s while running, expanding to a per-stage timeline:
friendly stage label, state chip (pending / running / writing files / done /
failed), percent bar or honest counter, rows, duration.

## Non-goals

No pipeline changes; no normalize/load internals (not observable from the
log); no new estimates written at run time.

## Left to the builder

Exact regexes; the stage label list; poll cadence; how run history pages
(most recent first, capped); clustering past runs' stage rows from the
metrics DB.
