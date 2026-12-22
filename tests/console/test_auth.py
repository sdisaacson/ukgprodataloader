# tests/console/test_auth.py
"""The Clerk auth gate: config resolution, verification behavior, exemptions."""

import types

import pytest
from starlette.requests import Request as StarletteRequest

from console import auth


def _request(path: str = "/") -> StarletteRequest:
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "headers": [(b"host", b"testserver")],
        "query_string": b"",
    }
    return StarletteRequest(scope)


def _signed_in(sub="user_123"):
    return types.SimpleNamespace(
        is_signed_in=True, payload={"sub": sub}, reason=None
    )


def _signed_out(reason="signed-out"):
    return types.SimpleNamespace(is_signed_in=False, payload=None, reason=types.SimpleNamespace(name=reason))


@pytest.fixture()
def clerk_env(monkeypatch):
    monkeypatch.setenv("CLERK_SECRET_KEY", "sk_test_dummy")
    monkeypatch.setenv("CLERK_JWT_KEY", "-----BEGIN PUBLIC KEY-----\nX\n-----END PUBLIC KEY-----")
    monkeypatch.setenv("CLERK_AUTHORIZED_PARTIES", "http://localhost:8000,http://127.0.0.1:8000")


def test_config_reads_clerk_env(clerk_env):
    cfg = auth.clerk_config()
    assert cfg["secret_key"] == "sk_test_dummy"
    assert "BEGIN PUBLIC KEY" in cfg["jwt_key"]
    assert cfg["authorized_parties"] == ["http://localhost:8000", "http://127.0.0.1:8000"]


