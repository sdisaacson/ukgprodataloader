# Pipeline: extract throughput — per_Page 1000 + concurrent fan-outs

**Date:** 2026-12-18
**Status:** approved 2026-12-18

## Intent

Extraction runs spend ~94% of wall clock waiting on serial UKG HTTP round-trips
(trace metrics, 2026-12-18: paygroup_payperiods extract 147–164s ≈ 7,700 requests
at ~19ms each; company_pay_statements 23.6s serial per pay group; normalize only
~10s at ~390k rows/s; load ~0.1s). Two levers, scoped together:

1. **per_Page 500 → 1000** on every REST request (user confirmed the API accepts
   1000): halves the request count of every paginated pull.
2. **Concurrent fan-outs**: pay groups, pay dates, and employees are
   embarrassingly parallel serial `for` loops today; run them on a bounded
   thread pool.

## Non-goals / anti-goals

- No concurrent page windows inside stage 1's single Link-paginated calendar
  walk (a separate lever; stage 1 stays serial).
- No normalize/load tuning (normalize is ~10s of a ~175s run), no orjson swaps
  (dlt 1.33 already serializes with orjson), no output-format changes (format
  is settled separately: extracts will be viewable in the console's bundled
  FINOS Perspective viewer, whose native feed is Arrow — its own design).
- No change to what each table contains: same rows, same per-stage tables, same
  consolidation, deterministic row order per stage.
- Never log secrets; the per-request log line from the previous design stays the
  observability for rate-limit/backoff behavior.

## Approach picked

**Manual bounded thread pools in the pipeline module's fetch helpers** — not
dlt-native parallelism (`parallelized=True` / `@dlt.defer` / async resources),
for three reasons grounded in this codebase:

- Stage 2 (company_pay_statements) is a *direct* runner that bypasses
  `pipeline.run()` entirely, and the estimate worker bypasses dlt altogether —
  dlt's extract pool would cover neither.
- Stages run one at a time through separate `pipeline.run()` calls (per-stage
  metrics, consolidation, error isolation); restructuring them into
  multi-resource sources to expose dlt's cross-resource pool would change all
  of that without adding within-stage concurrency.
- One shared helper gives both the run and the estimate worker the same
  concurrency on the same session (auth, backoff, request log hook).

The helper: `_map_concurrent(fn, items, max_workers)` (module-level,
ThreadPoolExecutor) submits `fn` over `items` and yields results **in
submission order** — deterministic outputs, stable file naming, in-order row
streams — and re-raises the first worker exception (executor shutdown with
`cancel_futures=True` on the error path).

Application:

| Site | Today | After |
|---|---|---|
| stage 1 calendar walk | serial Link pagination | unchanged (non-goal) |
| stage 2 direct runner | serial per pay group | workers per group; a group's own pages stay serial; page files carry the group index (`company_pay_statements.<group_index:05d>.<slug>.p<page:04d>.jsonl`), so filenames stay deterministic and gapless per group |
| stage 3/5 `_per_pay_date` | serial per pay date | concurrent per date, in-order |
| stages 6–9 `_per_employee` | serial per employee | concurrent per employee, in-order |
| estimate stage 2 (per-group POST + binary search) | serial | concurrent per group |
| estimate stages 3/4 (register walk, deductions Link math) | serial per date | concurrent per date |

per_Page bump: every `500` literal in `ukg_extract_pipeline_dashboard.py`
(stage 1 fetch, stage 2 resource body, stage 2 direct-runner body,
`_per_pay_date`, `_per_employee`) and `DEFAULT_PER_PAGE` in
`console/estimate_worker.py` → 1000. The estimate's binary-search and
Link-header math derive from that constant, so they stay consistent.

## Constraints and calls

- **Knob:** `UKG_EXTRACT_WORKERS` env var, default 8, read by the pipeline
  module; the estimate worker inherits it (same env pattern as runs).
