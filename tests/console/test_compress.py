# tests/console/test_compress.py
"""The encrypt core: one AES zip per table, verify-before-delete, manifest."""

import json
from pathlib import Path

import pyzipper
import pytest

from console import compress


def _tree(tmp_path):
    """Real extract tree: one csv for two stage tables, three jsonl parts for the page table."""
    tables_dir = tmp_path / "ukg_extracts"
    pr = tables_dir / "pay_register"
    pr.mkdir(parents=True)
    (pr / "pay_register.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    pd = tables_dir / "person_details"
    pd.mkdir(parents=True)
    (pd / "person_details.csv").write_text("id\n7\n", encoding="utf-8")
    cps = tables_dir / "company_pay_statements"
    cps.mkdir(parents=True)
    for i in range(3):
        (cps / f"company_pay_statements.0000{i}.p000{i}.jsonl").write_text(
            f'{{"i": {i}}}\n', encoding="utf-8"
        )
    batch_dir = tmp_path / "encrypted" / "20261219T120000Z"
    batch_dir.mkdir(parents=True)
    return tables_dir, batch_dir


def test_encrypts_verifies_deletes(tmp_path):
    tables_dir, batch_dir = _tree(tmp_path)
    entries = compress.encrypt_tables(tables_dir, batch_dir, ["pay_register"], "PW")
    assert not (tables_dir / "pay_register" / "pay_register.csv").exists()  # original gone
    zf = pyzipper.AESZipFile(batch_dir / "pay_register.zip")
    zf.setpassword(b"PW")
    assert sorted(zf.namelist()) == ["pay_register.csv"]
    assert zf.read("pay_register.csv") == b"a,b\n1,2\n"
    assert entries[0]["table"] == "pay_register"


def test_pay_statements_jsonl_zip_together(tmp_path):
    tables_dir, batch_dir = _tree(tmp_path)
    compress.encrypt_tables(tables_dir, batch_dir, ["company_pay_statements"], "PW")
    zf = pyzipper.AESZipFile(batch_dir / "company_pay_statements.zip")
    zf.setpassword(b"PW")
    names = zf.namelist()
    assert len(names) == 3 and all(n.endswith(".jsonl") for n in names)
    assert not (tables_dir / "company_pay_statements").exists()  # all parts deleted


def test_verify_failure_keeps_originals(tmp_path, monkeypatch):
    tables_dir, batch_dir = _tree(tmp_path)
    real_verify = compress._verify_archive

    def boom(zf, sources, table):
        if table == "pay_register":
            raise compress.CompressError("verify-failed", f"{table}: size drift")
        real_verify(zf, sources, table)

    monkeypatch.setattr(compress, "_verify_archive", boom)
    with pytest.raises(compress.CompressError) as e:
        compress.encrypt_tables(tables_dir, batch_dir, ["pay_register", "person_details"], "PW")
    assert e.value.reason == "verify-failed"
    assert (tables_dir / "pay_register" / "pay_register.csv").exists()  # originals kept
    assert not (batch_dir / "batch.json").exists()  # no manifest on failure


def test_manifest_has_no_passphrase(tmp_path):
    tables_dir, batch_dir = _tree(tmp_path)
    compress.encrypt_tables(tables_dir, batch_dir, ["pay_register"], "SECRET-PW")
    raw = (batch_dir / "batch.json").read_text(encoding="utf-8")
    assert "SECRET-PW" not in raw
    data = json.loads(raw)
    assert data["batch_id"] == batch_dir.name
    assert data["tables"][0]["table"] == "pay_register"


def test_resolve_archive_strict(tmp_path):
    root = tmp_path / "encrypted"
    batch = root / "20261219T120000Z"
    batch.mkdir(parents=True)
    (batch / "pay_register.zip").write_text("zip", encoding="utf-8")
    (root / "secret.txt").write_text("x", encoding="utf-8")
    assert compress.resolve_archive(root, "20261219T120000Z", "pay_register.zip") == (
        batch / "pay_register.zip"
    )
    assert compress.resolve_archive(root, "../../etc", "passwd") is None
    assert compress.resolve_archive(root, "20261219T120000Z", "../secret.txt") is None
    assert compress.resolve_archive(root, "nope", "pay_register.zip") is None
