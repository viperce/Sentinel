"""Transactional evidence for a bounded, single-operator offline laboratory.

Hashes detect accidental/incomplete alteration, not a malicious database owner.
Scope is a correlation namespace, not an authentication boundary.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sqlite3
from typing import Any

from .adapters import ADAPTER_VERSION, Batch, canonical_json, digest_json
from .replay import MAX_EVENTS, RULE_VERSION, Event, analyse, canonicalize_events, event_to_record, parse_event, strict_json_loads

DATABASE_VERSION = 1
MAX_SCOPE_IMPORTS = 1_000
MAX_SCOPE_PROVENANCE = 50_000
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class EvidenceError(ValueError):
    """Invalid, conflicting or inconsistent local evidence."""


_SCHEMA = (
    "CREATE TABLE events (scope TEXT NOT NULL, source TEXT NOT NULL, event_id TEXT NOT NULL, "
    "record_json TEXT NOT NULL, record_sha256 TEXT NOT NULL, PRIMARY KEY(scope,source,event_id))",
    "CREATE TABLE batches (batch_id TEXT PRIMARY KEY, scope TEXT NOT NULL, source TEXT NOT NULL, "
    "input_sha256 TEXT NOT NULL, config_sha256 TEXT NOT NULL, adapter TEXT NOT NULL, "
    "adapter_version TEXT NOT NULL, counts_json TEXT NOT NULL, skipped_json TEXT NOT NULL, "
    "imported_at TEXT NOT NULL)",
    "CREATE TABLE provenance (batch_id TEXT NOT NULL, line INTEGER NOT NULL, scope TEXT NOT NULL, "
    "source TEXT NOT NULL, event_id TEXT NOT NULL, raw_sha256 TEXT NOT NULL, "
    "PRIMARY KEY(batch_id,line), FOREIGN KEY(batch_id) REFERENCES batches(batch_id), "
    "FOREIGN KEY(scope,source,event_id) REFERENCES events(scope,source,event_id))",
    "CREATE TABLE findings (scope TEXT NOT NULL, finding_id TEXT NOT NULL, finding_json TEXT NOT NULL, "
    "PRIMARY KEY(scope,finding_id))",
    "CREATE TABLE evaluations (evaluation_id TEXT PRIMARY KEY, scope TEXT NOT NULL, "
    "event_set_sha256 TEXT NOT NULL, finding_set_sha256 TEXT NOT NULL, rule_version TEXT NOT NULL, evaluated_at TEXT NOT NULL)",
    "CREATE TABLE scope_state (scope TEXT PRIMARY KEY, evaluation_id TEXT NOT NULL, "
    "FOREIGN KEY(evaluation_id) REFERENCES evaluations(evaluation_id))",
)


def _valid_counts(counts: Any, skipped: Any) -> None:
    keys = {"lines", "blank", "records", "accepted", "unique", "duplicates", "skipped", "rejected", "timestamp_precision_reductions"}
    if not isinstance(counts, dict) or set(counts) != keys or any(type(v) is not int or not 0 <= v <= MAX_EVENTS for v in counts.values()):
        raise EvidenceError("invalid import accounting")
    if (counts["lines"] != counts["blank"] + counts["records"]
            or counts["records"] != counts["accepted"] + counts["skipped"] + counts["rejected"]
            or counts["accepted"] != counts["unique"] + counts["duplicates"]
            or counts["timestamp_precision_reductions"] > counts["accepted"]
            or counts["rejected"] != 0):
        raise EvidenceError("inconsistent import accounting")
    if (not isinstance(skipped, dict)
            or any(k not in {"not_windows", "unsupported_windows_event"} or type(v) is not int or v <= 0 for k, v in skipped.items())
            or sum(skipped.values()) != counts["skipped"]):
        raise EvidenceError("inconsistent skipped-record accounting")


def _evaluation(scope: str, events: list[Event], findings: list[dict]) -> tuple[str, str, str]:
    event_hash = digest_json([event_to_record(event) for event in events])
    finding_hash = digest_json(sorted(findings, key=lambda item: item["finding_id"]))
    identifier = digest_json({"scope": scope, "rule_version": RULE_VERSION, "events": event_hash, "findings": finding_hash})
    return identifier, event_hash, finding_hash


def _open(path: Path, *, writable: bool) -> sqlite3.Connection:
    path = path.absolute()
    if path.is_symlink():
        raise EvidenceError("database path must not be a symbolic link")
    if writable and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags, 0o600)
        os.close(fd)
    if not path.is_file():
        raise EvidenceError("database file does not exist")
    mode = "rw" if writable else "ro"
    conn = sqlite3.connect(path.as_uri() + f"?mode={mode}", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and writable:
            if conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchone():
                raise EvidenceError("unrecognised database; no migration attempted")
            conn.execute("BEGIN IMMEDIATE")
            for statement in _SCHEMA:
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version={DATABASE_VERSION}")
            conn.commit()
        elif version != DATABASE_VERSION:
            raise EvidenceError("unsupported database version")
        return conn
    except Exception:
        conn.close()
        raise


def _load_events(conn: sqlite3.Connection, scope: str) -> list[Event]:
    rows = conn.execute("SELECT * FROM events WHERE scope=? LIMIT ?", (scope, MAX_EVENTS + 1)).fetchall()
    if len(rows) > MAX_EVENTS:
        raise EvidenceError("scope exceeds offline evidence limit")
    result: list[Event] = []
    for row in rows:
        try:
            raw = strict_json_loads(row["record_json"])
            event = parse_event(raw)
            if (event.scope, event.source, event.event_id) != (row["scope"], row["source"], row["event_id"]):
                raise EvidenceError("stored event key mismatch")
            if digest_json(event_to_record(event)) != row["record_sha256"]:
                raise EvidenceError("stored event fingerprint mismatch")
        except (ValueError, TypeError) as exc:
            raise EvidenceError("stored event integrity check failed") from exc
        result.append(event)
    return canonicalize_events(result)


def _verified_findings(conn: sqlite3.Connection, scope: str, expected: list[dict]) -> list[dict]:
    rows = conn.execute("SELECT finding_id,finding_json FROM findings WHERE scope=? ORDER BY finding_id LIMIT ?",
                        (scope, MAX_EVENTS + 1)).fetchall()
    # Compare the stored projection to independently recomputed bounded evidence.
    # No arbitrary database JSON is interpreted; long valid evidence arrays do
    # not inherit a small event-record parser limit.
    if len(rows) != len(expected) or any(
        row["finding_id"] != finding["finding_id"] or row["finding_json"] != canonical_json(finding)
        for row, finding in zip(rows, expected)
    ):
        raise EvidenceError("stored finding projection differs from reproducible analysis")
    return expected


def ingest(path: Path, batch: Batch) -> dict[str, Any]:
    """Commit a complete batch and recomputed scope findings together, or roll back."""
    if batch.rejections or batch.counts.get("rejected", 0):
        raise EvidenceError("batch rejected; no evidence was imported")
    _valid_counts(batch.counts, batch.skipped)
    events = canonicalize_events(batch.events)
    if any((event.scope, event.source) != (batch.config.scope, batch.config.source) for event in events):
        raise EvidenceError("batch contains a different configured source or scope")
    if (not _SHA256.fullmatch(batch.batch_id) or not _SHA256.fullmatch(batch.input_sha256)
            or not _SHA256.fullmatch(batch.config.fingerprint)
            or batch.batch_id != digest_json({"input_sha256": batch.input_sha256,
                                              "configuration_sha256": batch.config.fingerprint,
                                              "adapter_version": ADAPTER_VERSION})):
        raise EvidenceError("invalid batch fingerprint")
    key_set = {(e.scope, e.source, e.event_id) for e in events}
    if len(events) != batch.counts["unique"] or len(batch.provenance) != batch.counts["accepted"]:
        raise EvidenceError("batch accounting does not match evidence")
    proof_keys = set()
    proof_lines = set()
    for item in batch.provenance:
        if ((item.scope, item.source, item.event_id) not in key_set
                or type(item.line) is not int or not 1 <= item.line <= batch.counts["lines"]
                or item.line in proof_lines or not _SHA256.fullmatch(item.raw_sha256)):
            raise EvidenceError("invalid evidence provenance")
        proof_keys.add((item.scope, item.source, item.event_id))
        proof_lines.add(item.line)
    if proof_keys != key_set:
        raise EvidenceError("event missing provenance")
    conn = _open(path, writable=True)
    new_count = 0
    try:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM scope_state WHERE scope=?", (batch.config.scope,)).fetchone():
            _snapshot_conn(conn, batch.config.scope)
        elif any(conn.execute(f"SELECT 1 FROM {table} WHERE scope=? LIMIT 1", (batch.config.scope,)).fetchone()
                 for table in ("events", "batches", "findings", "provenance")):
            raise EvidenceError("existing evidence has no current evaluation")
        existing = _load_events(conn, batch.config.scope)
        existing_keys = {(event.scope, event.source, event.event_id) for event in existing}
        by_key = {(event.scope, event.source, event.event_id): event for event in existing}
        for event in events:
            key = (event.scope, event.source, event.event_id)
            if key in by_key and by_key[key] != event:
                raise EvidenceError("conflicting stored event identifier")
            by_key[key] = event
        combined = canonicalize_events(by_key.values())
        if len(combined) > MAX_EVENTS:
            raise EvidenceError("scope exceeds offline evidence limit")
        for event in events:
            raw = event_to_record(event)
            key = (event.scope, event.source, event.event_id)
            if key not in existing_keys:
                conn.execute("INSERT INTO events VALUES (?,?,?,?,?)", (*key, canonical_json(raw), digest_json(raw)))
                new_count += 1
        now = datetime.now(timezone.utc).isoformat()
        batch_present = conn.execute("SELECT 1 FROM batches WHERE batch_id=?", (batch.batch_id,)).fetchone() is not None
        if not batch_present:
            import_count = conn.execute("SELECT COUNT(*) FROM batches WHERE scope=?", (batch.config.scope,)).fetchone()[0]
            proof_count = conn.execute("SELECT COUNT(*) FROM provenance WHERE scope=?", (batch.config.scope,)).fetchone()[0]
            if import_count >= MAX_SCOPE_IMPORTS or proof_count + len(batch.provenance) > MAX_SCOPE_PROVENANCE:
                raise EvidenceError("scope exceeds offline import or provenance limit")
            conn.execute("INSERT INTO batches VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (batch.batch_id, batch.config.scope, batch.config.source, batch.input_sha256,
                          batch.config.fingerprint, batch.config.adapter, ADAPTER_VERSION,
                          canonical_json(batch.counts), canonical_json(batch.skipped), now))
            conn.executemany("INSERT INTO provenance VALUES (?,?,?,?,?,?)",
                             [(batch.batch_id, p.line, p.scope, p.source, p.event_id, p.raw_sha256)
                              for p in batch.provenance])
        findings = analyse(combined)
        conn.execute("DELETE FROM findings WHERE scope=?", (batch.config.scope,))
        conn.executemany("INSERT INTO findings VALUES (?,?,?)",
                         [(f["scope"], f["finding_id"], canonical_json(f)) for f in findings])
        evaluation_id, event_set_hash, finding_set_hash = _evaluation(batch.config.scope, combined, findings)
        conn.execute("INSERT OR IGNORE INTO evaluations VALUES (?,?,?,?,?,?)",
                     (evaluation_id, batch.config.scope, event_set_hash, finding_set_hash, RULE_VERSION, now))
        conn.execute("INSERT INTO scope_state VALUES (?,?) ON CONFLICT(scope) DO UPDATE SET evaluation_id=excluded.evaluation_id",
                     (batch.config.scope, evaluation_id))
        conn.commit()
        return {"mode": "offline-lab", "scope": batch.config.scope, "batch_id": batch.batch_id,
                "already_imported": batch_present, "new_events": new_count,
                "existing_events": len(events) - new_count, "scope_events": len(combined),
                "findings": len(findings), "counts": batch.counts, "skipped": batch.skipped,
                "evaluation_id": evaluation_id}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _snapshot_conn(conn: sqlite3.Connection, scope: str) -> dict[str, Any]:
    state = conn.execute("SELECT * FROM scope_state WHERE scope=?", (scope,)).fetchone()
    if state is None:
        raise EvidenceError("scope has no verified import")
    if conn.execute("PRAGMA foreign_key_check").fetchone():
        raise EvidenceError("database contains broken evidence references")
    events = _load_events(conn, scope)
    expected = sorted(analyse(events), key=lambda item: item["finding_id"])
    stored = _verified_findings(conn, scope, expected)
    evaluation_id, event_hash, finding_hash = _evaluation(scope, events, expected)
    evaluation = conn.execute("SELECT * FROM evaluations WHERE evaluation_id=?", (state["evaluation_id"],)).fetchone()
    if (evaluation is None or evaluation["scope"] != scope or state["evaluation_id"] != evaluation_id
            or evaluation["event_set_sha256"] != event_hash or evaluation["finding_set_sha256"] != finding_hash
            or evaluation["rule_version"] != RULE_VERSION):
        raise EvidenceError("current evaluation integrity check failed")
    batches = []
    batch_rows = conn.execute("SELECT * FROM batches WHERE scope=? ORDER BY imported_at,batch_id LIMIT ?", (scope, MAX_SCOPE_IMPORTS + 1)).fetchall()
    provenance = [dict(row) for row in conn.execute(
        "SELECT batch_id,line,scope,source,event_id,raw_sha256 FROM provenance WHERE scope=? ORDER BY batch_id,line LIMIT ?",
        (scope, MAX_SCOPE_PROVENANCE + 1))]
    if len(batch_rows) > MAX_SCOPE_IMPORTS or len(provenance) > MAX_SCOPE_PROVENANCE:
        raise EvidenceError("scope exceeds offline import or provenance limit")
    proofs_by_batch: dict[str, list[dict]] = {}
    all_keys = {(event.scope, event.source, event.event_id) for event in events}
    observed_keys = set()
    for proof in provenance:
        key = (proof["scope"], proof["source"], proof["event_id"])
        if key not in all_keys or not _SHA256.fullmatch(proof["raw_sha256"]):
            raise EvidenceError("stored provenance integrity check failed")
        observed_keys.add(key)
        proofs_by_batch.setdefault(proof["batch_id"], []).append(proof)
    if observed_keys != all_keys:
        raise EvidenceError("stored event is missing provenance")
    for row in batch_rows:
        counts = strict_json_loads(row["counts_json"])
        skipped = strict_json_loads(row["skipped_json"])
        _valid_counts(counts, skipped)
        expected_batch = digest_json({"input_sha256": row["input_sha256"], "configuration_sha256": row["config_sha256"],
                                     "adapter_version": row["adapter_version"]})
        if (not _SHA256.fullmatch(row["input_sha256"]) or not _SHA256.fullmatch(row["config_sha256"])
                or expected_batch != row["batch_id"] or row["adapter_version"] != ADAPTER_VERSION
                or row["adapter"] not in {"normalized-v2", "wazuh-windows"}):
            raise EvidenceError("stored batch fingerprint mismatch")
        proofs = proofs_by_batch.pop(row["batch_id"], [])
        unique_keys = {(p["scope"], p["source"], p["event_id"]) for p in proofs}
        if (len(proofs) != counts["accepted"] or len(unique_keys) != counts["unique"]
                or any(p["scope"] != scope or p["source"] != row["source"]
                       or not 1 <= p["line"] <= counts["lines"] for p in proofs)):
            raise EvidenceError("stored provenance differs from import accounting")
        batches.append({"batch_id": row["batch_id"], "source": row["source"], "adapter": row["adapter"],
                        "counts": counts, "skipped": skipped, "imported_at": row["imported_at"],
                        "input_sha256": row["input_sha256"]})
    if proofs_by_batch:
        raise EvidenceError("stored provenance has an unknown batch")
    return {"mode": "offline-lab", "schema_version": DATABASE_VERSION, "scope": scope,
            "evaluation_id": evaluation_id, "events": [event_to_record(event) for event in events],
            "findings": stored, "imports": batches, "provenance": provenance,
            "coverage": "Unmeasured: local file replay does not establish live collection coverage."}


def snapshot(path: Path, scope: str) -> dict[str, Any]:
    """Return a verified current projection for exactly one explicitly named scope."""
    if not isinstance(scope, str) or not scope or len(scope) > 128:
        raise EvidenceError("an explicit scope is required")
    conn = _open(path, writable=False)
    try:
        conn.execute("BEGIN")
        result = _snapshot_conn(conn, scope)
        conn.rollback()
        return result
    finally:
        conn.close()


def backup(path: Path, destination: Path) -> None:
    """Use SQLite's consistent online backup API; never overwrite an existing copy."""
    if path.resolve() == destination.resolve() or destination.exists() or destination.is_symlink():
        raise EvidenceError("backup destination must be a new file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = _open(path, writable=False)
    fd = None
    target = None
    try:
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
        fd = None
        target = sqlite3.connect(destination)
        src.backup(target)
        if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise EvidenceError("backup database check failed")
        target.close()
        target = None
    except Exception:
        if target is not None:
            target.close()
        if fd is not None:
            os.close(fd)
        # Keep an incomplete copy for diagnosis rather than silently overwriting later.
        raise
    finally:
        src.close()
