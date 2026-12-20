"""Clerk authentication gate for the UKG extracts console.

Replaces the single-password model: every console route requires a valid
Clerk session (the __session cookie that ClerkJS sets on the app's domain,
or a Bearer token). Verification runs locally against CLERK_JWT_KEY
(networkless); unauthenticated requests raise NotAuthenticated, which the
app turns into a redirect to /login — ClerkJS there renders the sign-in.
"""

import base64
import os

from fastapi import Request
from fastapi.responses import RedirectResponse

from clerk_backend_api import Clerk
from clerk_backend_api.security import authenticate_request
from clerk_backend_api.security.types import AuthenticateRequestOptions

SESSION_KEY = "authenticated"  # kept for the metrics ASGI gate's scope checks
EXEMPT_PATHS = frozenset({"/healthz", "/login"})
DEFAULT_AUTHORIZED_PARTIES = ("http://localhost:8000", "http://localhost:5173",
                              "http://127.0.0.1:8000")

_sdk: Clerk | None = None


class NotAuthenticated(Exception):
    """An unauthenticated request reached a protected route."""


def clerk_config() -> dict:
    """Resolve Clerk credentials from the environment; RuntimeError when unset."""
    secret_key = os.environ.get("CLERK_SECRET_KEY", "").strip()
    if not secret_key:
        raise RuntimeError(
            "set CLERK_SECRET_KEY (and CLERK_JWT_KEY / CLERK_PUBLISHABLE_KEY) "
            "to enable Clerk authentication"
        )
    parties = [
        p.strip()
        for p in os.environ.get("CLERK_AUTHORIZED_PARTIES", "").split(",")
        if p.strip()
    ] or list(DEFAULT_AUTHORIZED_PARTIES)
    return {
        "secret_key": secret_key,
        "jwt_key": os.environ.get("CLERK_JWT_KEY") or None,
        "authorized_parties": parties,
    }


def clerk_sdk() -> Clerk:
    global _sdk
    if _sdk is None:
        _sdk = Clerk(bearer_auth=clerk_config()["secret_key"])
    return _sdk


def _authenticate(request: Request):
    """Verify the session token on the request; local RS256 when CLERK_JWT_KEY
    is set, JWKS-with-caching otherwise."""
    cfg = clerk_config()
    return authenticate_request(
        request,
        AuthenticateRequestOptions(
            secret_key=cfg["secret_key"],
            jwt_key=cfg["jwt_key"],
            authorized_parties=cfg["authorized_parties"],
            accepts_token=["session_token"],
        ),
    )


def require_auth(request: Request) -> None:
    """Redirect unauthenticated requests to the login page.

    Registered as a global dependency, so every route is gated unless its
    path is exempt. Raises instead of returning a redirect because FastAPI
    does not short-circuit on responses returned from decorator-level
    dependencies; `redirect_to_login` turns the exception into the 302.
    """
    if request.url.path in EXEMPT_PATHS:
        return
    try:
        state = _authenticate(request)
    except NotAuthenticated:
        raise
    except Exception:
        # Misconfiguration or a Clerk/JWKS outage must land the operator on
        # the sign-in page, never a 500 wall (fail closed, fail gently).
        raise NotAuthenticated()
    if not state.is_signed_in:
        raise NotAuthenticated()
    request.state.user_id = (state.payload or {}).get("sub")


def boot_check() -> str | None:
    """Fail fast at startup: refuse to boot without CLERK_SECRET_KEY; return
    a warning when the localhost authorized-parties default applies (tokens
    minted for a real domain will be rejected — a /↔/login redirect loop)."""
    clerk_config()  # raises RuntimeError when unconfigured
    if os.environ.get("CLERK_AUTHORIZED_PARTIES", "").strip():
        return None
    return (
        "CLERK_AUTHORIZED_PARTIES is unset: defaulting to the localhost "
        "origins. Sign-ins from any other domain (e.g. a production host) "
        "will be rejected in a redirect loop — set it to your app's origin."
    )


async def redirect_to_login(
    request: Request, exc: NotAuthenticated
) -> RedirectResponse:
    return RedirectResponse("/login", status_code=302)


def _publishable_key() -> str:
    return os.environ.get("CLERK_PUBLISHABLE_KEY", "")


def clerk_frontend_api() -> str | None:
    """The Frontend API URL encoded in the publishable key, e.g.
    https://example-foo.clerk.accounts.dev — None when unset/undecodable."""
    pk = _publishable_key()
    if not pk or "_" not in pk:
        return None
    parts = pk.split("_", 2)  # pk_test_<payload> / pk_live_<payload>
    encoded = parts[2] if len(parts) > 2 else ""
    padded = encoded + "=" * (-len(encoded) % 4)
    try:
        decoded = base64.urlsafe_b64decode(padded.encode()).decode()
    except Exception:
        return None
    # the payload is the Frontend API URL followed by a $-terminated signature
    return decoded.split("$", 1)[0] or None


def clerk_fqdn() -> str | None:
    url = clerk_frontend_api()
    return url.removeprefix("https://").removeprefix("http://") if url else None
