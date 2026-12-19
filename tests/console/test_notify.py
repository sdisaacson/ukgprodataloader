# tests/console/test_notify.py
"""The passphrase email: message contents, config gating, and SMTP seam."""

import pytest
from console import notify


def test_sends_message_with_passphrase(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port):
            sent["conn"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            sent["tls"] = "starttls"

        def login(self, u, p):
            sent["auth"] = (u, p)

        def sendmail(self, frm, to, msg):
            sent["msg"] = msg

    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    notify.send_passphrase_email(
        host="smtp.example.com", port=587, sender="extracts@example.com",
        user="extracts@example.com", password="pw", tls="starttls",
        to_addr="billing@customer.example", tenant_name="Retail Department",
        batch_id="20261219T120000Z", archive_names=["pay_register.zip"],
        passphrase="SECRET-PASS",
    )
    assert sent["conn"] == ("smtp.example.com", 587)
    assert sent["tls"] == "starttls" and sent["auth"] == ("extracts@example.com", "pw")
    assert "SECRET-PASS" in sent["msg"] and "pay_register.zip" in sent["msg"] and "7-Zip" in sent["msg"]
    assert "7z x" in sent["msg"] and "unzip" in sent["msg"]  # Linux decrypt guidance
    assert "billing@customer.example" in sent["msg"]  # To header


def test_ssl_mode_uses_smtp_ssl(monkeypatch):
    sent = {}

    class FakeSMTPSSL:
        def __init__(self, host, port):
            sent["conn"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def sendmail(self, frm, to, msg):
            sent["msg"] = msg

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTPSSL)
    notify.send_passphrase_email(
        host="smtp.example.com", port=465, sender="extracts@example.com", user="",
        password=None, tls="ssl", to_addr="a@b.c", tenant_name="t",
        batch_id="b", archive_names=["x.zip"], passphrase="p",
    )
    assert sent["conn"] == ("smtp.example.com", 465)
    assert "auth" not in sent  # no username: no AUTH attempt


def test_unconfigured_raises(monkeypatch):
    with pytest.raises(notify.NotifyError) as e:
        notify.send_passphrase_email(host="", port=0, sender="", user="", password=None,
                                     tls="starttls", to_addr="a@b.c", tenant_name="t",
                                     batch_id="b", archive_names=[], passphrase="p")
    assert e.value.reason == "not-configured"


def test_send_failure_wrapped(monkeypatch):
    class Boom:
        def __init__(self, *a):
            raise OSError("refused")

    monkeypatch.setattr(notify.smtplib, "SMTP", Boom)
    with pytest.raises(notify.NotifyError) as e:
        notify.send_passphrase_email(host="h", port=1, sender="s@x", user="", password=None,
                                     tls="none", to_addr="a@b.c", tenant_name="t",
                                     batch_id="b", archive_names=[], passphrase="p")
    assert e.value.reason == "send-failed"
