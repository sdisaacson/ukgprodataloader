"""FastAPI app factory for the UKG extracts console."""

import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from console import auth, config, routes


def create_app(
    *, tenants_root: Path | None = None, settings_file: Path | None = None
) -> FastAPI:
    tenants_root = tenants_root if tenants_root is not None else config.TENANTS_DIR
    settings_file = settings_file if settings_file is not None else config.SETTINGS_FILE
    app_password = auth.get_password()
    templates = Jinja2Templates(directory=config.TEMPLATES_DIR)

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

    return app
