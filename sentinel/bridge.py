"""Derive bounded synthetic capture measurements from one verified ledger read.

The public boundary accepts a SQLite path, never an exported snapshot document.
The explicit synthetic declaration is bound to expected logical fingerprints;
it remains an operator assertion rather than source authentication. All retained
selected-source attempts and lifecycle/configuration history accompany the
bounded event-window measurements. No source data or ledger state is changed.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
from pathlib import Path
import stat
from typing import Any

from .adapters import canonical_json, digest_json
from . import capture, journal
from .bridge_contract import BRIDGE_VERSION, MAX_PROVENANCE_BYTES, parse_request, validate_provenance
from .bundle import publish_bundle
from .replay import parse_timestamp


MAX_DATABASE_BYTES = 512 * 1024 * 1024
ARTIFACT_ID = "measurements"


class BridgeError(ValueError):
    """The selected ledger or explicit conversion contract cannot be used."""


def _json_bytes(value: Any) -> bytes:
    return (canonical_json(value) + "\n").encode("utf-8")


def _preflight_database(path: Path) -> None:
    """Bound regular main/WAL files under trusted operator-selected parents.

    This is a quiescent preflight, not a concurrent hostile-writer resource
    guarantee. The logical snapshot fingerprint, not these file sizes or a
    main-file digest, identifies the evidence read by the bridge.
    """
    if not isinstance(path, Path):
        raise BridgeError("bridge requires an explicit collection database path")
    total = 0
    for candidate, required in ((path, True), (Path(str(path) + "-wal"), False)):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            if required:
                raise BridgeError("bridge database does not exist") from None
            continue
        if not stat.S_ISREG(info.st_mode):
            raise BridgeError("bridge database inputs must be regular non-symbolic files")
        total += info.st_size
        if total > MAX_DATABASE_BYTES:
            raise BridgeError("bridge database exceeds the offline byte bound")


def _history(view: dict, request: dict) -> dict:
    source = request["source"]
    current = [item for item in view["current_sources"] if item["source"] == source]
    if len(current) != 1:
        raise BridgeError("bridge source is absent from the selected scope")
    versions = [item for item in view["configuration_versions"] if item["source"] == source]
    if not versions or any(item["adapter"] != "wazuh-windows" for item in versions):
        raise BridgeError("bridge requires exclusively Wazuh historical source configurations")
    known_origins = {(origin["namespace"], origin["generation"])
                     for version in versions for origin in version["origins"]}
    reviews = {(origin["namespace"], origin["generation"]) for origin in request["origins"]}
    if not reviews.issubset(known_origins):
        raise BridgeError("bridge origin review has no historical source binding")
    return {
        "configuration_versions": versions,
        "lifecycle_events": [item for item in view["lifecycle_events"] if item["source"] == source],
        "attempts": [item for item in view["attempts"] if item["receipt"]["source"] == source],
        "attempt_contexts": [item for item in view["attempt_contexts"] if item["source"] == source],
        "batches": [item for item in view["batches"] if item["source"] == source],
        "batch_contexts": [item for item in view["batch_contexts"] if item["source"] == source],
        "current_source": current[0],
    }


def _first_commits(history: dict) -> dict[str, tuple[dict, dict]]:
    contexts = {item["attempt_sequence"]: item for item in history["attempt_contexts"]}
    result = {}
    for attempt in history["attempts"]:
        receipt = attempt["receipt"]
        if receipt["outcome"] == "imported":
            # A new repackaged batch can already be a semantic retry. Earlier
            # rejected attempts may also have this batch ID: neither selects
            # the first receipt that actually committed these envelopes.
            result.setdefault(attempt["batch"]["batch_id"],
                              (attempt, contexts[receipt["sequence"]]))
    if set(result) != {item["batch_id"] for item in history["batches"]}:
        raise BridgeError("bridge batch history lacks a first successful receipt")
    return result


def _phases(request: dict, history: dict) -> tuple[list[str], dict, dict[int, str], str | None]:
    sequences = [item["receipt"]["sequence"] for item in history["attempts"]]
    plan = request["phase_plan"]
    if plan is None:
        return ["whole"], {"whole": "present"}, dict.fromkeys(sequences, "whole"), None
    assignments = {item["attempt_sequence"]: item["segment"] for item in plan["assignments"]}
    if list(assignments) != sequences:
        raise BridgeError("bridge phase plan must cover every retained selected-source attempt")
    return ["before", "during", "after"], plan["segments"], assignments, plan["reason"]


def _measurements(view: dict, request: dict, history: dict, statuses: dict,
                  phases: dict[int, str]) -> tuple[bytes, list[dict], dict]:
    first = _first_commits(history)
    start, end = (parse_timestamp(request["window"][key]) for key in ("start", "end"))
    if len(view["envelopes"]) != len(view["envelope_contexts"]):
        raise BridgeError("bridge envelope context inventory is incomplete")
    retained = [(envelope, context) for envelope, context in zip(view["envelopes"], view["envelope_contexts"])
                if context["source"] == request["source"]]
    retained.sort(key=lambda pair: (first[pair[1]["batch_id"]][0]["receipt"]["sequence"],
                                    pair[1]["batch_id"], pair[1]["line"]))
    chunks, mappings, originals = [], [], set()
    total_bytes = outside = 0
    for envelope, context in retained:
        stamp = parse_timestamp(envelope["event"]["timestamp"])
        tick = envelope["submicrosecond_tick"]
        if not (start, 0) <= (stamp, tick) < (end, 0):
            outside += 1
            continue
        if len(mappings) >= capture.MAX_RECORDS_PER_ARTIFACT:
            raise BridgeError("bridge selected evidence exceeds the measurement count bound")
        attempt, commit_context = first[context["batch_id"]]
        if context["configuration_version"] != commit_context["configuration_version"]:
            raise BridgeError("bridge envelope version differs from its first committing attempt")
        receipt = attempt["receipt"]
        segment = phases[receipt["sequence"]]
        if statuses[segment] != "present":
            raise BridgeError("bridge selected evidence belongs to a declared unmeasured phase")
        measurement = {
            "scope": request["scope"], "source": request["source"], "segment": segment,
            "origin": deepcopy(envelope["origin"]),
            "source_time": envelope["event"]["timestamp"], "submicrosecond_tick": tick,
            "event_type": envelope["upstream"]["event_type"],
            "principal": envelope["event"]["principal"], "asset": envelope["event"]["asset"],
            "logon_type": envelope["logon_type"], "upstream_received_at": envelope["received_at"],
            "local_attempt_at": receipt["recorded_at"],
        }
        line = _json_bytes(measurement)
        total_bytes += len(line)
        if len(line) > capture.MAX_RECORD_BYTES or total_bytes > capture.MAX_ARTIFACT_BYTES:
            raise BridgeError("bridge selected evidence exceeds the measurement byte bound")
        chunks.append(line)
        mappings.append({
            "measurement_line": len(mappings) + 1,
            "measurement_sha256": hashlib.sha256(line).hexdigest(),
            "envelope": envelope, "envelope_sha256": digest_json(envelope),
            "envelope_context": context,
            "first_commit": {key: commit_context[key] for key in
                             ("attempt_sequence", "lifecycle_revision", "configuration_version")},
        })
        origin = envelope["origin"]
        originals.add((request["scope"], origin["namespace"], origin["generation"], origin["native_id"]))
    outcomes = Counter(item["receipt"]["outcome"] for item in history["attempts"])
    accounting = {
        "scope_attempts": len(view["attempts"]), "scope_lifecycle_events": len(view["lifecycle_events"]),
        "retained_source_envelopes": len(retained), "outside_window_envelopes": outside,
        "selected_measurements": len(mappings), "selected_originals": len(originals),
        "attempts_total": len(history["attempts"]),
        "imported_attempts": outcomes["imported"], "rejected_attempts": outcomes["rejected"],
        "failed_attempts": outcomes["failed"],
        "retry_attempts": sum(item["receipt"]["is_retry"] for item in history["attempts"]),
        "committed_batches": len(history["batches"]),
    }
    return b"".join(chunks), mappings, accounting


def _manifest(request: dict, measurements: bytes, count: int, segments: list[str],
              statuses: dict, reason: str | None) -> dict:
    stages = {}
    for name in capture.STAGES:
        stages[name] = {
            "source": "unmeasured-" + name, "selection": "unknown", "captured_at": None,
            "segments": dict.fromkeys(segments, "not_collected"), "artifact": None,
            "reason": "No independently supplied sample; this bridge derives only the Sentinel stage.",
        }
    present = any(value == "present" for value in statuses.values())
    stages["sentinel"] = {
        "source": request["source"], "selection": "bounded_sample",
        "captured_at": request["snapshot_at"] if present else None,
        "segments": statuses, "reason": reason,
        "artifact": {"id": ARTIFACT_ID, "sha256": hashlib.sha256(measurements).hexdigest(),
                     "bytes": len(measurements), "records": count} if present else None,
    }
    return capture.parse_manifest({
        "schema_version": 1, "case_id": request["case_id"], "execution": "synthetic",
        "description": request["description"], "scope": request["scope"],
        "window": request["window"], "origins": request["origins"],
        "segments": segments, "stages": stages,
    })


def _build(database: Path, raw_request: Any) -> tuple[dict[str, bytes], dict]:
    request = parse_request(raw_request)
    _preflight_database(database)
    view = journal.snapshot(database, request["scope"], now=parse_timestamp(request["snapshot_at"]))
    if view["database_schema_version"] != 2:
        raise BridgeError("bridge requires collection schema 2; no automatic upgrade is performed")
    if (view["state_sha256"] != request["expected_state_sha256"]
            or view["evaluation_id"] != request["expected_evaluation_id"]):
        raise BridgeError("bridge synthetic declaration differs from the verified snapshot")
    history = _history(view, request)
    segments, statuses, phases, reason = _phases(request, history)
    measurements, mappings, accounting = _measurements(view, request, history, statuses, phases)
    manifest = _manifest(request, measurements, len(mappings), segments, statuses, reason)
    artifact = manifest["stages"]["sentinel"]["artifact"]
    assessment = capture.assess_capture(manifest, {ARTIFACT_ID: measurements} if artifact is not None else {})
    files = {"manifest.json": _json_bytes(manifest), "measurements.jsonl": measurements,
             "assessment.json": _json_bytes(assessment)}
    inventory = {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                 for name, data in files.items()}
    inventory["measurements.jsonl"]["records"] = len(mappings)
    provenance = {
        "schema_version": 1, "kind": "sentinel-ledger-capture-provenance", "bridge_version": BRIDGE_VERSION,
        "request": request, "request_sha256": digest_json(request),
        "snapshot": {"database_schema_version": 2, "scope": view["scope"],
                     "state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"],
                     "evaluated_at": request["snapshot_at"], "coverage": "unknown",
                     "fingerprint_scope": "entire_selected_scope"},
        "source_history": history, "accounting": accounting, "measurements": mappings, "files": inventory,
        "accounting_scope": "all_retained_selected_source_attempts", "coverage": "unknown",
        "real_capture_executed": False, "lineage_assurance": "operator_asserted",
    }
    encoded = _json_bytes(provenance)
    if len(encoded) > MAX_PROVENANCE_BYTES:
        raise BridgeError("bridge provenance exceeds its byte bound; history is never truncated")
    validate_provenance(encoded, manifest_bytes=files["manifest.json"], measurements=measurements,
                        assessment_bytes=files["assessment.json"])
    files["provenance.json"] = encoded
    summary = {"mode": "offline-ledger-capture", "bridge_version": BRIDGE_VERSION,
               "scope": request["scope"], "source": request["source"],
               "state_sha256": view["state_sha256"], "evaluation_id": view["evaluation_id"],
               "measurements": len(mappings), "retained_attempts": len(history["attempts"]),
               "coverage": "unknown", "real_capture_executed": False}
    return files, summary


def build_bundle(database: Path, request: Any) -> dict[str, bytes]:
    """Verify one database snapshot and return validated, bounded member bytes.

    This never accepts exported JSON as a ledger or determines whether supplied
    data is synthetic. The caller must make the explicit hash-bound declaration
    truthfully. No files or ledger records are written by this function.
    """
    return _build(database, request)[0]


def convert_ledger(database: Path, request: Any, output: Path) -> dict:
    """Derive a verified synthetic sample and publish a NEW completed bundle."""
    if not isinstance(output, Path) or output.exists() or output.is_symlink():
        raise BridgeError("bridge output requires a new bundle directory")
    files, summary = _build(database, request)
    return {**summary, **publish_bundle(output, files)}
