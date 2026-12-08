# UKG Extracts Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A single-password web console where the operator manages per-tenant UKG credentials and triggers background extract runs, each tenant isolated to its own dlt config/secrets and its own extracts folder.

**Architecture:** FastAPI app in `console/`; the filesystem is the registry (one directory per tenant holding `.dlt/config.toml`, `.dlt/secrets.toml`, `run.log`, `run.status`). Runs are subprocesses of the existing pipeline launched in the tenant directory (cwd-based dlt config resolution does the isolation), with process-group cancel and pid-liveness so status survives app restarts. No database; no run history.

**Tech Stack:** Python ≥3.11, FastAPI, Uvicorn, Jinja2, starlette SessionMiddleware; pytest + httpx (dev). Runs the existing `ukg_extracts_pipeline.py`.

**Spec:** `docs/superpowers/specs/2026-12-07-ukg-extracts-console-design.md` (approved). The plan argues from the spec; read both.

## Global Constraints

- Branch `extracts-console` only. Commit after every task; message style: plain descriptive + `Co-Authored-By: Claude Code <noreply@anthropic.com>`.
- `requires-python` bumped to `">=3.11"` (stdlib `tomllib`).
- Allowed new deps, nothing else: `fastapi`, `uvicorn`, `jinja2`; dev: `pytest`, `httpx`.
- Secrets files chmod `0o600`; secret values must never appear in any HTTP response body, log line, exception message, or template.
- Server binds `127.0.0.1` (env `CONSOLE_HOST`/`CONSOLE_PORT`, default port 8000).
- Window format `UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"`; start date → `T00:00:00.000Z`, end date → `T23:59:59.000Z`; defaults: end = today UTC, start = end − 30 days.
- Run states exactly: `idle`, `running`, `done`, `failed`, `cancelled`; `failed` may carry `reason` (`"app-restarted"`).
- `run.status` JSON keys: `state`, `pid`, `started`, `ended`, `exit_code`, `reason` (ISO-8601 UTC timestamps, `null` when unset).
- One run per tenant; global concurrency cap default `2`; cancel grace `GRACE_SECONDS = 10`.
- No run history, no database: only transient `run.status`/`run.log`, overwritten per run.
- No tenant delete anywhere in v1.
- Environment passed to every pipeline subprocess: `DLT_HOME=<tenant dir>`, `PYTHONPATH=<repo root>`, optional `START_DATE`/`END_DATE`.

## Review Focus

Failure modes the spec implies but no single unit test naturally covers; each is pinned by the named test in its owning task:

1. **Secret leakage** — a saved `UKG_*` value or the console password rendering in any page. Expect: write-only fields ("saved — leave blank to keep"), values never echoed. → `tests/console/test_routes_flow.py::test_responses_never_contain_secrets` (Task 9).
2. **Unstoppable wrong-window run** — Cancel must kill the child within `GRACE_SECONDS` and mark `cancelled`. → `tests/console/test_runner_cancel.py::test_cancel_marks_cancelled_and_kills_child` (Task 7).
3. **Two writers to one tenant** — starting while a run is effectively running (including a live orphan after app restart) must be refused. → `tests/console/test_runner_start.py::test_double_start_refused` (Task 6) and `tests/console/test_runner_liveness.py::test_guard_counts_live_orphan` (Task 8).
4. **Stale extracts path after drive drift** — changing the extracts root must reach the next run's `bucket_url`. → `tests/console/test_dltconfig.py::test_bucket_url_follows_extracts_root` (Task 6).
5. **Silent status loss after app restart** — `running` status with a dead pid becomes `failed`/`app-restarted`; a live orphan still counts as running. → `tests/console/test_runner_liveness.py` (Task 8).

---

### Task 1: Scaffold — deps, config paths, app settings, app factory

