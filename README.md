# Sample Shop — your first dltHub workspace

A runnable dlt REST API pipeline (`pipeline.py`) that loads a sample online-shop
API to dltHub platform, plus an interactive onboarding notebook
(`notebooks/onboarding_success/`) that reads the loaded data back — your coding
agent deploys and runs these during onboarding.

To make it your own, edit `pipeline.py` or ask your coding agent to build a
pipeline for your own source.

## Onboarding notebook

`notebooks/onboarding_success/` is a marimo app, deployed alongside the pipeline
via `__deployment__.py`. It reads the loaded `sample_shop` data back from
`playground` so you can browse the schema and run your first query.

## Destination

The pipeline loads into `playground`, a **managed destination** provided by the
dltHub platform — no credentials or config needed. The platform resolves the name
and owns the (delta-based) storage, so data persists across runs. That's why
`playground` appears nowhere in `.dlt/config.toml` or the `dlt` libraries: it is
resolved in the backend.

You *can* repoint it — to a built-in destination like `duckdb` or one you've
configured yourself in `.dlt/config.toml`/secrets — but an arbitrary, unconfigured
name fails the run. For this onboarding pipeline, keep `playground`: it's the
zero-setup destination that lets the example run and persist without any extra
configuration.

## Extracts console

`console/` is a single-password web console that manages per-tenant UKG
credentials and triggers background extract runs. Each tenant is isolated: its
own dlt config and secrets, and its own extracts folder, so one tenant's run
never reads or writes another's data.

**Password.** The console needs exactly one password: set the `CONSOLE_PASSWORD`
env var, or put the password in `console/.password`. Without one of the two the
server refuses to start. All pages except `/healthz` and `/login` require login.

**Start.** `uv run python -m console` serves the console on `127.0.0.1:8000`
(override with `CONSOLE_HOST` / `CONSOLE_PORT`), then log in at
`http://127.0.0.1:8000/`.

**Extracts root.** The Settings page sets where extracts are written
(`console/settings.json`). It is configurable because this workspace lives on a
removable drive whose mount point can shift after a remount — a hardcoded path
would silently break. Tenant `bucket_url`s are regenerated from the current
extracts root at each run start, never stored, so a moved root needs only a
settings update, not per-tenant edits.

**Where tenant files live.** Each tenant is a folder under
`console/tenants/<slug>/`: `tenant.json` (display name), `.dlt/config.toml` and
`.dlt/secrets.toml` (per-tenant dlt config and credentials), `run.log` (the
current/last run's log) and `run.status` (the run's state). Extracts land at
`<extracts_root>/<slug>/data_extracts`.

**Runs and cancel.** A run launches the pipeline in the background — full runs
take ~45+ minutes — with the tenant's `.dlt` as its `DLT_HOME`; the tenant page
shows live status and a log tail. Cancel sends SIGTERM to the run's process
group and escalates to SIGKILL after a 10-second grace period. There is no run
history: each run recreates the tenant's extracts from scratch.

**No delete in v1.** Tenants cannot be deleted from the console; they can only
be created and edited.

