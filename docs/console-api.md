# Console HTTP API

The console (`uv run python -m console`, default `127.0.0.1:8000`) is a FastAPI app whose
surface is a **JSON API under `/api`**, consumed by the React SPA in `frontend/`. This
document is the human-readable contract.

**No auto-generated schema.** FastAPI's `/openapi.json`, `/docs`, and `/redoc` are mounted as
raw routes outside the auth dependency, so the console disables them
(`openapi_url/docs_url/redoc_url = None` in `console/app.py`, pinned by
`test_docs_and_openapi_are_disabled`). There is no machine-readable schema by design; this
document is the contract.

Last verified against `feat/spa-frontend` 2026-12-20.

## Auth model

- **Clerk sessions.** Every `/api` route requires a verified Clerk session token (`__session`
  cookie set by ClerkJS, or a Bearer token), verified locally against `CLERK_JWT_KEY`
  via `clerk_backend_api.authenticate_request`, with `authorized_parties` pinned to the
  console origins (`CLERK_AUTHORIZED_PARTIES`, defaulting to localhost:8000 / :5173).
- **Sign-in.** Handled entirely by the SPA through Clerk components (`frontend/src`);
  the server has no `/login` page and no session state.
- **Unauthenticated.** Any gated request answers `401` with JSON `{"error": "unauthorized"}`
  — no redirects anywhere. This includes the mounted marimo metrics app, which verifies the
  same token at the ASGI level (HTTP and websocket handshakes both).
- **Exempt paths.** Only `GET /healthz` (the health probe). The SPA's viewer assets under
  `/files-static/` are served by the backend behind the same Clerk gate.
- Config: `CLERK_SECRET_KEY`, `CLERK_JWT_KEY` (PEM), `CLERK_PUBLISHABLE_KEY`,
  `CLERK_AUTHORIZED_PARTIES`. Missing `CLERK_SECRET_KEY` fails every gated request.

## Conventions

- **Success bodies are JSON**; binary endpoints are the exceptions pinned below (Arrow IPC
  bytes, attachment downloads).
- **Errors** are JSON `{"error": "<reason>"}` with a 4xx status, using the reason strings the
  frontend matches on: `unauthorized` (401), `already-running`, `run-active`, `cap`,
  `compress-active`, `no-tables`, `no-files`, `invalid dates`, `not-running`. An unknown
  tenant slug is **`404`**, checked **before any mutation** (a bad slug can never create a
  tenant directory or touch state).
- **Validation** failures are `422` with the first error message.
- **Secrets** (`api_key` / `client_id` / `username` / `password`) are write-only through the
  API: `GET /api/tenants/{slug}` reports only `secrets_set` booleans, blank secret fields in a
  settings POST preserve the stored values. Stored per-tenant in
  `console/tenants/<slug>/.dlt/secrets.toml` (mode 0600, never committed). Responses never
  contain secrets (pinned by `test_api_responses_never_contain_secrets`).
- **The SMTP password** is write-only the same way: `POST /api/settings` accepts
  `smtp_password` (blank keeps the saved value); `GET /api/settings` reports only
  `smtp_password_set`. Stored in `console/smtp.secrets.json` (mode 0600, gitignored — never
  inside `settings.json`). At send time the `SMTP_PASSWORD` environment variable overrides the
  saved value.

## Endpoints

| Method/Path | Request | Success | Errors |
|---|---|---|---|
| GET `/api/tenants` | — | `[{"slug","display_name","contact_email","status":{…RunStatus}}]` | — |
| POST `/api/tenants` | new-tenant fields | `201 {"slug"}` | `422 {"error"}` |
| GET `/api/tenants/{slug}` | — | `{"slug","display_name","contact_email","base_url","status","milestones"\|null,"secrets_set":{api_key,client_id,username,password}}` | `404` |
| POST `/api/tenants/{slug}/run` | `{start_date,end_date}` (ISO, empty ok) | `{"state":"running"}` | `409` `already-running`/`cap`; `422` `no-tables`/`no-files`/`invalid dates` |
| POST `/api/tenants/{slug}/cancel` | — | `{"state":"cancelled"\|"running"}` | `409` `not-running` |
| GET `/api/tenants/{slug}/files` | — | `{"files":[{table,name,rel,size}],"batches":[{batch_id,created_at,archives:[{name,bytes}]}],"compress":{…},"passphrase":str\|null,"smtp_ready":b,"contact_email":s}` | — |
| POST `/api/tenants/{slug}/compress` | `{"tables":["a",…]}` | `202 {"state":"running","batch_id"}` | `409` `compress-active`/`run-active`; `404` `no-files`; `422` `no-tables` |
| POST `/api/tenants/{slug}/compressed/delete` | — | `{"ok":true}` | `409` `compress-active` |
| GET `/api/tenants/{slug}/files/download?batch&name` | — | attachment | `404` |
| GET `/api/tenants/{slug}/files/view-meta?file` | — | `{"columns":{name:{fg_mode,fg_color}}}` | `404` |
| GET `/api/tenants/{slug}/files/data?file` | — | Arrow IPC bytes (`application/vnd.apache.arrow.file`) | `404`; `400` unparseable |
| GET `/api/tenants/{slug}/files/data?table` | — | Arrow IPC bytes for ALL parts of one extract table (multi-part groups from a concat cache) | `404` unknown table; `400` unparseable |
| GET `/api/tenants/{slug}/files/data?…&rename=old:new,…` | — | same, with columns renamed (workspaces join builder) | `400` bad/unknown/colliding rename |
| GET `/api/tenants/{slug}/workspaces/tables` | — | `{"tables":[{name,kind:"joined"\|"rawtable",rows,cols,columns,parts?,built_at,stale}]}` — joined + one entry per extract table | `404` |
| GET `/api/tenants/{slug}/workspaces/data?table&rename` | — | Arrow IPC for `employees`/`pay_events` caches, renamed on request | `404` unknown; `400` unparseable/bad rename |
| GET `/api/settings` | — | `{extracts_root,concurrency_cap,smtp_*}` | — |
| POST `/api/settings` | all settings fields | `{"ok":true}` | `422 {"error"}` |
| POST `/api/tenants/{slug}/settings` | tenant settings + `contact_email` | `{"ok":true}` | `422 {"error"}` |

