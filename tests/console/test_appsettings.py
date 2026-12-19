from pathlib import Path
from console.appsettings import AppSettings, load_settings, save_settings
from console.config import CONSOLE_DIR

def test_defaults_when_missing(tmp_path):
    s = load_settings(tmp_path / "settings.json")
    assert s.concurrency_cap == 2
    assert s.extracts_root == CONSOLE_DIR / "extracts"
    assert (s.smtp_host, s.smtp_port, s.smtp_from, s.smtp_user, s.smtp_tls) == ("", 0, "", "", "starttls")

def test_round_trip(tmp_path):
    f = tmp_path / "settings.json"
    save_settings(f, AppSettings(
        extracts_root=Path("/mnt/x"), concurrency_cap=3,
        smtp_host="smtp.example.com", smtp_port=587, smtp_from="extracts@example.com",
        smtp_user="extracts@example.com", smtp_tls="ssl",
    ))
    s = load_settings(f)
    assert (s.extracts_root, s.concurrency_cap) == (Path("/mnt/x"), 3)
    assert (s.smtp_host, s.smtp_port, s.smtp_from, s.smtp_user, s.smtp_tls) == (
        "smtp.example.com", 587, "extracts@example.com", "extracts@example.com", "ssl")
