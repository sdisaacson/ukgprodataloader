"""Clerk authentication gate for the UKG extracts console.

Every console route requires a valid Clerk session (the __session cookie that
ClerkJS sets on the app's domain, or a Bearer token). Verification runs
locally against CLERK_JWT_KEY (networkless); unauthenticated requests raise
NotAuthenticated, which the app turns into 401 JSON — the SPA's apiFetch
renders the reason inline, and the ASGI gate in front of /metrics 401s the
same way.
"""

import base64
import os

from fastapi import Request

from clerk_backend_api import Clerk
from clerk_backend_api.security import authenticate_request
from clerk_backend_api.security.types import AuthenticateRequestOptions

SESSION_KEY = "authenticated"  # kept for the metrics ASGI gate's scope checks
EXEMPT_PATHS = frozenset({"/healthz", "/og-image.png"})
# Dev (:5173) + the two-container compose deploy (:8080). A token minted on
# an origin missing from this list (or from CLERK_AUTHORIZED_PARTIES) is
# rejected on every API call: the operator stays "signed in" but every
# screen 401s.
DEFAULT_AUTHORIZED_PARTIES = ("http://localhost:8000", "http://localhost:5173",
                              "http://127.0.0.1:8000",
                              "http://localhost:8080", "http://127.0.0.1:8080")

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


def _session_credential_request(request: Request) -> Request:
    """Pin the exact __session cookie as the request's credential.

    Chrome orders same-path cookies by creation time, so a stale Clerk
    multi-tab cookie (__session_<tab>) can precede the fresh bare __session
    that AuthBridge keeps updated; clerk_backend_api's extractor grabs the
    FIRST __session* it parses and would verify the stale tab token, 401ing
    a signed-in user. Without an Authorization header, re-issue the request
    with one built from the bare __session cookie (dropping the cookie
    header from the verification copy); with a header — or no cookie — the
    request passes through untouched.
    """
    if "authorization" in request.headers:
        return request
    token = request.cookies.get("__session")
    if not token:
        return request
    headers = [
        (name, value)
        for name, value in request.headers.raw
        if name != b"cookie"
    ]
    headers.append((b"authorization", b"Bearer " + token.encode("latin-1")))
    return Request({**request.scope, "headers": headers})


def _authenticate(request: Request):
    """Verify the session token on the request; local RS256 when CLERK_JWT_KEY
    is set, JWKS-with-caching otherwise."""
    cfg = clerk_config()
    return authenticate_request(
        _session_credential_request(request),
        AuthenticateRequestOptions(
            secret_key=cfg["secret_key"],
            jwt_key=cfg["jwt_key"],
            authorized_parties=cfg["authorized_parties"],
            accepts_token=["session_token"],
        ),
    )


def require_auth(request: Request) -> None:
    """Verify the Clerk session on the request; raise NotAuthenticated when
    signed out (the app's handler answers 401 JSON). Registered as a router
    dependency, so every /api route is gated unless its path is exempt.
    """
    if request.url.path in EXEMPT_PATHS:
        return
    try:
        state = _authenticate(request)
    except NotAuthenticated:
        raise
    except Exception:
        # Misconfiguration or a Clerk/JWKS outage must fail closed as signed
        # out, never surface a 500 wall.
        raise NotAuthenticated() from None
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
