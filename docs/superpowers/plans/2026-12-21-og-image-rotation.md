# OG Image Rotation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Shared console links render a Techne Path share card whose image rotates through three creatives, once a day by default, sourced from technepath.com with a baked-in local fallback.

**Architecture:** The SPA shell carries static `og:`/`twitter:` tags whose image URL is a per-request marker that nginx substitutes with the absolute `/og-image.png` on the console's own host. That path proxies to a new auth-exempt backend endpoint that picks the day's source deterministically (`epoch // interval % N`) and either 302-redirects to a remote URL (`OG_IMAGE_URLS` env) or serves a committed local PNG fallback (`console/og/*.png`).

**Tech Stack:** FastAPI (stdlib-only module), pytest + fastapi.testclient, nginx (map + sub_filter), plain curl for asset fetch.

**Spec:** `docs/superpowers/specs/2026-12-21-og-image-rotation-design.md`

## Global Constraints

- All env values used by this feature are PUBLIC URLs — no secrets pass through `OG_IMAGE_URLS`; never add values to `clerk.env` or compose `env_file`.
- Tests run from repo root via `uv run pytest tests/console/... -q`.
- Commit messages end with `Co-Authored-By: Claude Code <noreply@anthropic.com>`.
- `docs/` is gitignored-but-tracked: `git add -f docs/...` for the plan file.
- Tag copy fixed by spec: title `Techne Path — Data Mainlines`, description `Production UKG Pro data pipelines with built-in reconciliation. From systems to signals.`
- Remote source list default (dev-compose + operator instructions): `https://technepath.com/og-share-images/og-data-mainlines-dark.png,https://technepath.com/og-share-images/og-data-mainlines-light.png,https://technepath.com/og-share-images/og-data-mainlines-quality.png`

## Review Focus

- `OG_IMAGE_URLS` set but blank after stripping (whitespace/commas only) must fall back to local files, never produce an empty rotation — pinned by `test_sources_blank_env_falls_back` (Task 1).
- Invalid `OG_ROTATE_HOURS` (`abc`, `0`, negative) must fail loudly at request time, not silently rotate at some other cadence — pinned by `test_invalid_interval_raises` (Task 1).
- Single-URL source list (N=1) must serve that URL every time, never crash on modulo — pinned by `test_pick_single_source` (Task 1).
- A signed-out client (no Clerk session) must still receive the image (endpoint stays public while every `/api` route 401s) — pinned by `test_og_image_public_while_api_gated` (Task 2).
- Behind TLS termination the injected `og:image` must carry the public scheme, not the container's http — verified by the curl steps in Task 3 (`https` via `X-Forwarded-Proto` map in prod, `$scheme` fallback in dev).

---

### Task 1: Rotation module + fallback assets

**Files:**
- Create: `console/ogimage.py`
- Modify: `console/config.py` (add `OG_IMAGES_DIR` after line 9 `TEMPLATES_DIR`)
- Create: `console/og/og-data-mainlines-dark.png`, `console/og/og-data-mainlines-light.png`, `console/og/og-data-mainlines-quality.png` (fetched from technepath.com)
- Test: `tests/console/test_ogimage.py`

**Interfaces:**
- Consumes: `console.config.CONSOLE_DIR`.
- Produces: `pick(now: float, interval_seconds: float, count: int) -> int`; `active_source(now: float | None = None) -> str | Path | None` (str = remote URL → 302; Path = local file → bytes; None = no sources). Reads env `OG_IMAGE_URLS`, `OG_ROTATE_HOURS` (hours, default 24).

- [x] **Step 1: Fetch the fallback PNGs**

```bash
mkdir -p console/og
for f in og-data-mainlines-dark og-data-mainlines-light og-data-mainlines-quality; do
  curl -fsS -o "console/og/$f.png" "https://technepath.com/og-share-images/$f.png"
done
file console/og/*.png   # all three: PNG image data
```

- [x] **Step 2: Add the path constant**

In `console/config.py` after `TEMPLATES_DIR = ...`:

