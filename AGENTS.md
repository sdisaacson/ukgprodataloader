# UKG Pro Data Loader — Agent Guide

## Project overview

This repo builds and runs **UKG Pro HR/payroll data extract pipelines**. It has two
runtime pieces:

1. **The pipeline** — `ukg_extract_pipeline_dashboard.py`, a dlt (data load tool)
   pipeline that pulls a date range of HR/payroll data from the UKG Pro REST API and
   writes CSV and JSONL extract files via dlt's filesystem destination. Full runs take
   ~45+ minutes.
2. **The console** — `console/`, a single-password FastAPI web app
   (`uv run python -m console`, default `127.0.0.1:8000`) that manages per-tenant UKG
   credentials, launches pipeline runs as background subprocesses, and lets an operator
   browse the extracted files in a Perspective datagrid viewer.

Supporting pieces: `metrics_logger.py` (per-stage run metrics appended to a per-tenant
`pipeline_metrics.sqlite`), `metrics_dashboard.py` (a marimo dashboard over that DB,
also mounted inside the console at `/metrics`), `scripts/` (helper scripts),
`datachecks/` (standalone validation scripts for pay dates / pay groups).

Tenants are fully isolated: each tenant is a folder under `console/tenants/<slug>/`
holding `tenant.json`, `.dlt/config.toml`, `.dlt/secrets.toml` (mode 0600), `run.log`,
`run.status`, and its own `pipeline_metrics.sqlite`. One tenant's run never touches
another's data. Extracts land at `<extracts_root>/<slug>/data_extracts/ukg_extracts/`
where `extracts_root` is an app-level setting (default `console/extracts/`).

## Technology stack

- **Python ≥ 3.11** (dev machine runs 3.14), managed entirely by **uv** — no manual
  Python install. Package name in `pyproject.toml` is `playground-1` (a leftover; the
  project is the UKG loader).
- **dlt** (`dlt[duckdb,filesystem,hub]`) with the **filesystem destination** — output
  is files on disk (CSV/JSONL), not a warehouse.
- **FastAPI + Starlette + Jinja2 + uvicorn** for the console; HTML pages driven by
  URL-encoded form POSTs (redirect-after-post), **not** a JSON API.
- **marimo** for the metrics dashboard (run standalone, or mounted as an ASGI sub-app).
- **pyarrow** (CSV/JSONL → Arrow IPC for the viewer), **pandas**, **ibis-framework**.
- **Perspective** (`@perspective-dev/viewer` 5.12.0, self-hosted under
  `console/static/perspective/`) for the browser datagrid.
- Docker/Podman for deployment (`Dockerfile`, `compose.yaml`).

## Build and run commands

```bash
uv sync                                # install everything from pyproject.toml + uv.lock
uv run pytest -q                       # run the test suite (~160 tests)
uv run python -m console               # start the console at 127.0.0.1:8000
                                       # (CONSOLE_HOST/CONSOLE_PORT override)
uv run python ukg_extract_pipeline_dashboard.py   # direct pipeline run (all stages)
uv run marimo edit metrics_dashboard.py           # standalone metrics dashboard
uv run python scripts/set_customer.py CUSTOMER    # repoint .dlt/config.toml bucket_url
uv run python scripts/fetch_perspective_assets.py # refresh self-hosted viewer assets
```

The console refuses to boot without a password: set `CONSOLE_PASSWORD` in the
environment or write it to `console/.password` (empty file also fails closed).

A direct pipeline run needs secrets resolvable via dlt's chain (`DLT_HOME` pointing at a
tenant dir, then environment): `UKG_BASE_URL` (required — the pipeline refuses to run
without it), `UKG_API_KEY`, `UKG_CLIENT_ID`, `UKG_USERNAME`, `UKG_PASSWORD`. The
`partner-id` header sent on every request is the fixed `PARTNER_ID` constant in the
pipeline module — not a secret, no setup needed. Example:

