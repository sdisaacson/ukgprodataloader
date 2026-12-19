# tests/console/test_auth.py
import pytest
from fastapi.testclient import TestClient
from console import auth
from console.app import create_app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    return TestClient(create_app(tenants_root=tmp_path / "t",
                                 settings_file=tmp_path / "s.json"))

def test_anonymous_redirects(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/login"

def test_login_success(client):
    r = client.post("/login", data={"password": "pw"}, follow_redirects=False)
    assert r.status_code == 302
    assert client.get("/").status_code == 200

def test_wrong_password(client):
    r = client.post("/login", data={"password": "nope"})
    assert r.status_code == 200 and "Invalid password" in r.text
    assert client.get("/", follow_redirects=False).status_code == 302

def test_non_ascii_password_rejected(client):
    r = client.post("/login", data={"password": "pässwörd"})
    assert r.status_code == 200 and "Invalid password" in r.text

def test_missing_password_setup_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("CONSOLE_PASSWORD", raising=False)
    # point away from the repo's console/.password so this holds on any machine
    monkeypatch.setattr(auth, "PASSWORD_FILE", tmp_path / "absent" / ".password")
    with pytest.raises(RuntimeError):
        create_app(tenants_root=tmp_path / "t", settings_file=tmp_path / "s.json")

@pytest.mark.parametrize("content", ["", "   \n\t"])  # empty and whitespace-only
def test_empty_password_file_raises(tmp_path, monkeypatch, content):
    """An empty console/.password must fail closed, not accept any password."""
    monkeypatch.delenv("CONSOLE_PASSWORD", raising=False)
    monkeypatch.setattr(auth, "PASSWORD_FILE", tmp_path / ".password")
    (tmp_path / ".password").write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError):
        auth.get_password()

def test_empty_password_file_setup_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("CONSOLE_PASSWORD", raising=False)
    monkeypatch.setattr(auth, "PASSWORD_FILE", tmp_path / ".password")
    (tmp_path / ".password").write_text("", encoding="utf-8")
    with pytest.raises(RuntimeError):
        create_app(tenants_root=tmp_path / "t", settings_file=tmp_path / "s.json")
