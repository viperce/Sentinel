"""Pure, versioned source lifecycle and conservative collection-health views.

Lifecycle order comes from persisted sequence numbers and attempt barriers,
never wall-clock sorting. Configuration changes preserve earlier versions;
retirement changes the current obligation without deleting evidence or errors.
Actor/reason fields are local assertions, not authenticated identities.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any, Iterable
import unicodedata

from .adapters import canonical_json
from .collection import validate_summary
from .health import (MAX_RECEIPTS, MAX_SOURCES, ImportReceipt, evaluate_health,
                     parse_expectation, parse_receipt, receipt_to_record)
from .replay import parse_timestamp, strict_json_loads

SCHEMA_VERSION = 1
MAX_OPERATIONS = 4096
MAX_CONFIGURATIONS = 4096
MAX_VERSIONS_PER_SOURCE = 100
MAX_SUMMARY_BYTES = 1_048_576
MIGRATION_REASON = "Earlier registration time was not retained by collection schema 1."
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ACTIONS = frozenset({"register", "reconfigure", "retire", "reactivate"})


@dataclass(frozen=True)
class LifecycleEvent:
    sequence: int
    after_attempt: int
    scope: str
    source: str
    revision: int
    action: str
    recorded_at: datetime | None
    actor: str
    reason: str
    provenance: str
    configuration_version: int
    configuration_sha256: str
    configuration_json: str | None


@dataclass(frozen=True)
class ConfigurationVersion:
    version: int
    lifecycle_revision: int
    summary_json: str


@dataclass(frozen=True)
class SourceState:
    scope: str
    source: str
    revision: int
    active: bool
    configuration_version: int
    configuration_sha256: str
    activation_revision: int
    activation_after_attempt: int
    versions: tuple[ConfigurationVersion, ...]
    operations: tuple[LifecycleEvent, ...]


@dataclass(frozen=True)
class ContextualReceipt:
    receipt: ImportReceipt
    configuration_version: int
    lifecycle_revision: int


def _integer(value: Any, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid lifecycle integer")
    return value


def _identifier(value: Any) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise ValueError("invalid lifecycle identity")
    return value


def _text(value: Any, maximum: int) -> str:
    if (not isinstance(value, str) or not value or value != value.strip() or len(value) > maximum
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)):
        raise ValueError("invalid lifecycle metadata")
    return value


def _time(value: Any) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("invalid lifecycle clock")
    try:
        return parse_timestamp(value.astimezone(timezone.utc).isoformat())
    except (OverflowError, ValueError) as exc:
        raise ValueError("invalid lifecycle clock") from exc


def _summary(raw: Any) -> tuple[dict, str]:
    canonical = validate_summary(raw)
    encoded = canonical_json(canonical)
    if len(encoded.encode("utf-8")) > MAX_SUMMARY_BYTES:
        raise ValueError("configuration summary exceeds lifecycle limit")
    return canonical, encoded


def parse_event(raw: Any) -> LifecycleEvent:
    fields = {"schema_version", "sequence", "after_attempt", "scope", "source", "revision", "action",
              "recorded_at", "actor", "reason", "provenance", "configuration_version",
              "configuration_sha256", "configuration_summary"}
    if (not isinstance(raw, dict) or set(raw) != fields or type(raw["schema_version"]) is not int
            or raw["schema_version"] != SCHEMA_VERSION):
        raise ValueError("invalid lifecycle event fields")
    action, provenance = raw["action"], raw["provenance"]
    if not isinstance(action, str) or action not in _ACTIONS:
        raise ValueError("invalid lifecycle action")
    if not isinstance(provenance, str) or provenance not in {"local", "migration"}:
        raise ValueError("invalid lifecycle provenance")
    scope, source = _identifier(raw["scope"]), _identifier(raw["source"])
    actor, reason = _text(raw["actor"], 128), _text(raw["reason"], 512)
    if provenance == "migration":
        if (action != "register" or raw["recorded_at"] is not None or actor != "migration"
                or reason != MIGRATION_REASON or raw["after_attempt"] != 0):
            raise ValueError("invalid migrated registration assertion")
        recorded_at = None
    else:
        recorded_at = parse_timestamp(raw["recorded_at"])
    fingerprint = raw["configuration_sha256"]
    if not isinstance(fingerprint, str) or _SHA256.fullmatch(fingerprint) is None:
        raise ValueError("invalid configuration fingerprint")
    summary_json = None
    if action in {"register", "reconfigure"}:
        summary, summary_json = _summary(raw["configuration_summary"])
        if (summary["scope"], summary["source"], summary["configuration_sha256"]) != (scope, source, fingerprint):
            raise ValueError("lifecycle configuration binding mismatch")
    elif raw["configuration_summary"] is not None:
        raise ValueError("status operation cannot introduce configuration")
    return LifecycleEvent(
        _integer(raw["sequence"], 1, MAX_OPERATIONS), _integer(raw["after_attempt"], 0, MAX_RECEIPTS),
        scope, source, _integer(raw["revision"], 1, MAX_OPERATIONS), action, recorded_at, actor, reason,
        provenance, _integer(raw["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE), fingerprint, summary_json,
    )


def event_to_record(event: LifecycleEvent) -> dict:
    if not isinstance(event, LifecycleEvent):
        raise ValueError("expected a lifecycle event")
    raw = {"schema_version": SCHEMA_VERSION, "sequence": event.sequence, "after_attempt": event.after_attempt,
           "scope": event.scope, "source": event.source, "revision": event.revision, "action": event.action,
           "recorded_at": None if event.recorded_at is None else _time(event.recorded_at).isoformat(),
           "actor": event.actor, "reason": event.reason, "provenance": event.provenance,
           "configuration_version": event.configuration_version, "configuration_sha256": event.configuration_sha256,
           "configuration_summary": None if event.configuration_json is None else
           strict_json_loads(event.configuration_json, max_bytes=MAX_SUMMARY_BYTES)}
    normalized = parse_event(raw)
    if event.configuration_json != normalized.configuration_json:
        raise ValueError("lifecycle configuration is not canonical")
    return raw


def _apply(states: dict, event: LifecycleEvent) -> None:
    key = event.scope, event.source
    old = states.get(key)
    if old is None:
        if event.action != "register" or event.revision != 1 or event.configuration_version != 1:
            raise ValueError("source requires its first registration")
        versions = (ConfigurationVersion(1, 1, event.configuration_json),)
        state = SourceState(event.scope, event.source, 1, True, 1, event.configuration_sha256,
                            1, event.after_attempt, versions, (event,))
    else:
        if event.action == "register" or event.revision != old.revision + 1:
            raise ValueError("source lifecycle revision mismatch")
        versions = old.versions
        if event.action == "reconfigure":
            if (not old.active or event.configuration_version != old.configuration_version + 1
                    or event.configuration_sha256 == old.configuration_sha256
                    or len(versions) >= MAX_VERSIONS_PER_SOURCE):
                raise ValueError("invalid configuration transition")
            for version in versions:
                previous = strict_json_loads(version.summary_json, max_bytes=MAX_SUMMARY_BYTES)
                if (previous["configuration_sha256"] == event.configuration_sha256
                        and version.summary_json != event.configuration_json):
                    raise ValueError("configuration fingerprint has inconsistent historical content")
            versions += (ConfigurationVersion(event.configuration_version, event.revision, event.configuration_json),)
        else:
            if (event.configuration_version, event.configuration_sha256) != (old.configuration_version, old.configuration_sha256):
                raise ValueError("status transition changed configuration")
            if (event.action == "retire" and not old.active) or (event.action == "reactivate" and old.active):
                raise ValueError("invalid source status transition")
        renew = event.action in {"reconfigure", "reactivate"}
        state = SourceState(event.scope, event.source, event.revision, event.action != "retire",
                            event.configuration_version, event.configuration_sha256,
                            event.revision if renew else old.activation_revision,
                            event.after_attempt if renew else old.activation_after_attempt,
                            versions, old.operations + (event,))
    states[key] = state


def _read_history(events: Iterable[LifecycleEvent], *, scope: str | None = None,
                  attempt_count: int | None = None) -> tuple[list[LifecycleEvent], dict]:
    if scope is not None:
        _identifier(scope)
    if attempt_count is not None:
        _integer(attempt_count, 0, MAX_RECEIPTS)
    rows, states = [], {}
    previous_barrier = 0
    versions = 0
    for index, event in enumerate(events, 1):
        if index > MAX_OPERATIONS:
            raise ValueError("lifecycle history exceeds operation limit")
        event = parse_event(event_to_record(event))
        if scope is None:
            scope = event.scope
        if event.scope != scope or event.sequence != index or event.after_attempt < previous_barrier:
            raise ValueError("lifecycle operation ordering mismatch")
        if attempt_count is not None and event.after_attempt > attempt_count:
            raise ValueError("lifecycle barrier exceeds committed attempts")
        previous_barrier = event.after_attempt
        _apply(states, event)
        if len(states) > MAX_SOURCES:
            raise ValueError("lifecycle inventory exceeds source limit")
        versions += int(event.action in {"register", "reconfigure"})
        if versions > MAX_CONFIGURATIONS:
            raise ValueError("lifecycle history exceeds configuration limit")
        rows.append(event)
    return rows, states


def replay_lifecycle(events: Iterable[LifecycleEvent], *, scope: str | None = None,
                     attempt_count: int | None = None) -> dict[tuple[str, str], SourceState]:
    """Validate one scope's complete ordered history and derive current states."""
    return _read_history(events, scope=scope, attempt_count=attempt_count)[1]


