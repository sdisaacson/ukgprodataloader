# tests/test_pipeline_base_url.py
from ukg_extracts_pipeline import _client

def test_env_base_url_wins(monkeypatch):
    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    assert "tenant.example.ultipro.com" in str(_client().base_url)

def test_fallback_default(monkeypatch):
    monkeypatch.delenv("UKG_BASE_URL", raising=False)
    assert "servicet.ultipro.com" in str(_client().base_url)
