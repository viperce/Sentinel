"""Optional bounded declarations; artifact binding is not execution attestation.

One synthetic LibreNMS assessment only. No imports named by input, file I/O,
ledger access, automatic build observation or alteration of existing identities.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re

from .librenms import (MAX_ATTEMPTS, MAX_BODIES, MAX_BODY_BYTES, MAX_MANIFEST_BYTES,
                      MAX_TOTAL_BODY_BYTES, MAX_TOTAL_ITEMS, DEVICE_FIELDS,
                      FAULT_FIELDS, REQUEST_PROFILE, RecordingError, _contexts,
                      assess_recording, parse_manifest)
from .replay import (_check_json_depth, _finite_float, _reject_json_constant,
                     _unique_json_object)

MAX_DESCRIPTOR_BYTES = 65_536
MAX_ASSESSMENT_BYTES = 134_217_728
MAX_CANONICAL_BYTES = 134_217_728
MAX_MODULES = 64
MAX_MODULE_BYTES = 1_048_576
MAX_TOTAL_MODULE_BYTES = 4_194_304
MAX_DISTRIBUTION_BYTES = 67_108_864
CANONICALIZATION = "sentinel-json-ascii-sorted-v1"
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
BODY_PATH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json\Z")
UTC_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z\Z")

# Explicit inventory layouts, never inferred from a version/commit or directory.
_MODULES_009 = tuple("sentinel/" + name + ".py" for name in (
    "__init__", "__main__", "adapters", "bridge", "bridge_contract", "bundle",
    "bundle_verify", "capture", "capture_cli", "collection", "collection_cli",
    "collection_report", "envelope", "evidence", "health", "journal", "journal_v1",
    "librenms", "librenms_cli", "lifecycle", "migration", "replay", "report"))
MODULE_PROFILES = {
    "sentinel-python-modules-0.0.9-v1": _MODULES_009,
    "sentinel-python-modules-0.0.10-v1": tuple(sorted(_MODULES_009 + (
        "sentinel/execution_provenance.py", "sentinel/execution_provenance_cli.py"))),
}
CONTRACT = {
    "assessment_schema": "sentinel.librenms.assessment", "assessment_schema_version": 1,
    "recording_schema": "sentinel.librenms.recording", "recording_schema_version": 1,
    "request_profile": REQUEST_PROFILE,
    "device_timestamp_profile": "librenms-device-iso-v1",
    "fault_timestamp_profile": "librenms-fault-naive-utc-v1",
    "canonicalization": CANONICALIZATION,
}
ASSURANCE = {key: False for key in (
    "source_authenticated", "synthetic_origin_verified", "execution_attested",
    "historical_ingestion_attributed", "ledger_reverified")}
COVERAGE = {"population": "unknown", "transitions": "unknown", "cross_endpoint_snapshot": False}
COUNT_LIMITS = {"attempt_entries": MAX_ATTEMPTS, "unique_attempts": MAX_ATTEMPTS,
                "replays": MAX_ATTEMPTS, "accepted": MAX_ATTEMPTS, "failed": MAX_ATTEMPTS,
                "rejected": MAX_ATTEMPTS, "observations": MAX_TOTAL_ITEMS,
                "bodies": MAX_BODIES, "body_bytes": MAX_TOTAL_BODY_BYTES}
SUBJECT_KEYS = {"kind", "assessment", "manifest", "bodies", "scope", "source_instance",
                "recording_canonical_sha256", "accounting"}
ASSESSMENT_KEYS = {"schema", "schema_version", "execution", "manifest_file_sha256", "manifest",
                   "upstream_authenticated", "synthetic_origin_verified", "coverage",
                   "incident_actions", "counts", "receipts", "observations"}
RECEIPT_KEYS = {"entry", "sequence", "attempt_id", "attempt", "context", "status", "code",
               "request_completed", "replay_of_entry", "retry_root", "first_successful_attempt",
               "observation_ids"}
OBSERVATION_KEYS = {"observation_id", "entity_id", "entity", "kind", "attempt_id", "attempt_sequence",
                    "configuration_version", "configuration_sha256", "lifecycle_revision",
                    "visibility_profile", "capture", "raw_reference", "canonical_item_sha256",
                    "fields", "values", "times"}


class ProvenanceError(ValueError):
    """A fixed error code without evidence values, paths or decoder diagnostics."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise ProvenanceError(code)