def transition(events: Iterable[LifecycleEvent], *, scope: str, source: str, action: str,
               expected_revision: int, after_attempt: int, at: datetime | None, actor: str,
               reason: str, configuration_summary: dict | None = None,
               provenance: str = "local") -> LifecycleEvent:
    """Construct a checked next operation; the caller must persist it atomically.

    ``expected_revision`` is the caller's compare-and-swap expectation, not a
    permission decision. A same-fingerprint reconfiguration is rejected. A
    deliberate rollback to an earlier fingerprint creates a new version.
    """
    _identifier(scope), _identifier(source)
    _integer(expected_revision, 0, MAX_OPERATIONS)
    _integer(after_attempt, 0, MAX_RECEIPTS)
    rows, states = _read_history(events, scope=scope, attempt_count=after_attempt)
    old = states.get((scope, source))
    if expected_revision != (0 if old is None else old.revision):
        raise ValueError("source lifecycle compare-and-swap failed")
    summary = None if configuration_summary is None else _summary(configuration_summary)[0]
    version = 1 if old is None else old.configuration_version + int(action == "reconfigure")
    fingerprint = summary["configuration_sha256"] if summary is not None else None if old is None else old.configuration_sha256
    raw = {"schema_version": SCHEMA_VERSION, "sequence": len(rows) + 1, "after_attempt": after_attempt,
           "scope": scope, "source": source, "revision": expected_revision + 1, "action": action,
           "recorded_at": None if at is None else _time(at).isoformat(), "actor": actor, "reason": reason,
           "provenance": provenance, "configuration_version": version, "configuration_sha256": fingerprint,
           "configuration_summary": summary}
    event = parse_event(raw)
    _read_history([*rows, event], scope=scope, attempt_count=after_attempt)
    return event


