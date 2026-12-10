# Console in Docker — short design

**Date:** 2026-12-10
**Status:** approved (user approved the sketched approach in chat: "do it")

## Intent

Run the extracts console as a container so it can move between machines with the repo, without
installing uv/Python on the host.

## Decisions

- **Bind host:** `CONSOLE_HOST=0.0.0.0` inside the container (required for published ports);
  the security boundary is the host-side publish — compose uses `127.0.0.1:8000:8000` so the
  console stays host-local unless the operator deliberately widens it.
- **Auth stays mandatory:** the image boots only with `CONSOLE_PASSWORD` (env) or a mounted
  `console/.password`. No default password anywhere.
- **Docs endpoints hardened:** `openapi_url/docs_url/redoc_url = None` — FastAPI mounts these
  outside the auth dependency, which is acceptable on localhost but not on a container
  interface. TDD'd: `/openapi.json` and `/docs` must 404.
- **State is bind-mounted, code is baked.** Host dirs mount at the *same* container paths the
  app already uses (repo at `/app`; defaults are repo-relative):
  `./console/tenants` → `/app/console/tenants` (tenant state, secrets, run logs, metrics DBs),
  `./console/extracts` → `/app/console/extracts` (default extracts root),
  `./console/settings.json` → `/app/console/settings.json` when it exists.
  No absolute-path rewriting needed: per-tenant `bucket_url` is regenerated from
  `extracts_root` at every run start, and everything else is repo-relative.
- **Base image:** `python:3.14-slim` (matches the lock/dev env), uv pinned
  (`ghcr.io/astral-sh/uv:0.12.6`, same minor as the host's 0.12.6), `uv sync --frozen --no-dev`.
- **Graceful-ish stop:** `stop_grace_period: 30m` + `init: true`. Docker stop still cannot
  gracefully stop the detached pipeline process group — the console's own Cancel button remains
  the right way to stop a run (docker stop mid-run = the documented truncation risk).

## Non-goals

- No multi-tenant TLS/reverse-proxy story (operator's side).
- No image publish pipeline; built locally.
- No change to run semantics (cancel, watcher, restart-safety).

## Verification

- Hardening: pytest RED→GREEN, full suite.
- Image: `podman build` (docker unavailable on this machine; podman 6.2.0 present), then a
  smoke run: `/healthz` 200 `{"ok":true}`, `/docs` 404, `/` 302→`/login` unauthenticated.
  Compose file validated by config render; full compose run left to the operator (rootless
  podman + external compose provider).
- **Post-operator-test fix (same day):** the first real `compose up` 500'd on every page —
  SELinux (Enforcing) denies the plain bind mounts of `user_home_t` dirs; the smoke test
  missed it because it mounted nothing. Fix: `:Z` relabel flags on the state volumes,
  verified with a mounted throwaway run (authenticated tenant list renders).