```bash
DLT_HOME=console/tenants/<slug> uv run python ukg_extract_pipeline_dashboard.py
```

The root-level `.dlt/config.toml` pins `bucket_url` to an **absolute path** — after
moving the clone it must be fixed or every stage writes to a nonexistent location
(see `docs/environment-setup.md` §3). Console runs don't use this file: each run
regenerates a per-tenant `.dlt/config.toml` from the configured extracts root.

## Code organization

- `ukg_extract_pipeline_dashboard.py` — **the only pipeline module** (`*_nb.py` copies
  in `__pycache__`/elsewhere are stale; tests pin the canonical file). Stages run
  strictly in dependency order: `paygroup_payperiods` → `company_pay_statements`
  (one POST per pay group, one NDJSON file per API page) → `pay_register` →
  `payroll_deductions_history` → per-employee stages (`employee_employment_details`,
  `employee_job_history_details`, `employee_compensation_details`, `person_details`).
  Later stages depend on in-process lookups (`_RANGE`/`_CACHE`) populated by earlier
  stages in the same `load_all` run.
- `console/` — the web app:
  - `app.py` — FastAPI app factory; auth dependency on all routes; OpenAPI/docs
    disabled by design; mounts the marimo dashboard behind an explicit session gate.
  - `auth.py` — single-password auth, session cookie signed with `sha256(password)`.
  - `routes.py` — all page/form handlers (tenant CRUD, run/cancel, files, settings).
  - `runner.py` — run lifecycle: concurrency guard, per-run config regeneration,
    detached subprocess spawn, status finalization, cancel (SIGTERM → SIGKILL after 10 s).
  - `registry.py` — filesystem tenant registry (slugify, tenant dir lookup).
  - `secretsio.py` — per-tenant `.dlt/secrets.toml` read/merge-write (always 0600).
  - `dltconfig.py` — regenerates a tenant's `.dlt/config.toml` against the extracts root.
  - `extractfiles.py` — extract file listing/loading; shared `format_bytes` helper.
  - `appsettings.py` — app settings (`extracts_root`, `concurrency_cap`) as JSON.
  - `metricsdb.py` — resolves which metrics sqlite a dashboard request reads.
  - `config.py` — path/format constants (`TENANTS_DIR`, `PIPELINE_SCRIPT`, ...).
- `metrics_logger.py` / `metrics_dashboard.py` — stage metrics sink and marimo viewer.
- `scripts/` — `set_customer.py` (repoint `bucket_url` from the `CUSTOMER` secret),
  `fetch_perspective_assets.py` (vendor pinned Perspective tarballs; stdlib only).
- `datachecks/` — standalone CSV/JSON validation scripts, not part of the app.
- `tests/` — pytest suite; console tests live in `tests/console/` and use
  `tests/console/stub_pipeline.py` instead of the real pipeline.
- `docs/` — `console-api.md` (the console's HTTP contract — there is no
  machine-readable schema by design), `environment-setup.md` (from-scratch setup),
  `superpowers/`.

## Development conventions

- Code and docs are in English; docstrings are terse and explain *why*, not *what*.
- No linter/formatter is configured — match the surrounding style (type hints on
  public functions, pathlib over os.path, stdlib-first).
- Console conventions: every successful POST answers `302` (post/redirect/get);
  operator-facing errors redirect back with `?error=<reason>`, never plain HTTP
  errors; the only 404 is an unknown tenant slug, checked **before any mutation**.
- Money fields are converted to `Decimal` (`decimalize_money` in the pipeline) so dlt
  infers exact decimal — never keep money in float.
- The files viewer loads every CSV column as a **string** so values display exactly as
  written (`"4500.00"` keeps trailing zeros). A corrupt extract file must answer 4xx
  with the parse message, never a 500.
- There is **no run history**: each run recreates the tenant's extracts from scratch.
- dlt metadata dirs (`_dlt_*`, `init`) are never listed or served by the files pages;
  file ids resolve strictly inside the tenant's extract dir.