- **Rate limits:** dlt's RESTClient already retries 429/5xx and connection
  errors with the runtime backoff in config (`request_max_attempts=10`, factor
  1.5) — verified to reach the client automatically via dlt's import-time
  config patch, no wiring needed; the per-request log line makes 429s visible.
  Default 8 sits well under the session adapter's real pool (dlt builds
  `HTTPAdapter(pool_maxsize=50)`); 50 is the knob's practical ceiling, no
  adapter change below it. Throttling on this tenant is 429s with backoff only
  (user-confirmed 2026-12-18) — no concurrency-aware retry predicate; default
  8 stands.
- **Filename scheme:** the only file consumer, `console/extractfiles.py`,
  suffix-checks `.jsonl` and never parses the numeric parts, and lexicographic
  order still equals row order under the group-index scheme; only tests
  hardcode today's names.
- **Env propagation:** both spawn paths (`start_run`, `start_estimate`) build
  `os.environ | overrides`, so `UKG_EXTRACT_WORKERS` reaches run and estimate
  workers with no console changes.
- **per_Page=1000 is not exercised per endpoint (user unsure, 2026-12-18)** —
  treat it as unverified. Landing order is decided: (1) land the per_Page bump
  alone; (2) verify no endpoint silently clamps before any concurrency lands —
  compare same-window row totals against the recorded serial run
  (paygroup_payperiods: 3,871,256 rows) and probe the pay-statements POST
  (page 1 at 1000 vs page 1 at 500 must return identical rows); (3) only then
  land concurrency. Run-vs-estimate totals alone are NOT a sufficient guard:
  the estimate derives from the same page sizes and would under-count a clamp
  the same way (binary search) or over-count it (Link math).
- **Session sharing:** the shared requests Session is used from pool threads
  (standard practice; urllib3 pools connections). The response hook prints from
  threads — lines may interleave; format unchanged.
- **Failure semantics:** any worker exception fails the stage/run exactly as
  the serial code does; in-flight siblings are cancelled best-effort. No new
  retry behavior beyond the existing session backoff.
- **Caches:** `_CACHE` population stays on the main thread after each stage's
  fetch loop, exactly as today.

## Expected effect (re-measured 2026-12-18, live canary on the tenant, window 2024-01-01→2026-12-31, UKG_EXTRACT_WORKERS=8)

Measured vs the Task 2 serial baseline at 1000/page (same window, same day):

| Stage | Serial | Concurrent (8) | Speedup |
|---|---|---|---|
| paygroup_payperiods (serial by design) | 6.5s | 8.4s | ~1x (run variance) |
| company_pay_statements | 244.0s | 79.5s | 3.1x |
| pay_register | 85.7s | 30.1s | 2.8x |
| payroll_deductions_history | 216.3s | 90.2s | 2.4x |
| employee_employment_details | 258.3s | 31.8s | 8.1x |
| employee_job_history_details | 195.2s | 20.7s | 9.5x |
| employee_compensation_details | 215.4s | 21.2s | 10.2x |
| person_details | 205.9s | 21.3s | 9.6x |
| **Whole run** | **~1,427s (23.8 min)** | **~303s (5.1 min)** | **4.7x** |

Zero 429s and zero 5xx at 8 workers; every stage's row total exactly matched the
serial baseline. Estimates' per-group/per-date portions shrink similarly (not
separately measured); the calendar-walk portion does not (non-goal above).

## What is left to the builder

- Exact `_map_concurrent` mechanics (futures list + ordered yield;
  `cancel_futures` on error), and whether stage 2 workers write their own files
  (distinct per-group paths — safe) or return rows for the main thread to
  write; pick one and keep shared counters off the workers.
- Tests extend `tests/test_dashboard_standalone.py` conventions (canned
  responses, no HTTP): per_Page=1000 in captured params/bodies; ordered
  concurrent fan-out; worker exception propagates; stage-2 filename scheme;
  estimate math under the new constant.
- Re-measure per the performance skill: progress logging on, compare stage
  durations. Sequence is fixed: land and measure per_Page first (clamp check
  above), then land concurrency and measure again.