```python
OG_IMAGES_DIR = CONSOLE_DIR / "og"
```

- [x] **Step 3: Write the failing tests** (`tests/console/test_ogimage.py`)

```python
"""OG share-image rotation: deterministic pick, env sources, local fallback."""

import time
from pathlib import Path

import pytest

from console import config, ogimage


def test_pick_advances_each_interval_and_wraps():
    assert [ogimage.pick(t, 3600.0, 3) for t in (0.0, 3600.0, 7200.0, 10800.0)] == [0, 1, 2, 0]

def test_pick_is_deterministic_within_interval():
    assert ogimage.pick(100.0, 3600.0, 3) == ogimage.pick(3599.9, 3600.0, 3)

def test_pick_single_source():
    assert ogimage.pick(0.0, 3600.0, 1) == 0
    assert ogimage.pick(99999.0, 3600.0, 1) == 0

def test_invalid_interval_raises(monkeypatch):
    # "abc" -> ValueError from float(); 0/negative -> ZeroDivisionError in
    # pick(); both are loud endpoint failures by design (Review Focus).
    for bad in ("abc", "0", "-24"):
        monkeypatch.setenv("OG_ROTATE_HOURS", bad)
        with pytest.raises(Exception):
            ogimage.active_source(now=0.0)

def test_sources_env_urls_in_order(monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS", "https://a.example/1.png, https://b.example/2.png ,")
    assert ogimage.active_source(now=0.0) == "https://a.example/1.png"

def test_sources_blank_env_falls_back(monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS", " , ,")
    src = ogimage.active_source(now=0.0)
    assert isinstance(src, Path) and src.suffix == ".png"

def test_sources_env_unset_uses_committed_fallback(monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    sources = ogimage._sources()
    assert len(sources) >= 3 and all(isinstance(s, Path) for s in sources)

def test_local_mode_picks_from_committed_dir(monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    expected = sorted(config.OG_IMAGES_DIR.glob("*.png"))[
        ogimage.pick(time.time(), 24 * 3600.0, 3)]
    assert ogimage.active_source() == expected
```

- [x] **Step 4: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_ogimage.py -q`
Expected: FAIL — `module 'console' has no attribute 'ogimage'` (or ImportError)

- [x] **Step 5: Implement `console/ogimage.py`**

```python
"""OG share-image rotation for the console (see docs/superpowers/specs/
2026-12-21-og-image-rotation-design.md).

Deterministic: every instance, and every crawler within one interval,
resolves the same image. Sources: OG_IMAGE_URLS (comma-separated remote
URLs, public values only) else committed console/og/*.png. OG_ROTATE_HOURS
scales the rotation (default 24); an invalid value must fail loudly.
"""

import os
import time
from pathlib import Path

from console import config


