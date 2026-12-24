# tests/console/test_api_files.py
"""API-level extract-files endpoints: listing shape, compress flow, delete,
downloads, viewer meta/data, and passphrase isolation."""

import json
import os
import time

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
    # The real auth seam: every request verifies as this admin test user.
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


def _seed_extract(tmp_path, tables=("pay_register", "person_details")):
    tables_dir = tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    for t in tables:
        d = tables_dir / t
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{t}.csv").write_text("a,b\n1,2\n", encoding="utf-8")


def _use_extracts_root(client, tmp_path):
    r = client.post("/api/settings", json={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": 2,
    })
    assert r.status_code == 200 and r.json() == {"ok": True}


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


def _seed_sftp_done(tmp_path) -> None:
    """A delivered-state marker, in the shape a stale tenant dir can carry."""
    (_tenant_dir(tmp_path) / "sftp_upload.json").write_text(
        json.dumps({"state": "done", "started": "2026-12-21T03:42:52", "ended": None}),
        encoding="utf-8",
    )


def _seed_delivered_batch(tmp_path, mtime: int):
    batch = tmp_path / "extracts" / "retail-department" / "encrypted" / "20261221-0342"
    batch.mkdir(parents=True, exist_ok=True)
    (batch / "pay_register.zip").write_bytes(b"PK\x03\x04")
    os.utime(batch, (mtime, mtime))
    return batch


def test_delivered_state_without_batches_shows_raw_files(client, tmp_path):
    """A bare sftp 'done' (stale schema, no batch) must not hide raw extracts:
    there are no archives to show in their place, so the files look missing."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    _seed_sftp_done(tmp_path)
    data = client.get("/api/tenants/retail-department/files").json()
    assert [f["name"] for f in data["files"]] == ["pay_register.csv", "person_details.csv"]


def test_delivered_batch_newer_than_raw_hides_raw_files(client, tmp_path):
    """The original intent stands: once a newer archive batch is delivered,
    the encrypted archives replace the raw listing."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    _seed_sftp_done(tmp_path)
    _seed_delivered_batch(tmp_path, mtime=2_000_000_000)  # newer than any raw file
    data = client.get("/api/tenants/retail-department/files").json()
    assert data["files"] == []


def test_new_run_after_delivery_shows_raw_files(client, tmp_path):
    """A run that finished after the last delivery is undelivered data —
    hiding it made a fresh extract look missing."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    _seed_sftp_done(tmp_path)
    _seed_delivered_batch(tmp_path, mtime=1_000_000_000)  # older than the raw csv
    data = client.get("/api/tenants/retail-department/files").json()
    assert [f["name"] for f in data["files"]] == ["pay_register.csv", "person_details.csv"]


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


def test_compress_double_post_while_in_flight_is_409(client, tmp_path, monkeypatch):
    """Review focus: a double POST (double-click) must 409 compress-active,
    not start two jobs. Holds the first job in flight across the second POST."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path, tables=("pay_register", "person_details"))
    real = compress.encrypt_tables

    def slow(*a, **k):
        time.sleep(1.0)
        return real(*a, **k)

    monkeypatch.setattr(compress, "encrypt_tables", slow)
    r = client.post("/api/tenants/retail-department/compress", json={"tables": ["pay_register"]})
    assert r.status_code == 202
    r = client.post("/api/tenants/retail-department/compress", json={"tables": ["person_details"]})
    assert r.status_code == 409 and r.json() == {"error": "compress-active"}
    _wait_compress(tmp_path)
    # exactly one batch materialized
    batches = list((tmp_path / "extracts" / "retail-department" / "encrypted").iterdir())
    assert len(batches) == 1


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
    assert client.get("/api/tenants/retail-department/files/download?batch=../../etc&name=passwd").status_code == 404
    assert client.get(f"/api/tenants/retail-department/files/download?batch={batch}&name=../x.zip").status_code == 404


# --- data endpoint depth (migrated from the legacy files-page tests) ---

def _tables_dir(tmp_path):
    return tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"


