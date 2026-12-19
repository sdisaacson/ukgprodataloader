"""Passphrase delivery email. The passphrase transits memory only — this
module never writes it anywhere."""

import smtplib
from email.message import EmailMessage


class NotifyError(Exception):
    """Email refusal/failure; reason in {"not-configured", "send-failed"}."""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


def send_passphrase_email(
    *,
    host: str,
    port: int,
    sender: str,
    user: str,
    password: str | None,
    tls: str,
    to_addr: str,
    tenant_name: str,
    batch_id: str,
    archive_names: list[str],
    passphrase: str,
) -> None:
    """Send the batch passphrase to the tenant contact; NotifyError on any problem."""
    if not (host and port and sender and to_addr):
        raise NotifyError("not-configured", "SMTP host, port, sender and contact email are required")

    lines = [
        f"The passphrase for extract batch {batch_id} of {tenant_name} is:",
        "",
        f"    {passphrase}",
        "",
        "Encrypted archives in this batch:",
        *(f"  - {name}" for name in archive_names),
        "",
        "To open an archive, use 7-Zip or WinZip (Windows) or Keka (macOS): open the",
        ".zip file and type the passphrase when asked.",
        "On Linux, use p7zip:  7z x <archive>.zip   (prompts for the passphrase;",
        "or pass it with -p). The classic unzip command cannot open AES zips.",
        "Keep this email - the passphrase is not stored anywhere else.",
    ]
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_addr
    msg["Subject"] = f"Extract passphrase for {tenant_name} (batch {batch_id})"
    msg.set_content("\n".join(lines), cte="7bit")  # ASCII body; keeps the wire form readable

    try:
        cls = smtplib.SMTP_SSL if tls == "ssl" else smtplib.SMTP
        with cls(host, port) as smtp:
            if tls == "starttls":
                smtp.starttls()
            if user:
                smtp.login(user, password or "")
            smtp.sendmail(sender, [to_addr], msg.as_string())
    except NotifyError:
        raise
    except Exception as e:
        raise NotifyError("send-failed", f"SMTP send failed: {e}") from e
