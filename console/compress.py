"""Compress & encrypt extract tables into AES-256 ZIP batches, deleting the
plaintext originals only after each archive verifies. The batch passphrase
never touches disk: it lives in the RESULTS dict (process memory) and in the
email/panel handoff only."""

import json
import os
import secrets
import shutil
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pyzipper

from console import extractfiles, notify

PASSPHRASE_BYTES = 24
STATUS_FILE = "compress.status"

RESULTS: dict[str, str] = {}  # batch_id -> passphrase; process memory only


class CompressError(Exception):
    """Refusal/failure; reason in {"no-tables", "no-files", "compress-active",
    "run-active", "verify-failed", "not-running", "error"}."""

    def __init__(self, reason: str, message: str | None = None, entries: list | None = None):
        self.reason = reason
        self.entries = entries  # tables completed before the failure (mid-batch)
        super().__init__(message or reason)


@dataclass
class CompressStatus:
    state: str
    pid: int | None = None
    started: str | None = None
    ended: str | None = None
    reason: str | None = None
    batch_id: str | None = None
    batch_dir: str | None = None
    tables: list[str] = field(default_factory=list)
    emailed: bool = False
    email_error: str | None = None

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "pid": self.pid,
            "started": self.started,
            "ended": self.ended,
            "reason": self.reason,
            "batch_id": self.batch_id,
            "batch_dir": self.batch_dir,
            "tables": self.tables,
            "emailed": self.emailed,
            "email_error": self.email_error,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CompressStatus":
        tables = data.get("tables")
        return cls(
            state=data.get("state", "idle"),
            pid=data.get("pid"),
            started=data.get("started"),
            ended=data.get("ended"),
            reason=data.get("reason"),
            batch_id=data.get("batch_id"),
            batch_dir=data.get("batch_dir"),
            tables=tables if isinstance(tables, list) else [],
            emailed=bool(data.get("emailed", False)),
            email_error=data.get("email_error"),
        )


