"""Single-password authentication gate for the UKG extracts console."""

import hashlib
import os

from fastapi import Request
from fastapi.responses import RedirectResponse

from console import config

PASSWORD_ENV_VAR = "CONSOLE_PASSWORD"
PASSWORD_FILE = config.CONSOLE_DIR / ".password"
SESSION_KEY = "authenticated"
EXEMPT_PATHS = frozenset({"/healthz", "/login"})


def get_password() -> str:
    """Resolve the console password from $CONSOLE_PASSWORD or console/.password."""
    password = os.environ.get(PASSWORD_ENV_VAR)
    if password:
        return password
    if PASSWORD_FILE.is_file():
        return PASSWORD_FILE.read_text(encoding="utf-8").strip()
    raise RuntimeError("set CONSOLE_PASSWORD or create console/.password")


def session_secret(password: str) -> str:
    """Derive the session-cookie signing key from the console password."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class NotAuthenticated(Exception):
    """An unauthenticated request reached a protected route."""


def require_auth(request: Request) -> None:
    """Redirect unauthenticated requests to the login page.

    Registered as a global dependency, so every route is gated unless its
    path is exempt. Raises instead of returning a redirect because FastAPI
    does not short-circuit on responses returned from decorator-level
    dependencies; `redirect_to_login` turns the exception into the 302.
    """
    if request.url.path in EXEMPT_PATHS:
        return
    if not request.session.get(SESSION_KEY):
        raise NotAuthenticated()


async def redirect_to_login(
    request: Request, exc: NotAuthenticated
) -> RedirectResponse:
    return RedirectResponse("/login", status_code=302)