def test_config_missing_secret_raises(monkeypatch):
    monkeypatch.delenv("CLERK_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        auth.clerk_config()


def test_authorized_parties_default_when_unset(monkeypatch, clerk_env):
    """The default covers both dev (5173) and the compose deploy (8080): a
    missing origin here rejects every token minted on that origin — the
    'signed in but session expired everywhere' failure."""
    monkeypatch.delenv("CLERK_AUTHORIZED_PARTIES", raising=False)
    cfg = auth.clerk_config()
    for origin in ("http://localhost:5173", "http://localhost:8080",
                   "http://127.0.0.1:8080"):
        assert origin in cfg["authorized_parties"], origin


def test_require_auth_signed_in_passes_and_stashes_user(monkeypatch, clerk_env):
    monkeypatch.setattr(auth, "_authenticate", lambda request: _signed_in())
    request = _request("/tenants")
    auth.require_auth(request)
    assert request.state.user_id == "user_123"


def test_require_auth_signed_out_raises(monkeypatch, clerk_env):
    monkeypatch.setattr(auth, "_authenticate", lambda request: _signed_out())
    with pytest.raises(auth.NotAuthenticated):
        auth.require_auth(_request("/tenants"))


def test_require_auth_exempt_paths_skip_verification(monkeypatch):
    """The health probe and the share image are auth-exempt after the
    cutover; /login no longer exists."""
    called = False

    def probe(request):
        nonlocal called
        called = True

    monkeypatch.setattr(auth, "_authenticate", probe)
    auth.require_auth(_request("/healthz"))
    assert called is False
    auth.require_auth(_request("/og-image.png"))
    assert called is False
    assert auth.EXEMPT_PATHS == frozenset({"/healthz", "/og-image.png"})


def test_require_auth_login_is_not_exempt(monkeypatch, clerk_env):
    """A signed-out request to the retired /login path is no longer waved
    through: it verifies like everything else (and 401s via the handler)."""
    monkeypatch.setattr(auth, "_authenticate", lambda request: _signed_out())
    with pytest.raises(auth.NotAuthenticated):
        auth.require_auth(_request("/login"))


def test_authenticate_passes_request_with_config(monkeypatch, clerk_env):
    """The SDK wrapper forwards the request plus secret/jwt/authorized parties."""
    captured = {}

    def fake_authenticate(request, options):
        captured["request"] = request
        captured["options"] = options
        return _signed_out()

    monkeypatch.setattr(auth, "authenticate_request", fake_authenticate)
    auth._authenticate(_request("/tenants"))
    assert captured["options"].secret_key == "sk_test_dummy"
    assert captured["options"].jwt_key.startswith("-----BEGIN PUBLIC KEY")
    assert captured["options"].authorized_parties == [
        "http://localhost:8000", "http://127.0.0.1:8000"]
    assert captured["options"].accepts_token == ["session_token"]


def test_publishable_key_derives_frontend_url(monkeypatch):
    # pk_test_<base64url("https://example-foo.clerk.accounts.dev$<signature>")>
    import base64
    fqdn = "https://example-foo.clerk.accounts.dev"
    pk = "pk_test_" + base64.urlsafe_b64encode(
        (fqdn + "$c2lnbmF0dXJl").encode()).decode().rstrip("=")
    monkeypatch.setenv("CLERK_PUBLISHABLE_KEY", pk)
    assert auth.clerk_frontend_api() == fqdn
    assert auth.clerk_fqdn() == "example-foo.clerk.accounts.dev"


def test_require_auth_fail_closed_on_verifier_errors(monkeypatch, clerk_env):
    """A verifier blow-up (missing env, JWKS network failure) redirects to
    sign-in instead of surfacing a 500."""
    monkeypatch.setattr(auth, "_authenticate",
                        lambda request: (_ for _ in ()).throw(RuntimeError("no CLERK_SECRET_KEY")))
    with pytest.raises(auth.NotAuthenticated):
        auth.require_auth(_request("/tenants"))
    monkeypatch.setattr(auth, "_authenticate",
                        lambda request: (_ for _ in ()).throw(OSError("jwks unreachable")))
    with pytest.raises(auth.NotAuthenticated):
        auth.require_auth(_request("/tenants"))


def test_gate_wired_even_without_override(tmp_path):
    """The design rests on the api router's dependency and the ASGI gate: an
    app WITHOUT the test override must answer unauthenticated /api and
    /metrics requests with 401 JSON (no redirects, no login page)."""
    from console.app import create_app
    app = create_app(tenants_root=tmp_path / "tenants",
                     settings_file=tmp_path / "settings.json")
    from fastapi.testclient import TestClient
    c = TestClient(app)  # no dependency override here
    r = c.get("/api/tenants")
    assert r.status_code == 401 and r.json() == {"error": "unauthorized"}
    r = c.get("/metrics")  # follows the mount's 307 to /metrics/
    assert r.status_code == 401 and r.json() == {"error": "unauthorized"}


def test_boot_check(monkeypatch, clerk_env):
    assert auth.boot_check() is None  # fully configured: silent
    monkeypatch.delenv("CLERK_AUTHORIZED_PARTIES", raising=False)
    warning = auth.boot_check()
    assert warning and "localhost" in warning  # production loop footgun warning
    monkeypatch.delenv("CLERK_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        auth.boot_check()


def _request_with_cookie_header(raw: bytes) -> StarletteRequest:
    return StarletteRequest(
        {
            "type": "http",
            "method": "GET",
            "path": "/metrics/",
            "query_string": b"",
            "headers": [(b"cookie", raw)],
        }
    )


def test_session_credential_prefers_bare_cookie_over_suffixed_stale():
    # Chrome orders same-path cookies by creation time, so a stale Clerk
    # multi-tab cookie (__session_<tab>) can precede the bare __session the
    # SPA keeps fresh. The SDK takes the FIRST __session* it sees, which
    # verifies the stale tab token and 401s a signed-in user. The console
    # must therefore pin the exact __session cookie into an Authorization
    # header before handing the request to the SDK.
    request = _request_with_cookie_header(
        b"__session_tab1=stale-token; __session=fresh-token; __client_uat=1"
    )
    out = auth._session_credential_request(request)
    assert out.headers["authorization"] == "Bearer fresh-token"


def test_session_credential_keeps_existing_bearer():
    request = StarletteRequest(
        {
            "type": "http",
            "method": "GET",
            "path": "/metrics/",
            "query_string": b"",
            "headers": [
                (b"authorization", b"bearer existing"),
                (b"cookie", b"__session=cookie-token"),
            ],
        }
    )
    assert auth._session_credential_request(request) is request


def test_session_credential_passthrough_without_cookie():
    request = _request_with_cookie_header(b"__client_uat=1")
    assert auth._session_credential_request(request) is request
