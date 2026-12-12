"""Versioned, bounded SQLite collection ledger with source lifecycle history.

Schema 2 retains every configuration revision and binds attempts/deliveries to
their historical configuration. Schema 1 uses a frozen verifier for reads and
requires explicit copy migration before new writes. Source retirement changes
future expectations, never earlier evidence, findings or failed attempts.
Migrated scopes also recheck their exact archived schema-1 state against the
retained original source/attempt/evidence prefix inside the same inspection.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from typing import Any

from .adapters import MAX_RECORD_BYTES, canonical_json, digest_json
from .collection import (CollectedBatch, CollectionConfig, CollectionInputError, batch_summary,
                         config_summary, load_batch, validate_batch_summary, validate_summary)
from .envelope import (MAX_ENVELOPES, Envelope, envelope_to_record, observation_key,
                       observation_ref, parse_binding, parse_envelope, project_events)
from .health import (MAX_RECEIPTS, MAX_SOURCES, ImportReceipt, evaluate_health, parse_expectation,
                     parse_receipt, receipt_to_record)
from . import journal_v1
from .lifecycle import (MAX_CONFIGURATIONS, MAX_OPERATIONS, MIGRATION_REASON, ContextualReceipt,
                        event_to_record as lifecycle_to_record, parse_event as parse_lifecycle,
                        replay_lifecycle, transition, evaluate_lifecycle_health)
from .replay import MAX_EVENTS, RULE_VERSION, analyse, event_to_record, parse_timestamp, strict_json_loads

APPLICATION_ID = 0x534E544C  # SNTL; legacy evidence databases use application_id=0.
DATABASE_VERSION = 2
PROJECTION_VERSION = "origin-v1"
MAX_BATCHES = 1000
_SCHEMA = (
    "CREATE TABLE sources (scope TEXT NOT NULL, source TEXT NOT NULL, document TEXT NOT NULL, "
    "sha256 TEXT NOT NULL, PRIMARY KEY(scope,source))",
    "CREATE TABLE batches (scope TEXT NOT NULL, batch_id TEXT NOT NULL, source TEXT NOT NULL, "
    "document TEXT NOT NULL, sha256 TEXT NOT NULL, configuration_version INTEGER NOT NULL, PRIMARY KEY(scope,batch_id), "
    "FOREIGN KEY(scope,source) REFERENCES sources(scope,source))",
    "CREATE TABLE envelopes (scope TEXT NOT NULL, batch_id TEXT NOT NULL, line INTEGER NOT NULL, "
    "document TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(scope,batch_id,line), "
    "FOREIGN KEY(scope,batch_id) REFERENCES batches(scope,batch_id))",
    "CREATE TABLE attempts (scope TEXT NOT NULL, sequence INTEGER NOT NULL, source TEXT NOT NULL, "
    "document TEXT NOT NULL, sha256 TEXT NOT NULL, configuration_version INTEGER NOT NULL, "
    "lifecycle_revision INTEGER NOT NULL, PRIMARY KEY(scope,sequence), "
    "FOREIGN KEY(scope,source) REFERENCES sources(scope,source))",
    "CREATE TABLE scope_state (scope TEXT PRIMARY KEY, document TEXT NOT NULL, sha256 TEXT NOT NULL)",
)

_LIFECYCLE_SCHEMA = (
    "CREATE TABLE source_versions (scope TEXT NOT NULL, source TEXT NOT NULL, version INTEGER NOT NULL, "
    "document TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(scope,source,version), "
    "FOREIGN KEY(scope,source) REFERENCES sources(scope,source))",
    "CREATE TABLE lifecycle_events (scope TEXT NOT NULL, sequence INTEGER NOT NULL, source TEXT NOT NULL, "
    "document TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(scope,sequence), "
    "FOREIGN KEY(scope,source) REFERENCES sources(scope,source))",
    "CREATE TABLE legacy_scope_state (scope TEXT PRIMARY KEY, document TEXT NOT NULL, sha256 TEXT NOT NULL)",
    "CREATE TABLE migration_manifest (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL, sha256 TEXT NOT NULL)",
)


JournalError = journal_v1.JournalError


def _clock(now: datetime | None) -> datetime:
    value = datetime.now(timezone.utc) if now is None else now
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise JournalError("collection clock requires an aware timestamp")
    return parse_timestamp(value.astimezone(timezone.utc).isoformat())


def _open(path: Path, *, writable: bool) -> sqlite3.Connection:
    path = path.absolute()
    if path.is_symlink():
        raise JournalError("collection path must not be a symbolic link")
    created = False
    if writable and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
        created = True
    if not path.is_file():
        raise JournalError("collection store does not exist")
    mode = "rw" if writable else "ro"
    conn = sqlite3.connect(path.as_uri() + f"?mode={mode}", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    try:
        application = conn.execute("PRAGMA application_id").fetchone()[0]
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if created:
            conn.execute("BEGIN IMMEDIATE")
            for statement in (*_SCHEMA, *_LIFECYCLE_SCHEMA):
                conn.execute(statement)
            conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
            conn.execute(f"PRAGMA user_version={DATABASE_VERSION}")
            conn.commit()
        elif application != APPLICATION_ID or version not in ({DATABASE_VERSION} if writable else {1, DATABASE_VERSION}):
            raise JournalError("not a supported collection ledger; no migration attempted")
        return conn
    except Exception:
        conn.close()
        raise


def _decode(row: sqlite3.Row, *, limit: int = MAX_RECORD_BYTES) -> dict:
    document = strict_json_loads(row["document"], max_bytes=limit)
    if not isinstance(document, dict) or canonical_json(document) != row["document"] or digest_json(document) != row["sha256"]:
        raise JournalError("collection document integrity check failed")
    return document


def _rows(conn: sqlite3.Connection, table: str, scope: str, maximum: int, order: str) -> list[sqlite3.Row]:
    # Table/order names are fixed internal constants, never user input.
    rows = conn.execute(f"SELECT * FROM {table} WHERE scope=? ORDER BY {order} LIMIT ?", (scope, maximum + 1)).fetchall()
    if len(rows) > maximum:
        raise JournalError("collection scope exceeds offline limits")
    return rows


def _state(scope: str, sources: list[dict], batches: list[dict], envelopes: list[dict], attempts: list[dict], events: list, findings: list,
           versions: list[dict], lifecycle_events: list[dict], attempt_contexts: list[dict], batch_contexts: list[dict], migration: dict | None) -> dict:
    event_hash = digest_json([event_to_record(event) for event in events])
    finding_hash = digest_json(findings)
    evaluation_id = digest_json({"scope": scope, "rule_version": RULE_VERSION,
                                 "projection_version": PROJECTION_VERSION,
                                 "events": event_hash, "findings": finding_hash})
    return {"schema_version": DATABASE_VERSION, "scope": scope, "rule_version": RULE_VERSION,
            "projection_version": PROJECTION_VERSION, "source_set_sha256": digest_json(sources),
            "batch_set_sha256": digest_json(batches), "envelope_set_sha256": digest_json(envelopes),
            "attempt_set_sha256": digest_json(attempts), "configuration_set_sha256": digest_json(versions),
            "lifecycle_set_sha256": digest_json(lifecycle_events), "attempt_context_sha256": digest_json(attempt_contexts),
            "batch_context_sha256": digest_json(batch_contexts), "migration_sha256": digest_json(migration), "evaluation_id": evaluation_id,
            "event_set_sha256": event_hash, "finding_set_sha256": finding_hash}


def _valid_batch(batch: CollectedBatch, summary: dict) -> None:
    if (not isinstance(batch.envelopes, tuple)
            or len(batch.envelopes) != summary["counts"]["accepted"]):
        raise JournalError("batch requires immutable envelopes")
    bindings = {canonical_json(b) for b in config_summary(batch.config)["origins"]}
    lines = set()
    for envelope in batch.envelopes:
        raw = envelope_to_record(envelope)
        binding = {"scope": envelope.origin.scope, "source": envelope.origin.source,
                   "namespace": envelope.origin.namespace, "generation": envelope.origin.generation}
        if (canonical_json(binding) not in bindings or envelope.raw_reference.input_sha256 != batch.input_sha256
                or envelope.raw_reference.line in lines or envelope.raw_reference.line > summary["counts"]["lines"]):
            raise JournalError("batch evidence differs from configured source or input")
        lines.add(envelope.raw_reference.line)
    if (len(batch.envelopes) != summary["counts"]["accepted"]
            or len(project_events(batch.envelopes)) != summary["counts"]["unique"]
            or lines.intersection(item["line"] for item in summary["rejections"])):
        raise JournalError("batch evidence differs from accounting")


def _migration_record(conn: sqlite3.Connection) -> dict | None:
    """Check the retained upgrade manifest and exact previous state documents."""
    rows = conn.execute("SELECT * FROM migration_manifest LIMIT 2").fetchall()
    archived = conn.execute("SELECT * FROM legacy_scope_state ORDER BY scope LIMIT 101").fetchall()
    if not rows:
        if archived:
            raise JournalError("archived legacy state has no migration manifest")
        return None
    if len(rows) != 1 or rows[0]["id"] != 1 or len(archived) > 100:
        raise JournalError("invalid migration metadata")
    record = _decode(rows[0], limit=1_048_576)
    keys = {"schema_version", "from_database_version", "to_database_version", "application_id",
            "migrated_at", "snapshot_database_sha256", "legacy_scopes"}
    if (set(record) != keys or type(record["schema_version"]) is not int or record["schema_version"] != 1
            or type(record["from_database_version"]) is not int or record["from_database_version"] != 1
            or type(record["to_database_version"]) is not int or record["to_database_version"] != DATABASE_VERSION
            or type(record["application_id"]) is not int or record["application_id"] != APPLICATION_ID
            or not isinstance(record["snapshot_database_sha256"], str)
            or len(record["snapshot_database_sha256"]) != 64
            or any(char not in "0123456789abcdef" for char in record["snapshot_database_sha256"])):
        raise JournalError("invalid migration manifest")
    parse_timestamp(record["migrated_at"])
    inventory = record["legacy_scopes"]
    if not isinstance(inventory, dict) or not 1 <= len(inventory) <= 100 or set(inventory) != {row["scope"] for row in archived}:
        raise JournalError("migration scope inventory differs from archived state")
    for row in archived:
        old = _decode(row)
        entry = inventory[row["scope"]]
        if (not isinstance(entry, dict) or set(entry) != {"state_sha256", "evaluation_id", "attempt_count"}
                or type(old.get("schema_version")) is not int or old.get("schema_version") != 1
                or old.get("scope") != row["scope"]
                or entry["state_sha256"] != row["sha256"] or entry["evaluation_id"] != old.get("evaluation_id")
                or type(entry["attempt_count"]) is not int or not 0 <= entry["attempt_count"] <= MAX_RECEIPTS):
            raise JournalError("migration archived-state fingerprint differs")
    return record


def _verify_migration_prefix(conn: sqlite3.Connection, scope: str, migration: dict | None, *,
                             sources: list[dict], operations: list, batches: list[dict],
                             envelopes: list[dict], envelope_contexts: list[dict], objects: list[Envelope],
                             attempts: list[dict], attempt_contexts: list[dict]) -> None:
    """Cross-check this scope's archive against its retained pre-upgrade history.

    Inputs are the bounded, validated arrays from this same inspection/read
    transaction. Migration provenance selects original registrations, including
    sources with no attempts; the recorded scope-wide sequence cutoff selects
    attempts. Neither wall clocks nor current source policy define the prefix.
    Fresh scopes skip this additional check. No historical bytes are rewritten.
    """
    if migration is None or scope not in migration["legacy_scopes"]:
        return
    entry = migration["legacy_scopes"][scope]
    cutoff = entry["attempt_count"]
    if cutoff > len(attempts):
        raise JournalError("migration prefix exceeds retained attempt history")

    original_sources = {event.source for event in operations if event.provenance == "migration"}
    # The main verifier already binds each sources row to its version-1 summary.
    # Preserve its original lexical order; later local registrations are excluded
    # even when they also occurred at the zero-attempt barrier.
    old_sources = [source for source in sources if source["source"] in original_sources]
    if not old_sources or len(old_sources) != len(original_sources):
        raise JournalError("migration prefix lacks its original source inventory")
    old_attempts = attempts[:cutoff]
    for context in attempt_contexts[:cutoff]:
        if (context["source"] not in original_sources or context["configuration_version"] != 1
                or context["lifecycle_revision"] != 1):
            raise JournalError("migration prefix attempt has non-original source context")

    # A rejected attempt may name a batch first accepted after migration. Only
    # imported prefix receipts admit historical batches, including empty ones
    # and first commits that were already semantic original-observation retries.
    committed = {attempt["batch"]["batch_id"] for attempt in old_attempts
                 if attempt["receipt"]["outcome"] == "imported"}
    old_batches = [batch for batch in batches if batch["batch_id"] in committed]
    old_envelopes, old_objects = [], []
    for record, context, envelope in zip(envelopes, envelope_contexts, objects, strict=True):
        if context["batch_id"] in committed:
            old_envelopes.append(record)
            old_objects.append(envelope)
    old_events = project_events(old_objects)
    old_findings = sorted(analyse(old_events), key=lambda item: item["finding_id"])
    expected = journal_v1._state(scope, old_sources, old_batches, old_envelopes,
                                 old_attempts, old_events, old_findings)
    archived = conn.execute("SELECT * FROM legacy_scope_state WHERE scope=?", (scope,)).fetchone()
    # Canonical bytes, not dict equality: JSON true must not compare as integer 1.
    # _migration_record checked the archive/manifest inventory in this transaction.
    if (archived is None or archived["document"] != canonical_json(expected)
            or archived["sha256"] != digest_json(expected)
            or entry["state_sha256"] != archived["sha256"]
            or entry["evaluation_id"] != expected["evaluation_id"]):
        raise JournalError("migration archived state differs from retained original prefix")


def _inspect(conn: sqlite3.Connection, scope: str, now: datetime, *, require_state: bool = True) -> dict:
    state_row = conn.execute("SELECT * FROM scope_state WHERE scope=?", (scope,)).fetchone()
    if require_state and state_row is None:
        raise JournalError("scope has no registered collection sources")
    if conn.execute("PRAGMA foreign_key_check").fetchone():
        raise JournalError("collection contains broken references")
    migration = _migration_record(conn)
    attempt_rows = _rows(conn, "attempts", scope, MAX_RECEIPTS, "sequence")
    sources = []
    by_source = {}
    for row in _rows(conn, "sources", scope, MAX_SOURCES, "source"):
        record = _decode(row, limit=1_048_576)
        summary = validate_summary(record)
        if summary != record or (record["scope"], record["source"]) != (scope, row["source"]):
            raise JournalError("stored source binding mismatch")
        by_source[row["source"]] = record
        sources.append(record)
    if not sources:
        raise JournalError("scope has no registered collection sources")
    versions = []
    by_version = {}
    for row in _rows(conn, "source_versions", scope, MAX_CONFIGURATIONS, "source,version"):
        record = _decode(row, limit=1_048_576)
        if (validate_summary(record) != record or (record["scope"], record["source"]) != (scope, row["source"])
                or row["source"] not in by_source or type(row["version"]) is not int or row["version"] < 1):
            raise JournalError("invalid historical configuration binding")
        by_version[(row["source"], row["version"])] = record
        versions.append({"configuration_version": row["version"], **record})
    lifecycle_records, operations = [], []
    for row in _rows(conn, "lifecycle_events", scope, MAX_OPERATIONS, "sequence"):
        record = _decode(row, limit=1_048_576)
        event = parse_lifecycle(record)
        if (lifecycle_to_record(event) != record
                or (event.scope, event.source, event.sequence) != (scope, row["source"], row["sequence"])):
            raise JournalError("stored lifecycle key mismatch")
        if event.provenance == "migration" and (migration is None or scope not in migration["legacy_scopes"]):
            raise JournalError("migrated registration lacks its upgrade record")
        lifecycle_records.append(record)
        operations.append(event)
    states = replay_lifecycle(operations, scope=scope, attempt_count=len(attempt_rows))
    if {source for state_scope, source in states} != set(by_source):
        raise JournalError("source inventory differs from lifecycle history")
    expected_versions = {}
    current_sources = []
    for (_, source), state in sorted(states.items()):
        for version in state.versions:
            expected_versions[(source, version.version)] = strict_json_loads(version.summary_json, max_bytes=1_048_576)
        if expected_versions[(source, 1)] != by_source[source]:
            raise JournalError("initial source configuration was replaced")
        current_sources.append({**expected_versions[(source, state.configuration_version)],
                                "configuration_version": state.configuration_version,
                                "revision": state.revision, "active": state.active,
                                "activation_revision": state.activation_revision,
                                "activation_after_attempt": state.activation_after_attempt})
    if expected_versions != by_version:
        raise JournalError("configuration versions differ from lifecycle history")
    batches = []
    batch_contexts = []
    by_batch = {}
    for row in _rows(conn, "batches", scope, MAX_BATCHES, "batch_id"):
        record = validate_batch_summary(_decode(row))
        source = by_version.get((row["source"], row["configuration_version"]))
        if (source is None or record["batch_id"] != row["batch_id"] or record["counts"]["rejected"] != 0
                or record["configuration_sha256"] != source["configuration_sha256"]):
            raise JournalError("stored collection batch differs from configuration")
        by_batch[row["batch_id"]] = (row["source"], record, row["configuration_version"])
        batches.append({"source": row["source"], **record})
        batch_contexts.append({"scope": scope, "source": row["source"], "batch_id": row["batch_id"],
                               "configuration_version": row["configuration_version"]})
    envelopes = []
    envelope_contexts = []
    objects = []
    by_batch_envelopes: dict[str, list[Envelope]] = {key: [] for key in by_batch}
    for row in _rows(conn, "envelopes", scope, MAX_ENVELOPES, "batch_id,line"):
        record = _decode(row)
        source_name, summary, version = by_batch[row["batch_id"]]
        source = by_version[(source_name, version)]
        origin = record.get("origin")
        if not isinstance(origin, dict):
            raise JournalError("invalid stored origin")
        binding = {"scope": scope, "source": source_name,
                   "namespace": origin.get("namespace"), "generation": origin.get("generation")}
        if binding not in source["origins"]:
            raise JournalError("stored envelope has an unconfigured original stream")
        envelope = parse_envelope(record, parse_binding(binding))
        if (envelope_to_record(envelope) != record or envelope.raw_reference.line != row["line"]
                or envelope.raw_reference.line > summary["counts"]["lines"]
                or envelope.raw_reference.input_sha256 != summary["input_sha256"]):
            raise JournalError("stored envelope differs from input accounting")
        by_batch_envelopes[row["batch_id"]].append(envelope)
        objects.append(envelope)
        envelopes.append(record)
        envelope_contexts.append({"source": source_name, "batch_id": row["batch_id"],
                                  "configuration_version": version, "line": row["line"]})
    for key, (_, summary, _) in by_batch.items():
        group = by_batch_envelopes[key]
        if len(group) != summary["counts"]["accepted"] or len(project_events(group)) != summary["counts"]["unique"]:
            raise JournalError("stored collection batch has missing evidence")
    attempts = []
    contextual_receipts = []
    attempt_contexts = []
    seen_batches = set()
    seen_observations = set()
    seen_source_observations: dict[str, set] = {key: set() for key in by_source}
    for index, row in enumerate(attempt_rows, start=1):
        record = _decode(row)
        if (set(record) != {"schema_version", "receipt", "configuration_sha256", "batch", "new_observations", "new_source_observations", "envelopes_added"}
                or type(record["schema_version"]) is not int or record["schema_version"] != 1):
            raise JournalError("invalid attempt fields")
        receipt = parse_receipt(record["receipt"])
        source = by_version.get((row["source"], row["configuration_version"]))
        if (source is None or (receipt.scope, receipt.source, receipt.sequence) != (scope, row["source"], index)
                or row["sequence"] != index or record["configuration_sha256"] != source["configuration_sha256"]):
            raise JournalError("invalid ordered collection receipt")
        summary = None if record["batch"] is None else validate_batch_summary(record["batch"])
        for key in ("new_observations", "new_source_observations", "envelopes_added"):
            if type(record[key]) is not int or not 0 <= record[key] <= 10_000:
                raise JournalError("invalid attempt evidence counters")
        if summary is None:
            if (receipt.outcome != "failed" or receipt.accepted or receipt.skipped or receipt.rejected
                    or receipt.is_retry or any(record[k] for k in ("new_observations", "new_source_observations", "envelopes_added"))):
                raise JournalError("incomplete input receipt claims parsed evidence")
        else:
            counts = summary["counts"]
            if (summary["configuration_sha256"] != source["configuration_sha256"]
                    or (receipt.accepted, receipt.skipped, receipt.rejected) != tuple(counts[k] for k in ("accepted", "skipped", "rejected"))):
                raise JournalError("receipt differs from batch accounting")
            if receipt.outcome == "imported":
                stored = by_batch.get(summary["batch_id"])
                if stored is None or stored[:2] != (receipt.source, summary):
                    raise JournalError("successful receipt lacks its committed batch")
                group = by_batch_envelopes[summary["batch_id"]]
                keys = {observation_key(e) for e in group}
                new_global = len(keys - seen_observations)
                new_source = len(keys - seen_source_observations[receipt.source])
                present = summary["batch_id"] in seen_batches
                if not present and stored[2] != row["configuration_version"]:
                    raise JournalError("batch version differs from its first successful receipt")
                retry = present or (counts["accepted"] > 0 and new_source == 0)
                latest = max((e.event.timestamp for e in group), default=None)
                if ((record["new_observations"], record["new_source_observations"], record["envelopes_added"])
                        != (new_global, new_source, 0 if present else len(group))
                        or receipt.is_retry != retry or receipt.latest_event_at != latest):
                    raise JournalError("retry or evidence receipt accounting mismatch")
                seen_batches.add(summary["batch_id"])
                seen_observations.update(keys)
                seen_source_observations[receipt.source].update(keys)
            elif (receipt.is_retry or any(record[k] for k in ("new_observations", "new_source_observations", "envelopes_added"))
                  or (receipt.outcome == "rejected") != (counts["rejected"] > 0)):
                raise JournalError("failed receipt claims committed evidence")
        if receipt.heartbeat_at is not None:
            raise JournalError("offline imports cannot claim a heartbeat")
        attempts.append(record)
        contextual_receipts.append(ContextualReceipt(receipt, row["configuration_version"], row["lifecycle_revision"]))
        attempt_contexts.append({"scope": scope, "source": row["source"], "attempt_sequence": index,
                                 "configuration_version": row["configuration_version"], "lifecycle_revision": row["lifecycle_revision"]})
    if seen_batches != set(by_batch):
        raise JournalError("collection batch is missing its committed receipt")
    _verify_migration_prefix(conn, scope, migration, sources=sources, operations=operations,
                             batches=batches, envelopes=envelopes, envelope_contexts=envelope_contexts,
                             objects=objects, attempts=attempts, attempt_contexts=attempt_contexts)
    events = project_events(objects)
    findings = sorted(analyse(events), key=lambda item: item["finding_id"])
    expected = _state(scope, sources, batches, envelopes, attempts, events, findings,
                      versions, lifecycle_records, attempt_contexts, batch_contexts, migration)
    if require_state and _decode(state_row) != expected:
        raise JournalError("collection state fingerprint mismatch")
    health = evaluate_lifecycle_health(operations, contextual_receipts, now=now)
    return {"mode": "offline-collection-lab", "database_schema_version": DATABASE_VERSION,
            "envelope_schema_version": 3, "scope": scope, "evaluation_id": expected["evaluation_id"],
            "state_sha256": digest_json(expected), "sources": sources, "batches": batches,
            "envelopes": envelopes, "attempts": attempts, "events": [event_to_record(event) for event in events],
            "findings": findings, "health": health, "coverage": "unknown",
            "configuration_versions": versions, "current_sources": current_sources,
            "lifecycle_events": lifecycle_records, "attempt_contexts": attempt_contexts,
            "batch_contexts": batch_contexts, "envelope_contexts": envelope_contexts,
            "migration": migration, "_state": expected, "_objects": objects,
            "_source_states": states, "_operations": operations}


def _write_state(conn: sqlite3.Connection, scope: str, now: datetime) -> dict:
    view = _inspect(conn, scope, now, require_state=False)
    state = view["_state"]
    conn.execute("INSERT INTO scope_state VALUES (?,?,?) ON CONFLICT(scope) DO UPDATE SET document=excluded.document,sha256=excluded.sha256",
                 (scope, canonical_json(state), digest_json(state)))
    return view


def _existing(conn: sqlite3.Connection, scope: str, now: datetime) -> dict | None:
    if conn.execute("SELECT 1 FROM scope_state WHERE scope=?", (scope,)).fetchone():
        return _inspect(conn, scope, now)
    if any(conn.execute(f"SELECT 1 FROM {table} WHERE scope=? LIMIT 1", (scope,)).fetchone()
           for table in ("sources", "batches", "envelopes", "attempts", "source_versions", "lifecycle_events")):
        raise JournalError("existing collection data is missing state")
    return None


def _persist_operation(conn: sqlite3.Connection, event) -> None:
    record = lifecycle_to_record(event)
    if event.action in {"register", "reconfigure"}:
        summary = record["configuration_summary"]
        conn.execute("INSERT INTO source_versions VALUES (?,?,?,?,?)",
                     (event.scope, event.source, event.configuration_version, canonical_json(summary), digest_json(summary)))
    conn.execute("INSERT INTO lifecycle_events VALUES (?,?,?,?,?)",
                 (event.scope, event.sequence, event.source, canonical_json(record), digest_json(record)))


def _register(conn: sqlite3.Connection, summary: dict, before: dict | None, now: datetime):
    key = summary["scope"], summary["source"]
    state = None if before is None else before["_source_states"].get(key)
    if state is not None:
        if strict_json_loads(state.versions[-1].summary_json, max_bytes=1_048_576) != summary:
            raise JournalError("source configuration changed; use the explicit configure operation")
        return False, state
    if before is not None and len(before["sources"]) >= MAX_SOURCES:
        raise JournalError("source inventory exceeds offline limit")
    history = [] if before is None else before["_operations"]
    attempts = 0 if before is None else len(before["attempts"])
    event = transition(history, scope=summary["scope"], source=summary["source"], action="register",
                       expected_revision=0, after_attempt=attempts, at=now,
                       actor="local-operator", reason="Initial offline source registration.", configuration_summary=summary)
    conn.execute("INSERT INTO sources VALUES (?,?,?,?)", (summary["scope"], summary["source"], canonical_json(summary), digest_json(summary)))
    _persist_operation(conn, event)
    state = replay_lifecycle([*history, event], scope=summary["scope"], attempt_count=attempts)[key]
    return True, state


def register(path: Path, config: CollectionConfig, *, now: datetime | None = None) -> dict:
    summary, now = config_summary(config), _clock(now)
    conn = _open(path, writable=True)
    try:
        conn.execute("BEGIN IMMEDIATE")
        before = _existing(conn, summary["scope"], now)
        added, state = _register(conn, summary, before, now)
        view = _write_state(conn, summary["scope"], now)
        conn.commit()
        return {"status": "registered", "source_added": added, "scope": summary["scope"],
                "source": summary["source"], "state_sha256": view["state_sha256"],
                "active": state.active, "revision": state.revision, "configuration_version": state.configuration_version}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _change_source(path: Path, scope: str, source: str, *, action: str, expected_revision: int,
                   reason: str, actor: str, now: datetime | None, summary: dict | None = None) -> dict:
    """Append a checked operation and its derived state in one write transaction."""
    now = _clock(now)
    if not path.is_file():
        raise JournalError("lifecycle changes require an existing collection ledger")
    conn = _open(path, writable=True)
    try:
        conn.execute("BEGIN IMMEDIATE")
        before = _existing(conn, scope, now)
        if before is None or (scope, source) not in before["_source_states"]:
            raise JournalError("source is not registered in the selected scope")
        try:
            event = transition(before["_operations"], scope=scope, source=source, action=action,
                               expected_revision=expected_revision, after_attempt=len(before["attempts"]),
                               at=now, actor=actor, reason=reason, configuration_summary=summary)
        except ValueError as exc:
            raise JournalError(str(exc)) from exc
        _persist_operation(conn, event)
        view = _write_state(conn, scope, now)
        state = view["_source_states"][(scope, source)]
        conn.commit()
        return {"status": {"reconfigure": "reconfigured", "retire": "retired", "reactivate": "reactivated"}[action],
                "scope": scope, "source": source, "active": state.active, "revision": state.revision,
                "configuration_version": state.configuration_version, "state_sha256": view["state_sha256"],
                "evaluation_id": view["evaluation_id"],
                "health": next(item for item in view["health"]["sources"] if item["source"] == source)}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def configure(path: Path, config: CollectionConfig, *, expected_revision: int, reason: str,
              actor: str = "local-operator", now: datetime | None = None) -> dict:
    """Create a configuration version; earlier policy and evidence remain intact."""
    summary = config_summary(config)
    return _change_source(path, summary["scope"], summary["source"], action="reconfigure",
                          expected_revision=expected_revision, reason=reason, actor=actor, now=now, summary=summary)


def retire(path: Path, scope: str, source: str, *, expected_revision: int, reason: str,
           actor: str = "local-operator", now: datetime | None = None) -> dict:
    """Remove a future source obligation without deleting its historical record."""
    return _change_source(path, scope, source, action="retire", expected_revision=expected_revision,
                          reason=reason, actor=actor, now=now)


def reactivate(path: Path, scope: str, source: str, *, expected_revision: int, reason: str,
               actor: str = "local-operator", now: datetime | None = None) -> dict:
    """Restore the obligation; new original evidence must establish freshness."""
    return _change_source(path, scope, source, action="reactivate", expected_revision=expected_revision,
                          reason=reason, actor=actor, now=now)


def _upgrade_v1(conn: sqlite3.Connection, legacy_views: dict[str, dict], *, now: datetime, manifest: dict) -> None:
    """Upgrade an already verified private copy inside the caller's transaction.

    The migration boundary owns source validation, copy isolation, rollback and
    publication. This helper never commits and never opens the original file.
    Original document/hash columns are retained byte for byte. The previous
    scope fingerprints are archived before schema-2 fingerprints replace them.
    """
    now = _clock(now)
    if (not conn.in_transaction or conn.execute("PRAGMA user_version").fetchone()[0] != 1
            or conn.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
            or not isinstance(legacy_views, dict) or not 1 <= len(legacy_views) <= 100
            or set(legacy_views) != {row[0] for row in conn.execute("SELECT scope FROM scope_state")}):
        raise JournalError("upgrade requires a verified schema-1 copy and explicit transaction")
    conn.execute("ALTER TABLE batches ADD COLUMN configuration_version INTEGER NOT NULL DEFAULT 1")
    conn.execute("ALTER TABLE attempts ADD COLUMN configuration_version INTEGER NOT NULL DEFAULT 1")
    conn.execute("ALTER TABLE attempts ADD COLUMN lifecycle_revision INTEGER NOT NULL DEFAULT 1")
    for statement in _LIFECYCLE_SCHEMA:
        conn.execute(statement)
    conn.execute("INSERT INTO legacy_scope_state SELECT scope,document,sha256 FROM scope_state")
    conn.execute("INSERT INTO migration_manifest VALUES (?,?,?)", (1, canonical_json(manifest), digest_json(manifest)))
    for scope, before in sorted(legacy_views.items()):
        history = []
        for summary in sorted(before["sources"], key=lambda item: item["source"]):
            event = transition(history, scope=scope, source=summary["source"], action="register",
                               expected_revision=0, after_attempt=0, at=None, actor="migration",
                               reason=MIGRATION_REASON, configuration_summary=summary, provenance="migration")
            _persist_operation(conn, event)
            history.append(event)
    conn.execute(f"PRAGMA user_version={DATABASE_VERSION}")
    preserved = ("sources", "batches", "envelopes", "attempts", "events", "findings", "evaluation_id")
    for scope, before in sorted(legacy_views.items()):
        after = _write_state(conn, scope, now)
        if any(after[key] != before[key] for key in preserved):
            raise JournalError("upgrade changed retained evidence or its interpretation")


def record_attempt(path: Path, config: CollectionConfig, *, now: datetime,
                   batch: CollectedBatch | None = None, failure_code: str | None = None) -> dict:
    source, now = config_summary(config), _clock(now)
    summary = None if batch is None else batch_summary(batch)
    if batch is not None:
        if config_summary(batch.config) != source:
            raise JournalError("attempt configuration differs from parsed batch")
        _valid_batch(batch, summary)
    if (batch is None) != (failure_code is not None):
        raise JournalError("attempt requires either a parsed batch or a failure code")
    # Validate caller-supplied failure codes before creating a database.
    if failure_code is not None:
        receipt_to_record(ImportReceipt(1, source["scope"], source["source"], now, "failed", failure_code=failure_code))
    conn = _open(path, writable=True)
    try:
        conn.execute("BEGIN IMMEDIATE")
        before = _existing(conn, source["scope"], now)
        _, source_state = _register(conn, source, before, now)
        if not source_state.active:
            raise JournalError("source is retired; explicit reactivation is required")
        existing_objects = [] if before is None else before["_objects"]
        sequence = 1 if before is None else len(before["attempts"]) + 1
        if sequence > MAX_RECEIPTS:
            raise JournalError("attempt journal is full; no automatic history deletion")
        new_global = new_source = added = 0
        retry = False
        latest = None
        outcome = "failed" if batch is None else "rejected" if summary["counts"]["rejected"] else "imported"
        failure_code = "rejected_records" if outcome == "rejected" else failure_code
        if outcome == "imported":
            all_keys = {observation_key(e) for e in existing_objects}
            source_keys = {observation_key(e) for e in existing_objects if e.event.source == source["source"]}
            incoming_keys = {observation_key(e) for e in batch.envelopes}
            present = conn.execute("SELECT 1 FROM batches WHERE scope=? AND batch_id=?", (source["scope"], batch.batch_id)).fetchone() is not None
            new_objects = [] if present else list(batch.envelopes)
            existing_batches = 0 if before is None else len(before["batches"])
            if (not present and (existing_batches >= MAX_BATCHES
                                 or len(existing_objects) + len(new_objects) > MAX_ENVELOPES
                                 or len(all_keys | incoming_keys) > MAX_EVENTS)):
                raise JournalError("evidence ledger is full; no automatic history deletion")
            try:
                project_events([*existing_objects, *new_objects])
            except ValueError:
                outcome, failure_code = "failed", "event_conflict"
            else:
                if not present:
                    conn.execute("INSERT INTO batches VALUES (?,?,?,?,?,?)",
                                 (source["scope"], batch.batch_id, source["source"], canonical_json(summary), digest_json(summary),
                                  source_state.configuration_version))
                    conn.executemany("INSERT INTO envelopes VALUES (?,?,?,?,?)",
                                     [(source["scope"], batch.batch_id, e.raw_reference.line,
                                       canonical_json(envelope_to_record(e)), digest_json(envelope_to_record(e))) for e in batch.envelopes])
                new_global, new_source = len(incoming_keys - all_keys), len(incoming_keys - source_keys)
                added = len(new_objects)
                retry = present or (summary["counts"]["accepted"] > 0 and new_source == 0)
                latest = max((e.event.timestamp for e in batch.envelopes), default=None)
        counts = {"accepted": 0, "skipped": 0, "rejected": 0} if summary is None else summary["counts"]
        receipt = ImportReceipt(sequence, source["scope"], source["source"], now, outcome,
                                counts["accepted"], counts["skipped"], counts["rejected"], retry,
                                latest, None, failure_code)
        entry = {"schema_version": 1, "receipt": receipt_to_record(receipt),
                 "configuration_sha256": source["configuration_sha256"], "batch": summary,
                 "new_observations": new_global, "new_source_observations": new_source, "envelopes_added": added}
        conn.execute("INSERT INTO attempts VALUES (?,?,?,?,?,?,?)", (source["scope"], sequence, source["source"],
                     canonical_json(entry), digest_json(entry), source_state.configuration_version, source_state.revision))
        view = _write_state(conn, source["scope"], now)
        conn.commit()
        return {"status": outcome, "receipt_persisted": True, "scope": source["scope"], "source": source["source"],
                "sequence": sequence, "is_retry": retry, "failure_code": failure_code,
                "configuration_version": source_state.configuration_version, "lifecycle_revision": source_state.revision,
                "new_observations": new_global, "new_source_observations": new_source, "envelopes_added": added,
                "scope_observations": len(view["events"]), "findings": len(view["findings"]),
                "evaluation_id": view["evaluation_id"], "state_sha256": view["state_sha256"],
                "counts": None if summary is None else summary["counts"],
                "health": next(s for s in view["health"]["sources"] if s["source"] == source["source"])}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def collect(path: Path, config: CollectionConfig, input_path: Path, *, now: datetime | None = None) -> dict:
    now = _clock(now)
    config_summary(config)
    if path.resolve() == input_path.resolve():
        raise JournalError("collection input cannot be its own ledger")
    try:
        batch = load_batch(input_path, config)
    except CollectionInputError as exc:
        return record_attempt(path, config, now=now, failure_code=exc.code)
    return record_attempt(path, config, now=now, batch=batch)


def snapshot(path: Path, scope: str, *, now: datetime | None = None) -> dict:
    now = _clock(now)
    if not isinstance(scope, str) or not scope or len(scope) > 128:
        raise JournalError("an explicit scope is required")
    conn = _open(path, writable=False)
    try:
        conn.execute("BEGIN")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        view = journal_v1._inspect(conn, scope, now) if version == 1 else _inspect(conn, scope, now)
        conn.rollback()
        return {k: v for k, v in view.items() if not k.startswith("_")}
    finally:
        conn.close()


def backup(path: Path, destination: Path) -> None:
    if path.resolve() == destination.resolve() or destination.exists() or destination.is_symlink():
        raise JournalError("backup requires a new destination")
    src = _open(path, writable=False)
    target = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
        target = sqlite3.connect(destination)
        src.backup(target)
        if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise JournalError("collection backup integrity check failed")
    finally:
        if target is not None:
            target.close()
        src.close()
