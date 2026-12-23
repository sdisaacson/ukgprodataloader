# tests/console/test_sftpupload.py
"""SFTP delivery: per-tenant connection settings stored in tenant secrets.
Uploads ride the compress pipeline — every table is AES-256 zipped exactly
like the Extract Files screen, the passphrase is emailed to the tenant
contact, and the resulting .zip archives are what gets sent. Once a delivery
has completed, the files listing shows only the zipped archives."""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import auth, sftpupload
from console.app import create_app

FORM = {"display_name": "Retail Department", "base_url": "https://servicet.ultipro.com",
        "api_key": "K", "client_id": "C", "username": "U", "password": "P"}


def _seed_extracts(tmp_path):
    tables = tmp_path / "extracts" / "retail-department" / "data_extracts" / "ukg_extracts"
    for t in ("person_details", "pay_register"):
        d = tables / t
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{t}.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    return tables


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    app = create_app(tenants_root=tmp_path / "tenants", settings_file=tmp_path / "settings.json")
    # The real auth seam: every request verifies as this admin test user.
    class _State:
        is_signed_in = True
        payload = {"sub": "test-admin"}

    monkeypatch.setenv("ADMIN_USER_IDS", "test-admin")
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
    c = TestClient(app)
    assert c.post("/api/tenants", json=FORM).status_code == 201
    assert c.post("/api/settings", json={
        "extracts_root": str(tmp_path / "extracts"), "concurrency_cap": 2}).status_code == 200
    return c


def _save_sftp(client):
    r = client.post("/api/tenants/retail-department/sftp", json={
        "url": "sftp://srv.example:2022/updates", "username": "svc",
        "password": "PW", "key": ""})
    assert r.status_code == 200, r.text


def test_split_url_defaults_port_and_reads_explicit():
    assert sftpupload.split_url("sftp://h.example:2022/x") == ("h.example", 2022, "x")
    assert sftpupload.split_url("h.example") == ("h.example", 22, "")
    assert sftpupload.split_url("sftp://h.example/deep/dir") == ("h.example", 22, "deep/dir")


def test_send_zips_uploads_every_archive_under_the_url_path(tmp_path):
    batch = tmp_path / "batch"
    batch.mkdir()
    for name in ("pay_register.zip", "person_details.zip"):
        (batch / name).write_bytes(b"PK\x03\x04")
    log = []

    class Stub:
        def put(self, local, remote):
            log.append(remote)

        def close(self):
            pass

    def connect(host, port, username, password, key_filename=None):
        log.append(("connect", host, port, username, password, key_filename))
        return Stub()

    sftpupload.send_zips(sorted(batch.glob("*.zip")), tmp_path / "tenant",
                         "sftp://h:2022/out", "svc", "pw", None, connect=connect)
    state = sftpupload.read_state(tmp_path / "tenant")
    assert state["state"] == "done" and state["error"] is None
    assert sorted(n for n in log if isinstance(n, str)) == [
        "out/pay_register.zip", "out/person_details.zip"]
    assert ("connect", "h", 2022, "svc", "pw", None) in log


def test_send_zips_with_no_archives_fails_the_state(tmp_path):
    sftpupload.send_zips([], tmp_path / "tenant", "h.example", "svc", "pw", None,
                         connect=lambda *a, **k: None)
    state = sftpupload.read_state(tmp_path / "tenant")
    assert state["state"] == "failed" and "archive" in state["error"]


def test_state_roundtrip(tmp_path):
    assert sftpupload.read_state(tmp_path / "t") is None
    sftpupload.write_state(tmp_path / "t", "done", ["a.zip"], None)
    assert sftpupload.read_state(tmp_path / "t")["files"] == ["a.zip"]


def test_sftp_settings_save_and_detail_roundtrip(client, tmp_path):
    r = client.post("/api/tenants/retail-department/sftp", json={
        "url": "sftp://srv.example:2022/updates", "username": "svc",
        "password": "PW", "key": "KEYDATA", "key_name": "id_rsa.pem"})
    assert r.status_code == 200, r.text
    detail = client.get("/api/tenants/retail-department").json()
    assert detail["sftp"]["url"] == "sftp://srv.example:2022/updates"
    assert detail["sftp"]["username"] == "svc"
    assert detail["sftp"]["password_set"] is True and detail["sftp"]["key_set"] is True
    assert detail["sftp"]["key_name"] == "id_rsa.pem"  # shown as "key saved: id_rsa.pem"
    assert "PW" not in json.dumps(detail) and "KEYDATA" not in json.dumps(detail)
    # saving again with blank password/key keeps the stored ones (and the name)
    client.post("/api/tenants/retail-department/sftp", json={
        "url": "sftp://srv.example", "username": "svc", "password": "", "key": ""})
    detail = client.get("/api/tenants/retail-department").json()
    assert detail["sftp"]["url"] == "sftp://srv.example"
    assert detail["sftp"]["password_set"] is True
    assert detail["sftp"]["key_set"] is True and detail["sftp"]["key_name"] == "id_rsa.pem"


