import uvicorn

from console.__main__ import build_server


def test_build_server(monkeypatch):
    """build_server() returns a uvicorn.Server on the pinned defaults; env overrides win."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")  # create_app() needs a password
    monkeypatch.delenv("CONSOLE_HOST", raising=False)
    monkeypatch.delenv("CONSOLE_PORT", raising=False)
    server = build_server()
    assert isinstance(server, uvicorn.Server)
    assert server.config.host == "127.0.0.1"
    assert server.config.port == 8000

    monkeypatch.setenv("CONSOLE_HOST", "0.0.0.0")
    monkeypatch.setenv("CONSOLE_PORT", "8123")
    server = build_server()
    assert server.config.host == "0.0.0.0"
    assert server.config.port == 8123