def test_data_csv_columns_are_strings(client, tmp_path):
    """Spec: CSV values display as the DBAs' contract wrote them — '4500.00'
    must not lose its trailing zeros to type inference."""
    import pyarrow as pa
    import pyarrow.ipc as ipc

    create_retail(client)
    _use_extracts_root(client, tmp_path)
    f = _tables_dir(tmp_path) / "pay_register" / "pay_register.csv"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("employee,amount\nADJ,4500.00\n", encoding="utf-8")
    r = client.get("/api/tenants/retail-department/files/data?file=pay_register/pay_register.csv")
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.schema.field("amount").type == pa.string()
    assert table.column("amount").to_pylist() == ["4500.00"]


def test_data_malformed_file_is_400_not_500(client, tmp_path):
    """Partially-written or corrupt files exist (live runs, crashed runs);
    viewing one must answer 4xx with the parse message, never 500."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    f = _tables_dir(tmp_path) / "pay_register" / "pay_register.csv"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"a,b\n\xff\xfe,broken-utf8\n")
    r = client.get("/api/tenants/retail-department/files/data?file=pay_register/pay_register.csv")
    assert 400 <= r.status_code < 500
    assert r.status_code != 500


def test_data_jsonl_nested_arrays_are_stringified(client, tmp_path):
    """Perspective's engine cannot zip ragged list columns (deductions(5) vs
    earnings(3) in one row). Nested values must ship as JSON strings so the
    grid renders; top-level columns stay as-is."""
    import json as _json

    import pyarrow as pa
    import pyarrow.ipc as ipc

    create_retail(client)
    _use_extracts_root(client, tmp_path)
    f = _tables_dir(tmp_path) / "company_pay_statements" / "company_pay_statements.00001.CABIWK.p0001.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(
        '{"employee": "E1", "deductions": [1, 2, 3], "earnings": [1]}\n'
        '{"employee": "E2", "deductions": [], "earnings": [4, 5]}\n',
        encoding="utf-8",
    )
    r = client.get("/api/tenants/retail-department/files/data?file=company_pay_statements/company_pay_statements.00001.CABIWK.p0001.jsonl")
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.schema.field("employee").type == pa.string()
    assert table.column("employee").to_pylist() == ["E1", "E2"]
    for nested in ("deductions", "earnings"):
        assert table.schema.field(nested).type == pa.string(), nested
    assert _json.loads(table.column("deductions").to_pylist()[0]) == [1, 2, 3]


@pytest.mark.parametrize("bad", [
    "../../secrets", "_dlt_loads/x.jsonl", "company_pay_statements/notes.csv",
    "a/b/c.csv", "/etc/passwd", "company_pay_statements",
])
def test_data_traversal_is_404(client, tmp_path, bad):
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _seed_extract(tmp_path)
    assert client.get(
        "/api/tenants/retail-department/files/data", params={"file": bad}
    ).status_code == 404


# --- numeric-column helpers (moved into console.api at the cutover) ---

def test_numeric_csv_columns_mark_only_all_numeric_columns(tmp_path):
    from console.api import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_text("employee,amount,code,empty,mixed\nADJ,4500.00,610,,1\nXY2,12.5,300,N/A,x\n")
    assert _numeric_csv_columns(f) == ["amount", "code"]


def test_numeric_csv_columns_empty_or_headerless(tmp_path):
    from console.api import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_text("a,b\n,\n")
    assert _numeric_csv_columns(f) == []
    g = tmp_path / "y.csv"
    g.write_text("")
    assert _numeric_csv_columns(g) == []


def test_numeric_csv_columns_survives_broken_utf8(tmp_path):
    from console.api import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_bytes(b"a,b\n\xff\xfe,x\n")
    assert _numeric_csv_columns(f) == []


def test_numeric_jsonl_columns_follow_value_types(tmp_path):
    from console.api import _numeric_jsonl_columns

    f = tmp_path / "x.jsonl"
    f.write_text('{"a": 1, "b": "x", "c": true, "d": null}\n{"a": 2.5, "d": 3}\n')
    # nulls are blanks: they don't disqualify a column, same as empty CSV cells
    assert _numeric_jsonl_columns(f) == ["a", "d"]


def test_numeric_jsonl_columns_survives_broken_lines(tmp_path):
    from console.api import _numeric_jsonl_columns

    f = tmp_path / "x.jsonl"
    f.write_text('{"a": 1}\nnot json\n{"a": "s"}\n')
    assert _numeric_jsonl_columns(f) == []


# --- passphrase discipline (migrated from the legacy compress page tests) ---

def test_passphrase_never_written_under_tenant_dir(client, tmp_path):
    """The passphrase transits memory only: after a batch, no file under the
    tenant dir may contain it."""
    create_retail(client)
    _use_extracts_root(client, tmp_path)
    _run_one_batch(tmp_path)
    pw = compress.RESULTS[compress.read_status(_tenant_dir(tmp_path)).batch_id]
    leaked = [f for f in _tenant_dir(tmp_path).rglob("*")
              if f.is_file() and pw in f.read_text(encoding="utf-8", errors="ignore")]
    assert leaked == []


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


def test_tenant_detail_row_counts_are_read_only_until_triggered(client, tmp_path):
    create_retail(client)
    _seed_extract(tmp_path)
    _use_extracts_root(client, tmp_path)
    tables_dir = (
        tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    assert not (tables_dir / "row_counts.json").exists()
    r = client.get("/api/tenants/retail-department")
    assert r.status_code == 200, r.text
    # read-only: counting a big tenant's files must never run in the request
    assert r.json()["row_counts"] is None
    assert not (tables_dir / "row_counts.json").exists()


def test_rowcounts_trigger_counts_in_background(client, tmp_path):
    create_retail(client)
    _seed_extract(tmp_path)
    _use_extracts_root(client, tmp_path)
    r = client.post("/api/tenants/retail-department/rowcounts")
    assert r.status_code == 202, r.text
    tables_dir = (
        tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    for _ in range(100):
        if (tables_dir / "row_counts.json").is_file():
            break
        time.sleep(0.05)
    counts = client.get("/api/tenants/retail-department").json()["row_counts"]
    assert counts["files"]["person_details/person_details.csv"] == 1
    assert counts["files"]["pay_register/pay_register.csv"] == 1
    assert counts["total_rows"] == 2


def test_tenant_detail_reconciliation_is_null_until_computed(client, tmp_path):
    create_retail(client)
    _seed_extract(tmp_path)
    _use_extracts_root(client, tmp_path)
    r = client.get("/api/tenants/retail-department")
    assert r.status_code == 200, r.text
    # read-only: a big tenant's page load must never trigger the parse
    assert r.json()["reconciliation"] is None


def test_reconciliation_trigger_computes_in_background(client, tmp_path):
    create_retail(client)
    _seed_extract(tmp_path)
    _use_extracts_root(client, tmp_path)
    r = client.post("/api/tenants/retail-department/reconciliation")
    assert r.status_code == 202, r.text
    tables_dir = (
        tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    for _ in range(100):  # tiny fixture: background thread finishes fast
        if (tables_dir / "reconciliation.json").is_file():
            break
        time.sleep(0.05)
    report = client.get("/api/tenants/retail-department").json()["reconciliation"]
    assert report is not None and len(report["checks"]) == 6
    assert report["ok"] is False  # roster table missing from this seed


def test_reconciliation_trigger_recomputes_even_when_fresh(client, tmp_path):
    create_retail(client)
    _seed_extract(tmp_path)
    _use_extracts_root(client, tmp_path)
    tables_dir = (
        tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    # a genuinely fresh report (just written from the current files) must
    # not stop an explicit re-run: the manifest has to be regenerated anyway
    from console import reconcile as _rec

    _rec.write_reconciliation(tables_dir)
    manifest = tables_dir / "reconciliation.json"
    first = manifest.read_text(encoding="utf-8")
    r = client.post("/api/tenants/retail-department/reconciliation")
    assert r.status_code == 202, r.text
    data = first
    for _ in range(100):
        data = manifest.read_text(encoding="utf-8")
        if data != first:
            break
        time.sleep(0.05)
    assert data != first  # recomputed despite being fresh
