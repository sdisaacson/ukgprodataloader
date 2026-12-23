"""FastAPI app factory for the UKG extracts console.

The console is a JSON API (`/api`, console/api.py) consumed by the React SPA
in frontend/; there are no server-rendered pages. Authentication is Clerk:
the api router verifies the Clerk session on every route (console/auth.py)
and unauthenticated requests get 401 JSON. The marimo metrics mount sits
behind an ASGI-level gate that verifies the same token (see _ClerkGate).
"""

from pathlib import Path
from urllib.parse import parse_qs, urlencode

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from console import api, auth, config, ogimage, roles


class _ClerkGate:
    """Auth gate in front of the mounted marimo dashboard.

    Mounted ASGI apps bypass FastAPI's dependency system, so this gate
    verifies the Clerk session token itself — from the Starlette scope's
    headers/cookies — for both HTTP requests and marimo's websocket kernel
    (the browser sends cookies on the websocket handshake).
    """

    def __init__(self, inner, roles_file: Path):
        self.inner = inner
        self.roles_file = roles_file

    async def __call__(self, scope, receive, send):
        proto = scope["type"]  # "http" | "websocket", before any rewrite
        if proto not in ("http", "websocket"):
            await self.inner(scope, receive, send)
            return
        # Starlette's Request asserts scope["type"] == "http"; the verifier
        # only needs the headers, so verify against an http-flavored copy —
        # the inner app still gets the original websocket scope (without
        # this, every kernel handshake dies as marimo's 'kernel not found').
        verify_scope = scope
        if proto == "websocket":
            verify_scope = {**scope, "type": "http",
                            "scheme": "https" if scope.get("scheme") == "wss" else "http"}
        try:
            # off the event loop: the JWKS fallback path performs network I/O
            state = await anyio.to_thread.run_sync(auth._authenticate, Request(verify_scope))
        except Exception as exc:
            # unconfigured/misconfigured Clerk behaves as signed out — but log
            # it: a silent close here reads as marimo's "kernel not found"
            print(f"metrics gate: verification error on {proto}: "
                  f"{type(exc).__name__}: {exc}", flush=True)
            state = None
        if state is None or not state.is_signed_in:
            if proto == "websocket":
                print(f"metrics gate: websocket rejected "
                      f"({'verification error' if state is None else 'signed out'})",
                      flush=True)
                await send({"type": "websocket.close", "code": 1008})
            else:
                await JSONResponse(
                    status_code=401, content={"error": "unauthorized"}
                )(scope, receive, send)
            return
        if proto == "websocket":
            print("metrics gate: websocket accepted", flush=True)
        else:
            # Role scoping (roles.json): admins roam any tenant; users are
            # forced onto their own dashboard; unassigned users are locked
            # out. Websocket kernel sessions are not re-checked — they belong
            # to a page view that was already gated here.
            role = roles.resolve(
                roles.load(self.roles_file),
                (state.payload or {}).get("sub"))
            if role != "admin":
                if not isinstance(role, tuple):
                    await JSONResponse(
                        status_code=401, content={"error": "unauthorized"}
                    )(scope, receive, send)
                    return
                slug = role[1]
                params = parse_qs(scope.get("query_string", b"").decode("latin-1"))
                if params.get("tenant") != [slug]:
                    params["tenant"] = [slug]
                    target = f"{scope['path']}?{urlencode(params, doseq=True)}"
                    await RedirectResponse(target, status_code=302)(scope, receive, send)
                    return
        await self.inner(scope, receive, send)


def create_app(
    *,
    tenants_root: Path | None = None,
    settings_file: Path | None = None,
    roles_file: Path | None = None,
) -> FastAPI:
    tenants_root = tenants_root if tenants_root is not None else config.TENANTS_DIR
    settings_file = settings_file if settings_file is not None else config.SETTINGS_FILE
    roles_file = roles_file if roles_file is not None else config.ROLES_FILE

    app = FastAPI(
        title="UKG Extracts Console",
        # FastAPI mounts the schema routes outside the auth dependency, so they
        # would be reachable unauthenticated; the console does not serve them.
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )
    app.state.tenants_root = tenants_root
    app.state.settings_file = settings_file
    app.state.roles_file = roles_file

    async def not_authenticated_handler(request: Request, exc: auth.NotAuthenticated):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})

    app.add_exception_handler(auth.NotAuthenticated, not_authenticated_handler)

    @app.exception_handler(RequestValidationError)
    async def api_validation_handler(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        msg = str(first.get("msg", "invalid request"))
        return JSONResponse(status_code=422, content={"error": msg})

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        payload = exc.detail if isinstance(exc.detail, dict) else {"error": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content=payload)

    # Permanently auth-exempt: the health probe must answer without login.
    @app.get("/healthz")
    def healthz() -> dict[str, bool]:
        return {"ok": True}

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

    # The SPA's viewer loads its self-hosted perspective assets from here;
    # same Clerk gate as the API (scripts/styles send the __session cookie).
    @app.get("/files-static/{name:path}", dependencies=[Depends(auth.require_auth)])
    def files_static(name: str):
        root = (config.CONSOLE_DIR / "static" / "perspective").resolve()
        candidate = (root / name).resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(candidate)

    # Every console endpoint lives in api.router; the router's auth dependency
    # gates each one (the health probe and the share image are exempt — see
    # auth.EXEMPT_PATHS).
    app.include_router(api.api_router)

    # Embedded metrics dashboard: mounted ASGI apps bypass FastAPI's dependency
    # system, so the marimo app sits behind an explicit Clerk gate.
    if (config.REPO_ROOT / "metrics_dashboard.py").is_file():
        import marimo

        builder = marimo.create_asgi_app(quiet=True)
        # Path "/" internally: the external Mount at /metrics owns the prefix.
        builder = builder.with_app(
            path="/", root=str(config.REPO_ROOT / "metrics_dashboard.py")
        )
        app.mount("/metrics", _ClerkGate(builder.build(), roles_file=roles_file))

    return app