def state_to_record(state: SourceState) -> dict:
    """Serialize a derived source state while checking its retained lineage."""
    if (not isinstance(state, SourceState) or not isinstance(state.operations, tuple)
            or not 1 <= len(state.operations) <= MAX_OPERATIONS or not isinstance(state.versions, tuple)):
        raise ValueError("invalid derived source state")
    _identifier(state.scope), _identifier(state.source)
    _integer(state.revision, 1, MAX_OPERATIONS)
    _integer(state.configuration_version, 1, MAX_VERSIONS_PER_SOURCE)
    _integer(state.activation_revision, 1, MAX_OPERATIONS)
    _integer(state.activation_after_attempt, 0, MAX_RECEIPTS)
    if type(state.active) is not bool or not 1 <= len(state.versions) <= MAX_VERSIONS_PER_SOURCE:
        raise ValueError("invalid derived source state")
    for version in state.versions:
        if not isinstance(version, ConfigurationVersion):
            raise ValueError("invalid derived source configuration")
        _integer(version.version, 1, MAX_VERSIONS_PER_SOURCE)
        _integer(version.lifecycle_revision, 1, MAX_OPERATIONS)
    rebuilt, previous_sequence, previous_barrier = {}, 0, 0
    for event in state.operations:
        event = parse_event(event_to_record(event))
        if ((event.scope, event.source) != (state.scope, state.source)
                or event.sequence <= previous_sequence or event.after_attempt < previous_barrier):
            raise ValueError("invalid derived source lineage")
        previous_sequence, previous_barrier = event.sequence, event.after_attempt
        _apply(rebuilt, event)
    if rebuilt[(state.scope, state.source)] != state:
        raise ValueError("derived source state differs from history")
    versions = [{"version": v.version, "lifecycle_revision": v.lifecycle_revision,
                 "summary": strict_json_loads(v.summary_json, max_bytes=MAX_SUMMARY_BYTES)} for v in state.versions]
    return {"scope": state.scope, "source": state.source, "revision": state.revision,
            "lifecycle_state": "active" if state.active else "retired",
            "configuration_version": state.configuration_version, "configuration_sha256": state.configuration_sha256,
            "activation_revision": state.activation_revision, "activation_after_attempt": state.activation_after_attempt,
            "configuration_summary": versions[-1]["summary"], "configuration_versions": versions,
            "last_operation": event_to_record(state.operations[-1]),
            "registration_provenance": state.operations[0].provenance,
            "registration_recorded_at": None if state.operations[0].recorded_at is None else state.operations[0].recorded_at.isoformat()}


