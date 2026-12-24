# tests/console/test_rawtables.py
"""Grouped raw tables: the workspaces sidebar lists every extract table once
(company_pay_statements, not 96 part files) and files/data?table= serves all
parts of a group as one Arrow table."""

import json

import pytest
import pyarrow as pa
import pyarrow.ipc  # noqa: F401 — binds pa.ipc
from fastapi.testclient import TestClient

from console import auth, extractfiles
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

    class _State:
        is_signed_in = True
        payload = {"sub": "test-admin"}

    monkeypatch.setenv("ADMIN_USER_IDS", "test-admin")
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
    return app


@pytest.fixture()
def client(app):
    return TestClient(app)


def _setup(client, tmp_path):
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201, r.text
    r = client.post("/api/settings", json={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": 2,
    })
    assert r.status_code == 200 and r.json() == {"ok": True}


def _tables_dir(tmp_path):
    return tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"


def _seed_parts(tmp_path):
    d = _tables_dir(tmp_path) / "company_pay_statements"
    d.mkdir(parents=True, exist_ok=True)
    (d / "company_pay_statements.p0001.jsonl").write_text(
        '{"employee_id": "E1", "earnings": {"regular": 10}}\n'
        '{"employee_id": "E2", "earnings": {"regular": 20}}\n', encoding="utf-8")
    (d / "company_pay_statements.p0002.jsonl").write_text(
        '{"employee_id": "E1", "bonus": [1, 2]}\n', encoding="utf-8")
    single = _tables_dir(tmp_path) / "person_details"
    single.mkdir(parents=True, exist_ok=True)
    (single / "person_details.csv").write_text(
        "employee_id,first_name\nE1,Ann\n", encoding="utf-8")
    extractfiles.write_row_counts(_tables_dir(tmp_path))


def test_listing_groups_parts_into_one_table(client, tmp_path):
    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    assert r.status_code == 200, r.text
    raw = {t["name"]: t for t in r.json()["tables"] if t["kind"] == "rawtable"}
    assert set(raw) == {"company_pay_statements", "person_details"}
    pay = raw["company_pay_statements"]
    assert pay["parts"] == 2
    assert pay["rows"] == 3  # summed across parts
    assert raw["person_details"]["parts"] == 1
    assert raw["person_details"]["columns"] == ["employee_id", "first_name"]


def test_data_table_serves_concat_of_all_parts(client, tmp_path):
    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"table": "company_pay_statements"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/vnd.apache.arrow.file"
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert len(rows) == 3
    # part order preserved: p0001 (E1, E2 with earnings), then p0002 (E1 with bonus)
    assert rows[0]["employee_id"] == "E1"
    assert json.loads(rows[0]["earnings"]) == {"regular": 10}
    assert rows[0]["bonus"] is None  # union schema: missing -> null
    assert rows[2]["employee_id"] == "E1"
    assert json.loads(rows[2]["bonus"]) == [1, 2]
    assert rows[2]["earnings"] is None
    assert json.loads(rows[1]["earnings"]) == {"regular": 20}


def test_data_table_single_part_matches_file_serving(client, tmp_path):
    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"table": "person_details"})
    assert r.status_code == 200, r.text
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert rows == [{"employee_id": "E1", "first_name": "Ann"}]


def test_data_table_unknown_or_traversal_is_404(client, tmp_path):
    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    for name in ("nonexistent", "../x", "company_pay_statements/p0001", "."):
        r = client.get("/api/tenants/retail-department/files/data",
                       params={"table": name})
        assert r.status_code == 404, name
        assert "error" in r.json(), name


def test_data_table_concat_cache_rebuilds_when_corrupt(client, tmp_path):
    from console import joindata

    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"table": "company_pay_statements"})
    assert r.status_code == 200, r.text  # first pick builds the concat cache
    cache = joindata.raw_cache_path(
        tmp_path / "extracts", "retail-department", "company_pay_statements")
    assert cache is not None and cache.is_file()
    cache.write_bytes(b"garbage, not arrow")  # newer than its sources
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"table": "company_pay_statements"})
    assert r.status_code == 200, r.text
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert len(rows) == 3


def test_data_table_rename_applies_to_concat(client, tmp_path):
    _setup(client, tmp_path)
    _seed_parts(tmp_path)
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"table": "company_pay_statements",
                           "rename": "employee_id:emp"})
    assert r.status_code == 200, r.text
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert {row["emp"] for row in rows} == {"E1", "E2"}


def test_jsonl_groups_list_no_garbage_columns(client, tmp_path):
    _setup(client, tmp_path)
    d = _tables_dir(tmp_path) / "company_pay_statements"
    d.mkdir(parents=True, exist_ok=True)
    (d / "company_pay_statements.p0001.jsonl").write_text(
        '{"employee_id": "E1", "earnings": {"regular": 10}}\n', encoding="utf-8")
    extractfiles.write_row_counts(_tables_dir(tmp_path))
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    raw = {t["name"]: t for t in r.json()["tables"] if t["kind"] == "rawtable"}
    pay = raw["company_pay_statements"]
    # a jsonl first line parsed as csv yields garbage names — the join
    # builder must see nothing until the concat cache provides real columns
    assert pay["columns"] == []
    assert pay["cols"] is None
