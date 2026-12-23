# Roles & Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two console roles — admin (global) and user (one assigned tenant) — enforced server-side on every route, with an in-console Access UI and a per-tenant metrics gate.

**Architecture:** A console-owned `roles.json` maps Clerk user IDs to admin or one tenant slug; effective admins = file ∪ `ADMIN_USER_IDS` env (env authoritative for its ids, never persisted). New FastAPI dependencies (`require_admin`, `guard_tenant`) gate routes next to the existing `require_auth`; the metrics `_ClerkGate` resolves roles at the ASGI layer. The SPA fetches `/api/me` and hides what the backend already refuses.

**Tech Stack:** FastAPI dependency injection, `clerk_backend_api` SDK (`auth.clerk_sdk()`), pytest + TestClient monkeypatching `auth._authenticate`, React context.

**Spec:** `docs/superpowers/specs/2026-12-23-roles-and-access-design.md`

## Global Constraints

- Suite green after every task (currently 297); tests first per TDD.
- Commit trailer `Co-Authored-By: Claude Code <noreply@anthropic.com>`; `git add -f docs/...`.
- `roles.json` holds user IDs and slugs only — never credentials; 0600 on write.
- NEVER edit `console/clerk.env` (secrets file): dev `ADMIN_USER_IDS` is an operator step, documented only.
- Tenant-probe responses masquerade: unauthorized == missing tenant (same status + body shape as `_tenant_or_404`'s 404).
- Errors stay JSON `{"error": ...}` with 4xx; 409 for refused state transitions.

## Review Focus

- Env revocation: an ID dropped from `ADMIN_USER_IDS` loses admin on next boot with no doc edit — pinned by `test_env_admins_authoritative` (Task 1).
- Admin supersedes assignment: an ID in both `admins` and `assignments` acts as admin everywhere, list unfiltered — pinned by `test_admin_supersedes_assignment` (Task 2).
- 404 masquerade fidelity: an assigned-to-other-tenant probe of a real slug returns byte-identical status and body to a nonexistent slug — pinned by `test_other_tenant_indistinguishable_from_missing` (Task 2).
- Last-admin lockout counts the union: removing the last file-admin succeeds while an env admin exists; removing the final admin overall is refused 409 — pinned by `test_last_admin_guard_counts_union` (Task 3).
- Metrics gate force: a user requesting a foreign `?tenant=` is 302'd to their own slug, path preserved — pinned by `test_gate_forces_user_tenant` (Task 4).

---

### Task 1: `console/roles.py` — storage, resolution, env authority

**Files:**
- Create: `console/roles.py`
- Modify: `console/config.py` (add `ROLES_FILE = CONSOLE_DIR / "roles.json"` after `OG_IMAGES_DIR`)
- Modify: `console/app.py` (`create_app` gains `roles_file: Path | None = None`; sets `app.state.roles_file = roles_file if roles_file is not None else config.ROLES_FILE`)
- Test: `tests/console/test_roles.py`

**Interfaces:**
- Produces (all later tasks):
  - `env_admins() -> list[str]` — parsed `ADMIN_USER_IDS` (comma-split, stripped, empties dropped).
  - `load(path: Path) -> dict` — `{"admins": list[str], "assignments": dict[str, str]}`; defaults on missing/unparsable.
  - `save(path: Path, doc: dict) -> None` — 0600 via `os.open` + `fchmod` (mirror `appsettings.save_smtp_password`), sorted keys, trailing newline.
  - `effective_admins(doc: dict) -> set[str]` — `set(doc["admins"]) | set(env_admins())`.
  - `resolve(doc: dict, user_id: str | None) -> "admin" | ("user", str) | None` — admin check first (env ∪ file), then `assignments.get(user_id)`.

- [ ] **Step 1: Write the failing tests** (`tests/console/test_roles.py`)

```python
"""roles.json storage + role resolution; env stays authoritative for its ids."""

import json

import pytest

from console import roles


def write_doc(path, admins=(), assignments=None):
    doc = {"admins": list(admins), "assignments": assignments or {}}
    roles.save(path, doc)
    return doc


def test_load_defaults_on_missing(tmp_path):
    assert roles.load(tmp_path / "nope.json") == {"admins": [], "assignments": {}}

def test_save_roundtrip_is_0600(tmp_path):
    p = tmp_path / "roles.json"
    write_doc(p, admins=["u1"], assignments={"u2": "acme"})
    assert json.loads(p.read_text())["assignments"] == {"u2": "acme"}
    assert (p.stat().st_mode & 0o777) == 0o600

def test_env_admins_parsed(monkeypatch):
    monkeypatch.setenv("ADMIN_USER_IDS", "u1, u2 ,,")
    assert roles.env_admins() == ["u1", "u2"]

def test_env_admins_authoritative(monkeypatch):
    # Never persisted: present only while the env lists them.
    monkeypatch.setenv("ADMIN_USER_IDS", "env-admin")
    doc = {"admins": [], "assignments": {}}
    assert roles.resolve(doc, "env-admin") == "admin"
    monkeypatch.delenv("ADMIN_USER_IDS")
    assert roles.resolve(doc, "env-admin") is None

def test_resolve_precedence(monkeypatch):
    monkeypatch.delenv("ADMIN_USER_IDS", raising=False)
    doc = {"admins": ["a1"], "assignments": {"u1": "acme", "a1": "other"}}
    assert roles.resolve(doc, "a1") == "admin"          # admin supersedes assignment
    assert roles.resolve(doc, "u1") == ("user", "acme")
    assert roles.resolve(doc, "nobody") is None
    assert roles.resolve(doc, None) is None
```

- [ ] **Step 2: Run to verify fail** — `uv run pytest tests/console/test_roles.py -q` → FAIL (`module 'console' has no attribute 'roles'`)

- [ ] **Step 3: Implement** `console/roles.py` with the exact signatures above (docstring cites the spec; env never written by `save`).

- [ ] **Step 4: Run to verify pass** — `uv run pytest tests/console/test_roles.py -q` → PASS.

- [ ] **Step 5: Wire `config.ROLES_FILE` + `app.state.roles_file`** — tiny test added to the same file: `create_app(roles_file=tmp_path/"r.json")` sets `app.state.roles_file`; default is `config.ROLES_FILE`. Then commit:

```bash
git add console/roles.py console/config.py console/app.py tests/console/test_roles.py
git commit -m "feat: role store and resolution with env-authoritative admins

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: Route gating — `require_admin`, `guard_tenant`, list filter, `/api/me`

**Files:**
- Modify: `console/roles.py` (add the two dependencies)
- Modify: `console/api.py` (route dependencies, `tenants_list` filter, `GET /api/me`)
- Test: `tests/console/test_api_access.py`

**Interfaces:**
- Consumes: Task 1 signatures; `auth.require_auth` sets `request.state.user_id`; `request.app.state.roles_file`; api.py's `_tenant_or_404` 404 shape (`HTTPException(status_code=404)`).
- Produces:
  - `roles.require_admin(request) -> None` — 403 `{"error": "admin role required"}` unless `resolve(...) == "admin"`.
  - `roles.guard_tenant(request, slug: str) -> None` — admin passes; `("user", slug)` passes; else `HTTPException(404)` (identical to missing tenant).
  - `GET /api/me` → `{"role": "admin"}` | `{"role": "user", "tenant": "<slug>"}` | `{"role": "none"}`.

- [ ] **Step 1: Write failing tests** (`tests/console/test_api_access.py`). Fixture pattern per `test_api_files.py`, but NO `require_auth` override — sign users in via a seam:

```python
def _sign_in_as(monkeypatch, user_id):
    class _State:
        is_signed_in = True
        payload = {"sub": user_id} if user_id else {}
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
```

Tests to write (each seeds a tmp `roles.json` via `app.state.roles_file` path): create-tenant admin-only (user → 403, admin → 201); `GET|POST /api/settings` admin-only; `/api/me` all three shapes; assigned user runs/gets their tenant (200), unassigned and other-tenant probes 404; `test_other_tenant_indistinguishable_from_missing` (assert status AND `r.json()` equal for foreign-real vs nonexistent slug); `tenants_list` filtered for user (only their slug), unfiltered for admin; `test_admin_supersedes_assignment` (id in both → `/api/me` admin + list unfiltered).

- [ ] **Step 2: Run to verify fail** — gated routes currently ignore roles → the 403/404/filter tests FAIL.

- [ ] **Step 3: Implement** — dependencies in `roles.py` (docstring: masquerade rationale); api.py: add `dependencies=[Depends(roles.require_admin)]` to `POST /tenants`, `GET /settings`, `POST /settings`; `Depends(roles.guard_tenant)` to the 14 tenant-scoped routes (`/tenants/{slug}`, `/rowcounts`, `/reconciliation`, `/sftp`, `/sftp/upload`, `/run`, `/cancel`, `/settings`, `/files`, `/compress`, `/compressed/delete`, `/files/download`, `/files/view-meta`, `/files/data`); `tenants_list` filters by `resolve` when role is user; new `GET /api/me` (no extra dependency).

- [ ] **Step 4: Run to verify pass** — file tests + full suite green.

- [ ] **Step 5: Commit**

```bash
git add console/roles.py console/api.py tests/console/test_api_access.py
git commit -m "feat: server-side role gating on every console route

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: `/api/access` — assignment management + Clerk picker

**Files:**
- Modify: `console/api.py` (3 routes + pydantic bodies), `console/roles.py` (`guard` helpers if needed)
- Test: `tests/console/test_api_access.py` (extend)

**Interfaces:**
- Produces:
  - `GET /api/access` → `{"admins": [{"user_id", "source": "env"|"file"}], "assignments": [{"user_id", "tenant_slug"}], "users": [{"id", "email", "name"}], "clerk_error": str | None}`. `users` via `auth.clerk_sdk().users.list(...)`; on ANY exception: `users=[]`, `clerk_error=str(exc)` — admins/assignments always return.
  - `POST /api/access/admins` body `{user_id: str, add: bool}` → 200 `{"ok": true}`; `add: false` refused with **409** `{"error": "cannot remove the last admin"}` when the removal would empty `effective_admins`. Writes mutate ONLY the file doc (env ids untouched).
  - `POST /api/access/assignments` body `{user_id: str, tenant_slug: str | None}` → 200 `{"ok": true}`; unknown slug → 404 (missing-tenant shape).
  - Tests monkeypatch `auth.clerk_sdk` with a stub exposing `.users.list` — Clerk is never called for writes.

- [ ] **Step 1: Failing tests** — picker degradation (`clerk_error` set, admins still returned), env-admin shown with `source: "env"` and excluded from removable list logic, add/remove admin roundtrip, `test_last_admin_guard_counts_union` (env admin present → removing last file-admin 200; no env admin → 409), assignment set/unset + unknown slug 404, all endpoints 403 for non-admin users.
- [ ] **Step 2: Verify fail** — routes don't exist (404) → FAIL.
- [ ] **Step 3: Implement** the three routes (`require_admin` dependency) + a module-level `_clerk_users(q: str)` helper wrapping the SDK call in try/except.
- [ ] **Step 4: Verify pass** — extended file + full suite.
- [ ] **Step 5: Commit**

```bash
git add console/api.py tests/console/test_api_access.py
git commit -m "feat: /api/access — role assignment management with Clerk picker

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: Metrics `_ClerkGate` — per-tenant force

**Files:**
- Modify: `console/app.py` (`_ClerkGate.__call__` after the auth-pass branch)
- Test: `tests/console/test_metrics_gate.py`

**Interfaces:**
- Consumes: `roles.resolve` + `roles_file` from `scope["app"].state.roles_file` (fallback to `config.ROLES_FILE` when absent); user id from the verified `state.payload`.
- Produces: admin → unchanged; `("user", slug)` → if query `tenant` missing/foreign, 302 to the same path with `tenant=<their slug>` (relative Location, matching nginx's `absolute_redirect off` world); `"none"`/None-role → existing 401 JSON.

- [ ] **Step 1: Failing tests** — mount `_ClerkGate` over a recording dummy ASGI app on a tiny FastAPI app with `state.roles_file` in tmp; monkeypatch `auth._authenticate` (same `_State` seam) and run via TestClient: admin + any `?tenant=` → passes through (dummy records scope, no redirect); user + own tenant → passes; user + foreign tenant → 302 with own slug in query; user + no param → 302 with own slug; unassigned user → 401 JSON.
- [ ] **Step 2: Verify fail** — gate currently passes any authenticated user → the redirect/401 tests FAIL.
- [ ] **Step 3: Implement** in `_ClerkGate.__call__` (role block after the signed-in branch; build the redirect from `scope["path"]` + `urllib.parse`).
- [ ] **Step 4: Verify pass** — new file + full suite.
- [ ] **Step 5: Commit**

```bash
git add console/app.py tests/console/test_metrics_gate.py
git commit -m "feat: metrics gate scopes users to their tenant's dashboard

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: SPA — role context, hidden surfaces, Access section

**Files:**
- Modify: `frontend/src/App.jsx`, `frontend/src/main.jsx` (or a new `frontend/src/roles.jsx` context), `frontend/src/pages/Tenants.jsx`, `frontend/src/pages/Settings.jsx`, `frontend/src/api.js` (add `fetchMe`/`fetchAccess` helpers matching existing `apiFetch` style)
- Test: none (SPA is built + verified through the dev stack, per repo convention)

**Interfaces:**
- Consumes: `GET /api/me`, `GET /api/access`, `POST /api/access/*` (Tasks 2–3).
- Produces: role context `{role, tenant}` available app-wide.

- [ ] **Step 1: Role context** — fetch `/api/me` once on mount beside the existing auth flow; `role === "user"` → metrics links point at `/metrics/?tenant=<slug>`; "New tenant" route + buttons and `/settings` nav/route render a "requires admin" panel instead; `role === "none"` → a "no access was assigned" full-page state with sign-out.
- [ ] **Step 2: Access section in Settings** (admins only reach the page): sections "Admins" (rows show user id, source chip env/file, remove button disabled for env rows) and "Tenant access" (rows user → tenant with unassign); add-user control with the email search (debounced `/api/access/users?q=`), role choice, tenant dropdown for the user role; 409 "cannot remove the last admin" surfaces as the row's inline error (apiFetch pattern).
- [ ] **Step 3: Build + verify through the dev stack**

```bash
podman compose -f dev-compose.yaml up -d --build frontend backend
# unauthenticated gates unchanged (401 JSON):
curl -s http://127.0.0.1:8080/api/me | head -c 80
# signed-in behavior needs a real Clerk session in the browser:
echo "operator step: open http://localhost:8080 signed in, confirm hidden surfaces + Access section"
```

Expected: build succeeds; `/api/me` answers 401 unauthenticated; visual check in browser for the three role states.

- [ ] **Step 4: Commit**

```bash
git add frontend/src
git commit -m "feat: SPA role gating and admin Access section

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: Deployment wiring + operator docs

**Files:**
- Modify: `dev-compose.yaml` (commented `roles.json` bind mount + pre-create note, mirroring the settings.json comment), `docs/superpowers/specs/2026-12-23-roles-and-access-design.md` (operator checklist appended)
- Test: none (config/docs)

- [ ] **Step 1: dev-compose.yaml** — commented lines under the settings mount: `- # - ./console/roles.json:/app/console/roles.json` plus the same "pre-create BEFORE first up (a missing path becomes a directory and the backend crashes at boot)" note; mention exporting `ADMIN_USER_IDS` (or adding to clerk.env) as the dev bootstrap.
- [ ] **Step 2: Operator checklist appended to the spec** — per instance (archiving AND datarescue, independently): Coolify env `ADMIN_USER_IDS=<operator's Clerk user id>`; Coolify Persistent Storage for `/app/console/roles.json` (or rely on console-dir mount if present); first-boot creates+seeds the file; grant further admins in the Access UI.
- [ ] **Step 3: Verify stack still boots + suite green**; commit:

```bash
git add dev-compose.yaml docs
git add -f docs/superpowers/specs/2026-12-23-roles-and-access-design.md
git commit -m "docs: roles deployment wiring for both instances

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Post-completion (operator, not code)

1. Set `ADMIN_USER_IDS` in Coolify on BOTH instances (independent, per partner decision).
2. Add Persistent Storage for `roles.json` on both (survives redeploys).
3. Sign in → Settings → Access: assign tenant users by email.
4. Spot-check matrix with two browser profiles (admin vs tenant user).
