"""Bounded, pure comparison of declared synthetic capture measurements.

This is a fixture contract, not a Windows/Wazuh parser, capture service or loss
estimator. Callers supply reviewed normalized JSONL bytes and explicit origin
bindings. Missing measurement stages remain unknown; matching samples never
establish complete live coverage. No file, URL or executable is opened here.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import re
from typing import Any
import unicodedata

from .adapters import canonical_json, digest_json
from .replay import parse_timestamp, strict_json_loads

SCHEMA_VERSION = 1
MAX_MANIFEST_BYTES = 65_536
MAX_ARTIFACT_BYTES = 1_048_576
MAX_TOTAL_ARTIFACT_BYTES = 4 * MAX_ARTIFACT_BYTES
MAX_RECORD_BYTES = 16_384
MAX_RECORDS_PER_ARTIFACT = 1_000
MAX_TOTAL_RECORDS = 4_000
MAX_ORIGINS = 32
MAX_DETAIL_IDENTITIES = 20
MAX_WINDOW_SECONDS = 86_400
STAGES = ("native", "archive", "alerts", "sentinel")
COMPARISONS = (("native", "archive"), ("archive", "alerts"),
               ("alerts", "sentinel"), ("native", "sentinel"))
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_ARTIFACT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_NATIVE_ID = re.compile(r"(?:0|[1-9][0-9]{0,19})\Z")
_MANIFEST_FIELDS = {"schema_version", "case_id", "execution", "description", "scope",
                    "window", "origins", "segments", "stages"}
_MEASUREMENT_FIELDS = {"scope", "source", "segment", "origin", "source_time",
                       "submicrosecond_tick", "event_type", "principal", "asset",
                       "logon_type", "upstream_received_at", "local_attempt_at"}


def _fields(value: Any, keys: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError(f"invalid capture {label} fields")
    return value


def _text(value: Any, label: str, maximum: int = 256) -> str:
    if (not isinstance(value, str) or not value or len(value) > maximum or value != value.strip()
            or any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in value)):
        raise ValueError(f"invalid capture {label}")
    return value


def _identifier(value: Any) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise ValueError("invalid capture identifier")
    return value


def _integer(value: Any, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("invalid capture bounded integer")
    return value


def _time(value: Any) -> str:
    return parse_timestamp(value).isoformat()


def parse_manifest(raw: Any) -> dict:
    """Validate and detach one synthetic assessment or unexecuted case plan.

    Artifact identifiers are opaque IDs, never paths. Their declared hashes and
    sizes are assertions until ``assess_capture`` verifies supplied bytes.
    """
    if isinstance(raw, (str, bytes)):
        raw = strict_json_loads(raw, max_bytes=MAX_MANIFEST_BYTES)
    raw = _fields(raw, _MANIFEST_FIELDS, "manifest")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported capture manifest version")
    if raw["case_id"] not in tuple(f"C{i}" for i in range(1, 11)):
        raise ValueError("invalid capture case")
    if raw["execution"] not in ("synthetic", "not_executed"):
        raise ValueError("capture contract accepts synthetic fixtures or unexecuted plans only")
    scope = _identifier(raw["scope"])
    window = _fields(raw["window"], {"start", "end"}, "window")
    start, end = parse_timestamp(window["start"]), parse_timestamp(window["end"])
    if not 0 < (end - start).total_seconds() <= MAX_WINDOW_SECONDS:
        raise ValueError("capture window must be positive and no longer than one day")
    segments = raw["segments"]
    if segments != ["whole"] and segments != ["before", "during", "after"]:
        raise ValueError("capture segments must be whole or before/during/after")
    segments = list(segments)
    if not isinstance(raw["origins"], list) or not 1 <= len(raw["origins"]) <= MAX_ORIGINS:
        raise ValueError("invalid capture origin inventory")
    origins, known_origins = [], set()
    for item in raw["origins"]:
        item = _fields(item, {"namespace", "generation", "reviewed_by", "reason"}, "origin review")
        key = _identifier(item["namespace"]), _identifier(item["generation"])
        if key in known_origins:
            raise ValueError("duplicate capture origin review")
        known_origins.add(key)
        origins.append({"namespace": key[0], "generation": key[1],
                        "reviewed_by": _text(item["reviewed_by"], "reviewer", 128),
                        "reason": _text(item["reason"], "review reason", 512)})
    source_stages = _fields(raw["stages"], set(STAGES), "stage inventory")
    stages, artifact_ids, total_bytes, total_records = {}, set(), 0, 0
    for name in STAGES:
        stage = _fields(source_stages[name], {"source", "selection", "captured_at", "segments", "artifact", "reason"}, "stage")
        source = _identifier(stage["source"])
        if stage["selection"] not in ("bounded_sample", "filtered", "unknown"):
            raise ValueError("invalid capture stage selection")
        statuses = _fields(stage["segments"], set(segments), "segment inventory")
        if any(value not in ("present", "missing", "not_collected") for value in statuses.values()):
            raise ValueError("invalid capture segment status")
        present = any(value == "present" for value in statuses.values())
        if raw["execution"] == "not_executed" and present:
            raise ValueError("unexecuted capture plan cannot contain measured segments")
        reason = None if stage["reason"] is None else _text(stage["reason"], "stage reason", 512)
        if any(value != "present" for value in statuses.values()) and reason is None:
            raise ValueError("missing capture segments require an explicit reason")
        artifact = None
        if present:
            item = _fields(stage["artifact"], {"id", "sha256", "bytes", "records"}, "artifact")
            identity = item["id"]
            if not isinstance(identity, str) or _ARTIFACT_ID.fullmatch(identity) is None or identity in artifact_ids:
                raise ValueError("invalid or reused capture artifact identifier")
            if not isinstance(item["sha256"], str) or _HASH.fullmatch(item["sha256"]) is None:
                raise ValueError("invalid capture artifact fingerprint")
            artifact_ids.add(identity)
            artifact = {"id": identity, "sha256": item["sha256"],
                        "bytes": _integer(item["bytes"], 0, MAX_ARTIFACT_BYTES),
                        "records": _integer(item["records"], 0, MAX_RECORDS_PER_ARTIFACT)}
            total_bytes += artifact["bytes"]
            total_records += artifact["records"]
            captured_at = _time(stage["captured_at"])
        else:
            if stage["artifact"] is not None or stage["captured_at"] is not None:
                raise ValueError("unmeasured capture stage cannot claim an artifact or capture time")
            captured_at = None
        stages[name] = {"source": source, "selection": stage["selection"], "captured_at": captured_at,
                        "segments": dict(statuses), "artifact": artifact, "reason": reason}
    if total_bytes > MAX_TOTAL_ARTIFACT_BYTES or total_records > MAX_TOTAL_RECORDS:
        raise ValueError("capture bundle exceeds aggregate bounds")
    result = {"schema_version": SCHEMA_VERSION, "case_id": raw["case_id"], "execution": raw["execution"],
              "description": _text(raw["description"], "description", 512), "scope": scope,
              "window": {"start": start.isoformat(), "end": end.isoformat()},
              "origins": origins, "segments": segments, "stages": stages}
    if len(canonical_json(result).encode("utf-8")) > MAX_MANIFEST_BYTES:
        raise ValueError("capture manifest exceeds byte limit")
    return result


def _measurement(raw: Any, manifest: dict, stage: dict) -> tuple[dict, tuple, str]:
    raw = _fields(raw, _MEASUREMENT_FIELDS, "measurement")
    if raw["scope"] != manifest["scope"] or raw["source"] != stage["source"]:
        raise ValueError("capture measurement differs from configured scope/source")
    segment = raw["segment"]
    if not isinstance(segment, str) or stage["segments"].get(segment) != "present":
        raise ValueError("capture measurement belongs to an unmeasured segment")
    origin = _fields(raw["origin"], {"namespace", "generation", "native_id"}, "measurement origin")
    namespace, generation = _identifier(origin["namespace"]), _identifier(origin["generation"])
    if (namespace, generation) not in {(item["namespace"], item["generation"]) for item in manifest["origins"]}:
        raise ValueError("capture measurement has an undeclared origin")
    native_id = origin["native_id"]
    if (not isinstance(native_id, str) or _NATIVE_ID.fullmatch(native_id) is None
            or int(native_id) > (1 << 64) - 1):
        raise ValueError("capture native identity must be canonical unsigned-64 decimal text")
    stamp = parse_timestamp(raw["source_time"])
    tick = _integer(raw["submicrosecond_tick"], 0, 9)
    start, end = parse_timestamp(manifest["window"]["start"]), parse_timestamp(manifest["window"]["end"])
    if not (start, 0) <= (stamp, tick) < (end, 0):
        raise ValueError("capture original time lies outside its declared half-open window")
    content = {"source_time": stamp.isoformat(), "submicrosecond_tick": tick,
               "event_type": _text(raw["event_type"], "event type", 128),
               "principal": _text(raw["principal"], "principal"), "asset": _text(raw["asset"], "asset"),
               "logon_type": None if raw["logon_type"] is None else _text(raw["logon_type"], "logon type", 32)}
    record = {"scope": manifest["scope"], "source": stage["source"], "segment": segment,
              "origin": {"namespace": namespace, "generation": generation, "native_id": native_id},
              **content,
              "upstream_received_at": None if raw["upstream_received_at"] is None else _time(raw["upstream_received_at"]),
              "local_attempt_at": None if raw["local_attempt_at"] is None else _time(raw["local_attempt_at"])}
    return record, (manifest["scope"], namespace, generation, native_id), canonical_json(content)


def _artifact(data: bytes, manifest: dict, stage: dict) -> tuple[list[dict], dict]:
    expected = stage["artifact"]
    if (type(data) is not bytes or len(data) > MAX_ARTIFACT_BYTES or len(data) != expected["bytes"]
            or hashlib.sha256(data).hexdigest() != expected["sha256"]):
        raise ValueError("capture artifact bytes differ from declared size/fingerprint")
    lines = data.splitlines(keepends=True)
    if len(lines) > MAX_RECORDS_PER_ARTIFACT or len(lines) != expected["records"]:
        raise ValueError("capture artifact record count differs from declared bound")
    records, contents = [], {}
    grouped = {segment: {} for segment in manifest["segments"]}
    for line in lines:
        if len(line) > MAX_RECORD_BYTES or not line.strip():
            raise ValueError("capture measurement line is blank or exceeds its bound")
        record, key, content = _measurement(strict_json_loads(line, max_bytes=MAX_RECORD_BYTES), manifest, stage)
        if key in contents and contents[key] != content:
            raise ValueError("capture artifact repeats conflicting original content")
        contents[key] = content
        grouped[record["segment"]][key] = content
        records.append(record)
    return records, grouped


def _identities(keys: set[tuple]) -> dict:
    sample = [{"scope": scope, "namespace": namespace, "generation": generation, "native_id": native_id}
              for scope, namespace, generation, native_id in sorted(keys)[:MAX_DETAIL_IDENTITIES]]
    return {"count": len(keys), "sample": sample, "omitted": max(0, len(keys) - MAX_DETAIL_IDENTITIES)}


def _timing(records: list[dict]) -> dict:
    source = sorted((parse_timestamp(row["source_time"]), row["submicrosecond_tick"]) for row in records)
    result = {"source_time": None}
    if source:
        result["source_time"] = {edge: {"timestamp": stamp.isoformat(), "submicrosecond_tick": tick}
                                 for edge, (stamp, tick) in (("first", source[0]), ("last", source[-1]))}
    for key in ("upstream_received_at", "local_attempt_at"):
        times = sorted(parse_timestamp(row[key]) for row in records if row[key] is not None)
        result[key] = None if not times else {"first": times[0].isoformat(), "last": times[-1].isoformat()}
    return result


def assess_capture(raw_manifest: Any, artifacts: Mapping[str, bytes]) -> dict:
    """Verify declared measurement bytes and compare observed original sets.

    Missing stages/segments produce unknown comparisons, not empty sets. A
    reference-only identity is absent from the compared sample; the assessor
    never classifies that difference as transport loss or infers a generation.
    """
    manifest = parse_manifest(raw_manifest)
    declared = {stage["artifact"]["id"] for stage in manifest["stages"].values() if stage["artifact"] is not None}
    if not isinstance(artifacts, Mapping) or len(artifacts) > len(STAGES) or set(artifacts) != declared:
        raise ValueError("capture artifact inventory differs from manifest")
    if any(type(value) is not bytes for value in artifacts.values()) or sum(len(value) for value in artifacts.values()) > MAX_TOTAL_ARTIFACT_BYTES:
        raise ValueError("capture artifacts exceed aggregate byte bounds")
    stage_results, groups = {}, {}
    for name in STAGES:
        stage = manifest["stages"][name]
        records, grouped = ([], {segment: {} for segment in manifest["segments"]}) if stage["artifact"] is None else _artifact(artifacts[stage["artifact"]["id"]], manifest, stage)
        if len(manifest["segments"]) > 1:
            grouped["all"] = {key: content for values in grouped.values() for key, content in values.items()}
        groups[name] = grouped
        segment_results = {}
        for segment in manifest["segments"]:
            selected = [row for row in records if row["segment"] == segment]
            measured = stage["segments"][segment] == "present"
            segment_results[segment] = {"availability": stage["segments"][segment],
                "records": len(selected) if measured else None,
                "unique_originals": len(grouped[segment]) if measured else None,
                "duplicate_measurements": len(selected) - len(grouped[segment]) if measured else None,
                "upstream_receipt_times_present": sum(row["upstream_received_at"] is not None for row in selected) if measured else None,
                "local_attempt_times_present": sum(row["local_attempt_at"] is not None for row in selected) if measured else None,
                "timing": _timing(selected)}
        unique = set().union(*(set(group) for group in grouped.values()))
        stage_results[name] = {"source": stage["source"], "selection": stage["selection"],
            "captured_at": stage["captured_at"], "artifact": stage["artifact"], "reason": stage["reason"],
            "records": len(records) if stage["artifact"] is not None else None,
            "unique_originals": len(unique) if stage["artifact"] is not None else None,
            "duplicate_measurements": len(records) - len(unique) if stage["artifact"] is not None else None,
            "timing": _timing(records), "segments": segment_results}
    comparisons = []
    comparison_segments = (["all"] if len(manifest["segments"]) > 1 else []) + manifest["segments"]
    for segment in comparison_segments:
        for reference, downstream in COMPARISONS:
            left_stage, right_stage = manifest["stages"][reference], manifest["stages"][downstream]
            result = {"segment": segment, "reference": reference, "downstream": downstream,
                      "reference_selection": left_stage["selection"], "downstream_selection": right_stage["selection"],
                      "status": "unknown", "matched": None, "reference_only": None,
                      "downstream_only": None, "content_conflicts": None,
                      "causal_classification": "unknown"}
            required = manifest["segments"] if segment == "all" else [segment]
            if all(left_stage["segments"][part] == right_stage["segments"][part] == "present" for part in required):
                left, right = groups[reference][segment], groups[downstream][segment]
                shared = set(left) & set(right)
                conflicts = {key for key in shared if left[key] != right[key]}
                result.update({"status": "compared", "matched": _identities(shared - conflicts),
                    "reference_only": _identities(set(left) - set(right)),
                    "downstream_only": _identities(set(right) - set(left)),
                    "content_conflicts": _identities(conflicts)})
            comparisons.append(result)
    return {"schema_version": SCHEMA_VERSION, "status": "synthetic_assessment" if manifest["execution"] == "synthetic" else "not_executed",
            "case_id": manifest["case_id"], "execution": manifest["execution"], "description": manifest["description"],
            "scope": manifest["scope"], "window": manifest["window"], "origins": manifest["origins"],
            "manifest_sha256": digest_json(manifest), "coverage": "unknown", "real_capture_executed": False,
            "lineage_assurance": "operator_asserted", "stages": stage_results, "comparisons": comparisons}
