"""Path and format constants for the UKG extracts console."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONSOLE_DIR = REPO_ROOT / "console"
TENANTS_DIR = CONSOLE_DIR / "tenants"
SETTINGS_FILE = CONSOLE_DIR / "settings.json"
TEMPLATES_DIR = CONSOLE_DIR / "templates"
OG_IMAGES_DIR = CONSOLE_DIR / "og"
ROLES_FILE = CONSOLE_DIR / "roles.json"
PIPELINE_SCRIPT = REPO_ROOT / "ukg_extract_pipeline_dashboard.py"
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"

DEFAULT_BASE_URL = "https://servicet.ultipro.com"
UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"