def _keys(value: object, keys: set[str], code: str = "provenance_schema_invalid") -> None:
    _require(type(value) is dict and set(value) == keys, code)


def _integer(value: object, minimum: int, maximum: int, code: str = "provenance_schema_invalid") -> None:
    _require(type(value) is int and minimum <= value <= maximum, code)


def _text(value: object, pattern=TOKEN, code: str = "provenance_schema_invalid") -> None:
    _require(type(value) is str and pattern.fullmatch(value) is not None, code)


def _json(raw: bytes, maximum: int, code: str) -> object:
    _require(type(raw) is bytes and len(raw) <= maximum, code)
    try:
        text = raw.decode("utf-8")
        _check_json_depth(text)
        return json.loads(text, object_pairs_hook=_unique_json_object,
                          parse_float=_finite_float, parse_constant=_reject_json_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProvenanceError(code) from exc


def file_reference(raw: bytes) -> dict:
    """Measure bytes only; this helper makes no schema or authenticity claim."""
    _require(type(raw) is bytes, "reference_input_invalid")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical_reference(value: object) -> dict:
    """Hash complete bounded canonical JSON without joining the whole encoding.

    JSON booleans, integers and floats keep distinct encodings. Only JSON-shaped
    values are admitted; tuples, non-string keys and non-finite numbers refuse.
    The public helper does not validate an application schema.
    """
    def shape(item, depth=0):
        _require(depth <= 64, "canonical_depth_limit")
        if type(item) is dict:
            _require(all(type(key) is str for key in item), "canonical_type_invalid")
            for child in item.values():
                shape(child, depth + 1)
        elif type(item) is list:
            for child in item:
                shape(child, depth + 1)
        else:
            _require(item is None or type(item) in (str, int, float, bool), "canonical_type_invalid")
    try:
        shape(value)
        encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=True, allow_nan=False,
                                   separators=(",", ":"))
        digest, size = hashlib.sha256(), 0
        for text in encoder.iterencode(value):
            chunk = text.encode("ascii")
            size += len(chunk)
            _require(size <= MAX_CANONICAL_BYTES, "canonical_bytes_limit")
            digest.update(chunk)
        return {"bytes": size, "sha256": digest.hexdigest()}
    except ProvenanceError:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError) as exc:
        raise ProvenanceError("canonical_input_invalid") from exc


def _same(left: object, right: object) -> bool:
    return canonical_reference(left) == canonical_reference(right)


def _reference(value: object, maximum: int, *, path: bool = False) -> None:
    _keys(value, {"bytes", "sha256", "path"} if path else {"bytes", "sha256"})
    _integer(value["bytes"], 0, maximum, "reference_size_invalid")
    _text(value["sha256"], SHA256, "reference_digest_invalid")
    if path:
        _text(value["path"], BODY_PATH, "reference_path_invalid")


def _counts(value: object) -> None:
    _keys(value, set(COUNT_LIMITS), "accounting_schema_invalid")
    for name, maximum in COUNT_LIMITS.items():
        _integer(value[name], 0, maximum, "accounting_value_invalid")
    _require(value["accepted"] + value["failed"] + value["rejected"] == value["unique_attempts"]
             and value["unique_attempts"] + value["replays"] == value["attempt_entries"],
             "accounting_inconsistent")


def _subject(value: object) -> None:
    _keys(value, SUBJECT_KEYS)
    _require(value["kind"] == "librenms_assessment", "subject_unsupported")
    _reference(value["assessment"], MAX_ASSESSMENT_BYTES)
    _reference(value["manifest"], MAX_MANIFEST_BYTES)
    _text(value["scope"])
    _text(value["source_instance"])
    _text(value["recording_canonical_sha256"], SHA256)
    _counts(value["accounting"])
    entries = value["bodies"]
    _require(type(entries) is list and len(entries) <= MAX_BODIES, "body_inventory_invalid")
    for item in entries:
        _reference(item, MAX_BODY_BYTES, path=True)
    paths = [item["path"] for item in entries]
    _require(paths == sorted(set(paths)), "body_inventory_invalid")
    _require(sum(item["bytes"] for item in entries) <= MAX_TOTAL_BODY_BYTES,
             "body_inventory_limit")


