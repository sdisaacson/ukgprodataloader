# tests/console/test_dltconfig.py
import tomllib
from console.dltconfig import regenerate_config

def test_bucket_url_follows_extracts_root(tmp_path):
    regenerate_config(tmp_path, "/mnt/one")
    text1 = (tmp_path / ".dlt" / "config.toml").read_text()
    assert "file:///mnt/one/%s/data_extracts" % tmp_path.name in text1
    assert "disable_compression = true" in text1
    assert "request_max_attempts = 10" in text1
    assert "request_backoff_factor = 1.5" in text1
    assert "request_timeout = 120" in text1
    assert "request_max_retry_delay = 60" in text1
    regenerate_config(tmp_path, "/mnt/two")
    text2 = (tmp_path / ".dlt" / "config.toml").read_text()
    assert "/mnt/two/" in text2 and "/mnt/one/" not in text2

def test_config_is_valid_toml_with_pinned_sections(tmp_path):
    regenerate_config(tmp_path, "/mnt/one")
    data = tomllib.loads((tmp_path / ".dlt" / "config.toml").read_text())
    assert data["destination"]["filesystem"]["bucket_url"] == \
        "file:///mnt/one/%s/data_extracts" % tmp_path.name
    assert data["data_writer"] == {"disable_compression": True}
    assert data["runtime"] == {"request_max_attempts": 10, "request_backoff_factor": 1.5,
                               "request_timeout": 120, "request_max_retry_delay": 60}
