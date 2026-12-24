# tests/console/test_api_workspaces.py
"""API-level workspaces endpoints: table listing (joined + raw) and
joined-cache Arrow serving, both behind guard_tenant."""

import pytest
import pyarrow as pa
import pyarrow.ipc  # noqa: F401 — binds pa.ipc
from fastapi.testclient import TestClient

from console import auth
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


def create_retail(client) -> None:
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201, r.text


def _use_extracts_root(client, tmp_path):
    r = client.post("/api/settings", json={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": 2,
    })
    assert r.status_code == 200 and r.json() == {"ok": True}


def _seed(tables_dir, table, header, rows=()):
    d = tables_dir / table
    d.mkdir(parents=True, exist_ok=True)
    body = "".join(r + "\n" for r in rows)
    (d / f"{table}.csv").write_text(header + "\n" + body, encoding="utf-8")


def _tables_dir(tmp_path):
    return tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"


def _setup(client, tmp_path):
    create_retail(client)
    _use_extracts_root(client, tmp_path)


def test_tables_lists_joined_and_raw(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    _seed(_tables_dir(tmp_path), "pay_register", "employee_id,check_amount",
          ["E1,100"])
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    assert r.status_code == 200, r.text
    tables = r.json()["tables"]
    joined = [t for t in tables if t["kind"] == "joined"]
    raw = [t for t in tables if t["kind"] == "rawtable"]
    assert [t["name"] for t in joined] == ["employees"]
    assert joined[0]["rows"] == 1 and joined[0]["stale"] is False
    register = next(t for t in raw if t["name"] == "pay_register")
    assert register["parts"] == 1
    assert register["cols"] == 2


def test_tables_empty_extracts_is_200_empty(client, tmp_path):
    _setup(client, tmp_path)
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    assert r.status_code == 200
    assert r.json() == {"tables": []}


def test_tables_cols_from_quoted_header(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", 'employee_id,"full,name"',
          ['E1,"a,b"'])
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    raw = {t["name"]: t for t in r.json()["tables"] if t["kind"] == "rawtable"}
    assert raw["person_details"]["cols"] == 2  # parsed fields, not commas


def test_data_serves_joined_arrow(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    assert client.get(
        "/api/tenants/retail-department/workspaces/tables").status_code == 200
    r = client.get("/api/tenants/retail-department/workspaces/data?table=employees")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.apache.arrow.file"
    reader = pa.ipc.open_file(pa.BufferReader(r.content))
    rows = reader.read_all().to_pylist()
    assert rows == [{"employee_id": "E1", "person__first_name": "Ann"}]


def test_data_unknown_table_is_404(client, tmp_path):
    _setup(client, tmp_path)
    for name in ("nonexistent", "../x", "raw:pay_register"):
        r = client.get(
            "/api/tenants/retail-department/workspaces/data",
            params={"table": name},
        )
        assert r.status_code == 404, name
        # app.py flattens HTTPException dict details into the body
        assert r.json() == {"error": "unknown table"}, name


def test_data_refreshes_stale_cache(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    assert client.get(
        "/api/tenants/retail-department/workspaces/tables").status_code == 200
    # a run finished after the page loaded: newer source, direct data call
    csv = _tables_dir(tmp_path) / "person_details" / "person_details.csv"
    csv.write_text("employee_id,first_name\nE1,Ann\nE2,Ben\n", encoding="utf-8")
    r = client.get("/api/tenants/retail-department/workspaces/data?table=employees")
    assert r.status_code == 200
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert len(rows) == 2  # served fresh, not the stale one-row cache


def test_data_rebuilds_corrupt_cache(client, tmp_path):
    from console import joindata

    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    assert client.get(
        "/api/tenants/retail-department/workspaces/tables").status_code == 200
    cache = joindata.cache_path(
        tmp_path / "extracts", "retail-department", "employees")
    cache.write_bytes(b"garbage, not arrow")  # newer than sources: never stale
    r = client.get("/api/tenants/retail-department/workspaces/data?table=employees")
    assert r.status_code == 200
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert rows == [{"employee_id": "E1", "person__first_name": "Ann"}]


def test_tables_survives_refresh_failure(client, tmp_path, monkeypatch):
    from console import joindata

    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "pay_register", "employee_id,check_amount",
          ["E1,100"])
    def _boom(*a, **k):
        raise OSError("boom")
    monkeypatch.setattr(joindata, "refresh", _boom)
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    assert r.status_code == 200  # raw listing survives a joined-table failure
    tables = r.json()["tables"]
    assert [t["kind"] for t in tables] == ["rawtable"]


def test_tables_listing_includes_columns(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    r = client.get("/api/tenants/retail-department/workspaces/tables")
    tables = r.json()["tables"]
    joined = next(t for t in tables if t["kind"] == "joined")
    assert joined["columns"] == ["employee_id", "person__first_name"]
    raw = next(t for t in tables if t["kind"] == "rawtable")
    assert raw["columns"] == ["employee_id", "first_name"]


def test_file_data_rename_serves_renamed_arrow(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    r = client.get("/api/tenants/retail-department/files/data",
                   params={"file": "person_details/person_details.csv",
                           "rename": "employee_id:emp"})
    assert r.status_code == 200, r.text
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert rows == [{"emp": "E1", "first_name": "Ann"}]


def test_file_data_rename_malformed_is_400(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    for bad in ("employee_id", ":x", "employee_id:", "a:b,a:c",
                "employee_id:emp,first_name:emp"):
        r = client.get("/api/tenants/retail-department/files/data",
                       params={"file": "person_details/person_details.csv",
                               "rename": bad})
        assert r.status_code == 400, bad
        assert "error" in r.json(), bad


def test_workspaces_data_rename_and_unknown_column(client, tmp_path):
    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann"])
    assert client.get(
        "/api/tenants/retail-department/workspaces/tables").status_code == 200
    r = client.get("/api/tenants/retail-department/workspaces/data",
                   params={"table": "employees", "rename": "employee_id:emp"})
    assert r.status_code == 200, r.text
    rows = pa.ipc.open_file(pa.BufferReader(r.content)).read_all().to_pylist()
    assert rows == [{"emp": "E1", "person__first_name": "Ann"}]
    bad = client.get("/api/tenants/retail-department/workspaces/data",
                     params={"table": "employees", "rename": "nope:x"})
    assert bad.status_code == 400
    assert "error" in bad.json()


def test_workspaces_data_rename_preserves_batches(client, tmp_path):
    # streaming rename walks record batches one at a time (a full
    # read_all() of the real pay cache peaked ~1.28 GB); batch count in the
    # response is the observable that pins that path
    import pyarrow.ipc  # noqa: F401 — binds pa.ipc
    from console import joindata

    _setup(client, tmp_path)
    _seed(_tables_dir(tmp_path), "person_details", "employee_id,first_name",
          ["E1,Ann", "E2,Ben", "E3,Cyd"])
    assert client.get(
        "/api/tenants/retail-department/workspaces/tables").status_code == 200
    cache = joindata.cache_path(
        tmp_path / "extracts", "retail-department", "employees")
    table = pa.ipc.open_file(pa.BufferReader(cache.read_bytes())).read_all()
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, table.schema) as writer:
        for batch in table.to_batches(max_chunksize=1):
            writer.write_batch(batch)
    cache.write_bytes(sink.getvalue().to_pybytes())
    r = client.get("/api/tenants/retail-department/workspaces/data",
                   params={"table": "employees", "rename": "employee_id:emp"})
    assert r.status_code == 200, r.text
    reader = pa.ipc.open_file(pa.BufferReader(r.content))
    assert reader.num_record_batches == 3
    assert [row["emp"] for row in reader.read_all().to_pylist()] == ["E1", "E2", "E3"]
