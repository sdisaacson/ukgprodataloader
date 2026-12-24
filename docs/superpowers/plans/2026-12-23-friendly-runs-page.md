# Friendly Runs Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the iframe Metrics page with a user-friendly Runs page: Start/Stop dates, job start/complete times, and live per-stage progress with honest percents — derived only from files the pipeline already writes (approach A).

**Architecture:** The console polls `run.log` (stage markers + request lines), `run.status`, `pipeline_metrics.sqlite` (completed-stage facts), and `estimate.json` (window-gated totals); the runner archives finished runs to `runs.jsonl`. One new module (`console/runprogress.py`) parses and merges; one new API route serves it; the SPA renders it.

**Tech Stack:** FastAPI + stdlib (regex, sqlite3, json), React SPA (existing `apiFetch`).

**Spec:** docs/superpowers/specs/2026-12-23-friendly-runs-page-design.md

## Global Constraints

- `ukg_extract_pipeline_dashboard.py` is NOT modified (approach A).
- Percent is shown only when a total is known: window-matched `estimate.json`, or the first employee stage's distinct-employeeId total. Otherwise an indeterminate counter — never a fake percent.
- Secrets rules apply: never read `secrets.toml`; never log request/response bodies.
- TDD: every task's test watched RED before implementation.

## Review Focus

- A `run.log` from an app-restarted run (log truncated at launch) — parser must treat a truncated/mid-stage log as the truth, never crash.
- A tenant with no `estimate.json`, or one for a different window — stages must show indeterminate counters, not zeros or 100%.
- `runs.jsonl` corrupt line / concurrent append during a crash-finalized run — history reader skips bad lines, appends are single-line atomic.
- An employee stage running with an empty register (no employeeIds) — counter stays at 0, no division by zero.
- Metrics DB missing/corrupt — completed-stage facts degrade to log-only view.

---

### Task 1: Run history archive in the runner

**Files:**
- Modify: `console/runner.py`
- Test: `tests/console/test_runner_milestones.py` (or a new `tests/console/test_run_history.py`)

**Interfaces:**
- Produces: `archive_run(tenant_dir: Path, status: RunStatus) -> None` (appends one JSON line to `<tenant_dir>/runs.jsonl`, keys: state, started, ended, exit_code, reason, start_date, end_date); `read_runs(tenant_dir: Path, limit: int = 50) -> list[dict]` (newest first, skips corrupt lines).
- `archive_run` is called on every finalization path: `_watch`, `_finish_cancel`, and `effective_status`'s app-restarted finalize.

- [ ] **Step 1: RED — write tests**: finalize via `_watch` (popen stub exiting 0) appends exactly one line; `read_runs` returns newest first and skips a corrupt line; cancelled run archived with `reason="cancelled"`.
- [ ] **Step 2: Run** `uv run pytest tests/console/test_run_history.py -q` → fail (functions missing).
- [ ] **Step 3: Implement** in `console/runner.py`; call from the three finalize paths.
- [ ] **Step 4: GREEN + full suite** `uv run pytest -q`.
- [ ] **Step 5: Commit** `feat: runner archives finished runs to runs.jsonl`.

### Task 2: Log parser

**Files:**
- Create: `console/runprogress.py`
- Test: `tests/console/test_runprogress.py`

**Interfaces:**
- Produces: `parse_run_log(text: str) -> dict` with keys `stages` (ordered marker names), `current_stage` (last marker or None), `requests` ({stage: count}), `employee_ids` ({stage: set[str]}) — employee ids parsed from `[?&]employee[iI][dD]=([^&\s]+)` in request lines.
- Log grammar (verbatim from the pipeline): `=== stage: {name} -> {fmt}`; `{METHOD} {path}?{query} -> {status} ({ms}ms)`.

- [ ] **Step 1: RED** — synthetic log: two stage markers, interleaved request lines (register with `payDate=…`, employment with `employeeId=abc` and `employeeID=xyz`), assert counts and id sets; a log with no markers returns empty dict shape.
- [ ] **Step 2: Run** → fail (module missing).
- [ ] **Step 3: Implement** `parse_run_log`.
- [ ] **Step 4: GREEN**.
- [ ] **Step 5: Commit** `feat: parse run.log into per-stage request progress`.

### Task 3: Estimate report window stamp

**Files:**
- Modify: `console/estimate.py` (report write), possibly `console/estimate_worker.py`
- Test: extend the estimate tests

**Interfaces:**
- Produces: the persisted `estimate.json` gains `start_date`/`end_date` (ISO days the estimate assumed). Window match rule: both fields equal the run's `start_date`/`end_date`.

- [ ] **Step 1: RED** — persisted report contains the window days passed in.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement** (stamp where the report is written).
- [ ] **Step 4: GREEN + suite**.
- [ ] **Step 5: Commit** `feat: estimate report records its window`.

### Task 4: Progress assembly + API route

**Files:**
- Modify: `console/runprogress.py` (assembly), `console/api.py` (route)
- Test: `tests/console/test_runprogress.py`, `tests/console/test_api_runs.py`

**Interfaces:**
- Produces: `build_progress(tenant_dir: Path, status, extracts_root: Path, slug: str) -> dict` → `{"stage": name|None, "phase": "writing files"|None, "requests_done": int, "total": int|None, "percent": float|None, "per_stage": {stage: {state, done, total, percent, rows, duration_sec, started_at, finished_at, exception}}}`. Completed-stage facts come from `job_metrics` rows with `recorded_at >= status.started`; totals from window-matched `estimate.json` (`read_report`) or the first employee stage's id count.
- Produces: `GET /tenants/{slug}/runs` → `{"current": {**status, "progress": …}, "history": [runs newest first]}`.

- [ ] **Step 1: RED** — assembly tests: fixture tenant dir with synthetic run.log + status + sqlite (created via `metrics_logger.save_metrics_to_sqlite`) + window-matched / mismatched / absent estimate; assert per-stage states, exact percent for later employee stages, indeterminate (percent None) for window mismatch. Route test: FastAPI TestClient, authorized stub as in existing api route tests, 404/403 behavior mirrors sibling tenant routes.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: GREEN + suite**.
- [ ] **Step 5: Commit** `feat: /runs endpoint merges status, log progress, metrics, estimates`.

### Task 5: The Runs page

**Files:**
- Modify: `frontend/src/pages/Metrics.jsx` (full rewrite), `frontend/src/styles.css` (progress bar + timeline styles)

**Interfaces:**
- Consumes: `apiFetch("/tenants/{slug}/runs?...")`; polls every 2 s while `current.state === "running"`, else on mount.
- Produces: default export `Metrics` — same route, new UI. Stage labels map (11 stages, friendly names). Row: Start date, Stop date, Started, Completed, Duration, Outcome chip. Expanded current run: per-stage rows with chip (`pending`/`running`/`writing files`/`done`/`failed`), percent bar (determinate) or done-counter (indeterminate), rows, duration.

- [ ] **Step 1: Implement** (SPA has no test harness; gate = `npm run build` green + headless-Chrome screenshot of a fixture-driven static harness).
- [ ] **Step 2: Visual check** — static harness with sample payloads; crop and read.
- [ ] **Step 3: Commit** `feat: friendly Runs page replaces the metrics iframe`.

### Task 6: Ship

- [ ] Full suite `uv run pytest -q` green; `npm run build` green.
- [ ] Redeploy dev stack frontend (+ backend rebuild for new route); restart frontend.
- [ ] Commit any stragglers; report with how to verify at 127.0.0.1:8080.
