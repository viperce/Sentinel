"""Bounded offline event replay; no live collectors, network access or response.

This is an experimental correlation contract, not a production detector. Event
scope and canonical identities must come from trusted adapter configuration.
Neither parsing a scope string nor keeping evidence references is authorization.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
import re
import sys
from typing import Iterable
import unicodedata

MAX_LINE_BYTES = 16384
MAX_JSON_BYTES = 1048576
MAX_EVENTS = 10000
MAX_FIELD_CHARS = 256
MAX_JSON_DEPTH = 64
WINDOW = timedelta(minutes=10)
KINDS = frozenset({"auth.failure", "auth.success", "backup.failure", "device.warning"})
RULE_VERSION = "0.0.3"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
EVENT_FIELDS = frozenset({"scope", "event_id", "timestamp", "source", "kind", "principal", "asset"})

# This profile deliberately requires a known offset, ASCII digits, uppercase
# T/Z, and at most microsecond precision. Leap seconds and -00:00 are rejected.
_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])\Z"
)


@dataclass(frozen=True)
class Event:
    scope: str
    event_id: str
    timestamp: datetime
    source: str
    kind: str
    principal: str
    asset: str


def _validate_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"invalid {field}")
    if len(value) > MAX_FIELD_CHARS:
        raise ValueError(f"invalid {field}")
    # Block terminal controls, bidi/zero-width controls, lone surrogates and
    # Unicode line/paragraph separators. Never silently normalize identities.
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in value):
        raise ValueError(f"invalid {field}")
    return value


def parse_timestamp(value: object) -> datetime:
    """Parse the explicit UTC-offset, post-Unix-epoch replay time profile.

    The epoch floor is a prototype data-quality rule, not RFC3339's minimum.
    There is no clock-dependent future cutoff. Overflow conversions are rejected.
    """
    if not isinstance(value, str) or _TIMESTAMP.fullmatch(value) is None or value.endswith("-00:00"):
        raise ValueError("invalid timestamp: expected supported RFC3339 with known offset")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError("invalid timestamp: invalid or out-of-range calendar value") from exc
    if result < EPOCH:
        raise ValueError("invalid timestamp: replay profile requires Unix epoch or later")
    return result


def parse_event(raw: object) -> Event:
    """Validate a v2 normalized event. Unknown fields are not silently ignored."""
    if not isinstance(raw, dict):
        raise ValueError("expected an event object")
    if set(raw) != EVENT_FIELDS:
        raise ValueError("unexpected or missing event fields")
    values = {key: _validate_text(raw[key], key) for key in EVENT_FIELDS}
    if values["kind"] not in KINDS:
        raise ValueError("unknown event kind")
    return Event(
        values["scope"], values["event_id"], parse_timestamp(values["timestamp"]),
        values["source"], values["kind"], values["principal"], values["asset"],
    )


def event_to_record(event: Event) -> dict[str, str]:
    """Return a validated canonical v2 record suitable for JSON serialization."""
    if not isinstance(event, Event) or not isinstance(event.timestamp, datetime):
        raise ValueError("expected a valid Event")
    try:
        if event.timestamp.utcoffset() is None:
            raise ValueError("Event timestamp must include a known offset")
        timestamp = event.timestamp.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError) as exc:
        raise ValueError("invalid Event timestamp") from exc
    record = {
        "scope": event.scope,
        "source": event.source,
        "event_id": event.event_id,
        "timestamp": timestamp,
        "kind": event.kind,
        "principal": event.principal,
        "asset": event.asset,
    }
    parse_event(record)
    return record


def event_key(event: Event) -> tuple[str, str, str]:
    """Identity is unique only inside both a scope and a source instance."""
    return event.scope, event.source, event.event_id


def canonicalize_events(events: Iterable[Event]) -> list[Event]:
    """Validate, UTC-normalize, deduplicate and sort a bounded batch.

    Input occurrences, including duplicates, count toward MAX_EVENTS. Matching
    identities with different content are rejected rather than overwritten.
    Cross-source copies are not deduplicated without trusted provenance.
    """
    by_id: dict[tuple[str, str, str], Event] = {}
    for count, event in enumerate(events, start=1):
        if count > MAX_EVENTS:
            raise ValueError("replay exceeds event limit")
        normalized = parse_event(event_to_record(event))
        identity = event_key(normalized)
        if identity in by_id and by_id[identity] != normalized:
            raise ValueError("conflicting event identifier")
        by_id[identity] = normalized
    return sorted(by_id.values(), key=lambda item: (item.timestamp, item.scope, item.source, item.event_id))


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite JSON number")
    return result


def _reject_json_constant(_value: str) -> None:
    raise ValueError("non-finite JSON number")


def _check_json_depth(text: str) -> None:
    """Bound container nesting before handing input to the JSON decoder."""
    depth = 0
    quoted = False
    escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON nesting exceeds depth limit")
        elif char in "]}":
            depth -= 1


def strict_json_loads(raw: str | bytes, *, max_bytes: int = MAX_LINE_BYTES) -> object:
    """Decode bounded UTF-8 JSON with no duplicate keys or non-finite numbers.

    Validation errors contain fixed descriptions, never payload fragments.
    The default is the 16-KiB replay line cap. Adapters may explicitly select
    a different bound up to 1 MiB for their own record or configuration format.
    The decoded value still needs the adapter's own schema validation.
    """
    if type(max_bytes) is not int or not 0 < max_bytes <= MAX_JSON_BYTES:
        raise ValueError("invalid JSON byte limit")
    if not isinstance(raw, (str, bytes)):
        raise ValueError("expected UTF-8 JSON text")
    try:
        encoded = raw.encode("utf-8") if isinstance(raw, str) else raw
        if len(encoded) > max_bytes:
            raise ValueError("JSON input exceeds byte limit")
        text = encoded.decode("utf-8")
        _check_json_depth(text)
        return json.loads(
            text, object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant, parse_float=_finite_float,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("invalid UTF-8 JSON input") from exc
    except ValueError as exc:
        # Python's integer-length guard is a plain ValueError. Keep only our
        # own safe fixed messages; never echo an arbitrary decoder exception.
        if str(exc) in {"JSON input exceeds byte limit", "JSON nesting exceeds depth limit", "duplicate JSON object key", "non-finite JSON number"}:
            raise
        raise ValueError("invalid JSON input") from exc


def load_events(path: Path) -> list[Event]:
    """Load a bounded UTF-8 JSONL fixture; blank lines count toward the limit."""
    events: list[Event] = []
    with path.open("rb") as stream:
        line_no = 0
        while line := stream.readline(MAX_LINE_BYTES + 1):
            line_no += 1
            if line_no > MAX_EVENTS or len(line) > MAX_LINE_BYTES:
                raise ValueError("replay exceeds input limits")
            if not line.strip():
                continue
            try:
                events.append(parse_event(strict_json_loads(line)))
            except ValueError as exc:
                raise ValueError(f"line {line_no}: {exc}") from exc
    return canonicalize_events(events)


def evidence_ref(event: Event) -> dict[str, str]:
    return {"scope": event.scope, "source": event.source, "event_id": event.event_id}


def _finding(rule: str, trigger: Event, evidence: list[Event], interpretation: str) -> dict:
    # Hash content, not only keys, so changed evidence cannot silently reuse an
    # ID across independent replay runs. This is not a chain-of-custody signature.
    identity = {"rule": rule, "rule_version": RULE_VERSION,
                "evidence": [event_to_record(item) for item in evidence]}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    result = {
        "finding_id": "sha256:" + digest,
        "rule": rule,
        "rule_version": RULE_VERSION,
        "severity": "review",
        "scope": trigger.scope,
        "asset": trigger.asset,
        "timestamp": trigger.timestamp.isoformat(),
        "evidence_refs": [evidence_ref(item) for item in evidence],
        "sources": sorted({item.source for item in evidence}),
        "interpretation": interpretation,
    }
    if rule == "LAB-AUTH-001":
        result["principal"] = trigger.principal
    return result


def analyse(events: Iterable[Event]) -> list[dict]:
    """Correlate a validated bounded batch independently of its input order.

    The example authentication rule requires at least three distinct failures
    followed by success, for the exact scope/principal/asset within ten minutes
    inclusive. Equal timestamps do not prove ordering: successes are processed
    before failures at that timestamp. A success consumes the earlier sequence.
    This function supplies neither live state nor tenant access control.
    """
    failures: dict[tuple[str, str, str], deque[Event]] = {}
    results: list[dict] = []
    ordered = canonicalize_events(events)
    for timestamp, group in groupby(ordered, key=lambda item: item.timestamp):
        simultaneous = list(group)
        for event in simultaneous:
            if event.kind != "auth.success":
                continue
            key = (event.scope, event.principal, event.asset)
            history = [prior for prior in failures.pop(key, [])
                       if timedelta(0) < timestamp - prior.timestamp <= WINDOW]
            if len(history) >= 3:
                results.append(_finding(
                    "LAB-AUTH-001", event, history + [event],
                    "Repeated failed authentication followed by success; verify legitimate activity. Not proof of compromise.",
                ))
        for event in simultaneous:
            if event.kind == "auth.failure":
                key = (event.scope, event.principal, event.asset)
                history = failures.setdefault(key, deque())
                while history and timestamp - history[0].timestamp > WINDOW:
                    history.popleft()
                history.append(event)
            elif event.kind in {"backup.failure", "device.warning"}:
                results.append(_finding(
                    "LAB-HEALTH-001", event, [event], "Reported health event; verify at source.",
                ))
    return sorted(results, key=lambda item: (item["timestamp"], item["scope"], item["rule"], item["finding_id"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        events = load_events(args.fixture)
        findings = analyse(events)
    except OSError as exc:
        print(f"Replay failed: cannot read fixture (OS error {exc.errno}).", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Replay failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"mode": "offline-demo", "schema_version": 2,
                      "events": len(events), "findings": findings}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
