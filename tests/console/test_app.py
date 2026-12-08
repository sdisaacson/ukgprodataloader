from fastapi.testclient import TestClient
from console.app import create_app

def test_healthz(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    app = create_app(tenants_root=tmp_path / "tenants",
                     settings_file=tmp_path / "settings.json")
    assert TestClient(app).get("/healthz").json() == {"ok": True}