def test_upload_trigger_refused_without_exports(client, tmp_path):
    _save_sftp(client)
    r = client.post("/api/tenants/retail-department/sftp/upload")
    assert r.status_code == 409, r.text
    assert "exported" in r.json()["error"]


def test_latest_batch_prefers_newest_batch_with_archives(tmp_path):
    from console import compress

    enc = compress.encrypted_root(tmp_path / "extracts", "retail-department")
    assert sftpupload.latest_batch(tmp_path / "extracts", "retail-department") is None
    old = enc / "20260101T000000Z"
    old.mkdir(parents=True)
    (old / "person_details.zip").write_bytes(b"PK\x03\x04")
    new = enc / "20260202T000000Z"
    new.mkdir(parents=True)
    (new / "pay_register.zip").write_bytes(b"PK\x03\x04")
    batch_dir, zips = sftpupload.latest_batch(tmp_path / "extracts", "retail-department")
    assert batch_dir == new and [z.name for z in zips] == ["pay_register.zip"]


def test_upload_sends_existing_encrypted_batch_without_raw_files(client, tmp_path, monkeypatch):
    from console import compress

    _save_sftp(client)
    enc = compress.encrypted_root(tmp_path / "extracts", "retail-department")
    batch = enc / "20260101T000000Z"
    batch.mkdir(parents=True)
    (batch / "person_details.zip").write_bytes(b"PK\x03\x04")
    monkeypatch.setattr(sftpupload, "_connect", lambda *a, **k: _Recording())
    r = client.post("/api/tenants/retail-department/sftp/upload")
    assert r.status_code == 202, r.text
    tenant_dir = tmp_path / "tenants" / "retail-department"
    state = _wait_upload_done(tenant_dir)
    assert state["state"] == "done", state
    assert state["files"] == ["person_details.zip"]
    data = client.get("/api/tenants/retail-department/files").json()
    assert data["files"] == [] and len(data["batches"]) == 1
    assert data["sftp_upload"]["state"] == "done"


def _wait_upload_done(tenant_dir):
    state = None
    for _ in range(400):
        state = sftpupload.read_state(tenant_dir)
        if state and state["state"] != "running":
            return state
        time.sleep(0.05)
    return state


def test_upload_encrypts_emails_and_sends(client, tmp_path, monkeypatch):
    _save_sftp(client)
    _seed_extracts(tmp_path)
    monkeypatch.setattr(sftpupload, "_connect", lambda *a, **k: _Recording())
    monkeypatch.setattr(sftpupload, "POLL_SECONDS", 0.05)
    r = client.post("/api/tenants/retail-department/sftp/upload")
    assert r.status_code == 202, r.text
    tenant_dir = tmp_path / "tenants" / "retail-department"
    state = _wait_upload_done(tenant_dir)
    assert state["state"] == "done", state
    assert sorted(state["files"]) == ["pay_register.zip", "person_details.zip"]
    # the compress job produced real encrypted archives in a batch dir
    status = json.loads((tenant_dir / "compress.status").read_text())
    assert status["state"] == "done" and status["batch_dir"]
    assert sorted(p.name for p in Path(status["batch_dir"]).glob("*.zip")) == [
        "pay_register.zip", "person_details.zip"]
    detail = client.get("/api/tenants/retail-department").json()
    assert detail["sftp_upload"]["state"] == "done"


def test_files_listing_shows_only_zips_after_upload(client, tmp_path, monkeypatch):
    _save_sftp(client)
    _seed_extracts(tmp_path)
    monkeypatch.setattr(sftpupload, "_connect", lambda *a, **k: _Recording())
    monkeypatch.setattr(sftpupload, "POLL_SECONDS", 0.05)
    client.post("/api/tenants/retail-department/sftp/upload")
    tenant_dir = tmp_path / "tenants" / "retail-department"
    state = _wait_upload_done(tenant_dir)
    assert state["state"] == "done", state
    data = client.get("/api/tenants/retail-department/files").json()
    assert data["files"] == []  # raw extracts are hidden after a delivery
    assert len(data["batches"]) == 1
    assert sorted(a["name"] for a in data["batches"][0]["archives"]) == [
        "pay_register.zip", "person_details.zip"]
    assert data["sftp_upload"]["state"] == "done"


def test_files_listing_keeps_raw_files_before_any_upload(client, tmp_path):
    _seed_extracts(tmp_path)
    data = client.get("/api/tenants/retail-department/files").json()
    assert [f["table"] for f in data["files"]] == ["pay_register", "person_details"]


class _Recording:
    def put(self, local, remote):
        pass

    def close(self):
        pass
