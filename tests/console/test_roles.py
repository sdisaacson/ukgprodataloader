"""roles.json storage + role resolution; env stays authoritative for its ids."""

import json

from console import config, roles
from console.app import create_app


def write_doc(path, admins=(), assignments=None):
    doc = {"admins": list(admins), "assignments": assignments or {}}
    roles.save(path, doc)
    return doc


def test_load_defaults_on_missing(tmp_path):
    assert roles.load(tmp_path / "nope.json") == {"admins": [], "assignments": {}}


def test_save_roundtrip_is_0600(tmp_path):
    p = tmp_path / "roles.json"
    write_doc(p, admins=["u1"], assignments={"u2": "acme"})
    assert json.loads(p.read_text())["assignments"] == {"u2": "acme"}
    assert (p.stat().st_mode & 0o777) == 0o600


def test_env_admins_parsed(monkeypatch):
    monkeypatch.setenv("ADMIN_USER_IDS", "u1, u2 ,,")
    assert roles.env_admins() == ["u1", "u2"]


def test_env_admins_authoritative(monkeypatch):
    monkeypatch.setenv("ADMIN_USER_IDS", "env-admin")
    doc = {"admins": [], "assignments": {}}
    assert roles.resolve(doc, "env-admin") == "admin"
    monkeypatch.delenv("ADMIN_USER_IDS")
    assert roles.resolve(doc, "env-admin") is None


def test_resolve_precedence(monkeypatch):
    monkeypatch.delenv("ADMIN_USER_IDS", raising=False)
    doc = {"admins": ["a1"], "assignments": {"u1": "acme", "a1": "other"}}
    assert roles.resolve(doc, "a1") == "admin"  # admin supersedes assignment
    assert roles.resolve(doc, "u1") == ("user", "acme")
    assert roles.resolve(doc, "nobody") is None
    assert roles.resolve(doc, None) is None


def test_app_state_roles_file(tmp_path):
    app = create_app(roles_file=tmp_path / "r.json")
    assert app.state.roles_file == tmp_path / "r.json"


def test_app_state_roles_file_default():
    app = create_app()
    assert app.state.roles_file == config.ROLES_FILE


def test_roles_file_env_override(monkeypatch):
    import importlib

    monkeypatch.setenv("ROLES_FILE", "/data/roles.json")
    importlib.reload(config)
    try:
        assert config.ROLES_FILE == importlib.import_module("pathlib").Path("/data/roles.json")
    finally:
        monkeypatch.delenv("ROLES_FILE")
        importlib.reload(config)
    assert config.ROLES_FILE == config.CONSOLE_DIR / "roles.json"
