# UKG Extracts Console — Design

Date: 2026-12-07
Status: draft — builder check pending, operator approval pending

## Intent

The operator manages UKG Pro data extracts for several departments. Each
department has its own UKG tenant (own base URL, customer API key, client id,
service user, service password) and receives its own extracts folder, which
another IT team distributes to the department. Today the operator hand-edits
per-tenant config/secrets files and runs the pipeline from the terminal.

This console replaces that with a small web UI: enter each tenant's settings
once, trigger runs on demand, watch status. Each run recreates that tenant's
extracts from its current settings; nothing else is kept. Scheduling stays
with the operator (runs are plain script invocations, so external cron can be
added later without design changes).

## Goals

- Per-tenant settings create/edit — **no delete in v1**: base URL plus the
  four `UKG_*` credentials, entered in the web UI, saved to dlt-native files.
- Per-tenant "Run" with an editable date window (default: trailing 30 days);
  full pipeline, all stages.
- Cancel a run in flight (45-minute runs make wrong-window launches a
  realistic event); half-written output is simply replaced by the next run.
- Configurable extracts root: one app-level setting for where tenants'
  extracts folders live (another IT team collects them for distribution);
  each tenant's `bucket_url` is regenerated from the root on every run, so
  removable-drive path drift never breaks the handoff.
- Strict isolation: each tenant has its own working directory, its own
  `.dlt/config.toml` and `.dlt/secrets.toml`, and its own extracts folder
  under the extracts root. No cross-tenant visibility; no merging, ever.
- Live run status (idle / running / done / failed / cancelled) and a
  transient per-tenant log. No run history of any kind.
- Single-operator gate: one password for the whole console.

## Non-goals

- Multi-user accounts, roles, self-registration (single operator).
- Run history, audit trail, or past-run artifacts.
- Deleting tenants (v1 is create and edit only; removal waits until tenant
  churn is understood).
