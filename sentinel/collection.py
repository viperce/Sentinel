"""Bounded file collection with explicit original-stream configuration.

This opt-in path wraps the legacy adapters; it does not change their contract.
Nothing in an incoming payload can select an origin namespace or generation.
No network, source authentication, complete-coverage claim or reset detection.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import hashlib
from pathlib import Path
import re
from types import MappingProxyType
from typing import Any, Mapping

from .adapters import (MAX_INPUT_BYTES, MAX_RECORD_BYTES, MAX_RECORDS, SourceConfig,
                       SkipRecord, canonical_json, digest_json, normalize_wazuh,
                       parse_config as parse_legacy_config)
from .envelope import (Envelope, OriginBinding, binding_to_record, envelope_to_record,
                       parse_binding, parse_envelope, project_events)
from .health import (SourceExpectation, expectation_to_record, parse_expectation)
from .replay import event_to_record, parse_event, parse_timestamp, strict_json_loads

COLLECTION_VERSION = "0.1.0"
MAX_REJECTION_DETAILS = 20
COUNT_KEYS = frozenset({"lines", "blank", "records", "accepted", "unique", "duplicates",
                        "skipped", "rejected", "timestamp_precision_reductions"})
SKIP_CODES = frozenset({"not_windows", "unsupported_windows_event"})
_OFFSET = re.compile(r"([+-][0-9]{2})([0-9]{2})\Z")
_SEVEN_DIGITS = re.compile(r"\.[0-9]{6}([0-9])(?:Z|[+-][0-9]{2}:[0-9]{2})\Z")
_PADDED_SOURCE_TIME = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})\."
    r"([0-9]{7})0{1,2}(Z|[+-][0-9]{2}:[0-9]{2})\Z")


class CollectionInputError(ValueError):
    """A fixed code only; partial file digests must not imply complete input."""

    def __init__(self, code: str):
        if code not in {"input_limits", "input_invalid", "input_unreadable", "event_conflict"}:
            raise ValueError("unknown collection failure code")
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class CollectionConfig:
    legacy: SourceConfig
    origins: Mapping[str, OriginBinding]
    expectation: SourceExpectation
    fingerprint: str
    canonical_config: str


def parse_config(raw: Any) -> CollectionConfig:
    if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int or raw["schema_version"] != 2:
        raise ValueError("collection requires configuration schema 2")
    adapter = raw.get("adapter")
    keys = {"schema_version", "adapter", "scope", "source", "collection"}
    keys |= {"manager", "agents", "principals"} if adapter == "wazuh-windows" else {"origin"}
    if not isinstance(adapter, str) or adapter not in {"normalized-v2", "wazuh-windows"} or set(raw) != keys:
        raise ValueError("invalid collection configuration fields")
    canonical_config = canonical_json(raw)
    if len(canonical_config.encode("utf-8")) > MAX_RECORD_BYTES:
        raise ValueError("configuration exceeds offline size limit")
    origin_rows = {}
    legacy_raw = {k: v for k, v in raw.items() if k not in {"collection", "origin"}}
    legacy_raw["schema_version"] = 1
    if adapter == "wazuh-windows":
        if not isinstance(raw["agents"], dict):
            raise ValueError("invalid agent bindings")
        agents = {}
        for agent_id, entry in raw["agents"].items():
            if not isinstance(entry, dict) or set(entry) != {"computer", "asset", "origin"}:
                raise ValueError("invalid original-stream agent binding")
            agents[agent_id] = {k: entry[k] for k in ("computer", "asset")}
            origin_rows[agent_id] = entry["origin"]
        legacy_raw["agents"] = agents
    else:
        origin_rows["default"] = raw["origin"]
    legacy = parse_legacy_config(legacy_raw)
    origins = {}
    for key, origin in origin_rows.items():
        if not isinstance(origin, dict) or set(origin) != {"namespace", "generation"}:
            raise ValueError("invalid configured origin")
        origins[key] = parse_binding({"scope": legacy.scope, "source": legacy.source, **origin})
    policy = raw["collection"]
    if not isinstance(policy, dict) or set(policy) != {"stale_after_seconds", "allowed_clock_skew_seconds"}:
        raise ValueError("invalid collection expectation")
    expectation = parse_expectation({"schema_version": 1, "scope": legacy.scope, "source": legacy.source,
                                     **policy, "heartbeat_after_seconds": None})
    return CollectionConfig(legacy, MappingProxyType(origins), expectation, digest_json(raw), canonical_config)


def load_config(path: Path) -> CollectionConfig:
    with path.open("rb") as stream:
        data = stream.read(MAX_RECORD_BYTES + 1)
    return parse_config(strict_json_loads(data, max_bytes=MAX_RECORD_BYTES))


def verified_config(config: CollectionConfig) -> CollectionConfig:
    """Reparse immutable material so direct callers cannot spoof a fingerprint."""
    if not isinstance(config, CollectionConfig) or not isinstance(config.legacy, SourceConfig):
        raise ValueError("expected collection configuration")
    expected = parse_config(strict_json_loads(config.canonical_config, max_bytes=MAX_RECORD_BYTES))
    if expected != config:
        raise ValueError("configuration differs from its canonical material")
    return expected


def config_summary(config: CollectionConfig) -> dict:
    """Persist reviewed bindings, not the account-name lookup table or payloads."""
    config = verified_config(config)
    return validate_summary({"schema_version": 2, "scope": config.legacy.scope,
                             "source": config.legacy.source, "adapter": config.legacy.adapter,
                             "configuration_sha256": config.fingerprint,
                             "expectation": expectation_to_record(config.expectation),
                             "origins": [binding_to_record(b) for b in config.origins.values()]})


def validate_summary(raw: Any) -> dict:
    keys = {"schema_version", "scope", "source", "adapter", "configuration_sha256", "expectation", "origins"}
    if (not isinstance(raw, dict) or set(raw) != keys or type(raw["schema_version"]) is not int
            or raw["schema_version"] != 2 or not isinstance(raw["adapter"], str)
            or raw["adapter"] not in {"normalized-v2", "wazuh-windows"}
            or not isinstance(raw["configuration_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", raw["configuration_sha256"])):
        raise ValueError("invalid stored source summary")
    expectation = parse_expectation(raw["expectation"])
    if (expectation.scope, expectation.source) != (raw["scope"], raw["source"]):
        raise ValueError("source expectation differs from configuration")
    if not isinstance(raw["origins"], list) or not 1 <= len(raw["origins"]) <= 1000:
        raise ValueError("invalid stored origin bindings")
    bindings = [binding_to_record(parse_binding(b)) for b in raw["origins"]]
    if any((b["scope"], b["source"]) != (raw["scope"], raw["source"]) for b in bindings):
        raise ValueError("original stream differs from configured source")
    # Several collector-local agent IDs may point to the same original stream.
    bindings = sorted({canonical_json(b): b for b in bindings}.values(), key=canonical_json)
    return {**raw, "origins": bindings, "expectation": expectation_to_record(expectation)}


@dataclass(frozen=True)
class CollectedBatch:
    config: CollectionConfig
    envelopes: tuple[Envelope, ...]
    counts: Mapping[str, int]
    skipped: Mapping[str, int]
    rejections: tuple[Mapping[str, Any], ...]
    input_sha256: str
    batch_id: str


def _receipt_time(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("invalid upstream receipt timestamp")
    # Wazuh samples use numeric offsets without a colon. Normalize only that
    # exact spelling; core timestamp validation still checks the whole value.
    value = _OFFSET.sub(r"\1:\2", value)
    return parse_timestamp(value).isoformat()


def _wazuh_source_time_input(raw: Any) -> Any:
    """Copy only a supported padded source-time spelling before legacy parsing.

    Do not validate or reject here: unsupported event types must retain the
    legacy adapter's skip-before-time-validation behavior. Unrecognized input
    is passed through unchanged for its existing type/date/precision checks.
    The caller still fingerprints original file bytes, never this copied view.
    """
    if not isinstance(raw, dict) or not isinstance(data := raw.get("data"), dict):
        return raw
    if not isinstance(win := data.get("win"), dict) or not isinstance(system := win.get("system"), dict):
        return raw
    stamp = system.get("systemTime")
    match = _PADDED_SOURCE_TIME.fullmatch(stamp) if isinstance(stamp, str) else None
    if match is None:
        return raw
    stamp = f"{match[1]}.{match[2]}{match[3]}"
    return {**raw, "data": {**data, "win": {**win, "system": {**system, "systemTime": stamp}}}}


def _envelope_record(raw: Any, config: CollectionConfig, line: int, line_sha: str) -> tuple[dict, OriginBinding, bool]:
    if config.legacy.adapter == "normalized-v2":
        event = parse_event(raw)
        if (event.scope, event.source) != (config.legacy.scope, config.legacy.source):
            raise ValueError("normalized source differs from configuration")
        origin = config.origins["default"]
        native_id = event.event_id
        received_at, rules, logon_type, tick, reduced = None, [], None, 0, False
        event_type = event.kind
        completeness = "unknown"
    else:
        adapted = _wazuh_source_time_input(raw)
        event, reduced = normalize_wazuh(adapted, config.legacy)
        origin = config.origins[raw["agent"]["id"]]
        system = adapted["data"]["win"]["system"]
        fields = raw["data"]["win"]["eventdata"]
        native_number = int(system["eventRecordID"])
        if native_number > (1 << 64) - 1:
            raise ValueError("Windows record identifier exceeds unsigned-long range")
        native_id = str(native_number)
        event_type = str(system["eventID"])
        match = _SEVEN_DIGITS.search(system["systemTime"])
        tick = int(match[1]) if match else 0
        received_at = _receipt_time(raw.get("timestamp"))
        rule = raw.get("rule", {})
        if not isinstance(rule, dict):
            raise ValueError("invalid upstream rule metadata")
        rule_id = rule.get("id")
        if type(rule_id) is int:
            rule_id = str(rule_id)
        rules = [] if rule_id is None else [rule_id]
        logon_type = fields.get("logonType")
        if type(logon_type) is int:
            logon_type = str(logon_type)
        if logon_type is not None:
            if not isinstance(logon_type, str) or not re.fullmatch(r"[0-9]{1,3}", logon_type):
                raise ValueError("invalid Windows logon type")
            logon_type = str(int(logon_type))
        completeness = "partial"  # Wazuh alert selection is not full Windows telemetry.
    return ({"schema_version": 3, "event": event_to_record(event),
             "origin": {"namespace": origin.namespace, "generation": origin.generation, "native_id": native_id},
             "received_at": received_at, "upstream": {"event_type": event_type, "rule_ids": rules},
             "logon_type": logon_type, "submicrosecond_tick": tick,
             "raw_reference": {"input_sha256": "0" * 64, "line": line, "raw_sha256": line_sha},
             "parse_status": "accepted", "completeness": completeness,
             "identity_assurance": "configured" if config.legacy.adapter == "wazuh-windows" else "unverified"}, origin, reduced)


def load_batch(path: Path, config: CollectionConfig) -> CollectedBatch:
    config = verified_config(config)  # Validate and detach caller objects before opening input.
    pending = []
    rejected = []
    counts = Counter({key: 0 for key in COUNT_KEYS})
    skipped = Counter()
    checksum = hashlib.sha256()
    size = 0
    try:
        with path.open("rb") as stream:
            while line := stream.readline(MAX_RECORD_BYTES + 1):
                counts["lines"] += 1
                size += len(line)
                if counts["lines"] > MAX_RECORDS or len(line) > MAX_RECORD_BYTES or size > MAX_INPUT_BYTES:
                    raise CollectionInputError("input_limits")
                checksum.update(line)
                if not line.strip():
                    counts["blank"] += 1
                    continue
                counts["records"] += 1
                try:
                    raw = strict_json_loads(line, max_bytes=MAX_RECORD_BYTES)
                    record, binding, reduced = _envelope_record(raw, config, counts["lines"], hashlib.sha256(line).hexdigest())
                    parse_envelope(record, binding)
                except SkipRecord as exc:
                    skipped[str(exc)] += 1
                    counts["skipped"] += 1
                    continue
                except (ValueError, TypeError, KeyError, OverflowError, RecursionError, UnicodeError):
                    counts["rejected"] += 1
                    if len(rejected) < MAX_REJECTION_DETAILS:
                        rejected.append(MappingProxyType({"line": counts["lines"], "reason": "invalid_or_unmapped_record"}))
                    continue
                pending.append((record, binding))
                counts["accepted"] += 1
                counts["timestamp_precision_reductions"] += int(reduced)
    except OSError as exc:
        raise CollectionInputError("input_unreadable") from exc
    input_sha = checksum.hexdigest()  # Only a complete, bounded read reaches here.
    envelopes = []
    for record, binding in pending:
        record["raw_reference"]["input_sha256"] = input_sha
        envelopes.append(parse_envelope(record, binding))
    try:
        unique = project_events(envelopes)
    except ValueError as exc:
        raise CollectionInputError("event_conflict") from exc
    counts["unique"] = len(unique)
    counts["duplicates"] = counts["accepted"] - len(unique)
    identifier = digest_json({"input_sha256": input_sha, "configuration_sha256": config.fingerprint,
                              "collection_version": COLLECTION_VERSION})
    return CollectedBatch(config, tuple(envelopes), MappingProxyType(dict(counts)), MappingProxyType(dict(skipped)),
                          tuple(rejected), input_sha, identifier)


def batch_summary(batch: CollectedBatch) -> dict:
    if not isinstance(batch, CollectedBatch):
        raise ValueError("expected a collected batch")
    config_summary(batch.config)
    result = {"batch_id": batch.batch_id, "input_sha256": batch.input_sha256,
              "configuration_sha256": batch.config.fingerprint, "collection_version": COLLECTION_VERSION,
              "counts": dict(batch.counts), "skipped": dict(batch.skipped),
              "rejections": [dict(item) for item in batch.rejections],
              "rejection_details_omitted": batch.counts["rejected"] - len(batch.rejections)}
    validate_batch_summary(result)
    return result


def validate_batch_summary(raw: Any) -> dict:
    keys = {"batch_id", "input_sha256", "configuration_sha256", "collection_version", "counts", "skipped",
            "rejections", "rejection_details_omitted"}
    if not isinstance(raw, dict) or set(raw) != keys or raw["collection_version"] != COLLECTION_VERSION:
        raise ValueError("invalid collected batch summary")
    for key in ("batch_id", "input_sha256", "configuration_sha256"):
        if not isinstance(raw[key], str) or not re.fullmatch(r"[0-9a-f]{64}", raw[key]):
            raise ValueError("invalid batch fingerprint")
    if digest_json({k: raw[k] for k in ("input_sha256", "configuration_sha256", "collection_version")}) != raw["batch_id"]:
        raise ValueError("batch fingerprint mismatch")
    counts = raw["counts"]
    if (not isinstance(counts, dict) or set(counts) != COUNT_KEYS
            or any(type(value) is not int or not 0 <= value <= MAX_RECORDS for value in counts.values())
            or counts["lines"] != counts["blank"] + counts["records"]
            or counts["records"] != counts["accepted"] + counts["skipped"] + counts["rejected"]
            or counts["accepted"] != counts["unique"] + counts["duplicates"]
            or counts["timestamp_precision_reductions"] > counts["accepted"]):
        raise ValueError("invalid collected batch accounting")
    if (not isinstance(raw["skipped"], dict) or any(k not in SKIP_CODES or type(v) is not int or v <= 0 for k, v in raw["skipped"].items())
            or sum(raw["skipped"].values()) != counts["skipped"]):
        raise ValueError("invalid skipped record accounting")
    rejects = raw["rejections"]
    if (not isinstance(rejects, list) or len(rejects) != min(counts["rejected"], MAX_REJECTION_DETAILS)
            or type(raw["rejection_details_omitted"]) is not int
            or raw["rejection_details_omitted"] != counts["rejected"] - len(rejects)):
        raise ValueError("invalid bounded rejection accounting")
    previous = 0
    for item in rejects:
        if (not isinstance(item, dict) or set(item) != {"line", "reason"}
                or item["reason"] != "invalid_or_unmapped_record" or type(item["line"]) is not int
                or not previous < item["line"] <= counts["lines"]):
            raise ValueError("invalid rejection summary")
        previous = item["line"]
    return raw
