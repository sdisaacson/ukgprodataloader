# Pipeline: one log line per UKG API request in extraction runs

**Date:** 2026-12-18
**Status:** approved 2026-12-18

## Intent

While a data extraction runs, each UKG API request should leave a line in the run's output —
method, path, status code, elapsed time — so progress and failures (429/500s, slow pages) are
visible in `run.log` and in a `tail -f`. Scope is extraction only: no estimate-specific work.

## Approach picked

**A — a response hook on the shared `_client()` session** (of the three ways discussed; B,
relaying child streams into the console server's terminal, was declined for now).

`_client()` in `ukg_extract_pipeline_dashboard.py` (canonical module) attaches one
`requests` response hook to its `Session`. Every stage's requests — calendar, pay statements,
pay register, deductions, the four employee endpoints — print one line each:

```
GET payroll/v1/pay-register?payDate=2026-12-04&per_Page=500 -> 200 (312ms)
POST payroll/v1/companies/pay-statements -> 200 (1401ms)
GET personnel/v1/person-details?employeeId=E1234 -> 429 (88ms)
```

Line format: `HTTP method, path+query -> status (elapsed ms)`, `print(..., flush=True)` so a
`tail -f run.log` is live (child stdout is a file, block-buffered without flush).

## Constraints and calls

- **Never log secrets.** Headers (Basic auth, api key) and bodies are never printed; URLs
  carry only path + non-secret query params (payDate, employeeId, per_Page).
- **Always-on**, no new env var. Volume: one short line per request — a 5k-employee run is
  ~20k lines (~2 MB) in `run.log`; accepted.
- The hook lives on the shared client, so estimate runs also emit the same lines into
  `estimate.log` as a free side effect. Nothing estimate-specific is built or claimed.
- The hook fires before `raise_for_status`, so failed statuses get their line, then the
  existing exception behavior runs unchanged.

## What is left to the builder

- Exact hook attachment mechanics (constructor `session=` param vs post-construction
  `.session.hooks`) — verified both exist in dlt 1.33.
- Tests extend `tests/test_dashboard_standalone.py` conventions: the hook's printed line for
  a canned response, and that `_client()` attaches it; no real HTTP.
