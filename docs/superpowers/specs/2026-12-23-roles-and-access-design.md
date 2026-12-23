# Roles & access control — design (2026-12-23)

## Intent

The console currently has one privilege level: any signed-in Clerk user can do
everything to every tenant. The business needs two roles — **admin** (global)
and **user** (assigned to exactly one tenant) — so client users can be given
access to their own tenant's pipeline without seeing or touching anyone else's,
while the operator keeps global control. Clerk remains purely the identity
provider; authorization is console-owned.

## Permission matrix (as decided with the partner)

| Capability | Admin | User |
|---|---|---|
| List tenants | all | assigned tenant only |
| View tenant page, files, data, viewer, reconciliation | all tenants | assigned tenant |
| Run / cancel extraction | all tenants | assigned tenant |
| Zip (compress), SFTP push, row counts, reconciliation trigger | all tenants | assigned tenant |
| Edit tenant settings — **including UKG and SFTP credentials** | all tenants | assigned tenant |
| Create tenants | yes | no |
| Global settings (`/settings`: extracts root, concurrency, SMTP) | yes | no |
| Metrics dashboard | any tenant | own tenant (forced) |
| Manage role assignments (new Access section) | yes | no |

Notes: the credential inclusion is deliberate — client users rotate their own
UKG/SFTP credentials. Tenant deletion does not exist today; if added later it
is admin-only. Everyone not listed below the bootstrap sees 401 (signed out)
or 404 (tenant-scoped routes masquerade as "missing tenant" so slugs are not
enumerable).

## Goals

- Backend is authoritative: every gated route checks the role server-side; the
  SPA only hides what the backend already refuses.
- Both prod instances behave identically with one env var + one persisted file.
- A signed-in user with no assignment can reach nothing beyond their profile.
- First-admin bootstrap that cannot leave the operator locked out.

## Non-goals / anti-goals

- No fine-grained per-action permissions beyond the matrix; no multi-tenant
  users; no Clerk Organizations (see Approaches); no audit log (future work).
- Anti-goal: users discovering other tenants' slugs or data via error
  differences (hence 404-masquerade); anti-goal: a deploy that locks the
  operator out (hence env bootstrap).

## Approaches considered

- **A. Local role map (chosen)** — a console-owned `roles.json` maps Clerk
  user IDs to `admin` or to a single tenant slug. Backend checks it per
  request (user ID already resolved by `auth.require_auth`). Assignment UI
  lives in the console; admins find people via the Clerk Backend API (secret
  key already held server-side). Tradeoff: assignments are console state to
  manage, and removing a user in Clerk leaves a dead entry (harmless — the
  session still verifies, but resolve() must handle unknown-to-Clerk ids).
- **B. Clerk Organizations** — org-per-tenant with `org:admin`/`org:member`
  claims riding the session. Rejected: tenants born in two places with a sync
  step, SPA must manage "active organization" context, and Clerk has no
  global-admin concept so an admin list is needed anyway.

## Storage

`roles.json` at `CONSOLE_DIR / "roles.json"` (same tier as `settings.json`;
atomic write, 0600). Not a secrets file — contains Clerk user IDs and slugs:

```json
{ "admins": ["user_<id>"], "assignments": { "user_<id>": "<tenant-slug>" } }
```

- Admin status: a user id in `admins`. Admin supersedes any assignment entry.
- Assignment: `assignments[user_id] = slug` (one tenant per user).
- **Persistence requires a compose bind mount** (`./console/roles.json:/app/console/roles.json`
  in dev; Persistent Storage path in Coolify for both instances) — same class
  of step as `settings.json`. Rejected alternative: storing inside
  `tenants_root` (already persisted) because the registry scans that
  directory.

Bootstrap: `ADMIN_USER_IDS` env var (comma-separated). **The env list stays
authoritative for its own ids and is never persisted**: effective admins =
`roles.json.admins` ∪ `ADMIN_USER_IDS`, computed at resolve time. Removing an
id from the Coolify env revokes that admin on the next deploy; the Access UI
shows env-seeded admins as read-only ("managed by ADMIN_USER_IDS"), and
removal from the UI is only offered for doc-seeded admins. The last-admin
lockout guard counts the union, so neither source can silently drop the final
admin. Until the union is empty-no-more, admin-only routes return 403 for
non-admins — fail closed, documented operator step. *(Builder-check call:
env-as-authoritative chosen over seed-once-persist, which would resurrect
UI-removed admins on every restart.)*

## Backend

New module `console/roles.py` (mirrors `appsettings.py` patterns):
- `load(path) / save(doc)` (atomic); the path comes from `config.ROLES_FILE`
  (overridable via the `ROLES_FILE` env var — the compose files point it into
  the roles-data named volume) and travels on `app.state.roles_file`.
- `seed_from_env(doc)` — union `ADMIN_USER_IDS`.
- `resolve(doc, user_id) -> "admin" | TenantRole(slug) | None`.

