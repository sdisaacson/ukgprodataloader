"""FastAPI app factory for the UKG extracts console."""

import base64
import json
import secrets
from pathlib import Path

import itsdangerous
from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from console import auth, config, extractfiles, routes


class _SessionGate:
    """Auth gate in front of the mounted marimo dashboard.

    Mounted ASGI apps bypass FastAPI's dependency system, and Starlette's
    SessionMiddleware only populates sessions for HTTP scopes — websocket
    scopes (marimo's kernel) pass through untouched. This gate checks the
    HTTP session from the scope, and validates the signed session cookie
    itself for websockets, replicating SessionMiddleware's own scheme
    (TimestampSigner -> b64decode -> JSON, 14-day max age).
    """

    def __init__(self, inner, secret: str):
        self.inner = inner
        self._signer = itsdangerous.TimestampSigner(secret)
        self._max_age = 14 * 24 * 60 * 60

    def _ws_session_ok(self, scope) -> bool:
        for key, value in scope.get("headers", []):
            if key != b"cookie":
                continue
            for part in value.decode("latin-1").split(";"):
                name, _, cookie_val = part.strip().partition("=")
                if name != "session" or not cookie_val:
                    continue
                try:
                    data = json.loads(
                        base64.b64decode(
                            self._signer.unsign(
                                cookie_val.encode("latin-1"), max_age=self._max_age
                            )
                        )
                    )
                except Exception:
                    continue
                if data.get(auth.SESSION_KEY):
                    return True
        return False

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            if not self._ws_session_ok(scope):
                await send({"type": "websocket.close", "code": 1008})
                return
        elif not scope.get("session", {}).get(auth.SESSION_KEY):
            await RedirectResponse("/login", status_code=302)(scope, receive, send)
            return
        await self.inner(scope, receive, send)


def create_app(
    *, tenants_root: Path | None = None, settings_file: Path | None = None
) -> FastAPI:
    tenants_root = tenants_root if tenants_root is not None else config.TENANTS_DIR
    settings_file = settings_file if settings_file is not None else config.SETTINGS_FILE
    app_password = auth.get_password()
    templates = Jinja2Templates(directory=config.TEMPLATES_DIR)
    templates.env.filters["filesize"] = extractfiles.format_bytes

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
    app.add_middleware(
        SessionMiddleware, secret_key=auth.session_secret(app_password)
    )
    app.add_exception_handler(auth.NotAuthenticated, auth.redirect_to_login)

    # Permanently auth-exempt: the health probe must answer without login.
    @app.get("/healthz")
    def healthz() -> dict[str, bool]:
        return {"ok": True}

    # Login is the other exempt path (see auth.EXEMPT_PATHS): it renders the
    # form, checks the password, and on success marks the session.
    @app.get("/login")
    def login_form(request: Request):
        return templates.TemplateResponse(request, "login.html", {"error": False})

    @app.post("/login")
    def login_submit(request: Request, password: str = Form(default="")):
        # compare_digest on bytes: timing-safe, and .encode() keeps non-ASCII
        # attempts a normal rejection instead of a TypeError.
        if not secrets.compare_digest(password.encode(), app_password.encode()):
            return templates.TemplateResponse(request, "login.html", {"error": True})
        request.session[auth.SESSION_KEY] = True
        return RedirectResponse("/", status_code=302)

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login", status_code=302)

    # All console pages live in routes.router; the app-level auth dependency
    # above gates every one of them (only /healthz and /login are exempt).
    app.include_router(routes.router)

    # Embedded metrics dashboard: mounted ASGI apps bypass FastAPI's dependency
    # system, so the marimo app sits behind an explicit session gate (see
    # _SessionGate for why websockets need their own check).
    if (config.REPO_ROOT / "metrics_dashboard.py").is_file():
        import marimo

        builder = marimo.create_asgi_app(quiet=True)
        # Path "/" internally: the external Mount at /metrics owns the prefix.
        builder = builder.with_app(
            path="/", root=str(config.REPO_ROOT / "metrics_dashboard.py")
        )
        app.mount(
            "/metrics",
            _SessionGate(builder.build(), auth.session_secret(app_password)),
        )

    return app
