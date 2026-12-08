from pathlib import Path
from console.appsettings import AppSettings, load_settings, save_settings
from console.config import CONSOLE_DIR

def test_defaults_when_missing(tmp_path):
    s = load_settings(tmp_path / "settings.json")
    assert s.concurrency_cap == 2
    assert s.extracts_root == CONSOLE_DIR / "extracts"

def test_round_trip(tmp_path):
    f = tmp_path / "settings.json"
    save_settings(f, AppSettings(extracts_root=Path("/mnt/x"), concurrency_cap=3))
    s = load_settings(f)
    assert (s.extracts_root, s.concurrency_cap) == (Path("/mnt/x"), 3)
