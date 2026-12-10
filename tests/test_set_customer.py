# tests/test_set_customer.py
"""scripts/set_customer.py: bucket_url gets a /<CUSTOMER> segment, idempotently."""

import importlib.util
import tomllib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "set_customer.py"
_spec = importlib.util.spec_from_file_location("set_customer", SCRIPT)
set_customer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(set_customer)

SAMPLE = """\
[runtime]
request_max_attempts = 10

[destination.filesystem]
# local extract folder
bucket_url = "file:///mnt/data_extracts"

[data_writer]
disable_compression = true
"""


def _bucket_url(text: str) -> str:
    return tomllib.loads(text)["destination"]["filesystem"]["bucket_url"]


def test_appends_customer_segment():
    out = set_customer.apply_customer_to_config(SAMPLE, "test")
    assert _bucket_url(out) == "file:///mnt/data_extracts/test"
    # comments and unrelated sections survive the line edit
    assert "# local extract folder" in out
    assert "[data_writer]" in out


def test_is_idempotent():
    once = set_customer.apply_customer_to_config(SAMPLE, "test")
    twice = set_customer.apply_customer_to_config(once, "test")
    assert once == twice


def test_missing_bucket_url_raises():
    import pytest

    with pytest.raises(KeyError):
        set_customer.apply_customer_to_config("[runtime]\nx = 1\n", "test")


def test_main_rewrites_config(tmp_path, monkeypatch, capsys):
    dlt_dir = tmp_path / ".dlt"
    dlt_dir.mkdir()
    cfg = dlt_dir / "config.toml"
    cfg.write_text(SAMPLE)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(set_customer, "_secret_or_none", lambda key: "test")

    set_customer.main()

    assert _bucket_url(cfg.read_text()) == "file:///mnt/data_extracts/test"
    assert "updated" in capsys.readouterr().out


def test_main_exits_without_customer(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(set_customer, "_secret_or_none", lambda key: None)
    try:
        set_customer.main()
    except SystemExit as e:
        assert "CUSTOMER" in str(e)
    else:
        raise AssertionError("expected SystemExit when CUSTOMER is unset")
