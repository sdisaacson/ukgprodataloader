# tests/console/test_routes_compress.py
"""Route-level tests for the compress & encrypt feature: controls, flow,
download, delete, and the guards around them."""

import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import compress, auth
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
def client(tmp_path, monkeypatch):
    """Auth'd TestClient over a tmp workspace."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    tenants_root = tmp_path / "tenants"
    app = create_app(tenants_root=tenants_root, settings_file=tmp_path / "settings.json")
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None  # signed in as a test user
    return c


def create_retail(client) -> None:
    r = client.post("/tenants/new", data=NEW_TENANT_FORM, follow_redirects=False)
    assert r.status_code == 302, r.text


def _use_extracts_root(client, tmp_path):
    """Point the app's extracts root at the tmp extracts tree."""
    r = client.post("/settings", data={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": "2",
    }, follow_redirects=False)
    assert r.status_code == 302


def _seed_extract(tmp_path):
    tables_dir = tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    pr = tables_dir / "pay_register"
    pr.mkdir(parents=True, exist_ok=True)
    (pr / "pay_register.csv").write_text("a,b\n1,2\n", encoding="utf-8")


def _tenant_dir(tmp_path):
    return tmp_path / "tenants" / "retail-department"


def _wait_compress_done(tmp_path, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if compress.read_status(_tenant_dir(tmp_path)).state == "done":
            return
        time.sleep(0.05)
    pytest.fail(f"compress not done; last={compress.read_status(_tenant_dir(tmp_path))!r}")


def test_files_page_shows_controls(client):
    create_retail(client)
    page = client.get("/tenants/retail-department/files").text
    assert 'id="compress-form"' in page and 'id="delete-compressed-form"' in page
    assert "Compress and Encrypt" in page and "Delete compressed files" in page
    assert "Compress All" in page
    assert 'id="compress-confirm"' in page and 'id="delete-compressed-confirm"' in page


def test_compress_flow_end_to_end(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    page = client.get("/tenants/retail-department/files").text
    assert 'value="pay_register"' in page  # per-table checkbox
    r = client.post("/tenants/retail-department/compress",
                    data={"tables": "pay_register"}, follow_redirects=False)
    assert r.status_code == 302 and "error=" not in r.headers["location"]
    assert "passphrase=" not in r.headers["location"]
    _wait_compress_done(tmp_path)
    page = client.get("/tenants/retail-department/files").text
    assert "pay_register.zip" in page and "download" in page
    status = compress.read_status(_tenant_dir(tmp_path))
    pw = compress.RESULTS[status.batch_id]
    assert pw in page  # once-panel renders from memory
    # the passphrase must exist nowhere on disk under the tenant dir (memory only)
    leaked = [f for f in _tenant_dir(tmp_path).rglob("*")
              if f.is_file() and pw in f.read_text(encoding="utf-8", errors="ignore")]
    assert leaked == []
    batch = status.batch_id
    dl = client.get(f"/tenants/retail-department/files/download?batch={batch}&name=pay_register.zip")
    assert dl.status_code == 200 and "attachment" in dl.headers["content-disposition"]
    # traversal is refused
    assert client.get(
        "/tenants/retail-department/files/download?batch=../../etc&name=passwd"
    ).status_code == 404
    assert client.get(
        f"/tenants/retail-department/files/download?batch={batch}&name=../x.zip"
    ).status_code == 404


def test_compress_empty_selection_error(client):
    create_retail(client)
    r = client.post("/tenants/retail-department/compress", data={"tables": ""},
                    follow_redirects=False)
    assert "error=" in r.headers["location"]


def _run_one_batch(tmp_path):
    _seed_extract(tmp_path)
    st = compress.start_compress(
        tenants_root=tmp_path / "tenants", slug="retail-department",
        extracts_root=tmp_path / "extracts", tables=["pay_register"])
    _wait_compress_done(tmp_path)
    return st


def test_delete_compressed(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _run_one_batch(tmp_path)
    enc = tmp_path / "extracts" / "retail-department" / "encrypted"
    assert enc.exists() and any(enc.iterdir())
    r = client.post("/tenants/retail-department/compressed/delete", data={}, follow_redirects=False)
    assert r.status_code == 302 and "error=" not in r.headers["location"]
    assert not enc.exists()


def test_delete_refused_while_compressing(client, tmp_path, monkeypatch):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    real = compress.encrypt_tables

    def slow(*a, **k):  # keep the job running across the delete attempt
        time.sleep(1.0)
        return real(*a, **k)

    monkeypatch.setattr(compress, "encrypt_tables", slow)
    r = client.post("/tenants/retail-department/compress",
                    data={"tables": "pay_register"}, follow_redirects=False)
    assert r.status_code == 302
    r = client.post("/tenants/retail-department/compressed/delete", data={}, follow_redirects=False)
    assert "error=compress-active" in r.headers["location"]
    _wait_compress_done(tmp_path)


def test_files_page_shows_refusals(client):
    create_retail(client)
    r = client.post("/tenants/retail-department/compress", data={"tables": ""},
                    follow_redirects=True)
    assert "no-tables" in r.text


def test_passphrase_panel_notes_skipped_email(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _run_one_batch(tmp_path)
    page = client.get("/tenants/retail-department/files").text
    assert "SMTP is not configured" in page
    # once a contact email is set, the note names that instead
    r = client.post("/tenants/retail-department/settings", data={
        "display_name": "", "base_url": "https://servicet.ultipro.com", "api_key": "",
        "client_id": "", "username": "", "password": "",
        "contact_email": "billing@customer.example",
    }, follow_redirects=False)
    assert r.status_code == 302
    page = client.get("/tenants/retail-department/files").text
    assert "No contact email" not in page or "billing@customer.example" in page


def test_files_page_is_one_table(client, tmp_path):
    """One table: group rows carry the checkbox + table name; fixed columns
    keep size and view aligned across every group."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    tables_dir = tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    pd = tables_dir / "person_details"
    pd.mkdir(parents=True, exist_ok=True)
    (pd / "person_details.csv").write_text("id\n7\n", encoding="utf-8")
    page = client.get("/tenants/retail-department/files").text
    assert page.count('<table class="files files-table">') == 1  # a single table
    assert page.index('id="compress-all"') < page.index("pay_register.csv")
    # group row: checkbox then table name, before that group's file rows
    i = page.index('value="pay_register"')
    assert i < page.index("<strong>pay_register</strong>") < page.index("pay_register.csv</td>")
    j = page.index('value="person_details"')
    assert j < page.index("<strong>person_details</strong>")
    # the old per-table heading layout is gone
    assert "table-heading" not in page and "files-controls" not in page
