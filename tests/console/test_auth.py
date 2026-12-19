# tests/console/test_auth.py
"""The Clerk auth gate: config resolution, verification behavior, exemptions."""

import types
from pathlib import Path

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
    monkeypatch.delenv("CLERK_AUTHORIZED_PARTIES", raising=False)
    cfg = auth.clerk_config()
    assert "http://localhost:8000" in cfg["authorized_parties"]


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
    called = False

    def probe(request):
        nonlocal called
        called = True

    monkeypatch.setattr(auth, "_authenticate", probe)
    auth.require_auth(_request("/healthz"))
    auth.require_auth(_request("/login"))
    assert called is False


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