def read_status(tenant_dir: Path) -> CompressStatus:
    """Read compress.status; a missing or unparsable file reads as idle."""
    try:
        data = json.loads((Path(tenant_dir) / STATUS_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
        return CompressStatus(state="idle")
    if not isinstance(data, dict):
        return CompressStatus(state="idle")
    return CompressStatus.from_dict(data)


def write_status(tenant_dir: Path, status: CompressStatus) -> None:
    (Path(tenant_dir) / STATUS_FILE).write_text(
        json.dumps(status.to_dict(), indent=2) + "\n", encoding="utf-8"
    )


def effective_status(tenant_dir: Path) -> CompressStatus:
    """read_status plus restart safety: a "running" status written by a dead
    process finalizes as failed/app-restarted — deleting the batch directory
    when its manifest shows zero completed tables (they are unrecoverable
    without the passphrase, which died with the old process)."""
    status = read_status(tenant_dir)
    if status.state == "running" and status.pid != os.getpid():
        batch_dir = Path(status.batch_dir) if status.batch_dir else None
        if batch_dir is not None:
            manifest = read_manifest(batch_dir)
            if not (manifest and manifest.get("tables")):
                shutil.rmtree(batch_dir, ignore_errors=True)
        failed = CompressStatus(
            state="failed",
            pid=status.pid,
            started=status.started,
            ended=_now_iso(),
            reason="app-restarted",
            batch_id=status.batch_id,
            batch_dir=status.batch_dir,
            tables=status.tables,
        )
        write_status(tenant_dir, failed)
        return failed
    return status


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def start_compress(
    *,
    tenants_root: Path,
    slug: str,
    extracts_root: Path,
    tables: list[str],
    settings_loader=None,
    contact_loader=None,
    smtp_password_loader=None,
) -> CompressStatus:
    """Launch one compress job for the tenant; CompressError on refusal."""
    tables = [t for t in dict.fromkeys(tables) if t]  # dedupe, keep order
    if not tables:
        raise CompressError("no-tables", "no tables selected")
    tenant_dir = Path(tenants_root) / slug
    from console import runner  # lazy both ways; START_LOCK serializes both guards

    with runner.START_LOCK:
        if effective_status(tenant_dir).state == "running":
            raise CompressError("compress-active", f"a compress job is active for {slug}")
        if runner.effective_status(tenant_dir).state == "running":
            raise CompressError("run-active", f"tenant {slug} is running")
        tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
        for t in tables:
            if not table_sources(tables_dir, t):
                raise CompressError("no-files", f"no extract files for table {t}")
        batch_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        batch_dir = encrypted_root(extracts_root, slug) / batch_id
        batch_dir.mkdir(parents=True, exist_ok=True)
        passphrase = new_passphrase()
        RESULTS[batch_id] = passphrase
        started = _now_iso()
        write_status(
            tenant_dir,
            CompressStatus(
                state="running",
                pid=os.getpid(),
                started=started,
                batch_id=batch_id,
                batch_dir=str(batch_dir),
                tables=tables,
            ),
        )
        threading.Thread(
            target=_run_batch,
            args=(tenant_dir, tables_dir, batch_dir, batch_id, tables, passphrase,
                  settings_loader, contact_loader, smtp_password_loader),
            name=f"compress-{slug}",
            daemon=True,
        ).start()
        return read_status(tenant_dir)


def forget_passphrase(batch_id: str) -> None:
    RESULTS.pop(batch_id, None)


def _run_batch(
    tenant_dir: Path,
    tables_dir: Path,
    batch_dir: Path,
    batch_id: str,
    tables: list[str],
    passphrase: str,
    settings_loader,
    contact_loader,
    smtp_password_loader=None,
) -> None:
    """Worker: encrypt+verify+delete per table, then hand off the passphrase.
    Completed tables stay completed on a mid-batch failure: their entries
    survive via CompressError.entries, so the passphrase is still handed off
    (ruling 1). Any unexpected exception finalizes failed instead of leaving
    the tenant stuck in a live-pid "running" status."""
    entries: list[dict] = []
    error: CompressError | None = None
    try:
        entries = encrypt_tables(tables_dir, batch_dir, tables, passphrase)
    except CompressError as e:
        error = e
        entries = list(e.entries or [])
    except Exception as e:  # the job must always finalize
        error = CompressError("error", f"{type(e).__name__}: {e}")
        entries = []
    emailed, email_error = False, None
    if entries:
        try:
            tenant_name = Path(tenant_dir).name
            from console import registry  # local: keep the module import-light

            tenant_name = registry.get_tenant(Path(tenant_dir).parent, Path(tenant_dir).name).display_name
            contact = contact_loader() if contact_loader else ""
            s = settings_loader() if settings_loader else None
            if s and s.smtp_host and s.smtp_port and s.smtp_from and contact:
                notify.send_passphrase_email(
                    host=s.smtp_host,
                    port=s.smtp_port,
                    sender=s.smtp_from,
                    user=s.smtp_user,
                    # SMTP_PASSWORD env wins (deployment override); otherwise
                    # the saved smtp secret authenticates
                    password=os.environ.get("SMTP_PASSWORD")
                    or (smtp_password_loader() if smtp_password_loader else "")
                    or None,
                    tls=s.smtp_tls,
                    to_addr=contact,
                    tenant_name=tenant_name,
                    batch_id=batch_id,
                    archive_names=[f"{e['table']}.zip" for e in entries],
                    passphrase=passphrase,
                )
                emailed = True
        except notify.NotifyError as e:
            email_error = e.reason
        except Exception as e:  # a broken contact/settings lookup must not fail the batch
            email_error = "send-failed"
            _ = e
    if not entries:
        RESULTS.pop(batch_id, None)  # nothing succeeded: the passphrase is worthless
    write_status(
        tenant_dir,
        CompressStatus(
            state="failed" if error else "done",
            pid=os.getpid(),
            started=_now_iso(),
            ended=_now_iso(),
            reason=error.reason if error else None,
            batch_id=batch_id,
            batch_dir=str(batch_dir),
            tables=tables,
            emailed=emailed,
            email_error=email_error,
        ),
    )


def new_passphrase() -> str:
    return secrets.token_urlsafe(PASSPHRASE_BYTES)


def encrypted_root(extracts_root, slug: str) -> Path:
    return Path(extracts_root) / slug / "encrypted"


def _table_sources(tables_dir: Path, table: str) -> list[Path]:
    files = [f for f in extractfiles.discover_files(tables_dir) if f["table"] == table]
    return [tables_dir / f["rel"] for f in files]


def table_sources(tables_dir: Path, table: str) -> list[Path]:
    return _table_sources(Path(tables_dir), table)


def _verify_archive(zf, sources: list[Path], table: str) -> None:
    """Member names and uncompressed sizes must match the sources exactly."""
    expected = {p.name: p.stat().st_size for p in sources}
    if set(zf.namelist()) != set(expected):
        raise CompressError("verify-failed", f"{table}: archive members differ from sources")
    for info in zf.infolist():
        if info.file_size != expected[info.filename]:
            raise CompressError("verify-failed", f"{table}: {info.filename} size differs")


def _encrypt_one(tables_dir: Path, batch_dir: Path, table: str, passphrase: str) -> dict:
    sources = _table_sources(tables_dir, table)
    if not sources:
        raise CompressError("no-files", f"no extract files for table {table}")
    files = [{"name": p.name, "bytes": p.stat().st_size} for p in sources]
    archive = batch_dir / f"{table}.zip"
    with pyzipper.AESZipFile(
        archive, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES
    ) as zf:
        zf.setpassword(passphrase.encode())
        for p in sources:
            zf.write(p, arcname=p.name)
    with pyzipper.AESZipFile(archive) as zf:
        zf.setpassword(passphrase.encode())
        _verify_archive(zf, sources, table)
    for p in sources:  # only after the archive verified
        p.unlink()
    table_dir = Path(tables_dir) / table
    if table_dir.is_dir() and not any(table_dir.iterdir()):
        table_dir.rmdir()  # don't leave an empty husk behind
    return {"table": table, "files": files}


def encrypt_tables(tables_dir: Path, batch_dir: Path, tables: list[str], passphrase: str) -> list[dict]:
    """Encrypt each table, verify, delete its originals. The manifest is
    rewritten after every table so a mid-batch death still names what
    completed; a failure raises CompressError with .entries holding the
    completed tables (their originals are gone and the passphrase matters)."""
    entries: list[dict] = []
    batch_dir = Path(batch_dir)
    try:
        for table in tables:
            entries.append(_encrypt_one(Path(tables_dir), batch_dir, table, passphrase))
            _write_manifest(batch_dir, entries)
    except CompressError as e:
        e.entries = entries
        raise
    return entries


def _write_manifest(batch_dir: Path, entries: list[dict]) -> None:
    existing = read_manifest(batch_dir)
    manifest = {
        "batch_id": batch_dir.name,
        "created_at": (existing or {}).get("created_at", "") or _now_iso(),
        "tables": entries,
    }
    (batch_dir / "batch.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def read_manifest(batch_dir: Path) -> dict | None:
    try:
        data = json.loads((Path(batch_dir) / "batch.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def resolve_archive(encrypted_root: Path, batch_id: str, name: str) -> Path | None:
    """Strict resolution inside the encrypted root; None for anything else."""
    if not isinstance(batch_id, str) or not isinstance(name, str):
        return None
    if "/" in batch_id or batch_id in ("", ".", "..") or batch_id.startswith("."):
        return None
    if "/" in name or name in ("", ".", "..") or name != Path(name).name:
        return None
    candidate = (Path(encrypted_root) / batch_id / name).resolve()
    root = Path(encrypted_root).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate
