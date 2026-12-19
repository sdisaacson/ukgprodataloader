"""`python -m console` entry point: uvicorn serving the extracts console."""

import os

import uvicorn

from console import auth
from console.app import create_app


def build_server() -> uvicorn.Server:
    warning = auth.boot_check()  # refuse to boot without Clerk credentials
    if warning:
        print(f"WARNING: {warning}", flush=True)
    """Bind uvicorn to CONSOLE_HOST/CONSOLE_PORT (defaults 127.0.0.1:8000) serving create_app()."""
    uv_config = uvicorn.Config(
        create_app(),
        host=os.environ.get("CONSOLE_HOST", "127.0.0.1"),
        port=int(os.environ.get("CONSOLE_PORT", "8000")),
    )
    return uvicorn.Server(uv_config)


if __name__ == "__main__":
    build_server().run()