`milestones` is `{count, last_stage, last_at, failed_stage}` read from the tenant's metrics
DB, frozen to the current/last run's `started` timestamp, or `null` when there is no DB yet.

## Non-`/api` surface

- `GET /healthz` → `{"ok": true}`, no auth.
- `GET /metrics?tenant=<slug>` — the embedded marimo dashboard (same notebook as
  `metrics_dashboard.py`), mounted as an ASGI sub-app behind an explicit session gate.
  Unauthenticated HTTP → `401 {"error": "unauthorized"}`; websocket upgrades without a valid
  session cookie → connection refused. `?tenant=` selects that tenant's metrics DB
  (invalid/absent slug falls back to the working-directory DB — direct-run/dev mode); a
  tenant whose DB doesn't exist yet renders a "no metrics database yet" note instead of an
  error. The SPA embeds it in an iframe on its Metrics page.
- `GET /files-static/{name}` — the self-hosted Perspective assets the SPA's viewer loads,
  served from `console/static/perspective/` behind the Clerk gate (containment-checked;
  anything outside the tree is `404`).

## Run lifecycle guarantees

- **State machine** (in `run.status` per tenant): `idle → running → done | failed | cancelled`.
  `done` ⇔ exit code 0; `failed` carries the non-zero exit code; `cancelled` carries
  `reason: "cancelled"`.
- **Runs outlive the console.** The pipeline is a detached subprocess; logging out, closing
  the browser, or restarting the server does not stop it.
- **Restart safety.** If the console restarts while a run is live, the next status read
  finalizes a dead-pid `running` status as `failed` with `reason: "app-restarted"`; a
  still-live pid keeps showing as running.
- **Progress without logs.** While running, the SPA polls the detail endpoint (5 s) and shows
  the milestones line from the tenant's metrics DB — frozen after the run ends, absent without
  error if the DB doesn't exist. The full log stays on disk at
  `console/tenants/<slug>/run.log` (deliberately not rendered).

## Runnable examples

```bash
BASE=http://127.0.0.1:8000
TOKEN="<a Clerk session token — copy it from the signed-in SPA's __session cookie/JWT>"

# list tenants
curl -H "Authorization: Bearer $TOKEN" "$BASE/api/tenants"

# start a run for a tenant (dates optional)
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"start_date":"2026-11-10","end_date":"2026-12-10"}' \
     "$BASE/api/tenants/testtenant/run"

# cancel it
curl -H "Authorization: Bearer $TOKEN" -X POST "$BASE/api/tenants/testtenant/cancel"
```

Credentials come from the environment, never from files committed beside this document.

## Not covered here

- The pipeline's own behaviour per stage (see `ukg_extract_pipeline_dashboard.py` and
  `docs/environment-setup.md`).
- Anything about the metrics/dashboard surface — `metrics_dashboard.py` is a separate marimo
  app, not part of the console's HTTP API.
- The SPA itself (`frontend/`): build (`npm run build`), dev server (`npm run dev`, proxies
  `/api`, `/metrics` and `/files-static` to :8000). Production is the two-container compose
  (`podman compose up -d --build`): nginx serves the SPA on :80 and proxies `/api`,
  `/metrics` and `/files-static` to the uvicorn backend; the nginx entrypoint templates the
  SPA's `/config.js` from `CLERK_PUBLISHABLE_KEY`.
