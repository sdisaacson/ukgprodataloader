# Console HTTP API

The console (`uv run python -m console`, default `127.0.0.1:8000`) is a FastAPI app whose
surface is **HTML pages driven by URL-encoded form POSTs** (redirect-after-post), not a JSON
API. This document is the human-readable contract.

**No auto-generated schema.** FastAPI's `/openapi.json`, `/docs`, and `/redoc` are mounted as
raw routes outside the app's auth dependency, so the console disables them
(`openapi_url/docs_url/redoc_url = None` in `console/app.py`, pinned by
`test_docs_and_openapi_are_disabled`). There is no machine-readable schema by design; this
document is the contract.

Last verified against `main` 2026-12-18.

## Auth model

- **Single password.** Resolved from `$CONSOLE_PASSWORD`, else `console/.password` (empty or
  missing file fails closed at startup — the server refuses to boot).
- **Session cookie.** Starlette `SessionMiddleware`, signed with `sha256(password)` — changing
  the password invalidates all sessions.
- **Everything is gated** except `GET /healthz` and `/login`. An unauthenticated request to any
  protected path returns `302 → /login`.
- `POST /login` compares timing-safely; a wrong password re-renders the form (HTTP 200 with an
  error flag), the right one sets the session and redirects to `/`.
- Logging out (or outliving the server) **never touches running pipelines** — runs are detached
  subprocesses in their own process group. See "Run lifecycle".

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/healthz` | none | liveness probe → `200 {"ok": true}` |
| GET | `/login` | none | login form |
| POST | `/login` | none | authenticate (`password` form field) |
| POST | `/logout` | any | clear session → `302 /login` |
| GET | `/` | yes | tenant list with per-tenant run state |
| GET | `/tenants/new` | yes | new-tenant form |
| POST | `/tenants/new` | yes | create tenant + write its secrets |
| GET | `/tenants/{slug}` | yes | tenant page: status, milestones, run + settings forms |
| GET | `/metrics` | session | live marimo metrics dashboard; `?tenant=<slug>` selects the tenant's metrics DB |
| GET | `/tenants/{slug}/files` | yes | completed extract files (stage CSVs + pay-statement pages) grouped by table |
| GET | `/tenants/{slug}/files/view` | yes | Perspective WASM grid page for one file (`?file=<table>/<name>`) |
| GET | `/tenants/{slug}/files/data` | yes | that file as Arrow IPC bytes (`?file=`, required) |
| GET | `/files-static/{name}` | yes | self-hosted Perspective viewer assets (pinned 5.12.0) |
| POST | `/tenants/{slug}/settings` | yes | update display name / base URL / credentials |
| POST | `/tenants/{slug}/run` | yes | start a pipeline run |
| POST | `/tenants/{slug}/cancel` | yes | cancel a running pipeline |
| POST | `/tenants/{slug}/estimate` | yes | start a read-only row estimate (UKG API walk) |
| GET | `/tenants/{slug}/estimate` | yes | row-estimate report page (auto-refreshes while estimating) |
| GET / POST | `/settings` | yes | app settings: extracts root + concurrency cap |

## Conventions

- **Redirects.** Every successful POST answers `302` to the relevant page (post/redirect/get).
- **Errors.** Operator-facing failures are *not* HTTP errors — they redirect back with
  `?error=<reason>` (e.g. `?error=already-running`), rendered as a banner on the page. The only
  plain HTTP error is **`404`** for an unknown tenant slug, checked **before any mutation**
  (a bad slug can never create a tenant directory or touch state).
- **Form encoding.** All POST bodies are `application/x-www-form-urlencoded`.
- **Secrets.** `api_key` / `client_id` / `username` / `password` are write-only through the API:
  pages render only a "saved · leave blank to keep" placeholder, and blank secret fields in a
  settings POST preserve the stored values. Stored per-tenant in
  `console/tenants/<slug>/.dlt/secrets.toml` (mode 0600, never committed). Responses never
  contain secrets (pinned by `test_responses_never_contain_secrets`).

## Endpoints in detail

### `POST /tenants/new`

Form fields: `display_name`, `base_url` (required, non-empty — validated before anything is
created), `api_key`, `client_id`, `username`, `password`.

- Success → `302 /tenants/{slug}`. The slug is derived from `display_name`.
- Invalid input (empty base URL, unusable slug) → `200` re-rendered form with an error message;
  nothing persisted.

Side effects: creates `console/tenants/<slug>/` with `tenant.json` and `.dlt/secrets.toml`.

### `POST /tenants/{slug}/settings`

Same fields as tenant creation (all optional). Non-blank `display_name` updates the display
name; blank secret fields keep the stored values; non-blank secrets replace them. Non-UKG keys
already in the tenant's `secrets.toml` survive every rewrite.

- Success → `302 /tenants/{slug}`; validation failure → `302 …?error=<message>`.

### `POST /tenants/{slug}/run`

Form fields: `start_date`, `end_date` (ISO `YYYY-MM-DD`, both optional).

| Input | Effect |
|---|---|
| both dates | exports `START_DATE` / `END_DATE` (UKG format) to the run |
| neither | run defaults to the last 30 UTC days |
| exactly one | ignored — the pipeline's own defaults apply |

- Success → `302 /tenants/{slug}`; the page immediately shows `running` with a start timestamp
  (and, once stages complete, stage milestones). This redirect **is** the "it started"
  verification.
- Errors → `302` with `?error=` one of: `already-running` (double-start is prevented
  atomically), `cap` (concurrency cap across tenants reached), `invalid dates` (malformed
  input, validated before any state changes).

Side effects, in order: regenerates the tenant's `.dlt/config.toml` against the configured
extracts root; truncates `run.log`; writes `run.status` (`running`, pid, started-at); spawns
`.venv/bin/python ukg_extract_pipeline_dashboard.py` as a detached process group with
`DLT_HOME` pointed at the tenant dir.

### `POST /tenants/{slug}/cancel`

SIGTERMs the run's process group, escalating to SIGKILL after a 10-second grace period, then
finalizes `run.status` as `cancelled`. Errors → `?error=not-running` when nothing is running.
Cancellation works even for a run orphaned by a console restart (the pid recorded in
`run.status` is signalled directly).

### `GET /metrics?tenant=<slug>`

The embedded marimo dashboard (same notebook as `metrics_dashboard.py`), mounted as an ASGI
sub-app behind an explicit session gate — mounted apps bypass FastAPI's dependency system, and
marimo's kernel websockets bypass the session middleware, so the gate checks both: HTTP
requests without a session → `302 /login`; websocket upgrades without a valid session cookie →
connection refused. `?tenant=` selects that tenant's metrics DB (invalid/absent slug falls back
to the working-directory DB — direct-run/dev mode); a tenant whose DB doesn't exist yet renders
a "no metrics database yet" note instead of an error. Each tenant page links here.

### `GET /tenants/{slug}/files`, `.../files/view`, `.../files/data`

Completed-extract browsing. The listing shows only "just completed data" — each table's
consolidated `*.csv` and the `company_pay_statements/*.jsonl` page files (lexical order equals
request order); dlt metadata dirs (`_dlt_*`, `init`) are never listed or served.
`.../files/data?file=<table>/<name>` converts the file to Arrow IPC
(`application/vnd.apache.arrow.file`) via pyarrow for the browser-side Perspective grid
(`@perspective-dev/viewer`, self-hosted under `/files-static/`). One file per grid load; the
`?file=` id resolves strictly inside the tenant's extract dir — anything else is `404`.
Unknown slug → `404` before the filesystem is touched.

## Run lifecycle guarantees

- **State machine** (in `run.status` per tenant): `idle → running → done | failed | cancelled`.
  `done` ⇔ exit code 0; `failed` carries the non-zero exit code; `cancelled` carries
  `reason: "cancelled"`.
- **Runs outlive the console.** The pipeline is a detached subprocess; logging out, closing the
  browser, or restarting the server does not stop it.
- **Restart safety.** If the console restarts while a run is live, the next status read
  finalizes a dead-pid `running` status as `failed` with `reason: "app-restarted"`; a
  still-live pid keeps showing as running.
- **Progress without logs.** While running, the tenant page polls (meta-refresh, 5 s) and shows
  `N stages done · last: <stage> at <time>` from the tenant's metrics DB — frozen after the run
  ends, absent without error if the DB doesn't exist. The full log stays on disk at
  `console/tenants/<slug>/run.log` (deliberately not rendered).

### `POST /tenants/{slug}/estimate`

Form fields: `start_date`, `end_date` (identical semantics to `/run`: both → env in UKG
format; neither → last 30 UTC days; exactly one → ignored).

- Success → `302 /tenants/{slug}/estimate` — the report page, which shows `estimating` and
  meta-refreshes every 5 s until the worker finishes.
- Errors → `302` with `?error=` one of: `already-estimating` (double-start is prevented
  atomically), `run-active` (the tenant's run must finish first — an estimate and a run never
  hit the API together), `invalid dates` (malformed pair, validated before any state changes).
  The mirror rule: `POST /tenants/{slug}/run` while an estimate is live → `?error=estimate-active`.

Side effects: truncates `estimate.log`; writes `estimate.status` (`estimating`, pid,
started-at); spawns `.venv/bin/python -m console.estimate_worker` as a detached process group
with `DLT_HOME` pointed at the tenant dir. The worker is read-only — it requests the UKG API
and writes only the estimate files (below); it never touches extract files or `config.toml`.

### `GET /tenants/{slug}/estimate`

The row-estimate report: expected row counts per extract file in pipeline stage order, each
with its basis (full calendar pull; per-group pay-statement binary search of the last
non-empty page; exact pay-register walk; Link-header deduction totals; minimum-per-unique-
employee for the four employee files), plus the range, the number of API requests the estimate
used, and when it was generated. While the worker runs, the page meta-refreshes every 5 s;
with no report yet it renders a "No estimate yet" note. The last report stays viewable from
`estimate.json` in the tenant dir until the next estimate replaces it. Unknown slug → `404`
before the filesystem is touched.

## Estimate lifecycle guarantees

- **State machine** (in `estimate.status` per tenant): `idle → estimating → done | failed`.
  `done` ⇔ exit code 0; `failed` carries the non-zero exit code, or `reason: "app-restarted"`
  / `"spawn-failed"`. There is no `cancelled` state — estimates are not cancellable (v1).
- **Mutual exclusion.** An estimate refuses (`run-active`) while that tenant's run is live,
  and a run refuses (`estimate-active`) while an estimate is live. Estimates do not count
  against the cross-tenant concurrency cap.
- **Restart safety.** Same ruling as runs: a dead-pid `estimating` status finalizes as
  `failed` with `reason: "app-restarted"` on the next status read, so the report page can
  never spin forever.
- **Artifacts.** `estimate.json` (the last report, atomically replaced), `estimate.log`
  (worker stdout — one stage line per stage plus a summary), and `estimate.status` — all in
  the tenant dir.

## Runnable examples

```bash
BASE=http://127.0.0.1:8000
JAR=$(mktemp)

# authenticate
curl -c "$JAR" -d "password=$CONSOLE_PASSWORD" "$BASE/login"

# start a run for a tenant (dates optional)
curl -b "$JAR" -d "start_date=2026-11-10" -d "end_date=2026-12-10" \
     "$BASE/tenants/testtenant/run"

# cancel it
curl -b "$JAR" -X POST "$BASE/tenants/testtenant/cancel"
```

Credentials come from the environment, never from files committed beside this document.

## Not covered here

- The pipeline's own behaviour per stage (see `ukg_extract_pipeline_dashboard.py` and
  `docs/environment-setup.md`).
- Anything about the metrics/dashboard surface — `metrics_dashboard.py` is a separate marimo
  app, not part of the console's HTTP API.
