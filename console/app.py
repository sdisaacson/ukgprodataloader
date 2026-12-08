"""FastAPI app factory for the UKG extracts console."""

from pathlib import Path

from fastapi import FastAPI

from console import config


def create_app(
    *, tenants_root: Path | None = None, settings_file: Path | None = None
) -> FastAPI:
    tenants_root = tenants_root if tenants_root is not None else config.TENANTS_DIR
    settings_file = settings_file if settings_file is not None else config.SETTINGS_FILE

    app = FastAPI(title="UKG Extracts Console")
    app.state.tenants_root = tenants_root
    app.state.settings_file = settings_file

    # Permanently auth-exempt: the health probe must answer without login.
    @app.get("/healthz")
    def healthz() -> dict[str, bool]:
        return {"ok": True}

    return app
