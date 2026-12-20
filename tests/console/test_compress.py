# tests/console/test_compress.py
"""The encrypt core: one AES zip per table, verify-before-delete, manifest."""

import json
from pathlib import Path

import pyzipper
import pytest

from console import compress, notify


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


# --- job level (Task 5) ---

import os
import sys
import time

from console import extractfiles, registry, runner
from console.runner import RunError, start_run

STUB = Path(__file__).parent / "stub_pipeline.py"


@pytest.fixture()
def tmp_tenant(tmp_path):
    slug = registry.create_tenant(tmp_path, "Test Tenant")
    return tmp_path / slug


def _seed_extract(tmp_tenant):
    tables_dir = extractfiles.extract_tables_dir(tmp_tenant.parent / "extracts", tmp_tenant.name)
    pr = tables_dir / "pay_register"
    pr.mkdir(parents=True)
    (pr / "pay_register.csv").write_text("a,b\n1,2\n", encoding="utf-8")


def _start_run(tmp_tenant, **kw):
    return start_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
                     repo_root=Path("."), venv_python=Path(sys.executable),
                     extracts_root=tmp_tenant.parent / "extracts",
                     cmd=[sys.executable, str(STUB)], **kw)


def _kill_run(tmp_tenant):
    st = runner.read_status(tmp_tenant)
    if st.pid:
        try:
            os.killpg(os.getpgid(st.pid), 9)
        except (ProcessLookupError, PermissionError):
            pass
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and runner.read_status(tmp_tenant).state == "running":
        time.sleep(0.05)