def _build(value: object) -> None:
    _require(type(value) is dict, "build_schema_invalid")
    if value.get("status") == "unknown":
        _keys(value, {"status"}, "build_schema_invalid")
        return
    _keys(value, {"status", "evidence_kind", "inventory", "inventory_sha256", "package_version",
                  "git_commit", "git_dirty", "distribution", "environment"}, "build_schema_invalid")
    _require(value["status"] == "declared" and value["evidence_kind"] == "declared-module-files",
             "build_evidence_unsupported")
    inventory = value["inventory"]
    _keys(inventory, {"schema", "schema_version", "profile", "origin", "modules"}, "inventory_schema_invalid")
    _require(inventory["schema"] == "sentinel.python-module-inventory" and
             type(inventory["schema_version"]) is int and inventory["schema_version"] == 1,
             "inventory_schema_unsupported")
    _require(type(inventory["profile"]) is str and inventory["profile"] in MODULE_PROFILES
             and inventory["origin"] == "source-files", "inventory_profile_unsupported")
    modules = inventory["modules"]
    _require(type(modules) is list and len(modules) <= MAX_MODULES, "inventory_count_invalid")
    for item in modules:
        _keys(item, {"path", "bytes", "sha256"}, "inventory_schema_invalid")
        _text(item["sha256"], SHA256, "inventory_digest_invalid")
        _integer(item["bytes"], 0, MAX_MODULE_BYTES, "module_bytes_limit")
        _require(type(item["path"]) is str, "inventory_path_invalid")
    _require(tuple(item["path"] for item in modules) == MODULE_PROFILES[inventory["profile"]],
             "inventory_paths_invalid")
    _require(sum(item["bytes"] for item in modules) <= MAX_TOTAL_MODULE_BYTES, "module_total_bytes_limit")
    _text(value["inventory_sha256"], SHA256)
    _require(value["inventory_sha256"] == canonical_reference(inventory)["sha256"], "inventory_digest_mismatch")
    if value["package_version"] is not None:
        _text(value["package_version"], LABEL)
    if value["git_commit"] is not None:
        _text(value["git_commit"], re.compile(r"[0-9a-f]{40}\Z"))
    _require(value["git_dirty"] is None or type(value["git_dirty"]) is bool, "build_schema_invalid")
    distribution = value["distribution"]
    if distribution is not None:
        _keys(distribution, {"kind", "bytes", "sha256"}, "distribution_schema_invalid")
        _require(distribution["kind"] == "wheel", "distribution_kind_unsupported")
        _integer(distribution["bytes"], 1, MAX_DISTRIBUTION_BYTES, "distribution_bytes_limit")
        _text(distribution["sha256"], SHA256)
    _keys(value["environment"], {"implementation", "python_version", "platform"}, "environment_schema_invalid")
    for label in value["environment"].values():
        if label is not None:
            _text(label, LABEL, "environment_label_invalid")


