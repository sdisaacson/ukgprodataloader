"""Files listing, Arrow data endpoint, gated static — auth, 404s, traversal."""

import json
import pathlib
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.ipc as ipc
import pytest
from fastapi.testclient import TestClient

from console import runner, auth
from console.app import create_app

STUB = Path(__file__).parent / "stub_pipeline.py"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Auth'd TestClient over a tmp workspace (mirror of test_routes_flow's)."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    monkeypatch.setattr(runner, "DEFAULT_CMD", [sys.executable, str(STUB)])
    app = create_app(
        tenants_root=tmp_path / "tenants", settings_file=tmp_path / "settings.json"
    )
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None  # signed in as a test user
    deadline = time.monotonic() + 10
    while runner.RUNS and time.monotonic() < deadline:
        time.sleep(0.05)
    return c


@pytest.fixture()
def seeded_client(client, tmp_path):
    extracts = tmp_path / "extracts"
    tables = extracts / "retail-department" / "data_extracts" / "ukg_extracts"
    (tables / "paygroup_payperiods").mkdir(parents=True)
    (tables / "paygroup_payperiods" / "paygroup_payperiods.csv").write_text("a,b\n1,2\n")
    (tables / "company_pay_statements").mkdir(parents=True)
    (tables / "company_pay_statements" / "company_pay_statements.00001.CABIWK.p0001.jsonl").write_text('{"a":1}\n')
    (tmp_path / "settings.json").write_text(json.dumps(
        {"extracts_root": str(extracts), "concurrency_cap": 1}))
    r = client.post("/tenants/new", data={
        "display_name": "Retail Department",
        "base_url": "https://servicet.ultipro.com",
    }, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/tenants/retail-department"
    return client


def test_files_page_lists_completed_data(seeded_client):
    page = seeded_client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert "paygroup_payperiods.csv" in page.text
    assert "company_pay_statements.00001.CABIWK.p0001.jsonl" in page.text


def test_files_page_sizes_are_human_readable(seeded_client):
    from console.extractfiles import format_bytes

    tables = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    f = tables / "paygroup_payperiods" / "paygroup_payperiods.csv"
    f.write_text("a,b\n1,2\n" + "pad," + "x" * 2556 + "\n")  # 2569 bytes -> "2.5 KB"
    page = seeded_client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert format_bytes(f.stat().st_size) in page.text
    assert f'title="{f.stat().st_size} bytes"' in page.text
    assert ">8 B<" in page.text  # the 8-byte jsonl page file


def test_files_page_large_group_renders_all_rows(seeded_client):
    """The single-table layout shows every row of a large group (the old
    per-group <details> collapse was dropped with it)."""
    tables = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    )
    stage = tables / "company_pay_statements"
    for i in range(2, 13):
        (stage / f"company_pay_statements.{i:05d}.CABIWK.p{i:04d}.jsonl").write_text('{"a":1}\n')
    page = seeded_client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert page.text.count('<table class="files files-table">') == 1
    assert "12 files" in page.text
    assert page.text.count(".p0012.jsonl</td>") == 1  # the last row renders, no collapse
    # collapsed rows are still in the markup
    assert "company_pay_statements.00012.CABIWK.p0012.jsonl" in page.text
    assert "<strong>company_pay_statements</strong> <small>· 12 files</small>" in page.text
    assert "<strong>paygroup_payperiods</strong> <small>· 1 file</small>" in page.text


def test_files_page_empty_tenant_renders(client):
    client.post("/tenants/new", data={
        "display_name": "Retail Department",
        "base_url": "https://servicet.ultipro.com",
    }, follow_redirects=False)
    page = client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert "No completed extracts yet" in page.text


def test_unknown_slug_404(client):
    assert client.get("/tenants/nope/files").status_code == 404
    assert client.get("/tenants/nope/files/data", params={"file": "a/b.csv"}).status_code == 404


def test_data_endpoint_serves_arrow(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.apache.arrow.file")
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    # every CSV column reads as string — values display exactly as written
    assert table.schema.field("a").type == pa.string()
    assert table.column("a").to_pylist() == ["1"]


def test_data_endpoint_jsonl_page(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "company_pay_statements/company_pay_statements.00001.CABIWK.p0001.jsonl"},
    )
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.column("a").to_pylist() == [1]


@pytest.mark.parametrize("bad", [
    "../../secrets", "_dlt_loads/x.jsonl", "company_pay_statements/notes.csv",
    "a/b/c.csv", "/etc/passwd", "company_pay_statements",
])
def test_data_endpoint_traversal_is_404(seeded_client, bad):
    assert seeded_client.get(
        "/tenants/retail-department/files/data", params={"file": bad}
    ).status_code == 404


def test_data_endpoint_missing_file_param_is_422(seeded_client):
    assert seeded_client.get("/tenants/retail-department/files/data").status_code == 422


