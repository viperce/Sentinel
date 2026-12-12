"""Strict, bounded requests and internal provenance consistency for the bridge.

These pure validators do not authenticate a source, open a ledger or establish
that an arbitrary JSON export was verified. The public bridge must obtain its
snapshot from the journal's read-only verification path. Synthetic declarations
and lineage reviews remain operator assertions, never inferred classifications.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from typing import Any
import unicodedata

from .adapters import canonical_json, digest_json
from .capture import (MAX_ARTIFACT_BYTES, MAX_MANIFEST_BYTES, MAX_ORIGINS,
                      MAX_RECORD_BYTES, MAX_RECORDS_PER_ARTIFACT, MAX_WINDOW_SECONDS,
                      STAGES, assess_capture, parse_manifest)
from .collection import validate_batch_summary, validate_summary
from .envelope import (MAX_ENVELOPES, envelope_to_record, parse_binding,
                       parse_envelope)
from .health import MAX_RECEIPTS, parse_receipt, receipt_to_record
from .lifecycle import (MAX_OPERATIONS, MAX_VERSIONS_PER_SOURCE, ConfigurationVersion,
                        SourceState, event_to_record as lifecycle_to_record,
                        parse_event as parse_lifecycle, state_to_record)
from .replay import _check_json_depth, parse_timestamp, strict_json_loads

BRIDGE_VERSION = "0.1.0"
MAX_REQUEST_BYTES = 65_536
MAX_PROVENANCE_BYTES = 16 * 1_048_576
MAX_ASSESSMENT_BYTES = 1_048_576
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_PHASES = ("before", "during", "after")
_REQUEST_FIELDS = {"schema_version", "case_id", "description", "scope", "source", "window",
                   "synthetic", "origins", "phase_plan", "snapshot_at",
                   "expected_state_sha256", "expected_evaluation_id"}
_PROVENANCE_FIELDS = {"schema_version", "kind", "bridge_version", "request", "request_sha256",
                      "snapshot", "source_history", "accounting", "measurements", "files",
                      "accounting_scope", "coverage", "real_capture_executed", "lineage_assurance"}
_ACCOUNTING_FIELDS = {"scope_attempts", "scope_lifecycle_events", "retained_source_envelopes",
                      "outside_window_envelopes", "selected_measurements", "selected_originals",
                      "attempts_total", "imported_attempts", "rejected_attempts", "failed_attempts",
                      "retry_attempts", "committed_batches"}
_ATTEMPT_FIELDS = {"schema_version", "receipt", "configuration_sha256", "batch",
                   "new_observations", "new_source_observations", "envelopes_added"}
_ATTEMPT_CONTEXT_FIELDS = {"scope", "source", "attempt_sequence", "configuration_version",
                           "lifecycle_revision"}
_BATCH_CONTEXT_FIELDS = {"scope", "source", "batch_id", "configuration_version"}
_ENVELOPE_CONTEXT_FIELDS = {"source", "batch_id", "configuration_version", "line"}
_CURRENT_FIELDS = {"configuration_version", "revision", "active", "activation_revision",
                   "activation_after_attempt"}


def _fields(raw: Any, keys: set[str], label: str) -> dict:
    if not isinstance(raw, dict) or set(raw) != keys:
        raise ValueError(f"invalid bridge {label} fields")
    return raw


def _integer(raw: Any, minimum: int, maximum: int) -> int:
    if type(raw) is not int or not minimum <= raw <= maximum:
        raise ValueError("invalid bridge bounded integer")
    return raw


def _identifier(raw: Any) -> str:
    if not isinstance(raw, str) or _IDENTIFIER.fullmatch(raw) is None:
        raise ValueError("invalid bridge identifier")
    return raw


def _hash(raw: Any) -> str:
    if not isinstance(raw, str) or _HASH.fullmatch(raw) is None:
        raise ValueError("invalid bridge fingerprint")
    return raw


def _text(raw: Any, maximum: int) -> str:
    if (not isinstance(raw, str) or not raw or len(raw) > maximum or raw != raw.strip()
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in raw)):
        raise ValueError("invalid bridge metadata")
    return raw


def _time(raw: Any) -> str:
    return parse_timestamp(raw).isoformat()


def _list(raw: Any, maximum: int, minimum: int = 0) -> list:
    if not isinstance(raw, list) or not minimum <= len(raw) <= maximum:
        raise ValueError("invalid bridge bounded inventory")
    return raw


def _json_bytes(raw: Any) -> bytes:
    try:
        return (canonical_json(raw) + "\n").encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError) as exc:
        raise ValueError("invalid bridge JSON data") from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate bridge JSON key")
        result[key] = value
    return result


def _finite_float(raw: str) -> float:
    result = float(raw)
    if not math.isfinite(result):
        raise ValueError("non-finite bridge JSON number")
    return result


def _reject_constant(_raw: str) -> None:
    raise ValueError("non-finite bridge JSON number")


def _provenance_input(raw: Any) -> dict:
    """Decode the separate 16-MiB profile without widening legacy JSON limits."""
    if isinstance(raw, (str, bytes)):
        try:
            data = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(data) > MAX_PROVENANCE_BYTES:
                raise ValueError("bridge provenance exceeds byte limit")
            text = data.decode("utf-8")
            _check_json_depth(text)
            result = json.loads(text, object_pairs_hook=_unique_object,
                                parse_float=_finite_float, parse_constant=_reject_constant)
        except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError) as exc:
            raise ValueError("invalid bounded bridge provenance JSON") from exc
    else:
        if len(_json_bytes(raw)) > MAX_PROVENANCE_BYTES:
            raise ValueError("bridge provenance exceeds byte limit")
        try:
            result = copy.deepcopy(raw)
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("invalid bridge provenance object") from exc
    return _fields(result, _PROVENANCE_FIELDS, "provenance")


def parse_request(raw: Any) -> dict:
    """Return a detached canonical request with explicit synthetic assertions."""
    if isinstance(raw, (str, bytes)):
        raw = strict_json_loads(raw, max_bytes=MAX_REQUEST_BYTES)
    raw = _fields(raw, _REQUEST_FIELDS, "request")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("unsupported bridge request version")
    if not isinstance(raw["case_id"], str) or raw["case_id"] not in tuple(f"C{i}" for i in range(1, 11)):
        raise ValueError("invalid bridge case")
    window = _fields(raw["window"], {"start", "end"}, "window")
    start, end = parse_timestamp(window["start"]), parse_timestamp(window["end"])
    if not 0 < (end - start).total_seconds() <= MAX_WINDOW_SECONDS:
        raise ValueError("bridge window must be positive and no longer than one day")
    synthetic = _fields(raw["synthetic"], {"statement", "declared_by", "reason"}, "synthetic declaration")
    if synthetic["statement"] != "synthetic_fixture_only":
        raise ValueError("bridge requires an explicit synthetic-only declaration")
    declaration = {"statement": "synthetic_fixture_only",
                   "declared_by": _text(synthetic["declared_by"], 128),
                   "reason": _text(synthetic["reason"], 512)}
    origins, seen = [], set()
    for item in _list(raw["origins"], MAX_ORIGINS, 1):
        item = _fields(item, {"namespace", "generation", "reviewed_by", "reason"}, "origin review")
        key = _identifier(item["namespace"]), _identifier(item["generation"])
        if key in seen:
            raise ValueError("duplicate bridge origin review")
        seen.add(key)
        origins.append({"namespace": key[0], "generation": key[1],
                        "reviewed_by": _text(item["reviewed_by"], 128),
                        "reason": _text(item["reason"], 512)})
    phase_plan = None
    if raw["phase_plan"] is not None:
        plan = _fields(raw["phase_plan"], {"segments", "assignments", "reason"}, "phase plan")
        segments = _fields(plan["segments"], set(_PHASES), "phase inventory")
        if any(not isinstance(status, str) or status not in ("present", "missing", "not_collected")
               for status in segments.values()):
            raise ValueError("invalid bridge phase availability")
        assignments, previous = [], 0
        for item in _list(plan["assignments"], MAX_RECEIPTS):
            item = _fields(item, {"attempt_sequence", "segment"}, "phase assignment")
            sequence = _integer(item["attempt_sequence"], 1, MAX_RECEIPTS)
            if sequence <= previous or not isinstance(item["segment"], str) or item["segment"] not in _PHASES:
                raise ValueError("invalid ordered bridge phase assignment")
            previous = sequence
            assignments.append({"attempt_sequence": sequence, "segment": item["segment"]})
        phase_plan = {"segments": dict(segments), "assignments": assignments,
                      "reason": _text(plan["reason"], 512)}
    result = {"schema_version": 1, "case_id": raw["case_id"],
              "description": _text(raw["description"], 512),
              "scope": _identifier(raw["scope"]), "source": _identifier(raw["source"]),
              "window": {"start": start.isoformat(), "end": end.isoformat()},
              "synthetic": declaration, "origins": origins, "phase_plan": phase_plan,
              "snapshot_at": _time(raw["snapshot_at"]),
              "expected_state_sha256": _hash(raw["expected_state_sha256"]),
              "expected_evaluation_id": _hash(raw["expected_evaluation_id"])}
    if len(_json_bytes(result)) > MAX_REQUEST_BYTES:
        raise ValueError("bridge request exceeds byte limit")
    return result


def _history(raw: Any, request: dict, accounting: dict) -> tuple[dict, dict, dict, dict]:
    history = _fields(raw, {"configuration_versions", "lifecycle_events", "attempts", "attempt_contexts",
                           "batches", "batch_contexts", "current_source"}, "source history")
    identity = request["scope"], request["source"]
    versions = {}
    for number, item in enumerate(_list(history["configuration_versions"], MAX_VERSIONS_PER_SOURCE, 1), 1):
        if not isinstance(item, dict) or "configuration_version" not in item:
            raise ValueError("invalid bridge configuration version")
        if _integer(item["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE) != number:
            raise ValueError("bridge configuration versions are not consecutive")
        summary = {key: value for key, value in item.items() if key != "configuration_version"}
        if (validate_summary(summary) != summary or (summary["scope"], summary["source"]) != identity
                or summary["adapter"] != "wazuh-windows"):
            raise ValueError("bridge requires canonical Wazuh-only source history")
        versions[number] = summary
    operations, previous, revisions = [], 0, {}
    for item in _list(history["lifecycle_events"], MAX_OPERATIONS, 1):
        event = parse_lifecycle(item)
        if (lifecycle_to_record(event) != item or (event.scope, event.source) != identity
                or not previous < event.sequence <= accounting["scope_lifecycle_events"]
                or event.after_attempt > accounting["scope_attempts"]):
            raise ValueError("invalid bridge lifecycle history")
        previous = event.sequence
        operations.append(event)
        if event.action in {"register", "reconfigure"}:
            if event.configuration_version in revisions:
                raise ValueError("duplicate bridge lifecycle configuration")
            revisions[event.configuration_version] = event.revision
    current = history["current_source"]
    if not isinstance(current, dict) or not _CURRENT_FIELDS <= set(current):
        raise ValueError("invalid bridge current source")
    summary = {key: value for key, value in current.items() if key not in _CURRENT_FIELDS}
    if (validate_summary(summary) != summary or (summary["scope"], summary["source"]) != identity
            or summary != versions[len(versions)] or set(revisions) != set(versions)
            or type(current["active"]) is not bool):
        raise ValueError("bridge current source differs from history")
    state = SourceState(identity[0], identity[1], _integer(current["revision"], 1, MAX_OPERATIONS),
                        current["active"], _integer(current["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE),
                        _hash(current["configuration_sha256"]),
                        _integer(current["activation_revision"], 1, MAX_OPERATIONS),
                        _integer(current["activation_after_attempt"], 0, accounting["scope_attempts"]),
                        tuple(ConfigurationVersion(number, revisions[number], canonical_json(version))
                              for number, version in versions.items()), tuple(operations))
    state_to_record(state)
    known_origins = {(item["namespace"], item["generation"])
                     for version in versions.values() for item in version["origins"]}
    if any((item["namespace"], item["generation"]) not in known_origins for item in request["origins"]):
        raise ValueError("bridge origin review is not a historical source binding")
    batches, batch_versions = {}, {}
    rows = _list(history["batches"], MAX_RECEIPTS)
    contexts = _list(history["batch_contexts"], MAX_RECEIPTS)
    if len(rows) != len(contexts):
        raise ValueError("bridge batch context inventory differs")
    previous_batch = ""
    for item, context in zip(rows, contexts):
        if not isinstance(item, dict) or item.get("source") != identity[1]:
            raise ValueError("invalid bridge batch source")
        summary = {key: value for key, value in item.items() if key != "source"}
        validate_batch_summary(summary)
        context = _fields(context, _BATCH_CONTEXT_FIELDS, "batch context")
        version = _integer(context["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE)
        batch_id = summary["batch_id"]
        if (version not in versions or (context["scope"], context["source"]) != identity
                or context["batch_id"] != batch_id or batch_id <= previous_batch
                or summary["counts"]["rejected"] != 0
                or summary["configuration_sha256"] != versions[version]["configuration_sha256"]):
            raise ValueError("invalid bridge committed batch binding")
        previous_batch = batch_id
        batches[batch_id], batch_versions[batch_id] = summary, version
    attempts = _list(history["attempts"], MAX_RECEIPTS)
    contexts = _list(history["attempt_contexts"], MAX_RECEIPTS)
    if len(attempts) != len(contexts):
        raise ValueError("bridge attempt context inventory differs")
    first, receipts, previous = {}, {}, 0
    for item, context in zip(attempts, contexts):
        item = _fields(item, _ATTEMPT_FIELDS, "attempt")
        if type(item["schema_version"]) is not int or item["schema_version"] != 1:
            raise ValueError("unsupported bridge attempt version")
        receipt = parse_receipt(item["receipt"])
        context = _fields(context, _ATTEMPT_CONTEXT_FIELDS, "attempt context")
        version = _integer(context["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE)
        revision = _integer(context["lifecycle_revision"], 1, MAX_OPERATIONS)
        sequence = _integer(context["attempt_sequence"], 1, accounting["scope_attempts"])
        if (receipt_to_record(receipt) != item["receipt"] or (receipt.scope, receipt.source) != identity
                or (context["scope"], context["source"]) != identity or receipt.sequence != sequence
                or sequence <= previous or version not in versions
                or item["configuration_sha256"] != versions[version]["configuration_sha256"]):
            raise ValueError("invalid bridge ordered attempt binding")
        previous = sequence
        applicable = [event for event in operations if event.after_attempt < sequence]
        if (not applicable or applicable[-1].action == "retire"
                or (applicable[-1].configuration_version, applicable[-1].revision) != (version, revision)):
            raise ValueError("bridge attempt crosses its historical lifecycle barrier")
        counters = tuple(_integer(item[key], 0, 10_000) for key in
                         ("new_observations", "new_source_observations", "envelopes_added"))
        if receipt.heartbeat_at is not None:
            raise ValueError("bridge offline attempt cannot claim a heartbeat")
        summary = item["batch"]
        if summary is None:
            if (receipt.outcome != "failed" or receipt.accepted or receipt.skipped or receipt.rejected
                    or receipt.is_retry or any(counters)):
                raise ValueError("bridge incomplete attempt claims parsed evidence")
        else:
            validate_batch_summary(summary)
            counts = summary["counts"]
            if (summary["configuration_sha256"] != item["configuration_sha256"]
                    or (receipt.accepted, receipt.skipped, receipt.rejected)
                    != tuple(counts[key] for key in ("accepted", "skipped", "rejected"))):
                raise ValueError("bridge attempt batch accounting differs")
            if receipt.outcome == "imported":
                batch_id = summary["batch_id"]
                if batches.get(batch_id) != summary:
                    raise ValueError("bridge successful attempt lacks its committed batch")
                repeated = batch_id in first
                if (counters[2] != (0 if repeated else counts["accepted"])
                        or not 0 <= counters[0] <= counters[1] <= counts["unique"]
                        or receipt.is_retry != (repeated or (counts["accepted"] > 0 and counters[1] == 0))
                        or (repeated and any(counters))):
                    raise ValueError("bridge successful attempt counters differ")
                if not repeated:
                    if batch_versions[batch_id] != version:
                        raise ValueError("bridge first commit differs from batch configuration")
                    first[batch_id] = {"attempt_sequence": sequence, "lifecycle_revision": revision,
                                       "configuration_version": version}
            elif (any(counters) or receipt.is_retry
                  or (receipt.outcome == "rejected") != (counts["rejected"] > 0)):
                raise ValueError("bridge unsuccessful attempt claims evidence")
        receipts[sequence] = item["receipt"]
    if set(first) != set(batches):
        raise ValueError("bridge committed batch is missing its first attempt")
    plan = request["phase_plan"]
    if plan is not None and [item["attempt_sequence"] for item in plan["assignments"]] != list(receipts):
        raise ValueError("bridge phase plan must cover every retained source attempt")
    observed = {"attempts_total": len(attempts), "committed_batches": len(batches),
                "retained_source_envelopes": sum(batch["counts"]["accepted"] for batch in batches.values()),
                "retry_attempts": sum(receipt["is_retry"] for receipt in receipts.values())}
    for outcome, name in (("imported", "imported_attempts"), ("rejected", "rejected_attempts"), ("failed", "failed_attempts")):
        observed[name] = sum(receipt["outcome"] == outcome for receipt in receipts.values())
    if any(accounting[name] != value for name, value in observed.items()):
        raise ValueError("bridge retained-history accounting differs")
    return versions, batches, first, receipts


def validate_provenance(raw: Any, *, manifest_bytes: bytes, measurements: bytes,
                        assessment_bytes: bytes) -> dict:
    """Validate internal bundle consistency, not independent ledger authenticity.

    The returned object is detached. Entire-scope state/evaluation hashes and
    counters are retained assertions from the bridge's verified snapshot; a
    selected-source sidecar cannot reconstruct or authenticate the entire scope.
    """
    result = _provenance_input(raw)
    if (type(result["schema_version"]) is not int or result["schema_version"] != 1
            or result["kind"] != "sentinel-ledger-capture-provenance"
            or result["bridge_version"] != BRIDGE_VERSION
            or result["accounting_scope"] != "all_retained_selected_source_attempts"
            or result["coverage"] != "unknown" or result["real_capture_executed"] is not False
            or result["lineage_assurance"] != "operator_asserted"):
        raise ValueError("invalid bridge provenance contract")
    request = parse_request(result["request"])
    if request != result["request"] or result["request_sha256"] != digest_json(request):
        raise ValueError("bridge request fingerprint or canonical form differs")
    snapshot = _fields(result["snapshot"], {"database_schema_version", "scope", "state_sha256", "evaluation_id",
                                          "evaluated_at", "coverage", "fingerprint_scope"}, "snapshot")
    if (type(snapshot["database_schema_version"]) is not int or snapshot["database_schema_version"] != 2
            or snapshot["scope"] != request["scope"] or snapshot["coverage"] != "unknown"
            or snapshot["fingerprint_scope"] != "entire_selected_scope"
            or snapshot["state_sha256"] != request["expected_state_sha256"]
            or snapshot["evaluation_id"] != request["expected_evaluation_id"]
            or snapshot["evaluated_at"] != request["snapshot_at"]):
        raise ValueError("bridge snapshot differs from its explicit request binding")
    accounting = _fields(result["accounting"], _ACCOUNTING_FIELDS, "accounting")
    for key in _ACCOUNTING_FIELDS:
        maximum = (MAX_OPERATIONS if key == "scope_lifecycle_events" else MAX_ENVELOPES
                   if key in {"retained_source_envelopes", "outside_window_envelopes"} else MAX_RECEIPTS)
        _integer(accounting[key], 0, maximum)
    if (accounting["outside_window_envelopes"] + accounting["selected_measurements"]
            != accounting["retained_source_envelopes"]
            or accounting["selected_originals"] > accounting["selected_measurements"]):
        raise ValueError("bridge window accounting differs")
    versions, batches, first, receipts = _history(result["source_history"], request, accounting)
    files = _fields(result["files"], {"manifest.json", "measurements.jsonl", "assessment.json"}, "file inventory")
    for name, data, maximum in (("manifest.json", manifest_bytes, MAX_MANIFEST_BYTES),
                                ("measurements.jsonl", measurements, MAX_ARTIFACT_BYTES),
                                ("assessment.json", assessment_bytes, MAX_ASSESSMENT_BYTES)):
        fields = {"sha256", "bytes", "records"} if name == "measurements.jsonl" else {"sha256", "bytes"}
        item = _fields(files[name], fields, "file descriptor")
        if (type(data) is not bytes or len(data) > maximum
                or _integer(item["bytes"], 0, maximum) != len(data)
                or _hash(item["sha256"]) != hashlib.sha256(data).hexdigest()):
            raise ValueError("bridge file fingerprint or byte length differs")
    manifest_raw = strict_json_loads(manifest_bytes, max_bytes=MAX_MANIFEST_BYTES)
    manifest = parse_manifest(manifest_raw)
    if manifest != manifest_raw or _json_bytes(manifest) != manifest_bytes:
        raise ValueError("bridge manifest must use canonical JSON bytes")
    segments = ["whole"] if request["phase_plan"] is None else list(_PHASES)
    availability = {"whole": "present"} if request["phase_plan"] is None else request["phase_plan"]["segments"]
    if (manifest["execution"] != "synthetic" or manifest["case_id"] != request["case_id"]
            or manifest["description"] != request["description"] or manifest["scope"] != request["scope"]
            or manifest["window"] != request["window"] or manifest["origins"] != request["origins"]
            or manifest["segments"] != segments):
        raise ValueError("bridge manifest differs from its request")
    sentinel = manifest["stages"]["sentinel"]
    phase_reason = None if request["phase_plan"] is None else request["phase_plan"]["reason"]
    if (sentinel["source"] != request["source"] or sentinel["selection"] != "bounded_sample"
            or sentinel["segments"] != availability or sentinel["reason"] != phase_reason):
        raise ValueError("bridge Sentinel stage differs from its selection")
    for name in STAGES:
        if name != "sentinel" and (manifest["stages"][name]["artifact"] is not None
                                   or any(status not in ("missing", "not_collected") for status in manifest["stages"][name]["segments"].values())
                                   or manifest["stages"][name]["selection"] != "unknown"):
            raise ValueError("bridge cannot manufacture another capture stage")
    present = any(status == "present" for status in availability.values())
    declaration = sentinel["artifact"]
    if present:
        if (sentinel["captured_at"] != request["snapshot_at"] or declaration["id"] != "measurements"
                or {key: declaration[key] for key in ("sha256", "bytes", "records")} != files["measurements.jsonl"]):
            raise ValueError("bridge measured artifact differs from its file inventory")
    elif measurements or sentinel["captured_at"] is not None or declaration is not None:
        raise ValueError("bridge unmeasured phases cannot retain measurement bytes")
    lines = measurements.splitlines(keepends=True)
    count = _integer(files["measurements.jsonl"]["records"], 0, MAX_RECORDS_PER_ARTIFACT)
    mappings = _list(result["measurements"], MAX_RECORDS_PER_ARTIFACT)
    if len(lines) != count or len(mappings) != count or count != accounting["selected_measurements"]:
        raise ValueError("bridge measurement inventory differs")
    phase_map = {} if request["phase_plan"] is None else {
        item["attempt_sequence"]: item["segment"] for item in request["phase_plan"]["assignments"]}
    seen, originals = set(), set()
    for number, (line, item) in enumerate(zip(lines, mappings), 1):
        item = _fields(item, {"measurement_line", "measurement_sha256", "envelope", "envelope_sha256",
                             "envelope_context", "first_commit"}, "measurement mapping")
        if (_integer(item["measurement_line"], 1, MAX_RECORDS_PER_ARTIFACT) != number
                or _hash(item["measurement_sha256"]) != hashlib.sha256(line).hexdigest()
                or not line.endswith(b"\n") or len(line) > MAX_RECORD_BYTES):
            raise ValueError("bridge measurement line reference differs")
        row = strict_json_loads(line, max_bytes=MAX_RECORD_BYTES)
        if _json_bytes(row) != line:
            raise ValueError("bridge measurement must use canonical JSONL bytes")
        context = _fields(item["envelope_context"], _ENVELOPE_CONTEXT_FIELDS, "envelope context")
        version = _integer(context["configuration_version"], 1, MAX_VERSIONS_PER_SOURCE)
        batch_id = _hash(context["batch_id"])
        native_line = _integer(context["line"], 1, 10_000)
        reference = batch_id, native_line
        if (context["source"] != request["source"] or version not in versions or batch_id not in batches
                or reference in seen or version != first[batch_id]["configuration_version"]):
            raise ValueError("invalid bridge envelope context")
        seen.add(reference)
        committing = _fields(item["first_commit"], {"attempt_sequence", "lifecycle_revision", "configuration_version"}, "first commit")
        for key, maximum in (("attempt_sequence", MAX_RECEIPTS), ("lifecycle_revision", MAX_OPERATIONS),
                             ("configuration_version", MAX_VERSIONS_PER_SOURCE)):
            _integer(committing[key], 1, maximum)
        if committing != first[batch_id]:
            raise ValueError("bridge measurement does not bind its first committing attempt")
        envelope = item["envelope"]
        if not isinstance(envelope, dict) or not isinstance(envelope.get("origin"), dict):
            raise ValueError("invalid bridge retained envelope")
        binding = {"scope": request["scope"], "source": request["source"],
                   "namespace": envelope["origin"].get("namespace"),
                   "generation": envelope["origin"].get("generation")}
        if binding not in versions[version]["origins"]:
            raise ValueError("bridge envelope has no historical origin binding")
        parsed = parse_envelope(envelope, parse_binding(binding))
        if (envelope_to_record(parsed) != envelope or digest_json(envelope) != _hash(item["envelope_sha256"])
                or parsed.raw_reference.line != native_line
                or native_line > batches[batch_id]["counts"]["lines"]
                or parsed.raw_reference.input_sha256 != batches[batch_id]["input_sha256"]
                or parsed.identity_assurance != "configured"
                or (parsed.upstream_event_type, parsed.event.kind) not in (("4624", "auth.success"), ("4625", "auth.failure"))):
            raise ValueError("bridge retained envelope differs from Wazuh evidence")
        segment = "whole" if request["phase_plan"] is None else phase_map[committing["attempt_sequence"]]
        if availability[segment] != "present":
            raise ValueError("bridge selected evidence belongs to an unavailable phase")
        expected = {"scope": request["scope"], "source": request["source"], "segment": segment,
                    "origin": envelope["origin"], "source_time": envelope["event"]["timestamp"],
                    "submicrosecond_tick": envelope["submicrosecond_tick"],
                    "event_type": envelope["upstream"]["event_type"],
                    "principal": envelope["event"]["principal"], "asset": envelope["event"]["asset"],
                    "logon_type": envelope["logon_type"], "upstream_received_at": envelope["received_at"],
                    "local_attempt_at": receipts[committing["attempt_sequence"]]["recorded_at"]}
        if row != expected:
            raise ValueError("bridge measurement differs from retained evidence or first attempt")
        originals.add((request["scope"], parsed.origin.namespace, parsed.origin.generation, parsed.native_id))
    if len(originals) != accounting["selected_originals"]:
        raise ValueError("bridge original-observation accounting differs")
    assessment = strict_json_loads(assessment_bytes, max_bytes=MAX_ASSESSMENT_BYTES)
    expected_assessment = assess_capture(manifest, {"measurements": measurements} if present else {})
    if assessment != expected_assessment or _json_bytes(assessment) != assessment_bytes:
        raise ValueError("bridge assessment differs from its declared measurements")
    if len(_json_bytes(result)) > MAX_PROVENANCE_BYTES:
        raise ValueError("bridge provenance exceeds byte limit")
    return result