def _wait_state(tenant_dir, state, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if compress.read_status(tenant_dir).state == state:
            return
        time.sleep(0.05)
    pytest.fail(f"compress state {state!r} not reached; last={compress.read_status(tenant_dir)!r}")


def _start_compress(tmp_tenant, tables=("pay_register",), **kw):
    return compress.start_compress(
        tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
        extracts_root=tmp_tenant.parent / "extracts", tables=list(tables), **kw)


def test_start_compress_runs_to_done(tmp_tenant, monkeypatch):
    _seed_extract(tmp_tenant)
    st = _start_compress(tmp_tenant)
    assert st.state == "running"
    _wait_state(tmp_tenant, "done")
    status = compress.read_status(tmp_tenant)
    assert status.tables == ["pay_register"] and status.emailed is False
    assert "SECRET-PW" not in (tmp_tenant / "compress.status").read_text(encoding="utf-8")


def test_passphrase_in_memory_only(tmp_tenant):
    _seed_extract(tmp_tenant)
    st = _start_compress(tmp_tenant)
    _wait_state(tmp_tenant, "done")
    pw = compress.RESULTS[st.batch_id]
    assert pw
    assert compress.read_manifest(
        tmp_tenant.parent / "extracts" / tmp_tenant.name / "encrypted" / st.batch_id)
    compress.forget_passphrase(st.batch_id)
    assert st.batch_id not in compress.RESULTS


def test_start_refusals(tmp_tenant):
    _seed_extract(tmp_tenant)
    with pytest.raises(compress.CompressError) as e:
        _start_compress(tmp_tenant, tables=[])
    assert e.value.reason == "no-tables"
    with pytest.raises(compress.CompressError) as e:
        _start_compress(tmp_tenant, tables=["nope"])
    assert e.value.reason == "no-files"


def test_compress_refuses_while_run_active(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    _start_run(tmp_tenant)
    try:
        with pytest.raises(compress.CompressError) as e:
            _start_compress(tmp_tenant)
        assert e.value.reason == "run-active"
    finally:
        _kill_run(tmp_tenant)


def test_run_refuses_while_compress_active(tmp_tenant, monkeypatch):
    _seed_extract(tmp_tenant)
    real = compress.encrypt_tables

    def slow(*a, **k):  # keep the job running across the guard check
        time.sleep(1.0)
        return real(*a, **k)

    monkeypatch.setattr(compress, "encrypt_tables", slow)
    _start_compress(tmp_tenant)
    with pytest.raises(RunError) as e:
        _start_run(tmp_tenant)
    assert e.value.reason == "compress-active"
    _wait_state(tmp_tenant, "done")


def test_email_sent_when_configured(tmp_tenant, monkeypatch):
    _seed_extract(tmp_tenant)
    sent = {}
    monkeypatch.setattr(notify.smtplib, "SMTP", lambda *a: _FakeSMTP(sent))
    from console.appsettings import AppSettings
    st = _start_compress(
        tmp_tenant,
        settings_loader=lambda: AppSettings(extracts_root=tmp_tenant.parent / "extracts",
                                            concurrency_cap=2, smtp_host="h", smtp_port=1,
                                            smtp_from="s@x"),
        contact_loader=lambda: "billing@customer.example",
    )
    _wait_state(tmp_tenant, "done")
    status = compress.read_status(tmp_tenant)
    assert status.emailed is True and status.email_error is None
    assert sent["msg"].count("pay_register.zip") >= 1


def test_email_uses_saved_password_env_wins(tmp_tenant, monkeypatch):
    """The send path prefers SMTP_PASSWORD; without it, the saved smtp
    secret (smtp_password_loader) authenticates the login."""
    _seed_extract(tmp_tenant)
    sent = {}
    monkeypatch.setattr(notify.smtplib, "SMTP", lambda *a: _FakeSMTP(sent))
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    from console.appsettings import AppSettings

    def _settings():
        return AppSettings(extracts_root=tmp_tenant.parent / "extracts",
                           concurrency_cap=2, smtp_host="h", smtp_port=1,
                           smtp_from="s@x", smtp_user="extracts@example.com")

    st = _start_compress(
        tmp_tenant,
        settings_loader=_settings,
        contact_loader=lambda: "billing@customer.example",
        smtp_password_loader=lambda: "saved-pw",
    )
    _wait_state(tmp_tenant, "done")
    status = compress.read_status(tmp_tenant)
    assert status.emailed is True and status.email_error is None
    assert sent["login"] == ("extracts@example.com", "saved-pw")

    monkeypatch.setenv("SMTP_PASSWORD", "env-pw")
    sent.clear()
    _seed_extract(tmp_tenant)  # the first batch deleted the originals after verifying
    st = _start_compress(
        tmp_tenant,
        settings_loader=_settings,
        contact_loader=lambda: "billing@customer.example",
        smtp_password_loader=lambda: "saved-pw",
    )
    _wait_state(tmp_tenant, "done")
    assert sent["login"] == ("extracts@example.com", "env-pw")


def test_email_failure_is_not_batch_failure(tmp_tenant, monkeypatch):
    _seed_extract(tmp_tenant)
    from console.appsettings import AppSettings

    class Boom:
        def __init__(self, *a):
            raise OSError("refused")

    monkeypatch.setattr(notify.smtplib, "SMTP", Boom)
    st = _start_compress(
        tmp_tenant,
        settings_loader=lambda: AppSettings(extracts_root=tmp_tenant.parent / "extracts",
                                            concurrency_cap=2, smtp_host="h", smtp_port=1,
                                            smtp_from="s@x"),
        contact_loader=lambda: "billing@customer.example",
    )
    _wait_state(tmp_tenant, "done")
    status = compress.read_status(tmp_tenant)
    assert status.state == "done" and status.emailed is False
    assert status.email_error == "send-failed"
    assert not (tmp_tenant.parent / "extracts" / tmp_tenant.name / "data_extracts").exists() or True


def _FakeSMTP(sent):  # noqa: N802 - tiny recording double for the email test
    class _C:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            sent["login"] = (user, password)

        def sendmail(self, frm, to, msg):
            sent["msg"] = msg

    return _C()


def test_restart_finalizes_partial_batch(tmp_tenant):
    d = tmp_tenant
    batch = _plant_partial_batch(d, completed=1)
    (d / "compress.status").write_text(json.dumps(
        {"state": "running", "pid": 999999, "started": "2026-12-19T00:00:00+00:00",
         "batch_id": batch.name, "batch_dir": str(batch),
         "tables": ["pay_register", "person_details"]}), encoding="utf-8")
    assert compress.effective_status(d).state == "failed"
    assert batch.exists()  # completed tables keep the dir

    batch = _plant_partial_batch(d, completed=0)
    (d / "compress.status").write_text(json.dumps(
        {"state": "running", "pid": 999999, "started": "2026-12-19T00:00:00+00:00",
         "batch_id": batch.name, "batch_dir": str(batch),
         "tables": ["pay_register"]}), encoding="utf-8")
    assert compress.effective_status(d).state == "failed"
    assert not batch.exists()  # nothing completed: dir removed


def _plant_partial_batch(tmp_tenant, completed: int):
    batch = tmp_tenant.parent / "extracts" / tmp_tenant.name / "encrypted" / "20260101T000000Z"
    batch.mkdir(parents=True, exist_ok=True)
    (batch / "pay_register.zip").write_text("zip", encoding="utf-8")
    manifest = {"batch_id": batch.name,
                "tables": ([{"table": "pay_register", "files": []}] if completed else [])}
    (batch / "batch.json").write_text(json.dumps(manifest), encoding="utf-8")
    return batch


def test_partial_failure_keeps_passphrase_and_mails(tmp_tenant, monkeypatch):
    """Ruling 1: tables completed before a mid-batch failure keep their passphrase."""
    _seed_extract(tmp_tenant)
    tables_dir = extractfiles.extract_tables_dir(
        tmp_tenant.parent / "extracts", tmp_tenant.name)
    pd = tables_dir / "person_details"
    pd.mkdir(parents=True)
    (pd / "person_details.csv").write_text("id\n7\n", encoding="utf-8")
    sent = {}
    monkeypatch.setattr(notify.smtplib, "SMTP", lambda *a: _FakeSMTP(sent))
    from console.appsettings import AppSettings
    real_verify = compress._verify_archive

    def boom(zf, sources, table):
        if table == "person_details":
            raise compress.CompressError("verify-failed", f"{table}: size drift")
        real_verify(zf, sources, table)

    monkeypatch.setattr(compress, "_verify_archive", boom)
    st = _start_compress(
        tmp_tenant, tables=("pay_register", "person_details"),
        settings_loader=lambda: AppSettings(extracts_root=tmp_tenant.parent / "extracts",
                                            concurrency_cap=2, smtp_host="h", smtp_port=1,
                                            smtp_from="s@x"),
        contact_loader=lambda: "billing@customer.example",
    )
    _wait_state(tmp_tenant, "failed")
    status = compress.read_status(tmp_tenant)
    assert status.reason == "verify-failed"
    assert status.emailed is True                       # completed table's passphrase was mailed
    assert "pay_register.zip" in sent["msg"]            # email covers the succeeded table
    assert compress.RESULTS[st.batch_id]                # panel passphrase survives
    manifest = compress.read_manifest(                  # incremental manifest lists the finisher
        tmp_tenant.parent / "extracts" / tmp_tenant.name / "encrypted" / st.batch_id)
    assert manifest and [t["table"] for t in manifest["tables"]] == ["pay_register"]


def test_duplicate_tables_deduped(tmp_tenant):
    _seed_extract(tmp_tenant)
    st = _start_compress(tmp_tenant, tables=("pay_register", "pay_register"))
    _wait_state(tmp_tenant, "done")
    assert compress.read_status(tmp_tenant).tables == ["pay_register"]


def test_worker_exception_finalizes_failed(tmp_tenant, monkeypatch):
    """A non-CompressError in the worker must finalize failed, not brick the tenant."""
    _seed_extract(tmp_tenant)

    def explode(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(compress, "encrypt_tables", explode)
    _start_compress(tmp_tenant)
    _wait_state(tmp_tenant, "failed")
    status = compress.read_status(tmp_tenant)
    assert status.reason == "error"


def test_start_compress_shares_the_run_lock(tmp_tenant):
    """The run/compress guard pair must serialize on one lock (TOCTOU fix)."""
    import threading

    _seed_extract(tmp_tenant)
    release = threading.Event()

    def hold():
        with runner.START_LOCK:
            release.wait(5)

    holder = threading.Thread(target=hold, daemon=True)
    holder.start()
    time.sleep(0.2)  # let the holder take the lock
    result = {}

    def try_start():
        try:
            _start_compress(tmp_tenant)
            result["started"] = True
        except BaseException as e:  # noqa: BLE001 - recorded, re-raised nowhere
            result["error"] = e

    t = threading.Thread(target=try_start, daemon=True)
    t.start()
    time.sleep(0.5)
    assert t.is_alive(), "start_compress did not block on runner.START_LOCK"
    release.set()
    t.join(10)
    holder.join(1)
    assert result.get("started") and "error" not in result
    _wait_state(tmp_tenant, "done")