**Files:**
- Modify: `pyproject.toml` (deps, `requires-python`, `[tool.pytest.ini_options] testpaths = ["tests"]`)
- Create: `console/__init__.py` (empty), `console/config.py`, `console/appsettings.py`, `console/app.py`
- Test: `tests/console/test_appsettings.py`, `tests/console/test_app.py`

**Interfaces:**
- Produces: `config.REPO_ROOT`, `config.PIPELINE_SCRIPT`, `config.VENV_PYTHON`, `config.CONSOLE_DIR`, `config.TENANTS_DIR`, `config.SETTINGS_FILE`, `config.DEFAULT_BASE_URL = "https://servicet.ultipro.com"`, `config.UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"` (all module-level `Path`/`str` constants); `appsettings.AppSettings(extracts_root: Path, concurrency_cap: int)`, `appsettings.load_settings(settings_file: Path) -> AppSettings`, `appsettings.save_settings(settings_file: Path, s: AppSettings) -> None`; `app.create_app(*, tenants_root: Path | None = None, settings_file: Path | None = None) -> FastAPI` (defaults from config; stores resolved values on `app.state`; `GET /healthz` returns `{"ok": true}`, permanently auth-exempt).

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_appsettings.py
from pathlib import Path
from console.appsettings import AppSettings, load_settings, save_settings
from console.config import CONSOLE_DIR

def test_defaults_when_missing(tmp_path):
    s = load_settings(tmp_path / "settings.json")
    assert s.concurrency_cap == 2
    assert s.extracts_root == CONSOLE_DIR / "extracts"

def test_round_trip(tmp_path):
    f = tmp_path / "settings.json"
    save_settings(f, AppSettings(extracts_root=Path("/mnt/x"), concurrency_cap=3))
    s = load_settings(f)
    assert (s.extracts_root, s.concurrency_cap) == (Path("/mnt/x"), 3)
```

```python
# tests/console/test_app.py
from fastapi.testclient import TestClient
from console.app import create_app

def test_healthz(tmp_path):
    app = create_app(tenants_root=tmp_path / "tenants",
                     settings_file=tmp_path / "settings.json")
    assert TestClient(app).get("/healthz").json() == {"ok": True}
```

- [ ] **Step 2: Run to verify failure** — `uv run pytest tests/console -v` → FAIL (`No module named console`).
- [ ] **Step 3: Add deps and bump Python floor** — `uv add fastapi uvicorn jinja2 && uv add --dev pytest httpx`; set `requires-python = ">=3.11"`; add `[tool.pytest.ini_options] testpaths = ["tests"]`. (`uv add` syncs this branch's deps into `.venv` — expected on this branch.)
- [ ] **Step 4: Implement `config.py`, `appsettings.py`, `app.py`** — per Interfaces; `load_settings` returns `AppSettings(CONSOLE_DIR / "extracts", 2)` when file missing or unparsable; `save_settings` writes JSON with parent `mkdir(parents=True)`.
- [ ] **Step 5: Run to verify pass** — `uv run pytest tests/console -v` → PASS.
- [ ] **Step 6: Commit** — `feat: console scaffold (config, settings store, app factory)`.

### Task 2: Pipeline reads UKG_BASE_URL

**Files:**
- Modify: `ukg_extracts_pipeline.py` (`_client()`, lines ~66-79 only)
- Test: `tests/test_pipeline_base_url.py`

**Interfaces:**
- Produces: `_client()` resolves base URL as `_secret_or_none("UKG_BASE_URL") or BASE_URL` (module constant unchanged); everything else in the pipeline untouched.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_pipeline_base_url.py
from ukg_extracts_pipeline import _client

def test_env_base_url_wins(monkeypatch):
    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    assert "tenant.example.ultipro.com" in str(_client().base_url)

def test_fallback_default(monkeypatch):
    monkeypatch.delenv("UKG_BASE_URL", raising=False)
    assert "servicet.ultipro.com" in str(_client().base_url)
```

