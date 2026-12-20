# tests/console/test_api_files.py
"""API-level extract-files endpoints: listing shape, compress flow, delete,
downloads, viewer meta/data, and passphrase isolation."""

import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import auth, compress
from console.app import create_app

NEW_TENANT_FORM = {
    "display_name": "Retail Department",
    "base_url": "https://servicet.ultipro.com",
    "api_key": "SEKRIT-KEY",
    "client_id": "SEKRIT-CLIENT",
    "username": "SEKRIT-USER",
    "password": "SEKRIT-PW",
}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    app = create_app(tenants_root=tmp_path / "tenants", settings_file=tmp_path / "settings.json")
    app.dependency_overrides[auth.require_auth] = lambda: None
    return app


@pytest.fixture()
def client(app):
    return TestClient(app)


def create_retail(client) -> None:
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201, r.text


def _seed_extract(tmp_path, tables=("pay_register", "person_details")):
    tables_dir = tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    for t in tables:
        d = tables_dir / t
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{t}.csv").write_text("a,b\n1,2\n", encoding="utf-8")


def _use_extracts_root(client, tmp_path):
    # the legacy form route until Task 3 adds POST /api/settings
    r = client.post("/settings", data={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": "2",
    }, follow_redirects=True)
    assert r.status_code == 200


def _tenant_dir(tmp_path):
    return tmp_path / "tenants" / "retail-department"


def _wait_compress(tmp_path, state="done", timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if compress.read_status(_tenant_dir(tmp_path)).state == state:
            return
        time.sleep(0.05)
    pytest.fail(f"compress not {state}: {compress.read_status(_tenant_dir(tmp_path))!r}")


def test_files_get_shape(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    data = client.get("/api/tenants/retail-department/files").json()
    assert [f["name"] for f in data["files"]] == ["pay_register.csv", "person_details.csv"]
    assert data["files"][0]["rel"] == "pay_register/pay_register.csv"
    assert data["batches"] == []
    assert data["compress"]["state"] == "idle"
    assert data["passphrase"] is None
    assert data["smtp_ready"] is False
    assert data["contact_email"] == ""


def test_compress_start_and_double_post(client, tmp_path, monkeypatch):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    r = client.post("/api/tenants/retail-department/compress", json={"tables": ["pay_register"]})
    assert r.status_code == 202 and r.json()["state"] == "running"
    _wait_compress(tmp_path)
    r = client.post("/api/tenants/retail-department/compress", json={"tables": ["pay_register"]})
    assert r.status_code == 404  # originals deleted: no files left for the table
    assert r.json() == {"error": "no-files"}


def test_compress_empty_selection(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    r = client.post("/api/tenants/retail-department/compress", json={"tables": []})
    assert r.status_code == 422 and r.json() == {"error": "no-tables"}


def test_delete_and_delete_while_active(client, tmp_path, monkeypatch):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    real = compress.encrypt_tables

    def slow(*a, **k):
        time.sleep(1.0)
        return real(*a, **k)

    monkeypatch.setattr(compress, "encrypt_tables", slow)
    r = client.post("/api/tenants/retail-department/compress", json={"tables": ["pay_register"]})
    assert r.status_code == 202
    r = client.post("/api/tenants/retail-department/compressed/delete", json={})
    assert r.status_code == 409 and r.json() == {"error": "compress-active"}
    _wait_compress(tmp_path)
    enc = tmp_path / "extracts" / "retail-department" / "encrypted"
    assert enc.exists()
    r = client.post("/api/tenants/retail-department/compressed/delete", json={})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert not enc.exists()


def test_download_serves_attachment_and_blocks_traversal(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _run_one_batch(tmp_path)
    batch = compress.read_status(_tenant_dir(tmp_path)).batch_id
    r = client.get(f"/api/tenants/retail-department/files/download?batch={batch}&name=pay_register.zip")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert client.get(f"/api/tenants/retail-department/files/download?batch=../../etc&name=passwd").status_code == 404


def test_view_meta_and_data(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    meta = client.get("/api/tenants/retail-department/files/view-meta?file=pay_register/pay_register.csv")
    assert meta.status_code == 200
    assert meta.json()["columns"] == {"a": {"fg_mode": "color", "fg_color": "#60a5fa"},
                                      "b": {"fg_mode": "color", "fg_color": "#60a5fa"}}
    data = client.get("/api/tenants/retail-department/files/data?file=pay_register/pay_register.csv")
    assert data.status_code == 200
    assert data.headers["content-type"] == "application/vnd.apache.arrow.file"


def test_passphrase_isolated(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _run_one_batch(tmp_path)
    pw = compress.RESULTS[compress.read_status(_tenant_dir(tmp_path)).batch_id]
    files_page = client.get("/api/tenants/retail-department/files").text
    assert pw in files_page
    for path in ("/api/tenants", "/api/tenants/retail-department", "/api/settings"):
        assert pw not in client.get(path).text


def _run_one_batch(tmp_path):
    _seed_extract(tmp_path)
    compress.start_compress(
        tenants_root=tmp_path / "tenants", slug="retail-department",
        extracts_root=tmp_path / "extracts", tables=["pay_register"])
    _wait_compress(tmp_path)
