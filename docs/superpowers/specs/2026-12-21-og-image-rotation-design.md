# OG image rotation — short design (2026-12-21)

## Intent

Every link to a console instance (archiving.sisaacson.io, datarescue.sisaacson.io)
shared on social media or iMessage shows a Techne Path "Data Mainlines" preview
card. The preview image rotates through three brand creatives, once a day by
default, so each day's shares carry a different ad.

## Goals

- `og:image` present on every console URL (the SPA serves one app shell for all
  paths, so one tag set covers the site).
- Deterministic rotation: everyone sharing on a given day sees the same image;
  steps to the next creative at the interval boundary and wraps.
- Interval configurable via `OG_ROTATE_HOURS` (default 24).
- Creative hosted on technepath.com (`OG_IMAGE_URLS` env, comma-separated,
  rotation order): replacing the files there updates previews with no console
  deploy. Public URLs, not secrets.
- Zero-config deployments still render a preview: three fallback PNGs baked
  into the backend image (`console/og/`, ~100KB committed).

## Non-goals

- Per-tenant or per-page og data (single app-shell tag set).
- Controlling platform preview caches (Twitter/Facebook cache for days to
  weeks; rotation shows on fresh shares and recrawls, not cached links).

## Approaches considered

- SPA/JS-side rotation — ruled out: scrapers don't execute JavaScript.
- nginx-only rotation — ruled out: nginx can't do date math.
- Backend serves local PNG bytes — works, but creative changes require a
  rebuild/redeploy; rejected once remote hosting was proposed.
- **Backend redirector to remote URLs, with baked-in local fallback — chosen.**

## Design

1. `console/ogimage.py` — pure selection function: `pick = (epoch //
   interval_seconds) % N`. Sources: `OG_IMAGE_URLS` env if set, else sorted
   `console/og/*.png`.
2. `GET /og-image.png` — auth-exempt (added to `auth.EXEMPT_PATHS`),
   `Cache-Control: no-cache`. Remote mode: 302 to the day's URL (modern
   scrapers follow og:image redirects). Local mode: FileResponse bytes.
3. `frontend/nginx.conf` — `location = /og-image.png` proxies to the backend;
   `sub_filter` injects the absolute per-request `og:image` URL into
   index.html responses (scheme via `X-Forwarded-Proto` map with `$scheme`
   fallback, host via `$http_host`).
4. `frontend/index.html` — full `og:`/`twitter:card` tag set
   (`summary_large_image`). Copy: title "Techne Path — Data Mainlines",
   description "Production UKG Pro data pipelines with built-in
   reconciliation. From systems to signals."
5. `console/og/` committed with the three current PNGs (fallback only).
6. Both prod instances get `OG_IMAGE_URLS` in Coolify at next deploy.

## Partner decisions

- Remote hosting on technepath.com; URLs supplied after publish. Baked-in
  fallback explicitly approved ("no need to veto. it's a good idea.").

## Left to builder

- Exact og tag list and order; nginx map/sub_filter syntax details; test
  breakdown per module.