(If dlt's provider caches and the env set at call time is not seen, resolve `os.environ` first, then `dlt.secrets`, then the constant — same precedence, still via `_secret_or_none` where possible.)
- [ ] **Step 2: Run** `uv run pytest tests/test_pipeline_base_url.py -v` → FAIL (env value ignored).
- [ ] **Step 3: Implement** the one-line base-url resolution in `_client()`.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** — `feat: UKG base URL configurable via UKG_BASE_URL (fallback unchanged)`.

### Task 3: Tenant registry

**Files:**
- Create: `console/registry.py`
- Test: `tests/console/test_registry.py`

**Interfaces:**
- Produces: `registry.Tenant` dataclass (`slug: str, display_name: str`); `registry.SLUG_RE = ^[a-z0-9][a-z0-9-]{0,63}$`; `registry.slugify(display_name: str) -> str` (lowercase, non-alphanumeric runs → `-`, strip leading/trailing `-`; `ValueError` if result fails `SLUG_RE`); `registry.tenant_dir(tenants_root: Path, slug: str) -> Path`; `registry.create_tenant(tenants_root: Path, display_name: str) -> str` (creates `<slug>/`, `<slug>/.dlt/`, `tenant.json` `{"display_name": ...}`; `ValueError` on invalid slug or existing dir); `registry.get_tenant(tenants_root, slug) -> Tenant` (`KeyError` if missing); `registry.list_tenants(tenants_root) -> list[Tenant]` (sorted by slug; skips non-dirs). No delete function, ever.

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_registry.py
import json, pytest
from console.registry import (Tenant, create_tenant, get_tenant,
                              list_tenants, slugify, tenant_dir)

def test_create_writes_layout(tmp_path):
    slug = create_tenant(tmp_path, "Retail Department")
    assert slug == "retail-department"
    d = tenant_dir(tmp_path, slug)
    assert (d / ".dlt").is_dir()
    assert json.loads((d / "tenant.json").read_text()) == {
        "display_name": "Retail Department"}
    assert get_tenant(tmp_path, slug) == Tenant(slug, "Retail Department")

def test_slugify_rejects_empty_or_punctuation():
    with pytest.raises(ValueError): slugify("")
    with pytest.raises(ValueError): slugify("!!!")

def test_duplicate_rejected(tmp_path):
    create_tenant(tmp_path, "Alpha")
    with pytest.raises(ValueError): create_tenant(tmp_path, "Alpha")

def test_list_sorted_and_skips_strays(tmp_path):
    create_tenant(tmp_path, "Beta Co")
    create_tenant(tmp_path, "Alpha")
    (tmp_path / "not-a-tenant.txt").write_text("x")
    assert [t.slug for t in list_tenants(tmp_path)] == ["alpha", "beta-co"]
```

- [ ] **Step 2: Run** → FAIL (module missing).
- [ ] **Step 3: Implement** per Interfaces.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** — `feat: tenant registry (filesystem, no delete)`.

### Task 4: Secrets I/O — write-only, 0600

**Files:**
- Create: `console/secretsio.py`
- Test: `tests/console/test_secretsio.py`

**Interfaces:**
- Consumes: nothing from other tasks (works on any tenant dir path).
- Produces: `secretsio.SECRET_KEYS = ("UKG_BASE_URL", "UKG_API_KEY", "UKG_CLIENT_ID", "UKG_USERNAME", "UKG_PASSWORD")`; `secretsio.secrets_path(tenant_dir: Path) -> Path` (`<dir>/.dlt/secrets.toml`); `secretsio.read_secrets(tenant_dir: Path) -> dict[str, str]` (tomllib; missing file → `{}`); `secretsio.write_secrets(tenant_dir: Path, values: dict[str, str]) -> None` (merge over existing, values quoted with `json.dumps` (valid TOML basic strings), file written `0o600` via `os.open`); `secretsio.apply_settings_update(tenant_dir: Path, *, base_url: str, api_key: str | None, client_id: str | None, username: str | None, password: str | None) -> None` — `""`/`None` keeps the existing value; `base_url` is always written and must be non-empty (`ValueError`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_secretsio.py
import stat
from console.secretsio import (apply_settings_update, read_secrets,
                               secrets_path, write_secrets)

def test_round_trip(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1", "UKG_USERNAME": "u"})
    assert read_secrets(tmp_path)["UKG_API_KEY"] == "k1"

def test_mode_0600(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1"})
    assert stat.S_IMODE(secrets_path(tmp_path).stat().st_mode) == 0o600

def test_blank_keeps_existing(tmp_path):
    apply_settings_update(tmp_path, base_url="https://a", api_key="K1",
                          client_id=None, username=None, password=None)
    apply_settings_update(tmp_path, base_url="https://b", api_key="",
                          client_id=None, username=None, password=None)
    s = read_secrets(tmp_path)
    assert s["UKG_API_KEY"] == "K1" and s["UKG_BASE_URL"] == "https://b"

def test_base_url_required(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        apply_settings_update(tmp_path, base_url="", api_key=None,
                              client_id=None, username=None, password=None)
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** per Interfaces.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** — `feat: secrets I/O (merge-on-write, 0600, write-only semantics)`.

### Task 5: Auth gate

**Files:**
- Create: `console/auth.py`, `console/templates/base.html`, `console/templates/login.html`
- Modify: `console/app.py` (SessionMiddleware, routes, `require_auth` dependency)
- Test: `tests/console/test_auth.py`

**Interfaces:**
- Consumes: `create_app` (Task 1).
- Produces: `auth.get_password() -> str` (env `CONSOLE_PASSWORD`, else `console/.password` file contents, else `RuntimeError("set CONSOLE_PASSWORD or create console/.password")`); all routes except `/healthz` and `/login` redirect (302 → `/login`) without a valid session; session cookie via `SessionMiddleware` with `secret_key = sha256(password).hexdigest()`; `POST /login` (form field `password`): success → 302 `/`, failure → 200 with "Invalid password", no session; `POST /logout` → 302 `/login`. `base.html` provides nav (Tenants, Settings) and minimal inline CSS; templates render with Jinja2Templates(directory=`console/templates`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_auth.py
import pytest
from fastapi.testclient import TestClient
from console.app import create_app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    return TestClient(create_app(tenants_root=tmp_path / "t",
                                 settings_file=tmp_path / "s.json"))

def test_anonymous_redirects(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/login"

def test_login_success(client):
    r = client.post("/login", data={"password": "pw"}, follow_redirects=False)
    assert r.status_code == 302
    assert client.get("/").status_code == 200

def test_wrong_password(client):
    r = client.post("/login", data={"password": "nope"})
    assert r.status_code == 200 and "Invalid password" in r.text
    assert client.get("/", follow_redirects=False).status_code == 302

def test_missing_password_setup_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("CONSOLE_PASSWORD", raising=False)
    with pytest.raises(RuntimeError):
        create_app(tenants_root=tmp_path / "t", settings_file=tmp_path / "s.json")
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `auth.py` and wire into `app.py`; `/healthz` exempt.
- [ ] **Step 4: Run** `uv run pytest tests/console -v` → PASS (earlier tests still green; update `test_app.py` healthz call to set `CONSOLE_PASSWORD` env if needed).
- [ ] **Step 5: Commit** — `feat: single-password auth gate`.

### Task 6: Runner — start, completion, guards, config regeneration

**Files:**
- Create: `console/dltconfig.py`, `console/runner.py`, `tests/console/stub_pipeline.py`
- Test: `tests/console/test_dltconfig.py`, `tests/console/test_runner_start.py`

**Interfaces:**
- Consumes: `config` constants (Task 1), `appsettings.load_settings` (Task 1).
- Produces:
  - `dltconfig.regenerate_config(tenant_dir: Path, extracts_root: Path) -> None` — writes `<tenant_dir>/.dlt/config.toml` with `[destination.filesystem] bucket_url = "file://<extracts_root>/<slug>/data_extracts"` (slug = `tenant_dir.name`), `[data_writer] disable_compression = true`, `[runtime] request_max_attempts = 10, request_backoff_factor = 1.5, request_timeout = 120, request_max_retry_delay = 60`.
  - `runner.RunStatus` dataclass (`state: str, pid: int | None, started: str | None, ended: str | None, exit_code: int | None, reason: str | None`) with `to_dict()/from_dict()`; `runner.read_status(tenant_dir: Path) -> RunStatus` (missing/unparsable file → idle); `runner.write_status(tenant_dir, RunStatus) -> None`.
  - `runner.RunError(Exception)` with `.reason` in `{"already-running", "cap", "not-running"}`; `runner.start_run(*, tenants_root: Path, slug: str, repo_root: Path, venv_python: Path, extracts_root: Path, start_date: str | None = None, end_date: str | None = None, cap: int = 2, cmd: list[str] | None = None) -> RunStatus` — `cmd` defaults `[venv_python, repo_root / "ukg_extracts_pipeline.py"]`; `runner.log_tail(tenant_dir: Path, max_bytes: int = 8000) -> str`; module-level `runner.pid_alive(pid: int) -> bool`.
  - `runner.GRACE_SECONDS = 10`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/stub_pipeline.py
import os, sys, time
print("stub start", flush=True)
time.sleep(float(os.environ.get("STUB_SLEEP", "2")))
print("stub end", flush=True)
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
```

```python
# tests/console/test_dltconfig.py
from console.dltconfig import regenerate_config
def test_bucket_url_follows_extracts_root(tmp_path):
    regenerate_config(tmp_path, "/mnt/one")
    text1 = (tmp_path / ".dlt" / "config.toml").read_text()
    assert "file:///mnt/one/%s/data_extracts" % tmp_path.name in text1
    regenerate_config(tmp_path, "/mnt/two")
    text2 = (tmp_path / ".dlt" / "config.toml").read_text()
    assert "/mnt/two/" in text2 and "/mnt/one/" not in text2
```

```python
# tests/console/test_runner_start.py
import os, sys, time, pytest
from pathlib import Path
from console.runner import RunError, log_tail, read_status, start_run

STUB = Path(__file__).parent / "stub_pipeline.py"   # helper defined in this file

def start(tmp_tenant, **kw):
    return start_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
                     repo_root=Path("."), venv_python=Path(sys.executable),
                     extracts_root=tmp_path_extracts(tmp_tenant),
                     cmd=[sys.executable, str(STUB)], **kw)
```
(Implementer: put shared fixtures/helpers directly in the test file — `tmp_tenant` creates `tenants/<slug>/` via `registry.create_tenant`; `tmp_path_extracts` returns a tmp subdir; `wait_for_state(tenant_dir, state, timeout=15)` polls `read_status` every 0.25 s. Required assertions, names fixed):
- `test_start_reaches_done` — env `STUB_SLEEP=0.2`; after `start_run`, status `running` with int pid; `wait_for_state` → `done`, `exit_code == 0`; `log_tail` contains `"stub start"`.
- `test_dates_reach_env` — `start_run(..., start_date="2025-11-07", end_date="2025-12-07")`, env `STUB_SLEEP=0.2`; after done, `log_tail` contains `2025-11-07T00:00:00.000Z` and `2025-12-07T23:59:59.000Z`; stub prints `os.environ.get("START_DATE")`/`END_DATE`.
- `test_double_start_refused` — env `STUB_SLEEP=30`; first start ok; second raises `RunError` with `reason == "already-running"`; then cancel-kill cleanup: `os.killpg(os.getpgid(pid), 9)` (cancel task comes later).
- `test_cap_refused` — `cap=1`, two tenants, start first ok, second raises `RunError` `reason == "cap"`; cleanup as above.
- `test_failing_stub_marks_failed` — env `STUB_EXIT=3`, `STUB_SLEEP=0.2` → `failed`, `exit_code == 3`.

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `dltconfig.py` and `runner.py`. `start_run` algorithm (pin):
  1. `read_status`; if `state == "running"` → `RunError("already-running")`.
  2. Count other tenants (scan `tenants_root`) with `read_status(...).state == "running"`; `>= cap` → `RunError("cap")`.
  3. `regenerate_config(tenant_dir, extracts_root)`.
  4. Write status `{state: "running", pid: None, started: now_iso}`; truncate `run.log` at launch.
  5. env = `os.environ | {"DLT_HOME": str(tenant_dir), "PYTHONPATH": str(repo_root)}` + dates: start → `f"{d}T00:00:00.000Z"`, end → `f"{d}T23:59:59.000Z"`; defaults (end=today UTC, start=end−30d) applied when both omitted; a single omitted date takes pipeline defaults (omit env).
  6. `Popen(cmd, cwd=tenant_dir, env=env, stdout=open(log,"w"), stderr=STDOUT, start_new_session=True)`; module dict `RUNS: dict[str, RunHandle]` (`RunHandle(popen, cancelled=False)`); watcher daemon thread per run: `rc = popen.wait()`; final = `done` if rc == 0 else `failed`; write `{final, pid, started, ended, exit_code: rc}`; `RUNS.pop(slug)` (Task 7 changes this body; keep the seam).
  7. Write pid into status; return it.
- [ ] **Step 4: Run** `uv run pytest tests/console -v` → PASS.
- [ ] **Step 5: Commit** — `feat: run lifecycle (start, watcher, guards, per-run config)`.

### Task 7: Runner — cancel

**Files:**
- Modify: `console/runner.py` (watcher body + `cancel_run`)
- Test: `tests/console/test_runner_cancel.py`

**Interfaces:**
- Consumes: `start_run`, `RUNS`, `RunHandle` (Task 6).
- Produces: `runner.cancel_run(*, tenants_root: Path, slug: str) -> RunStatus` — refuses with `RunError("not-running")` unless effective state is `running`. With an in-memory handle: set `handle.cancelled = True`, `os.killpg(os.getpgid(pid), SIGTERM)`; the watcher's poll loop escalates. Orphan path (no handle, live pid from status): `killpg(SIGTERM)` immediately, then daemon thread: sleep `GRACE_SECONDS`, `killpg(SIGKILL)` (ignore `ProcessLookupError`), write `cancelled` with `ended`/`reason: "cancelled"`.
- Watcher poll-loop body (replaces plain `wait()`; pin):

```python
deadline = None
while True:
    rc = handle.popen.poll()
    if rc is not None:
        break
    if handle.cancelled:
        deadline = deadline or time.monotonic() + GRACE_SECONDS
        if time.monotonic() > deadline:
            os.killpg(os.getpgid(handle.popen.pid), signal.SIGKILL)
    time.sleep(0.25)
final = "cancelled" if handle.cancelled else ("done" if rc == 0 else "failed")
```

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_runner_cancel.py
# env STUB_SLEEP=60 so the stub outlives the test
def test_cancel_marks_cancelled_and_kills_child(tmp_tenant):
    st = start(...)                     # helper from Task 6's test module style
    wait_for_state(tmp_tenant, "running")
    cancel_run(tenants_root=..., slug=...)
    final = wait_for_state(tmp_tenant, "cancelled")
    assert not pid_alive(final.pid)     # pins Review Focus 2

def test_cancel_not_running_raises(tmp_tenant):
    with pytest.raises(RunError) as e:
        cancel_run(tenants_root=..., slug=...)
    assert e.value.reason == "not-running"
```

- [ ] **Step 2: Run** → FAIL (`cancel_run` missing).
- [ ] **Step 3: Implement** per Interfaces (convert Task 6's watcher to the poll loop).
- [ ] **Step 4: Run** full `tests/console` → PASS.
- [ ] **Step 5: Commit** — `feat: cancel in-flight runs (process-group, SIGTERM→SIGKILL)`.

### Task 8: Runner — restart-safe liveness

**Files:**
- Modify: `console/runner.py` (`effective_status`; guards in `start_run`/`cancel_run` switch from `read_status` to `effective_status`)
- Test: `tests/console/test_runner_liveness.py`

**Interfaces:**
- Produces: `runner.effective_status(tenant_dir: Path) -> RunStatus` — `read_status`; if `state == "running"`: `pid is None` or not `pid_alive(pid)` → persist and return `{state: "failed", reason: "app-restarted", ended: now, started/pid preserved}`; otherwise return as-is.

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_runner_liveness.py
import subprocess
from console.runner import (RunError, effective_status, start_run,
                            write_status)

def test_dead_pid_marked_app_restarted(tmp_tenant):
    write_status(tmp_tenant, fake_running(pid=99999999))
    st = effective_status(tmp_tenant)
    assert st.state == "failed" and st.reason == "app-restarted"
    assert read-back file persisted the same

def test_guard_counts_live_orphan(tmp_tenant):
    orphan = subprocess.Popen([sys.executable, str(STUB)] , env={"STUB_SLEEP": "60"})
    write_status(tmp_tenant, fake_running(pid=orphan.pid))
    with pytest.raises(RunError) as e:
        start_run(... same tenant ...)
    assert e.value.reason == "already-running"   # pins Review Focus 3/5
    orphan.kill(); orphan.wait()
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `effective_status`; switch both guards to it.
- [ ] **Step 4: Run** full suite → PASS.
- [ ] **Step 5: Commit** — `feat: restart-safe run status (pid liveness, app-restarted)`.

### Task 9: Routes and templates

**Files:**
- Create: `console/routes.py`, `console/templates/{tenants,new_tenant,tenant,settings}.html`
- Modify: `console/app.py` (register routes under auth)
- Test: `tests/console/test_routes_flow.py`

**Interfaces:**
- Consumes: everything above (`registry`, `secretsio.apply_settings_update`, `runner.{start_run,cancel_run,effective_status,log_tail}`, `appsettings`, `auth`).
- Produces routes (all auth-gated):
  - `GET /` — tenant list: slug, display name, effective state.
  - `GET/POST /tenants/new` — form fields `display_name, base_url, api_key, client_id, username, password`; POST → `create_tenant` + `apply_settings_update` → 302 to tenant page; `ValueError` → re-render with message.
  - `GET /tenants/{slug}` — settings form (each saved secret shows placeholder `saved — leave blank to keep`, inputs always empty; `UKG_BASE_URL` shown in plain text since non-secret), run form (date inputs `start_date`, `end_date`, defaults today-30d / today), status line, `run.log` tail in a `<pre>`, Cancel button only when state `running`, and `<meta http-equiv="refresh" content="5">` only when running. Unknown slug → 404.
  - `POST /tenants/{slug}/settings` — display name + `apply_settings_update`; 302 back.
  - `POST /tenants/{slug}/run` — `start_run`; `RunError` → 302 back with `?error=<reason>`; page shows it.
  - `POST /tenants/{slug}/cancel` — `cancel_run`; 302 back.
  - `GET/POST /settings` — `extracts_root` (text), `concurrency_cap` (int); POST → `save_settings` → 302.
- Error surfacing via `?error=` query param rendered on the page (no flash infrastructure).

- [ ] **Step 1: Write the failing tests** — one flow test + the secret-leak pin + error surfacing:

```python
# tests/console/test_routes_flow.py  (client fixture: auth'd, tmp roots,
# start_run patched? NO — real runner with STUB cmd is injected by
# monkeypatching runner default cmd via app.state? Simplest: set env
# STUB_SLEEP small and monkeypatch console.runner.PIPELINE_DEFAULT to the
# stub — pin: runner exposes module constant DEFAULT_CMD used by start_run
# when cmd is None; tests monkeypatch it.)
def test_create_edit_run_flow(client):
    login; POST /tenants/new (all fields, api_key="SEKRIT-KEY")
    follow → GET /tenants/retail-department: 200, contains
      "saved — leave blank to keep", NOT "SEKRIT-KEY"
    POST /tenants/retail-department/settings (password blank → keeps)
    POST /tenants/retail-department/run (dates default) → running
    (STUB_SLEEP=0.2) → wait → page shows "done"
    POST /tenants/retail-department/cancel after re-starting long stub → cancelled

def test_responses_never_contain_secrets(client):
    ... after saving api_key="SEKRIT-KEY", username="SEKRIT-USER",
    GET /, /tenants/new, /tenants/<slug>, /settings
    assert "SEKRIT-" not in every response body   # pins Review Focus 1

def test_double_run_error_surfaced(client):
    long stub running; POST run again → redirect has error=already-running;
    page renders it
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** routes + templates. Note for the flow test: `runner.start_run` gains module constant `DEFAULT_CMD` (Task 6 seam formalized) so tests can monkeypatch `runner.DEFAULT_CMD` to the stub.
- [ ] **Step 4: Run** full suite → PASS.
- [ ] **Step 5: Commit** — `feat: console UI (tenants, run, cancel, settings, status)`.

### Task 10: Entry point, README, manual smoke

**Files:**
- Create: `console/__main__.py`
- Modify: `README.md` (add "Extracts console" section)
- Test: `tests/console/test_main.py` (trivial: module imports, `build_server()` returns uvicorn `Server` bound to 127.0.0.1)

**Interfaces:**
- Produces: `python -m console` → uvicorn serving `create_app()` on `CONSOLE_HOST` (default `127.0.0.1`) / `CONSOLE_PORT` (default `8000`).

- [ ] **Step 1: Write failing test** — `from console.__main__ import build_server; s = build_server(); assert s.config.host == "127.0.0.1"`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `__main__.py` (`build_server()` + `if __name__ == "__main__": build_server().run()`).
- [ ] **Step 4: Run** full suite → PASS.
- [ ] **Step 5: README section** — password setup (`CONSOLE_PASSWORD` or `console/.password`), start command, extracts-root setting and why (drive drift), where each tenant's files live, how runs/cancel behave, and the "no delete / no history" model.
- [ ] **Step 6: Manual smoke** — with `CONSOLE_PASSWORD=smoke uv run python -m console`: log in, create a tenant with dummy values, confirm the page renders saved-state placeholders and the extracts root is honored in `settings.json`. Stop the server.
- [ ] **Step 7: Commit** — `feat: console entry point and README`.

---

## Self-Review Notes

- Spec coverage: settings create/edit (T3, T4, T9), no delete (T3 has no delete; non-goal restated), run + window (T6, T9), cancel (T7, T9), configurable extracts root (T1 store, T6 regeneration, T9 page), isolation incl. `DLT_HOME` (T6), single password (T5), status + transient log, no history (T6/T8), restart safety (T8), `UKG_BASE_URL` pipeline change (T2), localhost bind + entry (T10). Coverage complete.
- Seam check: `DEFAULT_CMD` appears in Task 6 (implementation note) and Task 9 (monkeypatch) — Task 6's step 3 mentions `cmd` param; the plan pins the constant name in Task 9's note. No signature mismatches found; `RunError.reason` strings identical across tasks.
- Proportion: plan is ~1.5× spec length — acceptable for 10 tasks; bodies appear only where the algorithm is genuinely unspecified (watcher loop, start_run steps).