def parse_descriptor(raw: bytes) -> dict:
    """Validate a supplied declaration. No artifact is inferred or loaded."""
    value = _json(raw, MAX_DESCRIPTOR_BYTES, "descriptor_json_invalid")
    _keys(value, {"schema", "schema_version", "execution", "provenance", "observation",
                  "contract", "build", "subject", "assurance"})
    _require(value["schema"] == "sentinel.execution-provenance" and
             type(value["schema_version"]) is int and value["schema_version"] == 1,
             "provenance_schema_unsupported")
    _require(value["execution"] == "synthetic", "execution_unsupported")
    _keys(value["provenance"], {"fixture_author", "declaration", "contains_real_data"})
    _text(value["provenance"]["fixture_author"])
    _require(value["provenance"]["declaration"] == "entirely_synthetic" and
             value["provenance"]["contains_real_data"] is False, "synthetic_declaration_required")
    observation = value["observation"]
    _keys(observation, {"execution_id", "stage", "kind", "observer", "recorded_at"})
    _text(observation["execution_id"])
    _text(observation["observer"])
    _require(observation["stage"] == "librenms_assessment" and
             observation["kind"] == "retrospective_assertion", "observation_kind_unsupported")
    if observation["recorded_at"] is not None:
        _text(observation["recorded_at"], UTC_TIME, "observation_time_invalid")
        try:
            date = datetime.fromisoformat(observation["recorded_at"].replace("Z", "+00:00"))
            _require(date >= datetime(1970, 1, 1, tzinfo=timezone.utc), "observation_time_invalid")
        except ValueError as exc:
            raise ProvenanceError("observation_time_invalid") from exc
    _require(_same(value["contract"], CONTRACT), "contract_unsupported")
    _require(_same(value["assurance"], ASSURANCE), "assurance_unsupported")
    _build(value["build"])
    _subject(value["subject"])
    return value


def _inputs(raw_manifest: bytes, bodies: dict[str, bytes]) -> tuple[dict, list]:
    try:
        manifest = parse_manifest(raw_manifest)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ProvenanceError("recording_manifest_invalid") from exc
    _require(type(raw_manifest) is bytes, "recording_manifest_invalid")
    _require(type(bodies) is dict and all(type(key) is str and type(raw) is bytes
                                        for key, raw in bodies.items()), "body_inventory_invalid")
    declared = {}
    for attempt in manifest["attempts"]:
        item = attempt["body"]
        if item is not None:
            if item["path"] in declared:
                _require(_same(item, declared[item["path"]]), "body_inventory_conflict")
            declared[item["path"]] = item
    _require(len(declared) <= MAX_BODIES and set(bodies) == set(declared), "body_inventory_invalid")
    _require(sum(map(len, bodies.values())) <= MAX_TOTAL_BODY_BYTES, "body_inventory_limit")
    for path, raw in bodies.items():
        _require(len(raw) <= MAX_BODY_BYTES, "body_bytes_limit")
        _require(_same({"path": path, **file_reference(raw)}, declared[path]), "body_digest_mismatch")
    return manifest, [declared[path] for path in sorted(declared)]


def _scalar_bounds(value: object) -> None:
    """Assessment schema-1 contains no long/free-form source payload strings."""
    if type(value) is dict:
        _require(len(value) <= 64 and all(len(key) <= 128 for key in value), "assessment_scalar_limit")
        for child in value.values():
            _scalar_bounds(child)
    elif type(value) is list:
        _require(len(value) <= MAX_TOTAL_ITEMS, "assessment_array_limit")
        for child in value:
            _scalar_bounds(child)
    elif type(value) is str:
        _require(len(value) <= 1024, "assessment_scalar_limit")


def _identity(value: object, prefix: str) -> None:
    _text(value, re.compile(prefix + r"[0-9a-f]{64}\Z"), "assessment_identity_invalid")


def _entity(value: object) -> None:
    _keys(value, {"scope", "source_instance", "generation", "kind", "native_id"}, "assessment_shape_invalid")
    for key in ("scope", "source_instance", "generation"):
        _text(value[key])
    _require(value["kind"] in ("device", "fault"), "assessment_shape_invalid")
    _text(value["native_id"], re.compile(r"[1-9][0-9]{0,18}\Z"), "assessment_shape_invalid")


