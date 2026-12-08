# tests/console/test_auth.py
import pytest
from fastapi.testclient import TestClient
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
    with pytest.raises(RuntimeError):
        create_app(tenants_root=tmp_path / "t", settings_file=tmp_path / "s.json")
