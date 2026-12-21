"""SFTP delivery of exported extracts.

Per-tenant connection settings (url, username, password, key) live in the
tenant's secrets file alongside the UKG credentials and are never echoed by
the API. Uploads ride the compress pipeline: the API starts a compress job
(AES-256 zips per table, passphrase emailed to the tenant contact — exactly
like the Extract Files screen), this module then sends the resulting .zip
archives and records progress in sftp_upload.json. Only .zip archives are
ever uploaded; nothing plaintext ever leaves the machine."""

import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

POLL_SECONDS = 5.0  # how often the upload worker checks the compress job

STATE_FILE = "sftp_upload.json"


def split_url(url: str) -> tuple[str, int, str]:
    """(host, port, remote_dir): "h.example" → ("h.example", 22, ""); the
    URL's path names the remote directory uploads land in."""
    parts = urlsplit(url if "://" in url else f"//{url}", scheme="sftp")
    return parts.hostname or "", parts.port or 22, parts.path.strip("/")


def state_path(tenant_dir: Path) -> Path:
    return Path(tenant_dir) / STATE_FILE


def read_state(tenant_dir: Path) -> dict | None:
    try:
        return json.loads(state_path(tenant_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_state(tenant_dir: Path, state: str, files: list, error: str | None) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "state": state,
        "started": (read_state(tenant_dir) or {}).get("started") or now,
        "finished": now if state != "running" else None,
        "files": files,
        "error": error,
    }
    state_path(tenant_dir).parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path(tenant_dir).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, state_path(tenant_dir))
    return payload


def _connect(host: str, port: int, username: str, password: str, key_filename=None):
    """Real SFTP connection (paramiko); imported lazily so tests can stub."""
    import paramiko

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, port=port, username=username, password=password or None,
                   key_filename=key_filename, look_for_keys=False, allow_agent=False)
    return client.open_sftp()  # SFTPClient: .put/.close — the stub contract


def send_zips(zips: list[Path], tenant_dir: Path, url: str, username: str,
              password: str = "", key: str | None = None, connect=None) -> dict:
    """Upload the given .zip archives (best-effort; progress lands in
    sftp_upload.json). Remote names sit under the URL's path directory."""
    connect = connect or _connect
    write_state(tenant_dir, "running", [], None)
    key_filename = None
    try:
        if not zips:
            return write_state(tenant_dir, "failed", [],
                               "no encrypted archives were produced")
        host, port, remote_dir = split_url(url)
        if key:
            fd, key_filename = tempfile.mkstemp(prefix="sftp-key-")
            with os.fdopen(fd, "w") as f:
                f.write(key)
        try:
            client = connect(host, port, username, password, key_filename)
            try:
                names = []
                for zpath in zips:
                    remote = f"{remote_dir}/{zpath.name}" if remote_dir else zpath.name
                    client.put(str(zpath), remote)
                    names.append(zpath.name)
            finally:
                client.close()
        finally:
            if key_filename:
                os.unlink(key_filename)
        return write_state(tenant_dir, "done", names, None)
    except Exception as exc:
        return write_state(tenant_dir, "failed", [], f"{type(exc).__name__}: {exc}")


def latest_batch(extracts_root, slug):
    """Newest compress batch that still has archives: (batch_dir, [zips]) — or
    None when nothing is uploadable. Lets a tenant whose plaintext extracts
    are already archived (compress deletes them after verify) still deliver."""
    from console import compress  # lazy: import-light module

    enc = compress.encrypted_root(Path(extracts_root), slug)
    if not enc.is_dir():
        return None
    for batch_dir in sorted((d for d in enc.iterdir() if d.is_dir()), reverse=True):
        zips = sorted(batch_dir.glob("*.zip"))
        if zips:
            return batch_dir, zips
    return None


def wait_and_send(tenant_dir: Path, url: str, username: str,
                  password: str = "", key: str | None = None,
                  poll_seconds: float | None = None) -> dict:
    """Wait for the tenant's compress job to finish, then upload its batch's
    archives. The compress job itself encrypted the tables and emailed the
    passphrase to the contact."""
    from console import compress  # lazy: import-light module

    poll = poll_seconds if poll_seconds is not None else POLL_SECONDS
    tenant_dir = Path(tenant_dir)
    while True:
        status = compress.effective_status(tenant_dir)
        if status.state != "running":
            break
        time.sleep(poll)
    if status.state != "done" or not status.batch_dir:
        return write_state(tenant_dir, "failed", [],
                           f"archive step failed: {status.reason or status.state}")
    batch_dir = Path(status.batch_dir)
    return send_zips(sorted(batch_dir.glob("*.zip")), tenant_dir, url, username,
                     password, key)
