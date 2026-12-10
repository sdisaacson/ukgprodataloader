"""Stage 2 direct writer: filenames, money types by depth, filesystem safety."""

from pathlib import Path

import ukg_extract_pipeline_dashboard as m


def test_pay_group_slug_keeps_case_and_neutralises_path_characters():
    assert m._pay_group_slug("SALW") == "SALW"
    assert "/" not in m._pay_group_slug("SAL/W")
    # must stay exactly one path component, never "." or ".."
    for hostile in ("SAL/W", "../../etc", "..", "../..", ""):
        slug = m._pay_group_slug(hostile)
        assert Path(slug).name == slug
        assert slug not in {".", ".."}
        assert slug != ""


def test_page_filename_sorts_lexically_in_request_order():
    names = [
        m._page_filename(1, "SALW", 1),
        m._page_filename(2, "SALW", 2),
        m._page_filename(10, "RETAIL", 1),
    ]
    assert names[0] == "company_pay_statements.00001.SALW.p0001.jsonl"
    assert sorted(names) == names


def test_stringify_top_level_money_keeps_types_by_depth():
    row = {
        "grosswagescurrent": 5026.2,
        "payrate": 0.0,
        "pretax": False,
        "city": "Toronto",
        "accruals": [{"amountcurrent": 5.76}],
    }
    out = m._stringify_top_level_money(row)
    assert out["grosswagescurrent"] == "5026.2"
    assert out["payrate"] == "0.0"
    assert out["pretax"] is False
    assert out["city"] == "Toronto"
    # nested money must stay numeric, and the nesting must not be flattened
    assert isinstance(out["accruals"][0]["amountcurrent"], float)
    assert out["accruals"][0]["amountcurrent"] == 5.76


def test_stringify_top_level_money_passes_through_none_and_strings():
    row = {"grosswagesytd": None, "netpayytd": "1234.50"}
    out = m._stringify_top_level_money(row)
    assert out["grosswagesytd"] is None
    assert out["netpayytd"] == "1234.50"


def test_write_page_writes_compact_one_object_per_line(tmp_path):
    rows = [{"a": 1}, {"b": "x"}]
    name = "company_pay_statements.00001.SALW.p0001.jsonl"
    size = m._write_page(tmp_path, name, rows)
    written = tmp_path / name
    # compact separators, one JSON object per line, trailing newline
    assert written.read_text(encoding="utf-8") == '{"a":1}\n{"b":"x"}\n'
    assert size == written.stat().st_size


def test_clear_removes_pages_and_legacy_consolidated_file(tmp_path):
    page = tmp_path / "company_pay_statements.00001.SALW.p0001.jsonl"
    legacy = tmp_path / "company_pay_statements.jsonl"
    keep = tmp_path / "pay_register.csv"
    for path in (page, legacy, keep):
        path.write_text("x", encoding="utf-8")

    assert m._clear_pay_statement_files(tmp_path) == 2
    assert not page.exists()
    assert not legacy.exists()   # the glob alone would NOT match this name
    assert keep.exists()


def test_clear_tolerates_a_missing_directory(tmp_path):
    assert m._clear_pay_statement_files(tmp_path / "nope") == 0
