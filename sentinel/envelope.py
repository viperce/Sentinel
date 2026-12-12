"""Versioned observation lineage for the bounded offline collection laboratory.

A collector is not an original event stream. Cross-collector copies collapse
only when the caller supplies the same configured origin namespace, generation
and native record identifier in the same scope. Configuration is an assertion,
not source authentication. No content-similarity deduplication is performed.

The v2 Event and its rule implementation remain unchanged. Projection supplies
one deterministic Event per original observation and preserves original
envelopes separately for receipt times, wrapper rules and raw-file references.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any, Iterable
import unicodedata

from .replay import Event, MAX_EVENTS, analyse, canonicalize_events, event_to_record, parse_event, parse_timestamp

SCHEMA_VERSION = 3
MAX_ENVELOPES = 50_000
MAX_RULE_IDS = 16
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_FIELDS = frozenset({"schema_version", "event", "origin", "received_at", "upstream", "logon_type",
                     "submicrosecond_tick", "raw_reference", "parse_status", "completeness", "identity_assurance"})


@dataclass(frozen=True)
class OriginBinding:
    """Trusted caller configuration; namespace identifies one original stream.

    `generation` must change when native record identifiers may be reused, for
    example after clearing/recreating a Windows event log. This module cannot
    detect such a reset from a forwarded record or authenticate the binding.
    """

    scope: str
    source: str
    namespace: str
    generation: str


@dataclass(frozen=True)
class RawReference:
    input_sha256: str
    line: int
    raw_sha256: str


@dataclass(frozen=True)
class Envelope:
    event: Event
    origin: OriginBinding
    native_id: str
    received_at: datetime | None
    upstream_event_type: str
    upstream_rule_ids: tuple[str, ...]
    logon_type: str | None
    submicrosecond_tick: int
    raw_reference: RawReference
    parse_status: str
    completeness: str
    identity_assurance: str


def _object(value: Any, fields: set[str] | frozenset[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"invalid {label} fields")
    return value


def _text(value: Any, label: str, maximum: int = 256) -> str:
    if (not isinstance(value, str) or not value or len(value) > maximum or value != value.strip()
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)):
        raise ValueError(f"invalid {label}")
    return value


def _hash(value: Any, label: str) -> str:
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise ValueError(f"invalid {label}")
    return value


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_binding(raw: Any) -> OriginBinding:
    raw = _object(raw, {"scope", "source", "namespace", "generation"}, "origin binding")
    for value in raw.values():
        if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
            raise ValueError("invalid origin binding")
    return OriginBinding(raw["scope"], raw["source"], raw["namespace"], raw["generation"])


def binding_to_record(binding: OriginBinding) -> dict[str, str]:
    if not isinstance(binding, OriginBinding):
        raise ValueError("expected an origin binding")
    raw = {"scope": binding.scope, "source": binding.source,
           "namespace": binding.namespace, "generation": binding.generation}
    parse_binding(raw)
    return raw


def parse_envelope(raw: Any, binding: OriginBinding) -> Envelope:
    """Read an exact v3 envelope against separately supplied configuration.

    Binding values in a file never grant authority themselves. A caller must
    resolve `binding` from its own reviewed configuration before this call.
    Missing receipt time is `None`; no current clock is substituted. Complete
    means only the caller's stated record completeness, never network coverage.
    """
    binding = parse_binding(binding_to_record(binding))
    raw = _object(raw, _FIELDS, "envelope")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported envelope version")
    event = parse_event(raw["event"])
    origin = _object(raw["origin"], {"namespace", "generation", "native_id"}, "origin")
    if ((event.scope, event.source) != (binding.scope, binding.source)
            or origin["namespace"] != binding.namespace or origin["generation"] != binding.generation):
        raise ValueError("envelope differs from configured origin binding")
    native_id = _text(origin["native_id"], "native observation identifier")
    received_at = None if raw["received_at"] is None else parse_timestamp(raw["received_at"])
    upstream = _object(raw["upstream"], {"event_type", "rule_ids"}, "upstream")
    event_type = _text(upstream["event_type"], "upstream event type")
    rules = upstream["rule_ids"]
    if not isinstance(rules, list) or len(rules) > MAX_RULE_IDS:
        raise ValueError("invalid upstream rule identifiers")
    rules = [_text(rule, "upstream rule identifier", 128) for rule in rules]
    if len(set(rules)) != len(rules):
        raise ValueError("duplicate upstream rule identifier")
    logon_type = None if raw["logon_type"] is None else _text(raw["logon_type"], "logon type", 32)
    tick = raw["submicrosecond_tick"]
    if type(tick) is not int or not 0 <= tick <= 9:
        raise ValueError("invalid submicrosecond tick")
    reference = _object(raw["raw_reference"], {"input_sha256", "line", "raw_sha256"}, "raw reference")
    if type(reference["line"]) is not int or not 1 <= reference["line"] <= MAX_EVENTS:
        raise ValueError("invalid raw reference line")
    raw_reference = RawReference(_hash(reference["input_sha256"], "input fingerprint"), reference["line"],
                                 _hash(reference["raw_sha256"], "raw fingerprint"))
    if raw["parse_status"] != "accepted":
        raise ValueError("an observation envelope requires an accepted record")
    if raw["completeness"] not in ("unknown", "partial", "complete"):
        raise ValueError("invalid record completeness")
    if raw["identity_assurance"] not in ("configured", "unverified"):
        raise ValueError("invalid identity assurance")
    return Envelope(event, binding, native_id, received_at, event_type, tuple(sorted(rules)), logon_type,
                    tick, raw_reference, "accepted", raw["completeness"], raw["identity_assurance"])


def _receipt_record(value: datetime | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, datetime):
        raise ValueError("invalid receipt time")
    try:
        if value.utcoffset() is None:
            raise ValueError("receipt time requires an offset")
        result = value.astimezone(timezone.utc).isoformat()
        parse_timestamp(result)
        return result
    except (OverflowError, ValueError) as exc:
        raise ValueError("invalid receipt time") from exc


def _unchecked_record(envelope: Envelope) -> dict[str, Any]:
    if (not isinstance(envelope, Envelope) or not isinstance(envelope.origin, OriginBinding)
            or not isinstance(envelope.raw_reference, RawReference) or not isinstance(envelope.upstream_rule_ids, tuple)):
        raise ValueError("expected an immutable observation envelope")
    return {
        "schema_version": SCHEMA_VERSION,
        "event": event_to_record(envelope.event),
        "origin": {"namespace": envelope.origin.namespace, "generation": envelope.origin.generation,
                   "native_id": envelope.native_id},
        "received_at": _receipt_record(envelope.received_at),
        "upstream": {"event_type": envelope.upstream_event_type, "rule_ids": list(envelope.upstream_rule_ids)},
        "logon_type": envelope.logon_type,
        "submicrosecond_tick": envelope.submicrosecond_tick,
        "raw_reference": {"input_sha256": envelope.raw_reference.input_sha256, "line": envelope.raw_reference.line,
                          "raw_sha256": envelope.raw_reference.raw_sha256},
        "parse_status": envelope.parse_status,
        "completeness": envelope.completeness,
        "identity_assurance": envelope.identity_assurance,
    }


def envelope_to_record(envelope: Envelope) -> dict[str, Any]:
    """Revalidate even direct dataclass callers and return canonical JSON data."""
    record = _unchecked_record(envelope)
    normalized = parse_envelope(record, envelope.origin)
    return _unchecked_record(normalized)


def observation_key(envelope: Envelope) -> tuple[str, str, str, str]:
    record = envelope_to_record(envelope)
    return (record["event"]["scope"], record["origin"]["namespace"],
            record["origin"]["generation"], record["origin"]["native_id"])


def _project_record(record: dict[str, Any]) -> Event:
    key = (record["event"]["scope"], record["origin"]["namespace"],
           record["origin"]["generation"], record["origin"]["native_id"])
    event = dict(record["event"])
    event["source"] = "origin:" + _digest(key[1:3])
    event["event_id"] = "obs:" + _digest(key)
    return parse_event(event)


def observation_ref(envelope: Envelope) -> dict[str, str]:
    """Link an original envelope to its projected core evidence identity."""
    event = _project_record(envelope_to_record(envelope))
    return {"scope": event.scope, "source": event.source, "event_id": event.event_id}


def project_events(envelopes: Iterable[Envelope]) -> list[Event]:
    """Return deterministic original observations while validating every copy.

    Copies may differ in collector-local IDs, receipt times, wrapper rules, raw
    references and stated completeness/assurance. Differences in the original
    event's time (including its seventh fractional tick), kind, canonical
    identity, upstream type or logon type conflict and abort. Reused native IDs
    require a new configured generation; resets are never inferred from text.

    MAX_ENVELOPES bounds repeated lineage and MAX_EVENTS bounds unique original
    observations. The input iterator is stopped at the first excess item.
    """
    by_key: dict[tuple[str, str, str, str], tuple[dict[str, Any], Event]] = {}
    for count, envelope in enumerate(envelopes, start=1):
        if count > MAX_ENVELOPES:
            raise ValueError("envelope projection exceeds lineage limit")
        record = envelope_to_record(envelope)
        key = (record["event"]["scope"], record["origin"]["namespace"],
               record["origin"]["generation"], record["origin"]["native_id"])
        projected = _project_record(record)
        semantic = {"event": event_to_record(projected), "upstream_event_type": record["upstream"]["event_type"],
                    "logon_type": record["logon_type"], "submicrosecond_tick": record["submicrosecond_tick"]}
        if key in by_key and by_key[key][0] != semantic:
            raise ValueError("conflicting copies of an original observation")
        by_key[key] = (semantic, projected)
        if len(by_key) > MAX_EVENTS:
            raise ValueError("envelope projection exceeds observation limit")
    return canonicalize_events(item[1] for item in by_key.values())


def analyse_envelopes(envelopes: Iterable[Envelope]) -> list[dict]:
    """Use the unchanged example rules after explicit-provenance projection."""
    return analyse(project_events(envelopes))
