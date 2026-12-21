# tests/console/test_rowcounts.py
"""Per-file row counts for exported extracts: CSV (header excluded) and the
Company Pay Statements .jsonl pages, with per-table totals, persisted after a
successful run and served from the tenant detail endpoint."""


from console import extractfiles, runner


def _make_tables(extracts_root):
    tables = extracts_root / "slug" / "data_extracts" / "ukg_extracts"
    (tables / "person_details").mkdir(parents=True)
    (tables / "person_details" / "person_details.csv").write_text(
        "name,age\nann,1\nbob,2\n", encoding="utf-8"
    )
    (tables / "company_pay_statements").mkdir(parents=True)
    (tables / "company_pay_statements" / "cps.0001.p1.jsonl").write_text(
        '{"a":1}\n{"a":2}\n{"a":3}\n', encoding="utf-8"
    )
    (tables / "company_pay_statements" / "cps.0001.p2.jsonl").write_text(
        '{"a":4}\n', encoding="utf-8"
    )
    (tables / "_dlt_loads").mkdir(parents=True)
    (tables / "_dlt_loads" / "load.jsonl").write_text("{}\n", encoding="utf-8")
    (tables / "init").mkdir()
    (tables / "person_details" / "notes.txt").write_text("skip me\n", encoding="utf-8")
    return tables


def test_count_data_rows_csv_excludes_header(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    assert extractfiles.count_data_rows(f) == 2


def test_count_data_rows_csv_quoted_newline_is_one_row(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text('a,b\n"multi\nline",2\n', encoding="utf-8")
    assert extractfiles.count_data_rows(f) == 1


def test_count_data_rows_jsonl_counts_records_skips_blank_lines(tmp_path):
    f = tmp_path / "t.jsonl"
    f.write_text('{"a":1}\n\n{"a":2}\n', encoding="utf-8")
    assert extractfiles.count_data_rows(f) == 2


def test_count_data_rows_empty_csv_is_zero(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("", encoding="utf-8")
    assert extractfiles.count_data_rows(f) == 0


def test_build_row_counts_files_tables_and_grand_total(tmp_path):
    tables = _make_tables(tmp_path / "extracts")
    counts = extractfiles.build_row_counts(tables)
    assert counts["files"]["person_details/person_details.csv"] == 2
    assert counts["files"]["company_pay_statements/cps.0001.p1.jsonl"] == 3
    assert counts["files"]["company_pay_statements/cps.0001.p2.jsonl"] == 1
    assert counts["tables"]["company_pay_statements"] == 4  # jsonl pages totalled
    assert counts["tables"]["person_details"] == 2
    assert counts["total_rows"] == 6
    assert "_dlt_loads" not in counts["tables"]  # dlt-internal dirs excluded


def test_write_and_read_roundtrip_and_staleness(tmp_path):
    tables = _make_tables(tmp_path / "extracts")
    assert extractfiles.read_row_counts(tables) is None
    assert extractfiles.write_row_counts(tables)["total_rows"] == 6
    assert extractfiles.read_row_counts(tables)["total_rows"] == 6
    assert not extractfiles.row_counts_stale(tables)

    # a file rewritten after the manifest makes it stale
    csv = tables / "person_details" / "person_details.csv"
    csv.write_text("name,age\nann,1\n", encoding="utf-8")
    assert extractfiles.row_counts_stale(tables)

    # a newly added file (unknown key) makes it stale too
    (tables / "pay_register").mkdir()
    (tables / "pay_register" / "pay_register.csv").write_text("x\n1\n", encoding="utf-8")
    assert extractfiles.row_counts_stale(tables)

    # and counting again clears staleness with the new file included
    counts = extractfiles.write_row_counts(tables)
    assert counts["files"]["person_details/person_details.csv"] == 1
    assert counts["files"]["pay_register/pay_register.csv"] == 1
    assert counts["total_rows"] == 6
    assert not extractfiles.row_counts_stale(tables)


class _DonePopen:
    pid = 4242

    def poll(self):
        return 0


class _FailPopen:
    pid = 4243

    def poll(self):
        return 1


def test_watch_writes_row_counts_after_successful_run(tmp_path):
    extracts = tmp_path / "extracts"
    tables = _make_tables(extracts)
    tenant_dir = tmp_path / "tenants" / "slug"
    tenant_dir.mkdir(parents=True)
    handle = runner.RunHandle(popen=_DonePopen())
    runner.RUNS["slug"] = handle
    try:
        runner._watch("slug", tenant_dir, handle,
                      "2026-01-01T00:00:00+00:00", None, None, extracts)
    finally:
        runner.RUNS.pop("slug", None)
    assert runner.read_status(tenant_dir).state == "done"
    assert extractfiles.read_row_counts(tables)["total_rows"] == 6


def test_watch_failed_run_does_not_write_row_counts(tmp_path):
    extracts = tmp_path / "extracts"
    tables = _make_tables(extracts)
    tenant_dir = tmp_path / "tenants" / "slug"
    tenant_dir.mkdir(parents=True)
    handle = runner.RunHandle(popen=_FailPopen())
    runner.RUNS["slug"] = handle
    try:
        runner._watch("slug", tenant_dir, handle,
                      "2026-01-01T00:00:00+00:00", None, None, extracts)
    finally:
        runner.RUNS.pop("slug", None)
    assert runner.read_status(tenant_dir).state == "failed"
    assert extractfiles.read_row_counts(tables) is None
