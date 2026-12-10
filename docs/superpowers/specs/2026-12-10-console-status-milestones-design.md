# Console: replace the log tail with status + stage milestones

**Date:** 2026-12-10
**Status:** approved 2026-12-10

## Intent

The console tenant page is currently loudest where it should be quietest: a live log tail
dominates the page while the run status is a footnote. The operator (Scott) wants to click
Start, see confirmation the run started, and never depend on a streaming log. Outcomes and
progress come from small, structured state, not from a log.

**Goal:** the tenant page leads with run status and shows proof of life as stage milestones
("N stages done · last: <stage> at <time>"); the log tail section is gone.

**Non-goals:** no websockets/SSE or other streaming; no changes to what the runner writes to
`run.log` (it stays on disk for post-mortems); no changes to the pipeline module; no changes to
`metrics_dashboard.py` (its `to_pandas` breakage is separate, uncommitted work).

**Anti-goals:** silently losing the ability to answer "how far did the failed run get" — the
frozen milestones must carry that answer; tying the console to the pipeline module's internals.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| (a) Status only | Cheapest, but a multi-hour "running" cannot be distinguished from a hang — invites cancelling healthy runs | Rejected |
| **(b) Status + stage milestones** | Reads per-tenant `pipeline_metrics.sqlite`; real proof of life, no streaming, no pipeline coupling | **Chosen** |
| (c) Live "in stage: …" heartbeats | Pipeline writes stage starts back to `run.status`; most informative but couples console to pipeline and adds a writer to the status file | Rejected |

## Design

- **Remove the log tail** — delete the `Log tail` section from `console/templates/tenant.html`
  and stop passing `log` from `tenant_page`. `runner.log_tail()` stays (tests and CLI/post-mortem
  use); only the page section goes.
- **Status line stays as the lead** — it already shows state, started-at, reason, exit code, and
  the page meta-refreshes every 5 s while running. No JS introduced.
- **Milestones line while a run is live — and frozen after it ends.** Read the tenant's
  `pipeline_metrics.sqlite` (per-tenant by construction: `save_metrics_to_sqlite`'s default path
  is relative and the runner launches children with `cwd=<tenant dir>`). Select distinct
  `stage_name` where `recorded_at >= run.status.started`; render
  `N stages done · last: <stage_name> at <recorded_at>`.
  - **No total stage count** — the pipeline's stage list changes; "N of M" would rot. Count plus
    last milestone is the proof of life.
  - Direct stages (`load_id=None`, e.g. `company_pay_statements`) are included naturally by the
    time-window filter — that is exactly why this branch set `load_id=None`.
  - A failed run freezes its milestones — the "how far did it get" answer survives next to
    `failed` + reason on the page, with `run.log` still on disk beneath it.
  - A missing or unreadable metrics DB renders no milestones section — never an error page.
- **Both timestamp sources are UTC ISO strings** (`run.status` via `datetime`, metrics via
  `pendulum`), so an ISO comparison works; the builder verifies the exact formats align before
  relying on string comparison (fallback: parse both).

## What is left to the builder

- The exact SQL and whether `stage_name` display gets prettified (`load_job:` prefix handling —
  note both an `extract` row and a `load_job:<stage>` row exist per stage; dedupe to the stage
  name).
- Test placement and shape: route-level (template context gains milestones, loses `log`) plus a
  unit test for the milestone reader against a scratch sqlite fixture; console route tests already
  exist under `tests/console/` to extend.
- Whether `runner.log_tail` finds a new caller or sits unused for now.

## Adjacent, explicitly out

`metrics_dashboard.py`'s `mo.sql(...).to_pandas()` AttributeError (uncommitted work on this
checkout) breaks the dashboard page — a separate one-line-per-call-site fix, not part of this
design.