def test_viewer_page_renders(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/view",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    assert "perspective-viewer" in r.text


def test_viewer_page_embeds_numeric_columns(seeded_client):
    """The viewer tints numeric columns light blue via columns_config; the
    page gets the per-column styles from the server because CSV columns
    arrive as strings."""
    f = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
        / "paygroup_payperiods" / "paygroup_payperiods.csv"
    )
    f.write_text("employee,amount\nADJ,4500.00\n")
    r = seeded_client.get(
        "/tenants/retail-department/files/view",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    assert "columns_config" in r.text
    cfg = _embedded_numeric_config(r.text)
    assert set(cfg) == {"amount"}
    assert cfg["amount"]["fg_mode"] == "color"
    assert cfg["amount"]["fg_color"].startswith("#")


def _embedded_numeric_config(page_text):
    """Pull the columns_config literal the viewer template embeds."""
    import json
    import re

    m = re.search(r"columns_config: (\{.*?\}),\n", page_text, re.S)
    return json.loads(m.group(1)) if m else {}


def test_numeric_csv_columns_mark_only_all_numeric_columns(tmp_path):
    from console.routes import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_text("employee,amount,code,empty,mixed\nADJ,4500.00,610,,1\nXY2,12.5,300,N/A,x\n")
    assert _numeric_csv_columns(f) == ["amount", "code"]


def test_numeric_csv_columns_empty_or_headerless(tmp_path):
    from console.routes import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_text("a,b\n,\n")
    assert _numeric_csv_columns(f) == []
    g = tmp_path / "y.csv"
    g.write_text("")
    assert _numeric_csv_columns(g) == []


def test_numeric_csv_columns_survives_broken_utf8(tmp_path):
    from console.routes import _numeric_csv_columns

    f = tmp_path / "x.csv"
    f.write_bytes(b"a,b\n\xff\xfe,x\n")
    assert _numeric_csv_columns(f) == []


def test_numeric_jsonl_columns_follow_value_types(tmp_path):
    from console.routes import _numeric_jsonl_columns

    f = tmp_path / "x.jsonl"
    f.write_text('{"a": 1, "b": "x", "c": true, "d": null}\n{"a": 2.5, "d": 3}\n')
    # nulls are blanks: they don't disqualify a column, same as empty CSV cells
    assert _numeric_jsonl_columns(f) == ["a", "d"]


def test_numeric_jsonl_columns_survives_broken_lines(tmp_path):
    from console.routes import _numeric_jsonl_columns

    f = tmp_path / "x.jsonl"
    f.write_text('{"a": 1}\nnot json\n{"a": "s"}\n')
    assert _numeric_jsonl_columns(f) == []


def test_static_serves_perspective_assets_when_present(seeded_client):
    import console.config as config
    probe = config.CONSOLE_DIR / "static" / "perspective" / "probe.js"
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text("console.log(1)\n")
    try:
        r = seeded_client.get("/files-static/probe.js")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith(("text/javascript", "application/javascript"))
    finally:
        probe.unlink()


def test_static_traversal_is_404(seeded_client):
    assert seeded_client.get("/files-static/..%2F..%2Fsecrets.toml").status_code == 404
    assert seeded_client.get("/files-static/../pyproject.toml").status_code == 404


def test_csv_columns_arrive_as_strings(seeded_client):
    """Spec: CSV values display as the DBAs' contract wrote them — '4500.00'
    must not lose its trailing zeros to type inference."""
    import pyarrow.csv as pacsv

    f = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
        / "paygroup_payperiods" / "paygroup_payperiods.csv"
    )
    f.write_text("employee,amount\nADJ,4500.00\n")
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.schema.field("amount").type == pa.string()
    assert table.column("amount").to_pylist() == ["4500.00"]


def test_malformed_file_is_a_400_not_a_500(seeded_client):
    """Partially-written or corrupt files exist (live runs, crashed runs);
    viewing one must answer 4xx with the parse message, never 500."""
    f = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
        / "paygroup_payperiods" / "paygroup_payperiods.csv"
    )
    f.write_bytes(b"a,b\n\xff\xfe,broken-utf8\n")
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert 400 <= r.status_code < 500
    assert r.status_code != 500


def test_jsonl_nested_arrays_are_stringified_not_list_columns(seeded_client):
    """Perspective's engine cannot zip ragged list columns (deductions(5) vs
    earnings(3) in one row). Nested values must ship as JSON strings so the
    grid renders; top-level columns stay as-is."""
    tables = (
        pathlib.Path(seeded_client.app.state.settings_file).parent
        / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
        / "company_pay_statements"
    )
    (tables / "company_pay_statements.00002.CABIWK.p0002.jsonl").write_text(
        '{"employee": "E1", "deductions": [1, 2, 3], "earnings": [1]}\n'
        '{"employee": "E2", "deductions": [], "earnings": [4, 5]}\n'
    )
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "company_pay_statements/company_pay_statements.00002.CABIWK.p0002.jsonl"},
    )
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.schema.field("employee").type == pa.string()
    assert table.column("employee").to_pylist() == ["E1", "E2"]
    for nested in ("deductions", "earnings"):
        assert table.schema.field(nested).type == pa.string(), nested
    import json as _json
    assert _json.loads(table.column("deductions").to_pylist()[0]) == [1, 2, 3]
