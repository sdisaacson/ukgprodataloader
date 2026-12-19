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

- **Clerk sessions.** Every route requires a verified Clerk session token (`__session`
  cookie set by ClerkJS, or a Bearer token), verified locally against `CLERK_JWT_KEY`
  via `clerk_backend_api.authenticate_request`, with `authorized_parties` pinned to the
  console origins (`CLERK_AUTHORIZED_PARTIES`, defaulting to localhost:8000).
- **Sign-in.** `/login` renders ClerkJS sign-in (hosted to the Clerk Frontend API);
  on success ClerkJS sets the cookie and the page returns to `?next=` (same-site paths
  only). ClerkJS loads on every console page to keep the short-lived session token fresh.
- **Sign-out.** `POST /logout` renders a page that calls `Clerk.signOut()` and returns
  to `/login`.
- **Everything is gated** except `GET /healthz` and `/login`. The mounted marimo metrics
  app verifies the same token at the ASGI level (including websockets).
- Config: `CLERK_SECRET_KEY`, `CLERK_JWT_KEY` (PEM), `CLERK_PUBLISHABLE_KEY`,
  `CLERK_AUTHORIZED_PARTIES`. Missing `CLERK_SECRET_KEY` fails every gated request.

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

### `POST /tenants/{slug}/compress`

Form field `tables` (repeatable): table names from the files page checkboxes. One batch = one
UTC-timestamped directory `encrypted/<batch>/` under the tenant extracts root, one AES-256
`<table>.zip` per table (all `company_pay_statements` `.jsonl` parts together), a `batch.json`
manifest, and one passphrase — `secrets.token_urlsafe(24)`, emailed to the tenant contact when
SMTP is configured and shown once in the files-page panel. The passphrase is never persisted
server-side. Each table's plaintext originals are deleted only after its archive re-opens and
verifies. Refusals (`?error=`): `no-tables`, `no-files`, `compress-active` (double start),
`run-active` (mirror guard: `POST /run` refuses with `compress-active` while a batch runs).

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