- Scheduling inside the app.
- Stage selection (the pipeline's `stages=[...]` hook allows adding later).
- Distributing extracts to departments (handled by another IT team).
- Editing pipeline code from the web.

## Anti-goals

- Tenant secrets appearing in the repo, in logs, or echoed back to the
  browser.
- Any mechanism by which one tenant's settings, credentials, or extracts are
  readable or writable via another tenant.

## Constraints

- Runs on the same Linux host that produces the extracts (company network,
  can reach each tenant's UKG base URL).
- One necessary pipeline change: `BASE_URL` is hardcoded to
  `https://servicet.ultipro.com` (`ukg_extracts_pipeline.py:40`); it becomes
  per-tenant config (`UKG_BASE_URL`) with the current value as fallback, so
  the change is backward compatible.
- dlt resolves config/secrets relative to the process working directory, so
  per-tenant isolation is one directory per tenant; each run is a subprocess
  with that directory as cwd.
- Full runs take ~45+ minutes, so runs are backgrounded; the HTTP request
  returns immediately.
- Secrets files are chmod 600. The UI never displays saved secret values:
  write-only fields, "saved" indicator, blank field = keep existing value.

## Approaches considered

- **A. FastAPI + server-rendered HTML + subprocess runner (CHOSEN)** — small
  and fully controllable; the one-directory-per-tenant model maps 1:1 onto
  dlt's cwd-based config resolution; a single operator needs only a password
  gate. Trade-off: plain, hand-rolled UI.
- **B. marimo app** — rejected: its notebook execution model fights long
  background runs and multi-tenant state, and marimo is dropped on the lean
  (`no-dlthub`) branch this builds on.
- **C. Streamlit** — rejected: rerun-on-interaction model makes run state and
  background jobs clunky; auth is a bolt-on.

## Design (decisions made)

- **Branch/repo:** `extracts-console` branch (off `no-dlthub`), app in
  `console/` of the same repo — it runs the lean pipeline directly.
- **Stack:** Python, FastAPI + Uvicorn, Jinja2 templates, plain HTML forms.
  Status page uses simple polling; no JS framework.
- **Auth:** one password (from a chmod-600 password file or env var), session
  cookie after login. App binds to 127.0.0.1 by default.
- **The filesystem is the registry (no database):**

  ```
  console/tenants/<tenant-slug>/
    tenant.json          # {display_name} — non-secret metadata
    .dlt/config.toml     # bucket_url=file://<extracts_root>/<slug>/data_extracts,
                         # regenerated at each run launch; data_writer
                         # disable_compression, runtime retries
    .dlt/secrets.toml    # UKG_API_KEY, UKG_CLIENT_ID, UKG_USERNAME,
                         # UKG_PASSWORD, UKG_BASE_URL   (chmod 600)
    data_extracts/       # output, recreated per run
    run.log              # transient, truncated per run
    run.status           # transient JSON {state, pid, started, ended,
                         # exit_code}
  ```

- **App-level settings:** `console/settings.json` (gitignored) holds the
  extracts root path and the concurrency cap. A small Settings page edits
  the extracts root, because drive remounts move it. Paths are derived at
  run launch, never stored stale.

- **Run mechanics:** `POST /tenants/<slug>/run` with optional start/end dates
  → refuse if a run is already in flight → launch subprocess:
  `<repo>/.venv/bin/python <repo>/ukg_extracts_pipeline.py` with cwd = tenant
  dir, `PYTHONPATH=<repo>` (so `from ukg_pipeline import ...` resolves),
  `DLT_HOME=<tenant dir>` (so a missing tenant `.dlt` can never fall back to
  the repo root's credentials — builder's call), env `START_DATE`/`END_DATE`
  in the pipeline's `UKG_DATE_FMT` (the pipeline already reads these —
  `ukg_extracts_pipeline.py:55-63`; dlt env vars override toml), stdout/stderr
  → `run.log`. Run status written at start and completion. One concurrent run
  per tenant; multiple tenants may run at once (cap configurable, default 2).
- **Console restarts (builder's call):** the subprocess outlives the app.
  `run.status` records the child's pid; liveness is checked on read, so a
  live orphan still counts as running and keeps the double-run guard correct,
  while a dead pid from an app restart is marked `failed` with reason
  `app-restarted`. A live orphan is left to finish — the next run recreates
  the extracts regardless.
- **Cancel:** `POST /tenants/<slug>/cancel`. The child runs in its own
  process group; cancel sends SIGTERM to the group, then SIGKILL after a
  grace period (grace length left to the builder), writes state `cancelled`
  to `run.status`, and notes the cancellation in `run.log`. Half-written
  files in the extracts folder are left in place; the next run recreates
  everything per current settings.
- **Pipeline companion change (same branch):** read base URL from secrets as
  `UKG_BASE_URL`, fallback `https://servicet.ultipro.com`; tenant form
  includes it with the default filled in.
- **Date window form:** two date fields; defaults end = today,
  start = end − 30 days; converted to `START_DATE`/`END_DATE`.
- **Status view:** tenant page shows current state, start time, and the tail
  of `run.log`; auto-refresh while a run is in flight.

## Testing

- pytest suite for the app: auth gate; tenant create/edit writes files with
  correct permissions; secret masking (GET responses never contain secret
  values); blank-field-keeps-existing behavior; double-run guard;
  `run.status` transitions; cancel mid-run against a stub long-running child
  (asserts state `cancelled` and the child is gone); extracts-root change
  reflected in the tenant's regenerated `bucket_url`.
- Pipeline smoke test with a stub script to validate cwd/env/status plumbing
  without calling UKG.
- TDD per the superpowers workflow.

## Left to the builder

- Template look (plain and functional; no design system needed).
- Polling mechanism details (meta-refresh is acceptable for v1).
- Tenant-slug validation rules; concurrency cap default; log tail length.
- Cancel grace period before SIGKILL; SIGTERM handling in the runner.