`auth.require_auth` already sets `request.state.user_id`; new FastAPI
dependencies (in `roles.py`, next to the existing gate style):
- `require_admin` — 403 `{"error": "admin role required"}` unless admin.
- `guard_tenant(slug)` dependency factory — admin passes; user passes only
  when `slug` equals their assignment; everyone else gets the same 404 the
  missing-tenant path returns.

Route gating (api.py):
- `POST /api/tenants`, `GET|POST /api/settings`, all new `/api/access*` →
  `require_admin`.
- All 14 tenant-scoped routes (`/tenants/{slug}`... incl. files, viewer,
  downloads, run, cancel, settings, compress, sftp, rowcounts, reconciliation)
  → `guard_tenant(slug)`.
- `GET /api/tenants` — no dependency; handler filters the list to the
  assignment for users.
- New `GET /api/me` — any authenticated user → `{"role": "admin"}`
  or `{"role": "user", "tenant": "<slug>"}`; unassigned user →
  `{"role": "none"}` (SPA shows a "no access" state).

New admin endpoints (all `require_admin`):
- `GET /api/access` — current admins + assignments + known Clerk users
  (`id`, `email`, `name`) via Clerk Backend API `list_users` for the
  assignment picker. **Degrades gracefully:** admins and assignments always
  return (revocation works during a Clerk incident); when the Backend API
  fails, `users` comes back empty with a `clerk_error` field instead of a
  failed request. *(Builder-check call.)*
- `POST /api/access/admins` — `{user_id, add: bool}`.
- `POST /api/access/assignments` — `{user_id, tenant_slug | null}` (null
  unassigns). Validations: slug must exist; removing the last admin via
  `add: false` is refused (lockout guard). **Writes never validate user_ids
  against Clerk** — availability-independent, allows pre-provisioning, and a
  typo'd id is inert (resolves to no role); the picker prevents typos in the
  normal flow. *(Builder-check call.)*

Metrics `_ClerkGate` (mounted ASGI app, bypasses dependencies — extend it):
after the existing Clerk verification, resolve the role. Admin: unchanged.
User: if `?tenant=` is missing or foreign, 302 to `/metrics/?tenant=<their
slug>`. Role `none`: existing 401 JSON.

## SPA (frontend/src)

- Fetch `/api/me` at app root; hold role in a small context.
- Hide for users: "New tenant" (route + buttons), global Settings nav/route,
  metrics link rewritten to their tenant's dashboard. Admin sees all.
- Tenants page: renders whatever the (filtered) API returns; users land on
  their tenant.
- Settings page: gains the **Access** section (admins): lists admins and
  assignments; add-by-email search (calls `/api/access/users?q=`), role
  pickers, remove buttons; lockout guard surfaced as a disabled control.

## Constraints

- Tests first (TDD): role resolution incl. admin-supersedes + bootstrap seed;
  create/settings/access admin-only; one tenant-scoped route per verb class
  user-allowed + other-tenant-404; list filtering; `/api/me` shapes; metrics
  gate redirect/force; last-admin lockout guard. Suite must stay green
  (currently 297).
- Errors stay JSON `{"error": ...}`; no new exceptions to the SPA contract.
- Never log Clerk ids in a way that leaks tenant assignment into shared logs
  is acceptable (ids are not secrets) — but never log credentials (unchanged).
- `docs/` commits need `-f`; commit trailer per repo convention.

## Partner decisions

- Approach A over Clerk Organizations (explicit).
- Users may edit tenant settings including credentials (explicit, matrix).
- Metrics: users get their own tenant, admins any (explicit correction).
- Bootstrap via `ADMIN_USER_IDS` in Coolify (no objection raised).
- **Roles are per-instance** (explicit): archiving and datarescue each hold
  their own `roles.json`, their own `ADMIN_USER_IDS`, and their own
  assignments. A Clerk account with a role on one instance has none on the
  other until granted there too; both instances share the Clerk application,
  so both Access pickers list the same Clerk users.

## Left to builder

- Exact dependency wiring style in api.py (decorator dependencies vs in-handler
  helper) — follow repo patterns.
- Clerk Backend API call shape for user search (SDK version in lockfile).
- SPA context pattern and Access-section component layout.
- Whether the 302 in the metrics gate or an in-scope query rewrite is cleaner
  for the marimo notebook (either acceptable; tests decide).

## Operator checklist (per instance — archiving AND datarescue, independently)

1. Set `ADMIN_USER_IDS=<your Clerk user id>` in the Coolify env for the
   deployment. This is authoritative for its ids: removing an id there
   revokes that admin on the next deploy.
2. Roles storage is already wired in the compose files: `ROLES_FILE=/data/roles.json`
   with a named `roles-data` volume, which survives redeploys (Coolify recreates
   the deploy directory, so a bind like `./console/roles.json` would be wiped)
   and is scoped per app, keeping the two instances' role stores independent.
   No Coolify Persistent Storage step needed for roles.
3. Sign in → Settings → Access: search yourself by email to confirm admin,
   then assign tenant users (role: assign to their tenant).
4. Spot-check the matrix with two browser profiles: an admin sees
   Settings/New tenant and every tenant; a tenant user sees only their
   tenant, gets their own metrics dashboard, and cannot create tenants.
