"""Path and format constants for the UKG extracts console."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONSOLE_DIR = REPO_ROOT / "console"
TENANTS_DIR = CONSOLE_DIR / "tenants"
SETTINGS_FILE = CONSOLE_DIR / "settings.json"
TEMPLATES_DIR = CONSOLE_DIR / "templates"
OG_IMAGES_DIR = CONSOLE_DIR / "og"
# Roles persist by default beside the code; production composes point
# ROLES_FILE into a named volume so grants survive redeploys.
ROLES_FILE = Path(os.environ.get("ROLES_FILE", str(CONSOLE_DIR / "roles.json")))
PIPELINE_SCRIPT = REPO_ROOT / "ukg_extract_pipeline_dashboard.py"
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"

DEFAULT_BASE_URL = "https://servicet.ultipro.com"
UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"
