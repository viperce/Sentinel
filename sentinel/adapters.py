"""Bounded, local-file adapters. These do not authenticate or contact a source."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from types import MappingProxyType
from typing import Any, Mapping
import unicodedata

from .replay import Event, canonicalize_events, event_to_record, parse_event, strict_json_loads

ADAPTER_VERSION = "0.1.0"
MAX_RECORD_BYTES = 65_536
MAX_RECORDS = 10_000
MAX_INPUT_BYTES = 16 * 1024 * 1024
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_WINDOWS_TIME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})\.([0-9]{7})(Z|[+-][0-9]{2}:[0-9]{2})\Z")
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def _identity_key(value: str) -> str:
    # Conservative ASCII case normalization. Do not collapse distinct Unicode
    # identities such as sharp-S and SS through a general Unicode casefold.
    return value.translate(_ASCII_LOWER)


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _text(value: Any, field: str, maximum: int = 256) -> str:
    if (not isinstance(value, str) or not value or len(value) > maximum
            or value != value.strip() or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)):
        raise ValueError(f"invalid {field}")
    return value


@dataclass(frozen=True)
class SourceConfig:
    adapter: str
    scope: str
    source: str
    manager: str | None
    agents: Mapping[str, Mapping[str, str]]
    principals: Mapping[str, str]
    fingerprint: str


def parse_config(raw: Any) -> SourceConfig:
    if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise ValueError("unsupported source configuration")
    adapter = raw.get("adapter")
    if adapter not in {"normalized-v2", "wazuh-windows"}:
        raise ValueError("unsupported adapter")
    keys = {"schema_version", "adapter", "scope", "source"}
    if adapter == "wazuh-windows":
        keys |= {"manager", "agents", "principals"}
    if set(raw) != keys:
        raise ValueError("unexpected or missing configuration fields")
    for field in ("scope", "source"):
        if not isinstance(raw[field], str) or not _IDENTIFIER.fullmatch(raw[field]):
            raise ValueError(f"invalid configured {field}")
    agents: dict[str, dict[str, str]] = {}
    principals: dict[str, str] = {}
    manager = None
    if adapter == "wazuh-windows":
        manager = _text(raw["manager"], "manager")
        if not isinstance(raw["agents"], dict) or not 1 <= len(raw["agents"]) <= 1_000:
            raise ValueError("invalid configured agents")
        for agent_id, entry in raw["agents"].items():
            if (not isinstance(agent_id, str) or not re.fullmatch(r"[0-9]{1,12}", agent_id)
                    or not isinstance(entry, dict) or set(entry) != {"computer", "asset"}):
                raise ValueError("invalid agent mapping")
            agents[agent_id] = {k: _text(entry[k], "agent mapping") for k in ("computer", "asset")}
        if not isinstance(raw["principals"], dict) or not 1 <= len(raw["principals"]) <= 1_000:
            raise ValueError("invalid configured principals")
        for name, identity in raw["principals"].items():
            _text(name, "principal mapping")
            if name.count("\\") != 1 or any(not v or v == "-" for v in name.split("\\")):
                raise ValueError("principal mappings require domain and user")
            key = _identity_key(name)
            if key in principals:
                raise ValueError("ambiguous principal mapping")
            principals[key] = _text(identity, "canonical principal")
    frozen_agents = MappingProxyType({key: MappingProxyType(value) for key, value in agents.items()})
    return SourceConfig(adapter, raw["scope"], raw["source"], manager, frozen_agents,
                        MappingProxyType(principals), digest_json(raw))


def load_config(path: Path) -> SourceConfig:
    with path.open("rb") as stream:
        data = stream.read(MAX_RECORD_BYTES + 1)
    if len(data) > MAX_RECORD_BYTES:
        raise ValueError("configuration exceeds size limit")
    return parse_config(strict_json_loads(data, max_bytes=MAX_RECORD_BYTES))


@dataclass(frozen=True)
class Provenance:
    scope: str
    source: str
    event_id: str
    line: int
    raw_sha256: str


@dataclass(frozen=True)
class Batch:
    config: SourceConfig
    events: tuple[Event, ...]
    provenance: tuple[Provenance, ...]
    counts: dict[str, int]
    skipped: dict[str, int]
    rejections: tuple[dict[str, Any], ...]
    input_sha256: str
    batch_id: str


class SkipRecord(Exception):
    """An explicitly unsupported observation; counted, never silently ignored."""


def _object(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"invalid {field}")
    return value


def normalize_wazuh(raw: Any, config: SourceConfig) -> tuple[Event, bool]:
    """Map only original Windows Security 4624/4625 observations, never severity."""
    raw = _object(raw, "envelope")
    data = _object(raw.get("data", {}), "data")
    if "win" not in data:
        raise SkipRecord("not_windows")
    win = _object(data["win"], "win")
    system = _object(win.get("system"), "system")
    event_type = system.get("eventID")
    if type(event_type) is int:
        event_type = str(event_type)
    if event_type not in {"4624", "4625"}:
        raise SkipRecord("unsupported_windows_event")
    channel = _text(system.get("channel"), "channel")
    provider = _text(system.get("providerName"), "provider")
    if channel.casefold() != "security" or provider != "Microsoft-Windows-Security-Auditing":
        raise ValueError("unexpected Windows provider or channel")
    manager = _object(raw.get("manager"), "manager")
    if manager.get("name") != config.manager:
        raise ValueError("unconfigured manager")
    agent = _object(raw.get("agent"), "agent")
    agent_id = agent.get("id")
    if not isinstance(agent_id, str) or agent_id not in config.agents:
        raise ValueError("unconfigured agent")
    binding = config.agents[agent_id]
    computer = _text(system.get("computer"), "computer")
    if _identity_key(computer) != _identity_key(binding["computer"]):
        raise ValueError("agent computer mismatch")
    fields = _object(win.get("eventdata"), "eventdata")
    domain = _text(fields.get("targetDomainName"), "target domain")
    user = _text(fields.get("targetUserName"), "target user")
    if "\\" in domain or "\\" in user:
        raise ValueError("ambiguous target identity")
    principal = config.principals.get(_identity_key(f"{domain}\\{user}"))
    if principal is None:
        raise ValueError("unmapped target identity")
    record_id = system.get("eventRecordID")
    if type(record_id) is int:
        record_id = str(record_id)
    if not isinstance(record_id, str) or not re.fullmatch(r"[0-9]{1,20}", record_id):
        raise ValueError("missing stable Windows record identifier")
    stamp = _text(system.get("systemTime"), "source time")
    tick = "0"
    precision_reduced = False
    if match := _WINDOWS_TIME.fullmatch(stamp):
        stamp = f"{match[1]}.{match[2][:6]}{match[3]}"
        tick = match[2][6]
        precision_reduced = True
    event = parse_event({"scope": config.scope, "source": config.source, "event_id": "pending-id",
                         "timestamp": stamp, "kind": "auth.success" if event_type == "4624" else "auth.failure",
                         "principal": principal, "asset": binding["asset"]})
    # Canonical instant prevents Z/+00:00/fraction spelling from multiplying one
    # observation. Keep the seventh decimal tick in identity, even though the
    # correlator operates at microsecond precision and cannot order 100ns ties.
    record = event_to_record(event)
    record["event_id"] = "win:" + digest_json({"agent": agent_id, "computer": _identity_key(computer),
                                              "channel": channel.casefold(), "record": str(int(record_id)),
                                              "time": record["timestamp"], "submicrosecond_tick": tick})
    event = parse_event(record)
    return event, precision_reduced


def load_batch(path: Path, config: SourceConfig) -> Batch:
    """Parse a bounded file with full accounting. Callers must reject failed batches."""
    events: list[Event] = []
    provenance: list[Provenance] = []
    rejected: list[dict[str, Any]] = []
    counts = Counter(lines=0, blank=0, records=0, accepted=0, unique=0, duplicates=0,
                     skipped=0, rejected=0, timestamp_precision_reductions=0)
    skipped: Counter = Counter()
    checksum = hashlib.sha256()
    bytes_read = 0
    with path.open("rb") as stream:
        while line := stream.readline(MAX_RECORD_BYTES + 1):
            counts["lines"] += 1
            bytes_read += len(line)
            if counts["lines"] > MAX_RECORDS or len(line) > MAX_RECORD_BYTES or bytes_read > MAX_INPUT_BYTES:
                raise ValueError("input exceeds offline batch limits")
            checksum.update(line)
            if not line.strip():
                counts["blank"] += 1
                continue
            counts["records"] += 1
            try:
                raw = strict_json_loads(line, max_bytes=MAX_RECORD_BYTES)
                if config.adapter == "normalized-v2":
                    event = parse_event(raw)
                    if (event.scope, event.source) != (config.scope, config.source):
                        raise ValueError("source or scope differs from configuration")
                    precision_reduced = False
                else:
                    event, precision_reduced = normalize_wazuh(raw, config)
            except SkipRecord as exc:
                skipped[str(exc)] += 1
                counts["skipped"] += 1
                continue
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError, UnicodeError):
                # Do not echo payloads, object keys, account names, or parser internals.
                rejected.append({"line": counts["lines"], "reason": "invalid_or_unmapped_record"})
                counts["rejected"] += 1
                continue
            counts["accepted"] += 1
            counts["timestamp_precision_reductions"] += int(precision_reduced)
            events.append(event)
            provenance.append(Provenance(event.scope, event.source, event.event_id,
                                         counts["lines"], hashlib.sha256(line).hexdigest()))
    unique = canonicalize_events(events)  # Conflicting IDs abort, never overwrite.
    counts["unique"] = len(unique)
    counts["duplicates"] = counts["accepted"] - len(unique)
    input_sha = checksum.hexdigest()
    batch_id = digest_json({"input_sha256": input_sha, "configuration_sha256": config.fingerprint,
                            "adapter_version": ADAPTER_VERSION})
    return Batch(config, tuple(unique), tuple(provenance), dict(counts), dict(skipped),
                 tuple(rejected), input_sha, batch_id)
