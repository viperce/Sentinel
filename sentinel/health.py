"""Pure collection-health evaluation for the bounded offline laboratory.

Import attempts are not live heartbeats. Freshness of original event evidence,
freshness of a successful import, and explicitly configured heartbeat evidence
are evaluated separately. No result establishes network safety or complete
telemetry coverage. Callers provide an aware clock; this module performs no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any, Iterable

from .replay import parse_timestamp

SCHEMA_VERSION = 1
MAX_SOURCES = 1_000
MAX_RECEIPTS = 1_000
MAX_RECORDS = 10_000
MAX_INTERVAL_SECONDS = 365 * 24 * 60 * 60
MAX_SEQUENCE = (1 << 63) - 1
FAILURE_CODES = frozenset({
    "rejected_records", "input_unreadable", "input_limits", "input_invalid",
    "event_conflict", "storage_failure", "source_mismatch", "unknown_failure",
})
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")


@dataclass(frozen=True)
class SourceExpectation:
    scope: str
    source: str
    stale_after_seconds: int
    allowed_clock_skew_seconds: int = 300
    heartbeat_after_seconds: int | None = None


@dataclass(frozen=True)
class ImportReceipt:
    sequence: int
    scope: str
    source: str
    recorded_at: datetime
    outcome: str
    accepted: int = 0
    skipped: int = 0
    rejected: int = 0
    is_retry: bool = False
    latest_event_at: datetime | None = None
    heartbeat_at: datetime | None = None
    failure_code: str | None = None


def _identifier(value: Any) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise ValueError("invalid health source identifier")
    return value


def _integer(value: Any, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("invalid health integer")
    return value


def _time(value: Any) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError("invalid health timestamp")
    try:
        if value.utcoffset() is None:
            raise ValueError("invalid health timestamp")
        return parse_timestamp(value.astimezone(timezone.utc).isoformat())
    except (ValueError, OverflowError) as exc:
        raise ValueError("invalid health timestamp") from exc


def _optional_time(value: Any) -> datetime | None:
    return None if value is None else _time(value)


def _stamp(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def parse_expectation(raw: Any) -> SourceExpectation:
    keys = {"schema_version", "scope", "source", "stale_after_seconds",
            "allowed_clock_skew_seconds", "heartbeat_after_seconds"}
    if (not isinstance(raw, dict) or set(raw) != keys
            or type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION):
        raise ValueError("invalid source expectation")
    heartbeat = raw["heartbeat_after_seconds"]
    if heartbeat is not None:
        heartbeat = _integer(heartbeat, 1, MAX_INTERVAL_SECONDS)
    return SourceExpectation(
        _identifier(raw["scope"]), _identifier(raw["source"]),
        _integer(raw["stale_after_seconds"], 1, MAX_INTERVAL_SECONDS),
        _integer(raw["allowed_clock_skew_seconds"], 0, MAX_INTERVAL_SECONDS), heartbeat,
    )


def expectation_to_record(expectation: SourceExpectation) -> dict[str, Any]:
    if not isinstance(expectation, SourceExpectation):
        raise ValueError("expected source expectation")
    raw = {"schema_version": SCHEMA_VERSION, "scope": expectation.scope, "source": expectation.source,
           "stale_after_seconds": expectation.stale_after_seconds,
           "allowed_clock_skew_seconds": expectation.allowed_clock_skew_seconds,
           "heartbeat_after_seconds": expectation.heartbeat_after_seconds}
    parse_expectation(raw)
    return raw


def parse_receipt(raw: Any) -> ImportReceipt:
    keys = {"schema_version", "sequence", "scope", "source", "recorded_at", "outcome",
            "accepted", "skipped", "rejected", "is_retry", "latest_event_at",
            "heartbeat_at", "failure_code"}
    if (not isinstance(raw, dict) or set(raw) != keys
            or type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION):
        raise ValueError("invalid import receipt")
    outcome = raw["outcome"]
    if (not isinstance(outcome, str) or outcome not in {"imported", "rejected", "failed"}
            or type(raw["is_retry"]) is not bool):
        raise ValueError("invalid import receipt outcome")
    accepted, skipped, rejected = (_integer(raw[key], 0, MAX_RECORDS)
                                   for key in ("accepted", "skipped", "rejected"))
    if accepted + skipped + rejected > MAX_RECORDS:
        raise ValueError("import receipt exceeds record limit")
    failure = raw["failure_code"]
    if failure is not None and (not isinstance(failure, str) or failure not in FAILURE_CODES):
        raise ValueError("invalid import receipt failure code")
    recorded_at = parse_timestamp(raw["recorded_at"])
    latest = None if raw["latest_event_at"] is None else parse_timestamp(raw["latest_event_at"])
    heartbeat = None if raw["heartbeat_at"] is None else parse_timestamp(raw["heartbeat_at"])
    if outcome == "imported":
        if rejected != 0 or failure is not None or (accepted > 0) != (latest is not None):
            raise ValueError("inconsistent successful import receipt")
    elif failure is None or latest is not None or heartbeat is not None:
        raise ValueError("inconsistent failed import receipt")
    if outcome == "rejected" and rejected == 0:
        raise ValueError("rejected import receipt requires a rejection")
    return ImportReceipt(
        _integer(raw["sequence"], 1, MAX_SEQUENCE), _identifier(raw["scope"]),
        _identifier(raw["source"]), recorded_at, outcome, accepted, skipped,
        rejected, raw["is_retry"], latest, heartbeat, failure,
    )


def receipt_to_record(receipt: ImportReceipt) -> dict[str, Any]:
    if not isinstance(receipt, ImportReceipt):
        raise ValueError("expected import receipt")
    raw = {
        "schema_version": SCHEMA_VERSION, "sequence": receipt.sequence,
        "scope": receipt.scope, "source": receipt.source,
        "recorded_at": _stamp(_time(receipt.recorded_at)), "outcome": receipt.outcome,
        "accepted": receipt.accepted, "skipped": receipt.skipped, "rejected": receipt.rejected,
        "is_retry": receipt.is_retry, "latest_event_at": _stamp(_optional_time(receipt.latest_event_at)),
        "heartbeat_at": _stamp(_optional_time(receipt.heartbeat_at)), "failure_code": receipt.failure_code,
    }
    parse_receipt(raw)
    return raw


def _age(now: datetime, value: datetime | None) -> float | None:
    return None if value is None else max(0.0, (now - value).total_seconds())


def _freshness(now: datetime, value: datetime | None, threshold: int) -> str:
    if value is None:
        return "unknown"
    return "current" if (now - value).total_seconds() <= threshold else "stale"


def _evaluate_source(expectation: SourceExpectation, rows: list[ImportReceipt], now: datetime) -> dict[str, Any]:
    rows.sort(key=lambda receipt: receipt.sequence)
    non_retries = [receipt for receipt in rows if not receipt.is_retry]
    effective_attempts = [receipt for receipt in rows
                          if not receipt.is_retry or receipt.outcome != "imported"]
    committed = [receipt for receipt in non_retries if receipt.outcome == "imported"]
    evidence = [receipt for receipt in committed if receipt.accepted > 0]
    heartbeat_rows = [receipt for receipt in committed if receipt.heartbeat_at is not None]
    latest_attempt = rows[-1] if rows else None
    latest_effective_attempt = effective_attempts[-1] if effective_attempts else None
    last_data_receipt = max((row.recorded_at for row in evidence), default=None)
    last_event = max((row.latest_event_at for row in evidence), default=None)
    last_heartbeat = max((row.heartbeat_at for row in heartbeat_rows), default=None)
    data_state = _freshness(now, last_event, expectation.stale_after_seconds)
    attempt_state = _freshness(now, last_data_receipt, expectation.stale_after_seconds)
    heartbeat_state = ("not_configured" if expectation.heartbeat_after_seconds is None else
                       _freshness(now, last_heartbeat, expectation.heartbeat_after_seconds))
    issues: set[str] = set()
    if data_state == "unknown":
        issues.add("no_supported_evidence")
    elif data_state == "stale":
        issues.add("stale_event_evidence")
    if attempt_state == "stale":
        issues.add("stale_successful_import")
    if heartbeat_state == "unknown":
        issues.add("missing_heartbeat")
    elif heartbeat_state == "stale":
        issues.add("stale_heartbeat")
    # Clock rollback is evaluated in durable journal sequence order, never by
    # sorting potentially regressed timestamps. A subsequent attempt at/after
    # the earlier high-water clock can resolve the active anomaly.
    high_water: datetime | None = None
    regressions = 0
    for receipt in rows:
        if (high_water is not None
                and (high_water - receipt.recorded_at).total_seconds() > expectation.allowed_clock_skew_seconds):
            regressions += 1
        high_water = receipt.recorded_at if high_water is None else max(high_water, receipt.recorded_at)
    if (latest_attempt is not None and high_water is not None
            and (high_water - latest_attempt.recorded_at).total_seconds() > expectation.allowed_clock_skew_seconds):
        issues.add("receipt_clock_regressed")
    if any((receipt.recorded_at - now).total_seconds() > expectation.allowed_clock_skew_seconds for receipt in rows):
        issues.add("receipt_clock_ahead")
    if last_event is not None and (last_event - now).total_seconds() > expectation.allowed_clock_skew_seconds:
        issues.add("event_clock_ahead")
    if (last_heartbeat is not None
            and (last_heartbeat - now).total_seconds() > expectation.allowed_clock_skew_seconds):
        issues.add("heartbeat_clock_ahead")
    event_skew_rows = [receipt for receipt in evidence
                      if (receipt.latest_event_at - receipt.recorded_at).total_seconds()
                      > expectation.allowed_clock_skew_seconds]
    heartbeat_skew_rows = [receipt for receipt in heartbeat_rows
                          if (receipt.heartbeat_at - receipt.recorded_at).total_seconds()
                          > expectation.allowed_clock_skew_seconds]
    # A corrected subsequent new-data receipt can resolve relative clock skew.
    # History remains visible. Retained data that is still ahead of the injected
    # evaluation clock remains an active anomaly through event_clock_ahead above;
    # a newer receipt carrying older data cannot hide a future evidence watermark.
    if evidence and evidence[-1] in event_skew_rows:
        issues.add("event_after_receipt")
    if heartbeat_rows and heartbeat_rows[-1] in heartbeat_skew_rows:
        issues.add("heartbeat_after_receipt")
    if latest_effective_attempt is not None:
        if latest_effective_attempt.outcome == "rejected":
            issues.add("latest_import_rejected")
        elif latest_effective_attempt.outcome == "failed":
            issues.add("latest_import_failed")
        elif latest_effective_attempt.accepted == 0:
            issues.add("latest_import_has_no_supported_evidence")
    # Unknown/stale take precedence over the more general degraded state, while
    # every active failure remains visible in issues. No state is named healthy.
    if data_state == "unknown":
        state = "unknown"
    elif data_state == "stale" or attempt_state == "stale" or heartbeat_state == "stale":
        state = "stale"
    elif issues:
        state = "degraded"
    else:
        state = "current"
    failures = [receipt for receipt in rows if receipt.outcome in {"rejected", "failed"}]
    counts = {key: sum(getattr(receipt, key) for receipt in non_retries)
              for key in ("accepted", "skipped", "rejected")}
    parsed = sum(counts.values())
    return {
        "scope": expectation.scope, "source": expectation.source, "state": state,
        "data_freshness": data_state, "attempt_freshness": attempt_state,
        "heartbeat_freshness": heartbeat_state, "coverage": "unknown",
        "issues": sorted(issues), "stale_after_seconds": expectation.stale_after_seconds,
        "allowed_clock_skew_seconds": expectation.allowed_clock_skew_seconds,
        "heartbeat_after_seconds": expectation.heartbeat_after_seconds,
        "latest_event_at": _stamp(last_event), "event_age_seconds": _age(now, last_event),
        "last_data_receipt_at": _stamp(last_data_receipt),
        "data_receipt_age_seconds": _age(now, last_data_receipt),
        "latest_attempt_at": _stamp(None if latest_attempt is None else latest_attempt.recorded_at),
        "latest_effective_attempt_at": _stamp(None if latest_effective_attempt is None else latest_effective_attempt.recorded_at),
        "latest_attempt_sequence": None if latest_attempt is None else latest_attempt.sequence,
        "last_heartbeat_at": _stamp(last_heartbeat), "heartbeat_age_seconds": _age(now, last_heartbeat),
        "attempts": len(rows), "retries": len(rows) - len(non_retries),
        "successful_attempts": sum(receipt.outcome == "imported" for receipt in rows),
        "rejected_attempts": sum(receipt.outcome == "rejected" for receipt in rows),
        "failed_attempts": sum(receipt.outcome == "failed" for receipt in rows),
        "last_failure_at": _stamp(None if not failures else failures[-1].recorded_at),
        "last_failure_code": None if not failures else failures[-1].failure_code,
        "receipt_clock_regressions": regressions,
        "event_receipt_skew_anomalies": len(event_skew_rows),
        "heartbeat_receipt_skew_anomalies": len(heartbeat_skew_rows),
        "parsed_non_retry_counts": counts,
        "parser_error_rate": None if parsed == 0 else counts["rejected"] / parsed,
    }


def evaluate_health(expectations: Iterable[SourceExpectation], receipts: Iterable[ImportReceipt], *, now: datetime) -> dict[str, Any]:
    """Evaluate bounded expected inventory and durable ordered import attempts.

    Repeated evidence must be marked ``is_retry`` by the transactional caller
    using original observation identities already committed for this configured
    source, not file bytes. A first proof from a different configured collector
    can establish that collector's freshness even when the original observation
    is already known globally. A retry is retained
    in attempt totals but cannot advance evidence/heartbeat freshness, clear a
    previous failed attempt, or multiply the non-retry parser-rate denominator.
    ``parser_error_rate`` measures only the retained, parsed, non-retry sample;
    it is neither an end-to-end delivery ratio nor a security detection metric.
    """
    now = _time(now)
    configured: dict[tuple[str, str], SourceExpectation] = {}
    for count, expectation in enumerate(expectations, start=1):
        if count > MAX_SOURCES:
            raise ValueError("health inventory exceeds source limit")
        expectation = parse_expectation(expectation_to_record(expectation))
        key = expectation.scope, expectation.source
        if key in configured:
            raise ValueError("duplicate health source expectation")
        configured[key] = expectation
    grouped: dict[tuple[str, str], list[ImportReceipt]] = {key: [] for key in configured}
    sequences: set[int] = set()
    for count, receipt in enumerate(receipts, start=1):
        if count > MAX_RECEIPTS:
            raise ValueError("health journal exceeds receipt limit")
        receipt = parse_receipt(receipt_to_record(receipt))
        key = receipt.scope, receipt.source
        if key not in grouped:
            raise ValueError("receipt has no configured source expectation")
        if receipt.sequence in sequences:
            raise ValueError("duplicate health journal sequence")
        sequences.add(receipt.sequence)
        grouped[key].append(receipt)
    sources = [_evaluate_source(configured[key], grouped[key], now) for key in sorted(configured)]
    return {
        "schema_version": SCHEMA_VERSION, "mode": "offline-collection-health",
        "evaluated_at": now.isoformat(), "coverage": "unknown",
        "source_count": len(sources), "receipt_count": len(sequences),
        "states": {state: sum(source["state"] == state for source in sources)
                   for state in ("unknown", "stale", "degraded", "current")},
        "sources": sources,
    }
