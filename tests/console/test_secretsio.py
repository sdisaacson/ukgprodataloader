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

def test_base_url_stored_stripped(tmp_path):
    apply_settings_update(tmp_path, base_url="  https://servicet.ultipro.com \n", api_key=None,
                          client_id=None, username=None, password=None)
    assert read_secrets(tmp_path)["UKG_BASE_URL"] == "https://servicet.ultipro.com"

def test_rewrite_enforces_0600(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1"})
    secrets_path(tmp_path).chmod(0o644)
    write_secrets(tmp_path, {"UKG_API_KEY": "k2"})
    assert stat.S_IMODE(secrets_path(tmp_path).stat().st_mode) == 0o600

def test_merge_preserves_other_keys(tmp_path):
    write_secrets(tmp_path, {"UKG_API_KEY": "k1", "OTHER_CREDENTIAL": "o"})
    write_secrets(tmp_path, {"UKG_API_KEY": "k2"})
    s = read_secrets(tmp_path)
    assert s["UKG_API_KEY"] == "k2" and s["OTHER_CREDENTIAL"] == "o"

def test_refuses_non_string_content(tmp_path):
    import pytest
    p = secrets_path(tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text('[section]\nkey = "v"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        write_secrets(tmp_path, {"UKG_API_KEY": "k1"})
    assert "[section]" in p.read_text(encoding="utf-8")  # untouched
