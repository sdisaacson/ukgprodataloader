"""Extract-file discovery and the containment-checked resolver."""

from pathlib import Path

import pytest

from console.extractfiles import (
    discover_files,
    extract_tables_dir,
    format_bytes,
    resolve_extract_file,
)


@pytest.fixture()
def tables_dir(tmp_path):
    d = tmp_path / "data_extracts" / "ukg_extracts"
    (d / "paygroup_payperiods").mkdir(parents=True)
    (d / "paygroup_payperiods" / "paygroup_payperiods.csv").write_text("a,b\n1,2\n")
    (d / "company_pay_statements").mkdir(parents=True)
    (d / "company_pay_statements" / "company_pay_statements.00001.CABIWK.p0001.jsonl").write_text('{"a":1}\n')
    (d / "company_pay_statements" / "company_pay_statements.00002.CABIWK.p0002.jsonl").write_text('{"a":2}\n')
    # never-listed internals
    (d / "_dlt_loads").mkdir()
    (d / "_dlt_loads" / "ukg_extracts__1.0.jsonl").write_text("{}\n")
    (d / "init").mkdir()
    # a csv in a subdir — not a completed-data file
    (d / "company_pay_statements" / "notes.csv").write_text("x\n")
    return d


def test_tables_dir_formula(tmp_path):
    assert extract_tables_dir(tmp_path, "t1") == tmp_path / "t1" / "data_extracts" / "ukg_extracts"


def test_discover_lists_only_completed_data(tables_dir):
    files = discover_files(tables_dir)
    rels = [f["rel"] for f in files]
    assert "paygroup_payperiods/paygroup_payperiods.csv" in rels
    assert "company_pay_statements/company_pay_statements.00001.CABIWK.p0001.jsonl" in rels
    assert "company_pay_statements/company_pay_statements.00002.CABIWK.p0002.jsonl" in rels
    assert all(not r.startswith("_dlt") for r in rels)
    assert all(not r.startswith("init") for r in rels)
    assert "company_pay_statements/notes.csv" not in rels  # csv under the jsonl-only dir
    sizes = {f["rel"]: f["size"] for f in files}
    assert sizes["paygroup_payperiods/paygroup_payperiods.csv"] == 8


def test_discover_pages_sort_lexically(tables_dir):
    rels = [f["rel"] for f in discover_files(tables_dir)]
    pages = [r for r in rels if r.startswith("company_pay_statements/")]
    assert pages == sorted(pages)


def test_resolver_happy_path(tables_dir):
    p = resolve_extract_file(tables_dir, "paygroup_payperiods/paygroup_payperiods.csv")
    assert p is not None and p.name == "paygroup_payperiods.csv"


@pytest.mark.parametrize("bad", [
    None, "", "../secrets", "..%2Fsecrets", "paygroup_payperiods/../../x.csv",
    "_dlt_loads/ukg_extracts__1.0.jsonl", "init/x.jsonl",
    "company_pay_statements/notes.csv",
    "company_pay_statements/sub/dir/x.jsonl", "/etc/passwd",
    "company_pay_statements", "a/b/c.csv",
])
def test_resolver_rejects_everything_outside_the_rules(tables_dir, bad):
    assert resolve_extract_file(tables_dir, bad) is None


def test_resolver_missing_file_returns_none(tables_dir):
    assert resolve_extract_file(tables_dir, "paygroup_payperiods/nope.csv") is None


@pytest.mark.parametrize("n, expected", [
    (0, "0 B"),
    (512, "512 B"),
    (1023, "1,023 B"),
    (1024, "1.0 KB"),
    (1536, "1.5 KB"),
    (5 * 1024**2, "5.0 MB"),
    (2.5 * 1024**2, "2.5 MB"),
    (int(3.2 * 1024**3), "3.2 GB"),
    (1024**4, "1.0 TB"),
    (1024**5, "1,024.0 TB"),  # clamps at TB
])
def test_format_bytes_scales_from_bytes(n, expected):
    assert format_bytes(n) == expected