- Runtime artifacts are gitignored and must never be committed: `console/tenants/`,
  `pipeline_metrics.sqlite*`, `ukg_extracts/`, `data_extracts/`, `graphify-out/`,
  `.envrc`, `*.secrets.toml`.

## Testing

```bash
uv run pytest -q          # ~160 tests; some console tests spawn stub subprocesses
```

- pytest config in `pyproject.toml`: `testpaths = ["tests"]`, `pythonpath = ["."]`.
- Top-level tests cover the pipeline (pay-statement file writing, empty-register
  employee stages), metrics logger/dashboard, and `set_customer.py`.
- `tests/console/` covers the console end to end with FastAPI's test client and a
  stub pipeline: auth, tenant registry, secrets I/O, runner start/cancel/liveness/
  milestones, routes flow, and the files endpoints.
- Behavior contracts are pinned by tests — e.g. `test_docs_and_openapi_are_disabled`,
  `test_responses_never_contain_secrets`, and the two tests pinning
  `ukg_extract_pipeline_dashboard.py` as the canonical pipeline file. When you change
  behavior, check for a pinning test first.
- If pytest fails to collect after a move, `uv sync --reinstall` is the reset button.

## Security considerations

- **Rule of the repo: secrets never go into git, chat, or docs.** Configure them
  through the console UI or the environment; if a secret value lands in a transcript,
  rotate it.
- Tenant UKG credentials are write-only through the API: pages render only a
  "saved · leave blank to keep" placeholder, blank fields preserve stored values, and
  secrets are stored per-tenant in `.dlt/secrets.toml` with mode 0600. The pipeline
  reads them via `dlt.secrets`, never directly, and values are never printed or logged.
- Auth: single password from `CONSOLE_PASSWORD` or `console/.password`; session cookie
  signed with `sha256(password)` (rotating the password invalidates all sessions);
  password comparison is timing-safe. Everything except `GET /healthz` and `/login`
  requires the session — including the mounted marimo dashboard, which has its own
  gate because mounted ASGI apps bypass FastAPI dependencies and websockets bypass the
  session middleware.
- The console serves loopback-only by default; the compose file keeps the host-side
  publish loopback-only too. Widen deliberately.
- `.envrc` holds local API keys and is gitignored — never read or transmit it.

## Deployment

- `Dockerfile` (base `python:3.14-slim`, uv pinned to 0.12.6) builds one image with
  console + pipeline: `podman build -t ukg-console .`
- `compose.yaml` runs it: `CONSOLE_PASSWORD=... podman compose up -d`. State is
  bind-mounted (`./console/tenants`, `./console/extracts`) at the same paths the app
  uses inside `/app`; the **`:Z`** flag is required on SELinux-enforcing hosts
  (without it every page 500s with `PermissionError`).
- `docker/podman stop` cannot gracefully stop a detached pipeline run — use the
  console's Cancel button; `stop_grace_period: 30m` bounds a hard stop.
- Git flow: work lands on feature branches, merges into `main`, and gets pushed.

## Gotchas

- `ukg_extract_pipeline_dashboard.py` is the only pipeline module — never edit stale
  `*_nb.py` copies.
- `__deployment__.py` is a stale dltHub workspace scaffold referencing modules that
  don't exist in this repo; ignore it.
- A wrong `companyId` in the pay-statements filter silently returns an empty list —
  filter by `payGroup` instead (see the API contract in the pipeline module docstring).
- The sqlite `-wal`/`-shm` sidecars next to `pipeline_metrics.sqlite` are safe to
  delete only when nothing is running.
- `docs/environment-setup.md` is the authoritative from-scratch setup guide;
  `docs/console-api.md` is the authoritative HTTP contract. (Note: setup doc's claim
  of "86 tests" is stale — the suite is ~160 tests now.)
