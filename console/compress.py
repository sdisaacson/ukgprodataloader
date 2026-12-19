"""Compress & encrypt extract tables into AES-256 ZIP batches, deleting the
plaintext originals only after each archive verifies. The batch passphrase
never touches disk: it lives in the RESULTS dict (process memory) and in the
email/panel handoff only."""

import json
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pyzipper

from console import extractfiles

PASSPHRASE_BYTES = 24

RESULTS: dict[str, str] = {}  # batch_id -> passphrase; process memory only


class CompressError(Exception):
    """Refusal/failure; reason in {"no-tables", "no-files", "compress-active",
    "run-active", "verify-failed", "not-running"}."""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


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
    """Encrypt each table, verify, delete its originals; manifest last so a
    failure never leaves one behind. Completed tables stay completed."""
    entries = []
    for table in tables:
        entries.append(_encrypt_one(Path(tables_dir), Path(batch_dir), table, passphrase))
    manifest = {
        "batch_id": Path(batch_dir).name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": entries,
    }
    (Path(batch_dir) / "batch.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return entries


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
