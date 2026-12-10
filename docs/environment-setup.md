# Environment Setup Guide

Step-by-step: bring this project up from nothing, e.g. on a new machine or after the repo
moves. Written for `main`; last verified 2026-12-10 (86 tests green).

## 1. Prerequisites

- **git** — to clone.
- **[uv](https://docs.astral.sh/uv/)** — the only toolchain requirement. It manages the Python
  interpreter itself (project needs **Python ≥ 3.11**; the current machine runs 3.14), the
  virtualenv, and all dependencies. You do not need to install Python manually.

```bash
uv --version   # any recent version works
```

## 2. Clone and install

```bash
git clone https://github.com/sdisaacson/ukgprodataloader.git
cd ukgprodataloader
uv sync          # creates .venv, installs everything from pyproject.toml + uv.lock
```

Verify the toolchain and the test suite before configuring anything:

```bash
uv run python --version      # ≥ 3.11
uv run pytest -q             # should end: 86 passed (some console tests spawn stub processes)
```

If `pytest` fails to collect, `uv sync --reinstall` is the reset button.

## 3. Fix the absolute paths (the one thing a moved clone MUST do)

`.dlt/config.toml` pins `bucket_url` to an **absolute filesystem path**:

```toml
bucket_url = "file:///home/sisaacson/Projects/ukgprodataloader/ukg_extracts"
```

After a move (different user, different mount point) this path is wrong and every pipeline
stage will write to a nonexistent location. Either edit it to the new repo root, or use the
helper script which points it at `<repo>/ukg_extracts`:

```bash
uv run python scripts/set_customer.py CUSTOMER_NAME   # repoints bucket_url at data_extracts/<CUSTOMER>
# or, to reset it to the plain repo-local extract bucket, hand-edit .dlt/config.toml
```

The console writes a **per-tenant** copy of this config at run start
(`console/dltconfig.py` regenerates `<tenant>/.dlt/config.toml` against the configured
extracts root), so this root-level file matters mainly for direct/manual pipeline runs.

## 4. Console bootstrap (the operator surface)

The console is a FastAPI app that manages per-tenant runs. Three things to configure:

```bash
# a) auth password — either an env var …
export CONSOLE_PASSWORD="choose-a-strong-password"
# … or a file (never committed; .gitignore covers it)
printf 'choose-a-strong-password' > console/.password && chmod 600 console/.password

# b) the extracts root — where extract buckets live (defaults may not exist on a fresh clone)
cat console/settings.json    # {"extracts_root": "...", "concurrency_cap": N}
# create the directory it names if it does not exist
```

Then start it:

```bash
uv run python -m console          # serves http://127.0.0.1:8000 (CONSOLE_HOST/CONSOLE_PORT override)
```

Log in with the password. Then **create a tenant** in the UI — that creates
`console/tenants/<slug>/` — and fill in the tenant's credentials in its Settings form:
`base_url`, `api_key`, `client_id`, `username`, `password`. These are written to the tenant's
own `.dlt/secrets.toml` (mode 0600, never committed).

## 5. Pipeline credentials and required secrets

The pipeline module resolves secrets through dlt's standard chain (tenant dir first via
`DLT_HOME`, then the environment). Required:

| Secret | Where | Notes |
|---|---|---|
| `UKG_BASE_URL` | tenant secrets (console Settings) or env | **required** — the pipeline refuses to run without it |
| `UKG_API_KEY`, `UKG_CLIENT_ID`, `UKG_USERNAME`, `UKG_PASSWORD` | tenant secrets via the console form | per-tenant UKG credentials |
| `PARTNER_ID` | environment (or dlt secrets) | sent as a header on every request |

Rule of the repo: **secrets never go into git, chat, or docs.** Configure them through the
console UI or the environment — and if a secret value ever lands in a transcript, rotate it.

## 6. Running the pipeline

- **Console (normal path):** tenant page → pick start/end dates → **Run**. The page shows run
  status and per-stage milestones; `run.log` stays on disk in the tenant dir for post-mortems.
  Under the hood each run is `.venv/bin/python ukg_extract_pipeline_dashboard.py` with
  `DLT_HOME` pointed at the tenant dir and `START_DATE`/`END_DATE` in the environment.
- **Direct run (debugging):**

  ```bash
  DLT_HOME=console/tenants/<slug> uv run python ukg_extract_pipeline_dashboard.py
  ```

Output lands under the configured extracts root: `<extracts_root>/ukg_extracts/<table>/` —
notably `company_pay_statements/` now holds one NDJSON file per API page, ordered by filename.

## 7. Observability

- **Metrics DB:** every run appends stage metrics to `pipeline_metrics.sqlite` — per-tenant
  (console runs write it inside the tenant dir; direct runs write to the working directory).
  The `-wal`/`-shm` sidecars are gitignored runtime artifacts; deleting them is safe when
  nothing is running (sqlite recreates them).
- **Dashboard:** `uv run marimo edit metrics_dashboard.py` — reads the working-directory
  metrics DB. Run it from a directory that has one.

## 8. Running in Docker/Podman (alternative to §4–§6)

Instead of installing uv on the host, run the console as a container:

```bash
CONSOLE_PASSWORD=choose-a-strong-password podman compose up -d   # or: docker compose up -d
# console on http://127.0.0.1:8000 (host-side publish is loopback-only)
```

- The image bakes the code; **state is bind-mounted**: `./console/tenants` (tenant state,
  secrets, run logs, metrics DBs) and `./console/extracts` (extract output) mount at the same
  paths the app uses inside `/app`, so tenant configs need no rewriting — per-tenant
  `bucket_url` is regenerated from the extracts root at every run start.
- The app listens on `0.0.0.0` *inside* the container (required for published ports); the
  compose file keeps the **host-side** publish loopback-only. Widen it deliberately if you
  want LAN access.
- `docker/podman stop` cannot gracefully stop a detached pipeline (SIGTERM reaches PID 1
  only). Use the console's **Cancel** button to stop a run; `stop_grace_period: 30m` bounds
  the damage of a hard stop mid-run.
- Build locally: `podman build -t ukg-console .` (or docker build). Base `python:3.14-slim`,
  uv pinned to the lock's minor.

## 9. Gotchas learned the hard way

- `ukg_extract_pipeline_dashboard.py` is the **only** pipeline module — `*_nb.py` copies are
  stale and two tests pin the canonical file. Never edit the copies.
- Don't commit runtime artifacts (`pipeline_metrics.sqlite*`, `ukg_extracts/`,
  `graphify-out/`, `.envrc`) — all gitignored now; a past accident tracked the sqlite WAL.
- `README.md` is the stale dltHub sample-shop template; this guide and the docs under
  `docs/superpowers/` are the real documentation.
- Bind-mount flag **`:Z`** on state volumes is required on Fedora (SELinux enforcing):
  without it every page 500s with `PermissionError` on `/app/console/tenants`. Already in
  `compose.yaml`; if you hand-roll `podman run`, add `:Z` yourself.
- The dev branch flow: work lands on feature branches, merges into `main`, and gets pushed.
  VS Code's Sync button does `pull --rebase` — if it stops mid-rebase, `git rebase --status`
  and `git rebase --continue` (after resolving) get you out; `git rebase --abort` always
  returns you to safety.