def _observation_shape(item: object, attempts: dict, manifest: dict, contexts: dict) -> None:
    _require(type(item) is dict and item.get("kind") in ("device", "fault"), "assessment_shape_invalid")
    fault = item["kind"] == "fault"
    _keys(item, OBSERVATION_KEYS | ({"device_reference", "claim"} if fault else {"poll_freshness"}),
          "assessment_shape_invalid")
    _identity(item["observation_id"], "lnobs-")
    _identity(item["entity_id"], "lnentity-")
    _entity(item["entity"])
    _text(item["attempt_id"])
    _require(item["attempt_id"] in attempts, "assessment_context_mismatch")
    attempt = attempts[item["attempt_id"]]
    config = manifest["configurations"][attempt["configuration_version"] - 1]
    context = contexts[attempt["sequence"]]
    expected = {"attempt_sequence": attempt["sequence"], "configuration_version": config["version"],
                "configuration_sha256": context["configuration_sha256"],
                "lifecycle_revision": attempt["lifecycle_revision"],
                "visibility_profile": config["visibility_profile"]}
    _require(_same({key: item[key] for key in expected}, expected), "assessment_context_mismatch")
    _require(_same({key: item["entity"][key] for key in ("scope", "source_instance", "generation", "kind")},
                  {"scope": manifest["scope"], "source_instance": manifest["source_instance"],
                   "generation": config["generation"], "kind": item["kind"]}), "assessment_context_mismatch")
    _keys(item["capture"], {"started_at", "finished_at", "started_at_utc", "finished_at_utc"}, "assessment_shape_invalid")
    for key in ("started_at", "finished_at"):
        _require(item["capture"][key] == attempt[key], "assessment_context_mismatch")
        _text(item["capture"][key + "_utc"], UTC_TIME, "assessment_shape_invalid")
    raw_ref = item["raw_reference"]
    _keys(raw_ref, {"path", "bytes", "sha256", "json_pointer"}, "assessment_shape_invalid")
    _require(attempt["body"] is not None and _same({key: raw_ref[key] for key in ("path", "bytes", "sha256")},
                                                  attempt["body"]), "assessment_reference_mismatch")
    _text(raw_ref["json_pointer"], re.compile(r"/(?:devices|alerts)/(?:0|[1-9][0-9]{0,2})\Z"), "assessment_shape_invalid")
    _text(item["canonical_item_sha256"], SHA256)
    required = FAULT_FIELDS if fault else DEVICE_FIELDS
    _require(type(item["fields"]) is dict, "assessment_shape_invalid")
    has_first = fault and "first_seen" in item["fields"]
    _keys(item["fields"], required | ({"first_seen"} if has_first else set()), "assessment_shape_invalid")
    values = ({"id", "device_id", "rule_id", "entity_id", "state", "open", "alerted", "entity_type", "entity_key"}
              if fault else {"device_id", "hostname", "status", "ignore", "disabled"})
    _keys(item["values"], values, "assessment_shape_invalid")
    for data in (item["fields"], item["values"]):
        _require(all(value is None or type(value) in (str, int, float, bool) for value in data.values()),
                 "assessment_shape_invalid")
    dates = ({"timestamp", "last_seen"} | ({"first_seen"} if has_first else set()) if fault else
             {"last_polled", "last_discovered", "last_ping", "last_poll_attempted"})
    _keys(item["times"], dates, "assessment_shape_invalid")
    for name, stamp in item["times"].items():
        _keys(stamp, {"raw", "utc", "profile", "time_basis"}, "assessment_shape_invalid")
        _require(_same(stamp["raw"], item["fields"][name]), "assessment_context_mismatch")
        _require(stamp["profile"] == (CONTRACT["fault_timestamp_profile"] if fault else CONTRACT["device_timestamp_profile"]),
                 "assessment_shape_invalid")
        if stamp["utc"] is not None:
            _text(stamp["utc"], UTC_TIME, "assessment_shape_invalid")
        _require(stamp["time_basis"] is None or type(stamp["time_basis"]) is str, "assessment_shape_invalid")
    if fault:
        reference = item["device_reference"]
        _keys(reference, {"entity_id", "entity", "resolution", "cross_endpoint_snapshot"}, "assessment_shape_invalid")
        _identity(reference["entity_id"], "lnentity-")
        _entity(reference["entity"])
        _require(reference["resolution"] == "unknown" and reference["cross_endpoint_snapshot"] is False,
                 "assessment_assurance_unsupported")
        _keys(item["claim"], {"state", "upstream_clear", "physical_recovery"}, "assessment_shape_invalid")
        _require(item["claim"]["state"] in ("clear", "active", "acknowledged", "worse", "better", "changed")
                 and type(item["claim"]["upstream_clear"]) is bool and item["claim"]["physical_recovery"] == "unknown",
                 "assessment_assurance_unsupported")
    else:
        freshness = item["poll_freshness"]
        _keys(freshness, {"state", "age_microseconds", "reason", "threshold_seconds"}, "assessment_shape_invalid")
        _require(freshness["state"] in ("unknown", "current", "stale") and
                 freshness["reason"] in ("missing_poll", "future_poll", "current_poll", "old_poll"), "assessment_shape_invalid")
        _integer(freshness["threshold_seconds"], 1, 604800)
        if freshness["age_microseconds"] is not None:
            _integer(freshness["age_microseconds"], 0, 2**63 - 1)


