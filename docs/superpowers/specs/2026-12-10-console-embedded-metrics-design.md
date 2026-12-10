# Embedded metrics dashboard (marimo in the console) — short design

**Date:** 2026-12-10
**Status:** approved (user picked both recommendations in chat)

## Intent

The metrics dashboard (`metrics_dashboard.py`, a marimo notebook) becomes part of the console:
each tenant page links to a live, interactive dashboard reading that tenant's metrics DB —
one server, one deploy, console auth in front.

## Decisions

- **Live mount, not a static export** — the Refresh button is the point (the user rejected
  log-tail/frozen-surface patterns). `marimo.create_asgi_app()` (0.26.1, verified installed)
  is mounted at **`/metrics`**; the tenant is selected by query param `?tenant=<slug>`, and
  each tenant page links to `/metrics?tenant=<slug>`.
- **Auth gate for the mount.** FastAPI app-level dependencies do not apply to mounted ASGI
  sub-apps (the same class of hole as the schema routes). A small ASGI wrapper checks the
  session for **both** scopes: HTTP via `scope["session"]` (populated by the app-level
  `SessionMiddleware`), websocket by validating the signed session cookie manually
  (`itsdangerous` unsign with `auth.session_secret`), since Starlette's session middleware
  passes non-HTTP scopes through untouched. Unauthenticated HTTP → `302 /login`;
  unauthenticated websocket → close before accept.
- **DB resolution is a console function, not notebook logic.** New
  `console/metricsdb.py::resolve_metrics_db(slug) -> str`: valid existing-slug-shaped slug →
  `console/tenants/<slug>/pipeline_metrics.sqlite`; anything else (missing/invalid/absent
  slug) → the legacy working-dir `pipeline_metrics.sqlite` (keeps the notebook's standalone
  host use working). The notebook imports it and additionally shows a friendly
  "no metrics yet" note when the resolved file doesn't exist (`mode=ro` connect on a missing
  file would otherwise error the cell).
- **Container paths just work:** the server cwd is `/app`, tenant DBs live under the mounted
  `/app/console/tenants`, and the path stays relative.

## Non-goals

- No cross-tenant/global view (opted against for now).
- No changes to how metrics rows are written.
- No marimo asset/token auth — the console session is the only gate.

## Verification

- TDD: auth-gate tests (unauthenticated HTTP → 302; helper unit tests) RED→GREEN; full suite.
- Live: rebuild the podman image, run with state mounts, log in, load
  `/metrics?tenant=testtenant` (HTTP 200 + marimo shell), and verify an unauthenticated
  websocket upgrade is refused while an authenticated one passes.