def parse_context(raw: Any) -> ContextualReceipt:
    if not isinstance(raw, dict) or set(raw) != {"receipt", "configuration_version", "lifecycle_revision"}:
        raise ValueError("invalid lifecycle receipt context")
    return ContextualReceipt(parse_receipt(raw["receipt"]),
                             _integer(raw["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE),
                             _integer(raw["lifecycle_revision"], 1, MAX_OPERATIONS))


def context_to_record(context: ContextualReceipt) -> dict:
    if not isinstance(context, ContextualReceipt):
        raise ValueError("expected a contextual receipt")
    raw = {"receipt": receipt_to_record(context.receipt), "configuration_version": context.configuration_version,
           "lifecycle_revision": context.lifecycle_revision}
    parse_context(raw)
    return raw


def _validated_contexts(events: list[LifecycleEvent], contexts: Iterable[ContextualReceipt]) -> list[ContextualReceipt]:
    result, latest, position = [], {}, 0
    for index, context in enumerate(contexts, 1):
        if index > MAX_RECEIPTS:
            raise ValueError("lifecycle receipts exceed attempt limit")
        context = parse_context(context_to_record(context))
        receipt = context.receipt
        if receipt.sequence != index:
            raise ValueError("lifecycle attempt sequence mismatch")
        while position < len(events) and events[position].after_attempt < index:
            event = events[position]
            latest[(event.scope, event.source)] = event
            position += 1
        event = latest.get((receipt.scope, receipt.source))
        if (event is None or event.action == "retire"
                or (context.configuration_version, context.lifecycle_revision)
                != (event.configuration_version, event.revision)):
            raise ValueError("receipt differs from its applicable source revision")
        result.append(context)
    if any(event.after_attempt > len(result) for event in events):
        raise ValueError("lifecycle barrier exceeds attempt history")
    return result


def evaluate_lifecycle_health(events: Iterable[LifecycleEvent], contextual_receipts: Iterable[ContextualReceipt],
                              *, now: datetime) -> dict:
    """Evaluate current source obligations without laundering historical failures.

    Freshness requires genuinely new evidence under the current configuration
    and after the latest register/reconfigure/reactivate barrier. Retry flags
    remain based on original observations already seen by the collector across
    all versions. Lifecycle changes themselves never produce a successful
    receipt. The full receipt history is retained and separately exposed.
    """
    now = _time(now)
    rows, states = _read_history(events)
    contexts = _validated_contexts(rows, contextual_receipts)
    grouped = {key: [] for key in states}
    for context in contexts:
        grouped[(context.receipt.scope, context.receipt.source)].append(context)
    output = []
    for key in sorted(states):
        state = states[key]
        summary = strict_json_loads(state.versions[-1].summary_json, max_bytes=MAX_SUMMARY_BYTES)
        expectation = parse_expectation(summary["expectation"])
        history = [context.receipt for context in grouped[key]]
        eligible = [context.receipt for context in grouped[key]
                    if context.configuration_version == state.configuration_version
                    and context.lifecycle_revision >= state.activation_revision
                    and context.receipt.sequence > state.activation_after_attempt]
        historical = evaluate_health([expectation], history, now=now)["sources"][0]
        current = evaluate_health([expectation], eligible, now=now)["sources"][0]
        issues = set(current["issues"])
        unresolved = None
        for receipt in history:
            if receipt.outcome in {"failed", "rejected"}:
                unresolved = receipt
            elif receipt.accepted > 0 and not receipt.is_retry:
                unresolved = None
        if unresolved is not None:
            issues.add("unresolved_import_failure")
        if not any(receipt.outcome == "imported" and receipt.accepted > 0 and not receipt.is_retry for receipt in eligible):
            issues.add("awaiting_current_period_evidence")
        # Reconfiguration/retirement cannot hide retained future clocks or a
        # still-regressed source receipt clock. Historical totals stay visible.
        issues.update(set(historical["issues"]) & {"receipt_clock_regressed", "receipt_clock_ahead",
                                                    "event_clock_ahead", "heartbeat_clock_ahead"})
        clocks = [event.recorded_at for event in state.operations if event.recorded_at is not None]
        if clocks:
            if any((stamp - now).total_seconds() > expectation.allowed_clock_skew_seconds for stamp in clocks):
                issues.add("lifecycle_clock_ahead")
            if (max(clocks) - clocks[-1]).total_seconds() > expectation.allowed_clock_skew_seconds:
                issues.add("lifecycle_clock_regressed")
        retained_state = current["state"]
        if retained_state == "current" and issues:
            retained_state = "degraded"
        current.update({"issues": sorted(issues), "state": retained_state if state.active else "retired",
                        "retained_state": retained_state, "lifecycle_state": "active" if state.active else "retired",
                        "revision": state.revision, "configuration_version": state.configuration_version,
                        "configuration_sha256": state.configuration_sha256,
                        "activation_revision": state.activation_revision, "activation_after_attempt": state.activation_after_attempt,
                        "current_period_receipts": len(eligible), "historical_health": historical,
                        "unresolved_failure_sequence": None if unresolved is None else unresolved.sequence})
        # Top-level accounting is lifetime retained history; freshness fields
        # above remain current-period-only. Historical_health makes that split
        # explicit and retains all old receipt timestamps and anomaly counts.
        for field in ("attempts", "retries", "successful_attempts", "rejected_attempts", "failed_attempts",
                      "last_failure_at", "last_failure_code", "latest_attempt_at", "latest_attempt_sequence",
                      "receipt_clock_regressions", "event_receipt_skew_anomalies", "heartbeat_receipt_skew_anomalies",
                      "parsed_non_retry_counts", "parser_error_rate"):
            current[field] = historical[field]
        output.append(current)
    active = [source for source in output if source["lifecycle_state"] == "active"]
    return {"schema_version": SCHEMA_VERSION, "mode": "offline-source-lifecycle-health",
            "evaluated_at": now.isoformat(), "coverage": "unknown", "source_count": len(output),
            "active_source_count": len(active), "retired_source_count": len(output) - len(active),
            "receipt_count": len(contexts),
            "states": {state: sum(source["state"] == state for source in active)
                       for state in ("unknown", "stale", "degraded", "current")},
            "sources": output}