def _assessment(raw: bytes, manifest: dict, raw_manifest: bytes, bodies: list) -> tuple[dict, dict]:
    value = _json(raw, MAX_ASSESSMENT_BYTES, "assessment_json_invalid")
    _keys(value, ASSESSMENT_KEYS, "assessment_shape_invalid")
    _scalar_bounds(value)
    _require(value["schema"] == "sentinel.librenms.assessment" and
             type(value["schema_version"]) is int and value["schema_version"] == 1 and
             value["execution"] == "synthetic", "assessment_schema_unsupported")
    _require(value["upstream_authenticated"] is False and value["synthetic_origin_verified"] is False
             and _same(value["coverage"], COVERAGE) and type(value["incident_actions"]) is list
             and not value["incident_actions"], "assessment_assurance_unsupported")
    _require(value["manifest_file_sha256"] == file_reference(raw_manifest)["sha256"]
             and _same(value["manifest"], manifest), "assessment_manifest_mismatch")
    _counts(value["counts"])
    _require(type(value["receipts"]) is list and len(value["receipts"]) == len(manifest["attempts"])
             and type(value["observations"]) is list, "assessment_accounting_mismatch")
    contexts, seen, roots, observations, totals, attempts = _contexts(manifest), {}, {}, [], {key: 0 for key in ("accepted", "failed", "rejected")}, {}
    for index, (receipt, attempt) in enumerate(zip(value["receipts"], manifest["attempts"]), 1):
        _keys(receipt, RECEIPT_KEYS, "assessment_shape_invalid")
        _require(_same(receipt["attempt"], attempt) and _same(receipt["entry"], index)
                 and _same(receipt["sequence"], attempt["sequence"]) and receipt["attempt_id"] == attempt["attempt_id"]
                 and _same(receipt["context"], contexts[attempt["sequence"]]), "assessment_context_mismatch")
        identity = attempt["attempt_id"]
        if identity in seen:
            replay = {**seen[identity], "entry": index, "replay_of_entry": seen[identity]["entry"], "observation_ids": []}
            _require(_same(receipt, replay), "assessment_replay_mismatch")
            continue
        _require(type(receipt["status"]) is str and receipt["status"] in totals
                 and receipt["replay_of_entry"] is None,
                 "assessment_shape_invalid")
        if receipt["code"] is not None:
            _text(receipt["code"])
        completed = {"complete": True, "failed": False, "partial": False, "unknown": None}[attempt["transport_status"]]
        _require(_same(receipt["request_completed"], completed), "assessment_context_mismatch")
        root = seen[attempt["retry_of"]]["retry_root"] if attempt["retry_of"] else identity
        first = roots.get(root)
        if first is None and receipt["status"] == "accepted":
            first = identity
            roots[root] = first
        _require(receipt["retry_root"] == root and receipt["first_successful_attempt"] == first,
                 "assessment_retry_mismatch")
        _require(type(receipt["observation_ids"]) is list and len(receipt["observation_ids"]) <= 1000,
                 "assessment_shape_invalid")
        for identifier in receipt["observation_ids"]:
            _identity(identifier, "lnobs-")
        _require(receipt["status"] == "accepted" or not receipt["observation_ids"], "assessment_accounting_mismatch")
        observations.extend(receipt["observation_ids"])
        totals[receipt["status"]] += 1
        seen[identity], attempts[identity] = receipt, attempt
    _require(len(observations) == len(set(observations)), "assessment_identity_conflict")
    for item in value["observations"]:
        _observation_shape(item, attempts, manifest, contexts)
    _require(observations == [item["observation_id"] for item in value["observations"]], "assessment_accounting_mismatch")
    expected = {"attempt_entries": len(manifest["attempts"]), "unique_attempts": len(seen),
                "replays": len(manifest["attempts"]) - len(seen), **totals,
                "observations": len(value["observations"]), "bodies": len(bodies),
                "body_bytes": sum(item["bytes"] for item in bodies)}
    _require(_same(value["counts"], expected), "assessment_accounting_mismatch")
    return value, canonical_reference(value)


