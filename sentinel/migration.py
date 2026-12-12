"""Explicit, bounded, copy-only collection-ledger schema migration.

The original database is opened read-only. A consistent SQLite backup is
verified, upgraded and verified again in a private staging directory. The new
name appears only through a no-replacement publication operation. Read-only
access does not prevent an unrelated process from changing the source; the
manifest fingerprints the consistent snapshot, not a claim about live writers.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time

from . import journal, journal_v1
from .adapters import canonical_json, digest_json


MAX_DATABASE_BYTES = 512 * 1024 * 1024
MAX_SCOPES = 100
BACKUP_TIMEOUT_SECONDS = 10.0
BACKUP_PAGES = 256
_TABLE_COLUMNS = {
    "sources": "scope,source,document,sha256",
    "batches": "scope,batch_id,source,document,sha256",
    "envelopes": "scope,batch_id,line,document,sha256",
    "attempts": "scope,sequence,source,document,sha256",
    "scope_state": "scope,document,sha256",
}
_TABLE_ORDER = {
    "sources": "scope,source", "batches": "scope,batch_id",
    "envelopes": "scope,batch_id,line", "attempts": "scope,sequence",
    "scope_state": "scope",
}
_PRESERVED_FIELDS = ("sources", "batches", "envelopes", "attempts", "events", "findings", "evaluation_id")


class MigrationError(journal_v1.JournalError):
    """Migration refused or failed without modifying the source ledger."""


def _size(conn: sqlite3.Connection) -> int:
    size = conn.execute("PRAGMA page_size").fetchone()[0]
    pages = conn.execute("PRAGMA page_count").fetchone()[0]
    if (type(size) is not int or type(pages) is not int
            or size <= 0 or pages <= 0 or size * pages > MAX_DATABASE_BYTES):
        raise MigrationError("migration snapshot exceeds the whole-ledger byte limit")
    return size


def _backup_snapshot(source: sqlite3.Connection, target: sqlite3.Connection) -> None:
    page_size = _size(source)
    deadline = time.monotonic() + BACKUP_TIMEOUT_SECONDS

    def progress(status: int, remaining: int, total: int) -> None:
        if time.monotonic() >= deadline:
            raise MigrationError("migration backup exceeded its time limit")
        if total * page_size > MAX_DATABASE_BYTES:
            raise MigrationError("migration snapshot exceeds the whole-ledger byte limit")
        if status not in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE, sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise MigrationError("migration backup could not complete")

    source.backup(target, pages=BACKUP_PAGES, progress=progress, sleep=0.01)


def _schema_rows(conn: sqlite3.Connection) -> list[tuple]:
    return [tuple(row) for row in conn.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name LIMIT 32")]


def _validate_legacy_schema(conn: sqlite3.Connection) -> None:
    # Compare with a fresh database made only from trusted frozen DDL. No copied
    # trigger/view/index statement is executed during the upgrade.
    reference = sqlite3.connect(":memory:")
    try:
        for statement in journal_v1._SCHEMA:
            reference.execute(statement)
        if _schema_rows(conn) != _schema_rows(reference):
            raise MigrationError("migration requires the unmodified schema-1 collection table contract")
    finally:
        reference.close()


def _integrity(conn: sqlite3.Connection) -> None:
    rows = conn.execute("PRAGMA quick_check(1)").fetchall()
    if len(rows) != 1 or rows[0][0] != "ok" or conn.execute("PRAGMA foreign_key_check").fetchone():
        raise MigrationError("migration SQLite integrity check failed")


def _scopes(conn: sqlite3.Connection) -> list[str]:
    # Table names are internal constants. Including every table prevents an
    # orphan scope from disappearing merely because it has no scope_state row.
    query = " UNION ".join(f"SELECT scope FROM {table}" for table in _TABLE_COLUMNS)
    scopes = [row[0] for row in conn.execute(query + " ORDER BY scope LIMIT ?", (MAX_SCOPES + 1,))]
    if not scopes or len(scopes) > MAX_SCOPES:
        raise MigrationError("migration requires between 1 and 100 complete legacy scopes")
    states = [row[0] for row in conn.execute("SELECT scope FROM scope_state ORDER BY scope LIMIT ?", (MAX_SCOPES + 1,))]
    if (scopes != states or any(not isinstance(scope, str) or not scope or len(scope) > 128 for scope in scopes)):
        raise MigrationError("migration found an incomplete legacy scope inventory")
    return scopes


def _legacy_fingerprints(conn: sqlite3.Connection, *, migrated: bool = False) -> dict[str, str]:
    result = {}
    for table, columns in _TABLE_COLUMNS.items():
        physical = "legacy_scope_state" if migrated and table == "scope_state" else table
        sha = hashlib.sha256()
        # Canonical JSON encodes the original string columns, including their
        # exact document bytes. Length prefixes make row boundaries unambiguous.
        for row in conn.execute(f"SELECT {columns} FROM {physical} ORDER BY {_TABLE_ORDER[table]}"):
            encoded = canonical_json(list(row)).encode("utf-8")
            sha.update(len(encoded).to_bytes(8, "big"))
            sha.update(encoded)
        result[table] = sha.hexdigest()
    return result


def _file_sha256(path: Path) -> str:
    if path.stat().st_size > MAX_DATABASE_BYTES:
        raise MigrationError("migration snapshot exceeds the whole-ledger byte limit")
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            sha.update(chunk)
    return sha.hexdigest()


def _staging_connection(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=1)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    return conn


def _verify_migrated(conn: sqlite3.Connection, legacy_views: dict, fingerprints: dict,
                     now: datetime, manifest: dict) -> dict:
    if (conn.execute("PRAGMA application_id").fetchone()[0] != journal.APPLICATION_ID
            or conn.execute("PRAGMA user_version").fetchone()[0] != journal.DATABASE_VERSION):
        raise MigrationError("migration produced an unexpected collection format")
    _size(conn)
    _integrity(conn)
    if _legacy_fingerprints(conn, migrated=True) != fingerprints:
        raise MigrationError("migration changed historical rows or their archived state")
    if _scopes(conn) != sorted(legacy_views):
        raise MigrationError("migration changed the complete scope inventory")
    if journal._migration_record(conn) != manifest:
        raise MigrationError("migration manifest differs from its verified snapshot")
    views = {}
    for scope, before in legacy_views.items():
        after = journal._inspect(conn, scope, now)
        if any(after[key] != before[key] for key in _PRESERVED_FIELDS):
            raise MigrationError("migration changed historical evidence or its interpretation")
        views[scope] = after
    return views


def _sync_directory(directory: Path) -> bool:
    if not hasattr(os, "O_DIRECTORY"):
        return False
    fd = None
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        os.fsync(fd)
        return True
    except OSError:
        # Publication already succeeded. Do not delete a complete destination
        # or report that no destination exists after a durability-only failure.
        return False
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def migrate(source: Path, destination: Path, *, now: datetime | None = None) -> dict:
    """Copy and validate a schema-1 collection ledger as a new schema-2 file.

    No original payload, source pathname, raw account map or credential is added
    to the manifest. A destination that already exists, even a dangling symlink,
    is never replaced. Hard-link publication is required; unsupported filesystems
    fail before publication rather than silently switching to an unsafe rename.
    """
    now = journal_v1._clock(now)
    source, destination = Path(source).absolute(), Path(destination).absolute()
    if source.is_symlink() or not source.is_file():
        raise MigrationError("migration source must be an existing regular non-symlink file")
    if source.resolve() == destination.resolve() or destination.exists() or destination.is_symlink():
        raise MigrationError("migration requires a new destination")
    if source.stat().st_size > MAX_DATABASE_BYTES:
        raise MigrationError("migration source exceeds the whole-ledger byte limit")

    staging_directory = None
    result = None
    try:
        # Open/identify the source before creating any output directories.
        original = journal_v1._open(source, writable=False)
        try:
            original.execute("BEGIN")
            _size(original)
            destination.parent.mkdir(parents=True, exist_ok=True)
            staging_directory = Path(tempfile.mkdtemp(prefix=".sentinel-migration-", dir=destination.parent))
            staging = staging_directory / "ledger.sqlite"
            fd = os.open(staging, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
            os.close(fd)
            target = _staging_connection(staging)
            try:
                _backup_snapshot(original, target)
            finally:
                target.close()
        finally:
            original.rollback()
            original.close()

        # Closed backup file fingerprint describes the actual verified snapshot.
        snapshot_sha256 = _file_sha256(staging)
        target = _staging_connection(staging)
        try:
            target.execute("BEGIN IMMEDIATE")
            _validate_legacy_schema(target)
            _integrity(target)
            scopes = _scopes(target)
            legacy_views = {scope: journal_v1._inspect(target, scope, now) for scope in scopes}
            fingerprints = _legacy_fingerprints(target)
            manifest = {
                "schema_version": 1, "from_database_version": 1,
                "to_database_version": journal.DATABASE_VERSION,
                "application_id": journal.APPLICATION_ID, "migrated_at": now.isoformat(),
                "snapshot_database_sha256": snapshot_sha256,
                "legacy_scopes": {scope: {
                    "state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"],
                    "attempt_count": len(view["attempts"]),
                } for scope, view in legacy_views.items()},
            }
            journal._upgrade_v1(target, legacy_views, now=now, manifest=manifest)
            _verify_migrated(target, legacy_views, fingerprints, now, manifest)
            target.commit()
        except Exception:
            target.rollback()
            raise
        finally:
            target.close()

        # Reopen after commit: verification must describe persisted content.
        target = journal._open(staging, writable=False)
        try:
            target.execute("BEGIN")
            views = _verify_migrated(target, legacy_views, fingerprints, now, manifest)
            target.rollback()
        finally:
            target.close()
        with staging.open("rb") as stream:
            os.fsync(stream.fileno())

        # No precheck can close the destination race; link fails atomically if
        # another actor creates that name. Never use replace/overwrite here.
        try:
            os.link(staging, destination, follow_symlinks=False)
        except FileExistsError:
            raise MigrationError("migration destination appeared before publication; it was preserved") from None
        except (OSError, NotImplementedError):
            raise MigrationError("migration requires filesystem support for safe no-replacement publication") from None

        result = {
            "status": "migrated", "database_schema_version": journal.DATABASE_VERSION,
            "migrated_scopes": len(views), "historical_rows_preserved": True,
            "source_open_mode": "read_only", "snapshot_database_sha256": snapshot_sha256,
            "manifest_sha256": digest_json(manifest),
            "scopes": {scope: {
                "evaluation_id": view["evaluation_id"], "state_sha256": view["state_sha256"],
                "legacy_state_sha256": legacy_views[scope]["state_sha256"],
            } for scope, view in views.items()},
            "directory_synced": _sync_directory(destination.parent),
        }
    finally:
        if staging_directory is not None:
            try:
                shutil.rmtree(staging_directory)
            except OSError:
                # It is safer to retain a private staged copy than to remove an
                # already published destination after a cleanup-only failure.
                if result is not None:
                    result["staging_removed"] = False
            else:
                if result is not None:
                    result["staging_removed"] = True
    return result
