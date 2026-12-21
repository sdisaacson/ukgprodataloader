# UKG Extracts Console

A web console (Clerk-authenticated) that manages per-tenant UKG credentials, runs
background extract runs against the UKG Pro REST API, and lets you browse the
extracted files in the browser. The pipeline it runs is
`ukg_extract_pipeline_dashboard.py` (dlt + the filesystem destination): each
run pulls a date range of HR/payroll data and writes CSV and JSONL extracts
under the tenant's extracts folder.

## Quick start

The console is two pieces: a **JSON backend** (`console/`, FastAPI) and a
**React SPA** (`frontend/`, Vite). Both authenticate through Clerk. Set these
env vars before starting (dev keys from your Clerk application's API keys
page):

    CLERK_SECRET_KEY=sk_test_...        # backend session verification
    CLERK_JWT_KEY=-----BEGIN PUBLIC KEY...  # networkless JWT verification (PEM)
    CLERK_PUBLISHABLE_KEY=pk_test_...   # ClerkJS sign-in + session refresh
    CLERK_AUTHORIZED_PARTIES=http://localhost:8000,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8080,http://127.0.0.1:8080

Without `CLERK_SECRET_KEY` the auth gate refuses requests, and the server
refuses to boot. For any non-localhost origin, set
`CLERK_AUTHORIZED_PARTIES=https://your.domain` — the localhost default
rejects tokens minted elsewhere (sign-in would fail in a loop). Then:

```
uv run python -m console                 # API on 127.0.0.1:8000 (CONSOLE_HOST/CONSOLE_PORT override)
cd frontend && npm install && npm run dev  # SPA on 127.0.0.1:5173, proxies /api, /metrics, /files-static
```

Sign in through the SPA at `http://127.0.0.1:5173/`. Everything except
`GET /healthz` requires a verified Clerk session; unauthenticated requests
get `401 {"error": "unauthorized"}`. `npm run build` produces `frontend/dist`
for static hosting.

### Production (Coolify)

Production runs on Coolify (https://archiving.sisaacson.io). It deploys
`compose.yaml`, which must not reference `env_file` — Coolify injects the
environment variables from its own UI instead (paste the contents of
`console/clerk.env` there as per-service env vars). The frontend publishes
host port 9034.

### Local compose

```
podman compose -f dev-compose.yaml up -d --build
```

Same two containers as production, tuned for this machine: `frontend`
(nginx: SPA on `127.0.0.1:8080`, proxying `/api`, `/metrics` and
`/files-static`) and `backend` (the console + pipeline; internal, reached
through the proxy). Both services load `console/clerk.env` (gitignored).
State (tenants, extracts) is bind-mounted from `console/` — see the header
of `dev-compose.yaml` for the mount list and the loopback/LAN note.

NOTE: after recreating the backend alone, restart the frontend too —
nginx resolves `backend` once at startup and will 502 on a stale IP.

## Tenants

Each tenant is a folder under `console/tenants/<slug>/`:

| file | purpose |
| --- | --- |
| `tenant.json` | display name |
| `.dlt/config.toml` | per-tenant dlt config (filesystem destination, `bucket_url`) |
| `.dlt/secrets.toml` | per-tenant UKG credentials (`chmod 600`) |
| `run.log` / `run.status` | current/last run's log and state |
| `pipeline_metrics.sqlite` | the tenant's own metrics DB |

Tenants are fully isolated: one tenant's run never reads or writes another's
data. Tenants are created (display name + UKG base URL) and edited from the
console; there is no delete in v1.

**Credentials.** Each tenant holds four UKG secrets — API key, client ID,
username, password. They are merged into the tenant's `.dlt/secrets.toml`
(written `0600`), never rendered back into the form: fields left blank keep
their saved value. The pipeline reads them via `dlt.secrets`, never directly,
and values are never printed or logged.

## Runs

A run launches the pipeline in the background — with concurrent fan-outs a
full three-year-window run lands in about five minutes (it was ~45+; shorter
windows are faster) — with the tenant's `.dlt` as its `DLT_HOME`. The run
form takes an optional date range (defaults to the last 30 UTC days); the
tenant page polls live status and per-stage milestones while a run is
active, each stage's outcome one click away.

- **Cancel** sends SIGTERM to the run's process group and escalates to SIGKILL
  after a 10-second grace period.
- **Concurrency** is capped (Settings page); starting a run beyond the cap is
  refused.
- **Fan-out concurrency**: the pipeline's API fan-out loops run on 8 workers
  by default (`UKG_EXTRACT_WORKERS` env, clamped to the 50-connection pool
  ceiling); lower it if the tenant ever rate-limits.
- **No run history**: each run recreates the tenant's extracts from scratch.

## Files and viewer

The files page lists a tenant's completed extracts: one CSV per table, plus
`company_pay_statements` as one JSONL file per API page. The data endpoint
serves them as Arrow, and each file opens in a Perspective datagrid viewer
(SPA page, self-hosted Perspective assets) that deliberately bends over
backwards for the DBAs' display contract:

- CSV values display **exactly as written** — every CSV column is loaded as a
  string, so `"4500.00"` never loses its trailing zeros to type inference.
- Nested JSONL values (deduction/earning arrays) render as readable JSON text.
- Numeric-looking columns are tinted light blue, detected server-side: content
  sampling for CSVs, value types for JSONL.
- A partially-written or corrupt file answers 4xx with the parse message,
  never a 500.

## Settings

The Settings page sets where extracts are written (`extracts_root`, stored in
`console/settings.json`), the concurrency cap, and the SMTP credentials that
deliver archive passphrases. The SMTP password is saved to
`console/smtp.secrets.json` (mode 0600, never committed, never rendered
back — blank keeps the saved value); an `SMTP_PASSWORD` environment variable
overrides it at send time. Tenant `bucket_url`s are regenerated from the
current extracts root at each run start and never stored, so relocating the
extracts root is a settings update — not per-tenant edits.

Extracts land at `<extracts_root>/<slug>/data_extracts/ukg_extracts/`.

## Development

Run the test suite with `uv run pytest tests/`. The console API has its own
suite under `tests/console/` (auth, tenants, runs with a stub pipeline, the
files endpoints), the pipeline's tests live alongside it at the top level,
and the SPA builds with `cd frontend && npm run build`. The HTTP contract is
documented in `docs/console-api.md`.