def validate_provenance(raw_descriptor: bytes | None, raw_assessment: bytes, raw_manifest: bytes,
                        bodies: dict[str, bytes], *, reassess: bool = False,
                        module_files: dict[str, bytes] | None = None) -> dict:
    """Bind exact local artifacts; optionally reproduce their current assessment.

    Declared producer files never become evidence of currently executed code or
    an earlier ingestion. Absence is explicit unknown, not an implicit capture.
    """
    _require(type(reassess) is bool, "reassessment_option_invalid")
    descriptor = None if raw_descriptor is None else parse_descriptor(raw_descriptor)
    manifest, inventory = _inputs(raw_manifest, bodies)
    assessment, canonical = _assessment(raw_assessment, manifest, raw_manifest, inventory)
    subject = {"kind": "librenms_assessment", "assessment": file_reference(raw_assessment),
               "manifest": file_reference(raw_manifest), "bodies": inventory,
               "scope": manifest["scope"], "source_instance": manifest["source_instance"],
               "recording_canonical_sha256": canonical_reference(manifest)["sha256"],
               "accounting": assessment["counts"]}
    build = {"status": "unknown"} if descriptor is None else descriptor["build"]
    if descriptor is not None:
        _require(_same(descriptor["subject"], subject), "subject_binding_mismatch")
    module_evidence = "not_declared" if build["status"] == "unknown" else "declared_only"
    if module_files is not None:
        _require(build["status"] == "declared" and type(module_files) is dict
                 and all(type(key) is str and type(raw) is bytes for key, raw in module_files.items()),
                 "module_files_invalid")
        declarations = {item["path"]: item for item in build["inventory"]["modules"]}
        _require(set(module_files) == set(declarations), "module_files_inventory_mismatch")
        _require(sum(map(len, module_files.values())) <= MAX_TOTAL_MODULE_BYTES, "module_total_bytes_limit")
        for path, raw in module_files.items():
            _require(len(raw) <= MAX_MODULE_BYTES, "module_bytes_limit")
            _require(_same({"path": path, **file_reference(raw)}, declarations[path]), "module_file_mismatch")
        module_evidence = "supplied_files_match"
    if reassess:
        try:
            reproduced = assess_recording(raw_manifest, bodies)
        except RecordingError as exc:
            raise ProvenanceError("reassessment_input_rejected") from exc
        _require(canonical_reference(reproduced) == canonical, "reassessment_mismatch")
    return deepcopy({"schema": "sentinel.execution-provenance.validation", "schema_version": 1,
        "descriptor_status": "absent" if descriptor is None else "validated",
        "descriptor_file": None if descriptor is None else file_reference(raw_descriptor),
        "subject": subject, "assessment_canonical": canonical,
        "validation": {"artifact_binding": "measured" if descriptor is None else "matched",
                       "assessment_semantics": "reproduced_by_current_verifier" if reassess else "not_reassessed",
                       "module_inventory": module_evidence},
        "producer_build": build,
        "current_verifier": {"operation": "librenms_reassessment" if reassess else "artifact_inspection",
                             "build": {"status": "unknown"}, "automatic_build_capture": False},
        "historical_ingestion_build": {"status": "unknown"}, "assurance": ASSURANCE,
        "coverage": COVERAGE, "incident_actions": []})