def pick(now: float, interval_seconds: float, count: int) -> int:
    """Index of the active image; advances every interval and wraps."""
    return int(now // interval_seconds) % count


def _sources() -> list[str | Path]:
    raw = os.environ.get("OG_IMAGE_URLS", "")
    urls = [u.strip() for u in raw.split(",") if u.strip()]
    if urls:
        return urls
    return sorted(config.OG_IMAGES_DIR.glob("*.png"))


def active_source(now: float | None = None) -> str | Path | None:
    """The day's share image: remote URL (redirect target) or local file."""
    if now is None:
        now = time.time()
    sources = _sources()
    if not sources:
        return None
    interval = float(os.environ.get("OG_ROTATE_HOURS", "24")) * 3600.0
    return sources[pick(now, interval, len(sources))]
```

- [x] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_ogimage.py -q`
Expected: PASS (8 passed)

- [x] **Step 7: Full suite, then commit**

Run: `uv run pytest tests/console -q` → PASS (no regressions; count was 284 + 8 = 292)

```bash
git add console/ogimage.py console/config.py console/og tests/console/test_ogimage.py
git commit -m "feat: OG share-image rotation module with committed fallbacks

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: Public `/og-image.png` endpoint

**Files:**
- Modify: `console/app.py` (route near `healthz`, ~line 105; imports at top)
- Modify: `console/auth.py:21` (`EXEMPT_PATHS`)
- Test: `tests/console/test_api_ogimage.py`
- Modify: `tests/console/test_auth.py:88` (exemption pin)

**Interfaces:**
- Consumes: `ogimage.active_source() -> str | Path | None` (Task 1).
- Produces: `GET /og-image.png` — None→404; Path→200 `image/png` FileResponse; str→302 RedirectResponse; all with `Cache-Control: no-cache`. Route defined on the app WITHOUT the auth dependency (public like `/healthz`); `/og-image.png` added to `EXEMPT_PATHS` as defense-in-depth.

- [x] **Step 1: Write the failing tests** (`tests/console/test_api_ogimage.py`)

```python
"""GET /og-image.png: rotation responses and the public (auth-exempt) contract."""

import time

import pytest
from fastapi.testclient import TestClient

from console import config, ogimage
from console.app import create_app


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    return create_app(tenants_root=tmp_path / "tenants",
                      settings_file=tmp_path / "settings.json")


@pytest.fixture()
def client(app):
    return TestClient(app)


def test_remote_source_redirects(client, monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS",
                       "https://a.example/1.png,https://b.example/2.png")
    r = client.get("/og-image.png")
    assert r.status_code == 302
    assert r.headers["location"] == ogimage.active_source()
    assert r.headers["cache-control"] == "no-cache"


def test_local_fallback_serves_bytes(client, monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    r = client.get("/og-image.png")
    first = sorted(config.OG_IMAGES_DIR.glob("*.png"))[
        ogimage.pick(time.time(), 24 * 3600.0, 3)]
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "no-cache"
    assert r.content == first.read_bytes()


def test_no_sources_404s(client, monkeypatch, tmp_path):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    monkeypatch.setattr(config, "OG_IMAGES_DIR", tmp_path / "empty")
    assert client.get("/og-image.png").status_code == 404


def test_og_image_public_while_api_gated(app, client):
    # No dependency override: Clerk is unconfigured, so gated routes 401.
    assert client.get("/api/tenants").status_code == 401
    assert client.get("/og-image.png").status_code in (200, 302)
```

- [x] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/console/test_api_ogimage.py -q`
Expected: FAIL — 404 on `/og-image.png` (route doesn't exist; TestClient raises or returns 404)

- [x] **Step 3: Implement**

`console/auth.py:21`:

```python
EXEMPT_PATHS = frozenset({"/healthz", "/og-image.png"})
```

`console/app.py` — extend the `fastapi.responses` import with `RedirectResponse`; add `from console import api, auth, config, ogimage`; after the `healthz` route:

```python
    # Social scrapers have no Clerk session: the share-image endpoint is
    # permanently public (also in auth.EXEMPT_PATHS). Rotation picks the
    # day's creative — remote URLs 302, the committed fallback serves bytes.
    @app.get("/og-image.png")
    def og_image():
        src = ogimage.active_source()
        if src is None:
            raise HTTPException(status_code=404)
        if isinstance(src, Path):
            return FileResponse(src, media_type="image/png",
                                headers={"Cache-Control": "no-cache"})
        return RedirectResponse(src, status_code=302,
                                headers={"Cache-Control": "no-cache"})
```

`tests/console/test_auth.py:88` — update the pin:

```python
    assert auth.EXEMPT_PATHS == frozenset({"/healthz", "/og-image.png"})
```

- [x] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/console/test_api_ogimage.py tests/console/test_auth.py -q`
Expected: PASS

- [x] **Step 5: Full suite, then commit**

Run: `uv run pytest tests/console -q` → PASS (297)

```bash
git add console/app.py console/auth.py tests/console/test_api_ogimage.py tests/console/test_auth.py
git commit -m "feat: public /og-image.png endpoint rotating the share image

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: SPA tags + nginx substitution + dev wiring

**Files:**
- Modify: `frontend/index.html` (head, after the viewport meta)
- Modify: `frontend/nginx.conf` (map above `server`; location + sub_filter inside)
- Modify: `dev-compose.yaml` (backend environment: `OG_IMAGE_URLS`, `OG_ROTATE_HOURS`)

**Interfaces:**
- Consumes: `GET /og-image.png` (Task 2).
- Produces: the deployed share-card contract — `og:image` absolute per request via `sub_filter`; markers `__OG_IMAGE__` / `__OG_URL__` never reach the browser.

- [x] **Step 1: Add the tag set to `frontend/index.html`**

After the viewport meta, before `<title>`:

```html
    <!-- Social share: nginx rewrites the __OG_IMAGE__/__OG_URL__ markers to
         this request's absolute URLs (scrapers require absolute og URLs and
         do not run JS) — see console/ogimage.py for the rotation. -->
    <meta property="og:title" content="Techne Path — Data Mainlines" />
    <meta property="og:description" content="Production UKG Pro data pipelines with built-in reconciliation. From systems to signals." />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="__OG_URL__" />
    <meta property="og:image" content="__OG_IMAGE__" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="Techne Path — Data Mainlines" />
    <meta name="twitter:description" content="Production UKG Pro data pipelines with built-in reconciliation. From systems to signals." />
    <meta name="twitter:image" content="__OG_IMAGE__" />
```

- [x] **Step 2: nginx — scheme map, substitution, proxy location**

In `frontend/nginx.conf`, above the `server {` block:

```nginx
# Share-card scheme: prod terminates TLS upstream (Coolify/Traefik), so trust
# the forwarded proto when present and fall back to this request's scheme.
map $http_x_forwarded_proto $og_scheme {
    default $scheme;
    https https;
}
```

Inside `server {`, before the SPA fallback:

```nginx
    # Social share: make the shell's og markers absolute per request.
    # sub_filter only touches text/html, so API JSON is unaffected; every
    # occurrence must be replaced (og:image and twitter:image share one).
    sub_filter '__OG_URL__' '$og_scheme://$http_host/';
    sub_filter '__OG_IMAGE__' '$og_scheme://$http_host/og-image.png';
    sub_filter_once off;

    # The rotating share image lives on the backend (auth-exempt).
    location = /og-image.png {
        proxy_pass http://backend:8000;
        proxy_set_header Host $http_host;
    }
```

- [x] **Step 3: dev-compose.yaml — give dev the real remote rotation**

In the `backend` service `environment:` section add (public URLs only):

```yaml
      OG_IMAGE_URLS: "https://technepath.com/og-share-images/og-data-mainlines-dark.png,https://technepath.com/og-share-images/og-data-mainlines-light.png,https://technepath.com/og-share-images/og-data-mainlines-quality.png"
```

- [x] **Step 4: Rebuild and verify through the running stack**

```bash
podman compose -f dev-compose.yaml up -d --build frontend backend
sleep 8
# 1) rotation endpoint answers and redirects to technepath.com:
curl -is http://127.0.0.1:8080/og-image.png | head -6   # 302, Location: https://technepath.com/...
# 2) shell carries absolute og tags, no markers left:
curl -s http://127.0.0.1:8080/ | grep -E 'og:image|__OG' # content="http://127.0.0.1:8080/og-image.png", no __OG markers
# 3) API stays JSON (sub_filter must not touch it):
curl -s http://127.0.0.1:8080/api/tenants | head -c 120  # JSON (401 body), not HTML
```

Expected: 302 with the day's technepath.com URL; og:image absolute with no `__OG` markers anywhere; `/api` response unchanged.

- [x] **Step 5: Commit**

```bash
git add frontend/index.html frontend/nginx.conf dev-compose.yaml
git commit -m "feat: share-card og tags with per-request absolute rotation URL

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Post-completion (operator, not code)

- Coolify env for both prod instances: `OG_IMAGE_URLS=<the three comma-separated technepath.com URLs>` (public values, paste in Coolify UI).
- Next deploy publishes the card on both instances; verify live with `curl -is https://archiving.sisaacson.io/og-image.png` and the Facebook Sharing Debugger / X Card Validator once.
