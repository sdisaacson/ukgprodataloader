"""FastAPI app factory for the UKG extracts console.

Authentication is Clerk: a global dependency verifies the Clerk session on
every route (console/auth.py), and unauthenticated requests redirect to
/login, which renders ClerkJS sign-in. The marimo metrics mount sits behind
an ASGI-level gate that verifies the same token (see _ClerkGate).
"""

from pathlib import Path

import anyio
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.templating import Jinja2Templates

from console import api, auth, config, extractfiles, routes


class _ClerkGate:
    """Auth gate in front of the mounted marimo dashboard.

    Mounted ASGI apps bypass FastAPI's dependency system, so this gate
    verifies the Clerk session token itself — from the Starlette scope's
    headers/cookies — for both HTTP requests and marimo's websocket kernel
    (the browser sends cookies on the websocket handshake).
    """

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.inner(scope, receive, send)
            return
        try:
            # off the event loop: the JWKS fallback path performs network I/O
            state = await anyio.to_thread.run_sync(auth._authenticate, Request(scope))
        except Exception:
            state = None  # unconfigured/misconfigured Clerk behaves as signed out
        if state is None or not state.is_signed_in:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            else:
                await RedirectResponse("/login", status_code=302)(scope, receive, send)
            return
        await self.inner(scope, receive, send)


def create_app(
    *, tenants_root: Path | None = None, settings_file: Path | None = None
) -> FastAPI:
    tenants_root = tenants_root if tenants_root is not None else config.TENANTS_DIR
    settings_file = settings_file if settings_file is not None else config.SETTINGS_FILE
    templates = Jinja2Templates(directory=config.TEMPLATES_DIR)
    templates.env.filters["filesize"] = extractfiles.format_bytes
    # ClerkJS needs the publishable key + Frontend API host; None simply
    # hides the script tags (tests run without Clerk env).
    templates.env.globals["clerk_pk"] = auth._publishable_key()
    templates.env.globals["clerk_fqdn"] = auth.clerk_fqdn()

    app = FastAPI(
        title="UKG Extracts Console",
        dependencies=[Depends(auth.require_auth)],
        # FastAPI mounts the schema routes outside the auth dependency, so they
        # would be reachable unauthenticated; the console does not serve them.
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )
    app.state.tenants_root = tenants_root
    app.state.settings_file = settings_file
    app.state.templates = templates
    async def not_authenticated_handler(request: Request, exc: auth.NotAuthenticated):
        if request.url.path.startswith("/api"):
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"error": "unauthorized"})
        return await auth.redirect_to_login(request, exc)

    app.add_exception_handler(auth.NotAuthenticated, not_authenticated_handler)

    @app.exception_handler(RequestValidationError)
    async def api_validation_handler(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api"):
            first = exc.errors()[0] if exc.errors() else {}
            msg = str(first.get("msg", "invalid request"))
            return JSONResponse(status_code=422, content={"error": msg})
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api"):
            payload = exc.detail if isinstance(exc.detail, dict) else {"error": str(exc.detail)}
            return JSONResponse(status_code=exc.status_code, content=payload)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    # Permanently auth-exempt: the health probe must answer without login.
    @app.get("/healthz")
    def healthz() -> dict[str, bool]:
        return {"ok": True}

    # Login is the other exempt path (see auth.EXEMPT_PATHS): it renders the
    # ClerkJS sign-in. On success ClerkJS sets the __session cookie and the
    # page redirects back to `next` (same-site paths only: no open redirects).
    @app.get("/login")
    def login_form(request: Request, next: str = ""):
        target = next if next.startswith("/") and not next.startswith("//") else "/"
        return templates.TemplateResponse(
            request, "login.html", {"next": target}
        )

    @app.post("/logout")
    def logout(request: Request):
        # No server session to clear (stateless verified JWTs); the page
        # signs out via ClerkJS and lands back on /login.
        return templates.TemplateResponse(request, "signout.html", {})

    # All console pages live in routes.router; the app-level auth dependency
    # above gates every one of them (only /healthz and /login are exempt).
    app.include_router(api.api_router)
    app.include_router(routes.router)

    # Embedded metrics dashboard: mounted ASGI apps bypass FastAPI's dependency
    # system, so the marimo app sits behind an explicit Clerk gate.
    if (config.REPO_ROOT / "metrics_dashboard.py").is_file():
        import marimo

        builder = marimo.create_asgi_app(quiet=True)
        # Path "/" internally: the external Mount at /metrics owns the prefix.
        builder = builder.with_app(
            path="/", root=str(config.REPO_ROOT / "metrics_dashboard.py")
        )
        app.mount("/metrics", _ClerkGate(builder.build()))

    return app
