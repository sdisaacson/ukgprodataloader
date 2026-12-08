# tests/console/test_secretsio.py
import stat
from console.secretsio import (apply_settings_update, read_secrets,
                               secrets_path, write_secrets)

def test_round_trip(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1", "UKG_USERNAME": "u"})
    assert read_secrets(tmp_path)["UKG_API_KEY"] == "k1"

def test_mode_0600(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1"})
    assert stat.S_IMODE(secrets_path(tmp_path).stat().st_mode) == 0o600

def test_blank_keeps_existing(tmp_path):
    apply_settings_update(tmp_path, base_url="https://a", api_key="K1",
                          client_id=None, username=None, password=None)
    apply_settings_update(tmp_path, base_url="https://b", api_key="",
                          client_id=None, username=None, password=None)
    s = read_secrets(tmp_path)
    assert s["UKG_API_KEY"] == "K1" and s["UKG_BASE_URL"] == "https://b"

def test_base_url_required(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        apply_settings_update(tmp_path, base_url="", api_key=None,
                              client_id=None, username=None, password=None)
