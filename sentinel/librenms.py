"""Bounded synthetic LibreNMS recordings; no collector, journal or incident writes.

Schema 1 checks author assertions and byte consistency. It authenticates neither
the upstream system nor the asserted synthetic origin. Source bodies stay exact.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import unicodedata

from .replay import strict_json_loads

MAX_MANIFEST_BYTES = 65_536
MAX_BODY_BYTES = 1_048_576
MAX_TOTAL_BODY_BYTES = 4_194_304
MAX_BODIES = 4
MAX_ITEMS = 1_000
MAX_TOTAL_ITEMS = 4_000
MAX_ITEM_BYTES = 65_536
MAX_ATTEMPTS = 64
MAX_CONFIGURATIONS = 16
MAX_LIFECYCLE = 32
MAX_NATIVE_ID = 9_223_372_036_854_775_807
UPSTREAM = {"release": "26.11.0", "commit": "49d74d08e636521ceeb4d78b672ddec2a5ea8fdb", "api_version": "v0"}
REQUEST_PROFILE = "librenms-26.11.0-devices-faults-v1"
REQUESTS = {
    "devices": {"method": "GET", "path": "/api/v0/devices", "query": {"type": "all", "order": "device_id asc"}},
    "faults": {"method": "GET", "path": "/api/v0/faults", "query": {"state": "0,1,2,3,4,5", "order": "id asc"}},
}
ARRAYS = {"devices": "devices", "faults": "alerts"}
STATE_LABELS = ("clear", "active", "acknowledged", "worse", "better", "changed")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
BODY_PATH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
NATIVE_ID = re.compile(r"[1-9][0-9]{0,18}\Z")
ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})\Z")
NAIVE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?\Z")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
SECRET_KEYS = frozenset({"community", "authpass", "cryptopass", "password", "passwd", "token", "accesstoken", "authorization", "xauthtoken", "cookie", "setcookie", "apikey", "secret", "privatekey", "clientsecret"})
ROOT_KEYS = {"schema", "schema_version", "execution", "provenance", "upstream", "scope", "source_instance", "configurations", "lifecycle", "attempts"}
CONFIG_KEYS = {"version", "generation", "visibility_profile", "request_profile", "fault_time_basis", "freshness_policy"}
ATTEMPT_KEYS = {"sequence", "attempt_id", "configuration_version", "lifecycle_revision", "endpoint", "request", "started_at", "finished_at", "transport_status", "completion_provenance", "http_status", "failure_code", "retry_of", "body"}
DEVICE_FIELDS = {"device_id", "hostname", "status", "ignore", "disabled", "last_polled", "last_discovered", "last_ping", "last_poll_attempted"}
FAULT_FIELDS = {"id", "device_id", "rule_id", "entity_type", "entity_id", "entity_key", "state", "open", "alerted", "timestamp", "last_seen"}


class RecordingError(ValueError):
    """A fixed, payload-free error code; callers must not print decoder errors."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise RecordingError(code)


def _keys(value: object, keys: set[str], code: str = "manifest_schema_invalid") -> None:
    _require(type(value) is dict and set(value) == keys, code)


def _integer(value: object, minimum: int, maximum: int, code: str = "manifest_schema_invalid") -> int:
    _require(type(value) is int and minimum <= value <= maximum, code)
    return value


def _token(value: object) -> str:
    _require(type(value) is str and TOKEN.fullmatch(value) is not None, "manifest_schema_invalid")
    return value


def _text(value: object, maximum: int, code: str) -> str:
    _require(type(value) is str and 0 < len(value) <= maximum and value == value.strip(), code)
    _require(not any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in value), code)
    return value


def _canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _utc(value: datetime) -> str:
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _iso(value: object) -> datetime:
    _require(type(value) is str and ISO.fullmatch(value) is not None, "timestamp_unsupported")
    _require(not value.endswith("-00:00"), "timestamp_unsupported")
    if not value.endswith("Z"):
        hours, minutes = int(value[-5:-3]), int(value[-2:])
        _require(minutes < 60 and (hours < 14 or hours == 14 and minutes == 0), "timestamp_unsupported")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise RecordingError("timestamp_unsupported") from exc
    _require(result >= EPOCH, "timestamp_unsupported")
    return result


def _source_time(value: object, *, fault: bool, basis: str | None) -> dict:
    profile = "librenms-fault-naive-utc-v1" if fault else "librenms-device-iso-v1"
    result = {"raw": value, "utc": None, "profile": profile,
              "time_basis": basis if fault else "embedded_offset"}
    if value is None:
        return result
    if fault:
        _require(basis == "UTC", "fault_time_basis_unknown")
        _require(type(value) is str and NAIVE.fullmatch(value) is not None, "timestamp_unsupported")
        result["utc"] = _utc(_iso(value.replace(" ", "T") + "Z"))
    else:
        result["utc"] = _utc(_iso(value))
    return result


def _native(value: object) -> str:
    if type(value) is int:
        _require(1 <= value <= MAX_NATIVE_ID, "native_id_invalid")
        return str(value)
    _require(type(value) is str and NATIVE_ID.fullmatch(value) is not None, "native_id_invalid")
    _require(int(value) <= MAX_NATIVE_ID, "native_id_invalid")
    return value


def _flag(value: object, maximum: int, *, strings: bool) -> int:
    if strings and type(value) is str and re.fullmatch(r"[0-5]", value):
        value = int(value)
    return _integer(value, 0, maximum, "body_field_invalid")


def _sensitive(value: object) -> None:
    """Inspect parsed bounded data without copying or echoing arbitrary values."""
    pending = [value]
    while pending:
        current = pending.pop()
        if type(current) is dict:
            for key, item in current.items():
                normalized = key.lower().replace("-", "").replace("_", "")
                _require(normalized not in SECRET_KEYS or item is None, "sensitive_data_forbidden")
                pending.append(item)
        elif type(current) is list:
            pending.extend(current)


def _unique_attempts(manifest: dict) -> list[dict]:
    seen = set()
    result = []
    for attempt in manifest["attempts"]:
        if attempt["attempt_id"] not in seen:
            seen.add(attempt["attempt_id"])
            result.append(attempt)
    return result


def _body_declarations(manifest: dict) -> dict[str, dict]:
    result = {}
    for attempt in manifest["attempts"]:
        body = attempt["body"]
        if body is not None:
            _require(body["path"] not in result or result[body["path"]] == body, "body_reference_conflict")
            result[body["path"]] = body
    _require(len(result) <= MAX_BODIES, "body_count_limit")
    _require(sum(b["bytes"] for b in result.values()) <= MAX_TOTAL_BODY_BYTES, "total_body_bytes_limit")
    return result


def _contexts(manifest: dict) -> dict[int, dict]:
    unique = _unique_attempts(manifest)
    operations = manifest["lifecycle"]
    state, version, barrier = None, 0, 0
    for position, op in enumerate(operations, 1):
        _keys(op, {"revision", "operation", "after_sequence", "configuration_version"})
        _require(_integer(op["revision"], 1, MAX_LIFECYCLE) == position, "lifecycle_invalid")
        after = _integer(op["after_sequence"], 0, len(unique), "lifecycle_invalid")
        _require(after >= barrier, "lifecycle_invalid")
        barrier = after
        if position == 1:
            _require(op["operation"] == "register" and after == 0, "lifecycle_invalid")
            state, version = "active", 1
        elif op["operation"] == "configure":
            _require(state == "active", "lifecycle_invalid")
            version += 1
        elif op["operation"] == "retire":
            _require(state == "active", "lifecycle_invalid")
            state = "retired"
        elif op["operation"] == "reactivate":
            _require(state == "retired", "lifecycle_invalid")
            state = "active"
        else:
            raise RecordingError("lifecycle_invalid")
        _require(_integer(op["configuration_version"], 1, MAX_CONFIGURATIONS) == version, "lifecycle_invalid")
    _require(version == len(manifest["configurations"]), "lifecycle_invalid")
    result = {}
    index, state = 0, "active"
    for attempt in unique:
        while index < len(operations) and operations[index]["after_sequence"] < attempt["sequence"]:
            op = operations[index]
            if op["operation"] in {"register", "reactivate"}:
                state = "active"
            elif op["operation"] == "retire":
                state = "retired"
            index += 1
        op = operations[index - 1]
        _require(attempt["lifecycle_revision"] == op["revision"] and
                 attempt["configuration_version"] == op["configuration_version"], "attempt_context_conflict")
        config = manifest["configurations"][op["configuration_version"] - 1]
        result[attempt["sequence"]] = {"configuration_version": config["version"],
            "configuration_sha256": _digest(config), "lifecycle_revision": op["revision"],
            "state": state, "visibility_profile": config["visibility_profile"], "generation": config["generation"]}
    return result


def parse_manifest(raw_manifest: bytes) -> dict:
    """Validate exact versioned context before reading any referenced body."""
    _require(type(raw_manifest) is bytes, "manifest_bytes_required")
    _require(len(raw_manifest) <= MAX_MANIFEST_BYTES, "manifest_bytes_limit")
    try:
        manifest = strict_json_loads(raw_manifest, max_bytes=MAX_MANIFEST_BYTES)
    except ValueError as exc:
        raise RecordingError("manifest_json_invalid") from exc
    _keys(manifest, ROOT_KEYS)
    _require(manifest["schema"] == "sentinel.librenms.recording" and
             type(manifest["schema_version"]) is int and manifest["schema_version"] == 1,
             "manifest_schema_unsupported")
    _keys(manifest["provenance"], {"fixture_author", "declaration", "contains_real_data"})
    _token(manifest["provenance"]["fixture_author"])
    _require(manifest["execution"] == "synthetic" and
             manifest["provenance"]["declaration"] == "entirely_synthetic" and
             manifest["provenance"]["contains_real_data"] is False, "synthetic_provenance_required")
    _keys(manifest["upstream"], set(UPSTREAM))
    _require(manifest["upstream"] == UPSTREAM, "upstream_profile_unsupported")
    _token(manifest["scope"])
    _token(manifest["source_instance"])
    configs = manifest["configurations"]
    _require(type(configs) is list and 1 <= len(configs) <= MAX_CONFIGURATIONS, "configuration_limit")
    for version, config in enumerate(configs, 1):
        _keys(config, CONFIG_KEYS)
        _require(_integer(config["version"], 1, MAX_CONFIGURATIONS) == version, "configuration_invalid")
        _token(config["generation"])
        _token(config["visibility_profile"])
        _require(config["request_profile"] == REQUEST_PROFILE, "request_profile_unsupported")
        _require(config["fault_time_basis"] is None or config["fault_time_basis"] == "UTC", "fault_time_basis_unsupported")
        policy = config["freshness_policy"]
        _keys(policy, {"profile", "max_poll_age_seconds"})
        _require(policy["profile"] == "poll-age-v1", "freshness_profile_unsupported")
        _integer(policy["max_poll_age_seconds"], 1, 604800)
    _require(type(manifest["lifecycle"]) is list and 1 <= len(manifest["lifecycle"]) <= MAX_LIFECYCLE, "lifecycle_limit")
    entries = manifest["attempts"]
    _require(type(entries) is list and len(entries) <= MAX_ATTEMPTS, "attempt_limit")
    seen = {}
    for attempt in entries:
        _keys(attempt, ATTEMPT_KEYS)
        identity = _token(attempt["attempt_id"])
        _integer(attempt["sequence"], 1, MAX_ATTEMPTS)
        _integer(attempt["configuration_version"], 1, len(configs))
        _integer(attempt["lifecycle_revision"], 1, len(manifest["lifecycle"]))
        _require(type(attempt["endpoint"]) is str and attempt["endpoint"] in ARRAYS, "endpoint_unsupported")
        request = attempt["request"]
        _keys(request, {"method", "path", "query"})
        _require(type(request["method"]) is str and re.fullmatch(r"[A-Z]{1,12}", request["method"]) is not None, "request_shape_invalid")
        _require(type(request["path"]) is str and re.fullmatch(r"/api/v0/[a-z_]{1,32}", request["path"]) is not None, "request_shape_invalid")
        query = request["query"]
        _require(type(query) is dict and len(query) <= 12 and
                 set(query) <= {"type", "order", "state", "severity", "rule", "rule_id", "page", "limit", "offset", "cursor"}, "request_shape_invalid")
        for value in query.values():
            _text(value, 256, "request_shape_invalid")
        started, finished = _iso(attempt["started_at"]), _iso(attempt["finished_at"])
        _require(finished >= started, "capture_interval_invalid")
        _require(type(attempt["transport_status"]) is str and
                 attempt["transport_status"] in {"complete", "partial", "unknown", "failed"}, "transport_shape_invalid")
        _require(attempt["completion_provenance"] == "fixture-author-assertion", "completion_provenance_required")
        if attempt["http_status"] is not None:
            _integer(attempt["http_status"], 100, 599)
        if attempt["transport_status"] == "failed":
            _require(type(attempt["failure_code"]) is str and attempt["failure_code"] in {"timeout", "connection", "tls", "cancelled", "unknown"}, "transport_shape_invalid")
        else:
            _require(attempt["failure_code"] is None, "transport_shape_invalid")
        if attempt["retry_of"] is not None:
            _token(attempt["retry_of"])
        body = attempt["body"]
        if body is not None:
            _keys(body, {"path", "bytes", "sha256"})
            _require(type(body["path"]) is str and BODY_PATH.fullmatch(body["path"]) is not None, "body_path_invalid")
            _integer(body["bytes"], 0, MAX_BODY_BYTES, "body_bytes_limit")
            _require(type(body["sha256"]) is str and SHA256.fullmatch(body["sha256"]) is not None, "body_digest_invalid")
        if identity in seen:
            _require(_canonical(attempt) == _canonical(seen[identity]), "attempt_id_conflict")
            continue
        _require(attempt["sequence"] == len(seen) + 1, "attempt_sequence_invalid")
        if attempt["retry_of"] is not None:
            previous = seen.get(attempt["retry_of"])
            _require(previous is not None and all(attempt[k] == previous[k] for k in
                     ("endpoint", "configuration_version", "request")), "retry_context_conflict")
        seen[identity] = attempt
    _body_declarations(manifest)
    _contexts(manifest)
    return manifest


def _read_bodies(manifest: dict, bodies: dict[str, bytes]) -> dict[str, tuple[object, str | None]]:
    declarations = _body_declarations(manifest)
    _require(type(bodies) is dict and set(bodies) == set(declarations), "body_inventory_mismatch")
    parsed = {}
    total = 0
    for path, reference in declarations.items():
        raw = bodies[path]
        _require(type(raw) is bytes, "body_bytes_required")
        _require(len(raw) <= MAX_BODY_BYTES, "body_bytes_limit")
        total += len(raw)
        _require(total <= MAX_TOTAL_BODY_BYTES, "total_body_bytes_limit")
        _require(len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"], "body_fingerprint_mismatch")
        try:
            value = strict_json_loads(raw, max_bytes=MAX_BODY_BYTES)
        except ValueError as exc:
            if str(exc) == "JSON nesting exceeds depth limit":
                raise RecordingError("body_depth_limit") from exc
            parsed[path] = (None, "body_json_invalid")
            continue
        _sensitive(value)
        if type(value) is dict:
            for key in ARRAYS.values():
                items = value.get(key)
                if type(items) is list:
                    _require(len(items) <= MAX_ITEMS, "body_items_limit")
                    for item in items:
                        _require(len(_canonical(item)) <= MAX_ITEM_BYTES, "canonical_item_bytes_limit")
        parsed[path] = (value, None)
    total_items = 0
    for attempt in _unique_attempts(manifest):
        if attempt["body"] is not None:
            value = parsed[attempt["body"]["path"]][0]
            items = value.get(ARRAYS[attempt["endpoint"]]) if type(value) is dict else None
            if type(items) is list:
                total_items += len(items)
                _require(total_items <= MAX_TOTAL_ITEMS, "total_items_limit")
    return parsed


def _entity(manifest: dict, config: dict, kind: str, native: str) -> tuple[str, dict]:
    parts = {"scope": manifest["scope"], "source_instance": manifest["source_instance"],
             "generation": config["generation"], "kind": kind, "native_id": native}
    return "lnentity-" + _digest({"schema": "sentinel.librenms.entity.v1", **parts}), parts


def _project_item(item: object, manifest: dict, attempt: dict, context: dict, index: int) -> dict:
    fault = attempt["endpoint"] == "faults"
    required = FAULT_FIELDS if fault else DEVICE_FIELDS
    _require(type(item) is dict and required <= set(item), "body_schema_invalid")
    config = manifest["configurations"][attempt["configuration_version"] - 1]
    fields = {key: deepcopy(item[key]) for key in sorted(required)}
    if fault and "first_seen" in item:
        fields["first_seen"] = deepcopy(item["first_seen"])
    native = _native(item["id" if fault else "device_id"])
    if fault:
        values = {"id": native, "device_id": _native(item["device_id"]), "rule_id": _native(item["rule_id"]),
                  "entity_id": None if item["entity_id"] is None else _native(item["entity_id"]),
                  "state": _flag(item["state"], 5, strings=True), "open": _flag(item["open"], 1, strings=True),
                  "alerted": _flag(item["alerted"], 5, strings=True)}
        for key in ("entity_type", "entity_key"):
            values[key] = None if item[key] is None else _text(item[key], 256, "body_field_invalid")
        date_fields = ["timestamp", "last_seen"] + (["first_seen"] if "first_seen" in item else [])
    else:
        values = {"device_id": native, "hostname": _text(item["hostname"], 255, "body_field_invalid")}
        values.update({key: _flag(item[key], 1, strings=False) for key in ("status", "ignore", "disabled")})
        _require(item["last_poll_attempted"] is None, "last_poll_attempted_unsupported")
        date_fields = ["last_polled", "last_discovered", "last_ping", "last_poll_attempted"]
    times = {key: _source_time(item[key], fault=fault, basis=config["fault_time_basis"]) for key in date_fields}
    kind = "fault" if fault else "device"
    entity_id, entity = _entity(manifest, config, kind, native)
    raw_ref = {**attempt["body"], "json_pointer": f"/{ARRAYS[attempt['endpoint']]}/{index}"}
    item_digest = _digest(item)
    observation_id = "lnobs-" + _digest({"schema": "sentinel.librenms.observation.v1", "entity": entity,
        "attempt": attempt, "configuration": config,
        "lifecycle": manifest["lifecycle"][attempt["lifecycle_revision"] - 1],
        "raw_reference": raw_ref, "canonical_item_sha256": item_digest})
    result = {"observation_id": observation_id, "entity_id": entity_id, "entity": entity, "kind": kind,
        "attempt_id": attempt["attempt_id"], "attempt_sequence": attempt["sequence"],
        "configuration_version": config["version"], "configuration_sha256": context["configuration_sha256"],
        "lifecycle_revision": attempt["lifecycle_revision"], "visibility_profile": config["visibility_profile"],
        "capture": {"started_at": attempt["started_at"], "finished_at": attempt["finished_at"],
                    "started_at_utc": _utc(_iso(attempt["started_at"])), "finished_at_utc": _utc(_iso(attempt["finished_at"]))},
        "raw_reference": raw_ref, "canonical_item_sha256": item_digest, "fields": fields, "values": values, "times": times}
    if fault:
        device_id, device = _entity(manifest, config, "device", values["device_id"])
        result["device_reference"] = {"entity_id": device_id, "entity": device,
                                      "resolution": "unknown", "cross_endpoint_snapshot": False}
        result["claim"] = {"state": STATE_LABELS[values["state"]], "upstream_clear": values["state"] == 0,
                           "physical_recovery": "unknown"}
    else:
        threshold = config["freshness_policy"]["max_poll_age_seconds"]
        poll = times["last_polled"]["utc"]
        age = None
        if poll is None:
            state, reason = "unknown", "missing_poll"
        else:
            delta = _iso(attempt["finished_at"]) - _iso(poll)
            if delta < timedelta(0):
                state, reason = "unknown", "future_poll"
            else:
                age = (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
                state, reason = ("current", "current_poll") if age <= threshold * 1_000_000 else ("stale", "old_poll")
        result["poll_freshness"] = {"state": state, "age_microseconds": age, "reason": reason,
                                    "threshold_seconds": threshold}
    return result


def _assess_attempt(manifest: dict, attempt: dict, context: dict, parsed: dict) -> tuple[str, str | None, list]:
    if context["state"] == "retired":
        return "rejected", "source_retired", []
    if attempt["request"] != REQUESTS[attempt["endpoint"]]:
        return "rejected", "request_profile_unsupported", []
    if attempt["transport_status"] == "failed":
        return "failed", "transport_" + attempt["failure_code"], []
    if attempt["transport_status"] in {"partial", "unknown"}:
        return "failed", "transport_" + attempt["transport_status"], []
    if attempt["http_status"] != 200:
        return "failed", "http_status_unsuccessful", []
    if attempt["body"] is None:
        return "rejected", "body_missing", []
    value, error = parsed[attempt["body"]["path"]]
    if error is not None:
        return "rejected", error, []
    try:
        _require(type(value) is dict, "body_schema_invalid")
        if value.get("status") == "error":
            return "failed", "source_error", []
        _require(value.get("status") == "ok", "body_schema_invalid")
        items = value.get(ARRAYS[attempt["endpoint"]])
        _require(type(items) is list, "body_schema_invalid")
        _require(type(value.get("count")) is int and value["count"] == len(items), "body_count_mismatch")
        observations = []
        entities = set()
        for index, item in enumerate(items):
            observation = _project_item(item, manifest, attempt, context, index)
            _require(observation["entity_id"] not in entities, "duplicate_native_id")
            entities.add(observation["entity_id"])
            observations.append(observation)
        return "accepted", None, observations
    except RecordingError as exc:
        return "rejected", exc.code, []


def assess_recording(raw_manifest: bytes, bodies: dict[str, bytes]) -> dict:
    """Check the whole bounded recording and project each valid response atomically.

    Failed/rejected receipts are results. Fatal evidence/context/capacity errors
    raise RecordingError and yield no partial assessment. Inputs are not changed.
    """
    manifest = parse_manifest(raw_manifest)
    parsed = _read_bodies(manifest, bodies)
    contexts = _contexts(manifest)
    receipts, observations, seen, successful_roots = [], [], {}, {}
    counts = {"attempt_entries": len(manifest["attempts"]), "unique_attempts": 0, "replays": 0,
              "accepted": 0, "failed": 0, "rejected": 0, "observations": 0,
              "bodies": len(bodies), "body_bytes": sum(map(len, bodies.values()))}
    for entry, attempt in enumerate(manifest["attempts"], 1):
        identity = attempt["attempt_id"]
        if identity in seen:
            receipt = deepcopy(seen[identity])
            receipt.update(entry=entry, replay_of_entry=seen[identity]["entry"], observation_ids=[])
            receipts.append(receipt)
            counts["replays"] += 1
            continue
        context = contexts[attempt["sequence"]]
        status, code, projected = _assess_attempt(manifest, attempt, context, parsed)
        previous = seen.get(attempt["retry_of"])
        root = previous["retry_root"] if previous else identity
        first = successful_roots.get(root)
        if first is None and status == "accepted":
            first = identity
            successful_roots[root] = first
        receipt = {"entry": entry, "sequence": attempt["sequence"], "attempt_id": identity,
            "attempt": deepcopy(attempt), "context": deepcopy(context), "status": status, "code": code,
            "request_completed": {"complete": True, "partial": False, "failed": False, "unknown": None}[attempt["transport_status"]],
            "replay_of_entry": None, "retry_root": root,
            "first_successful_attempt": first, "observation_ids": [o["observation_id"] for o in projected]}
        seen[identity] = receipt
        receipts.append(receipt)
        observations.extend(projected)
        counts["unique_attempts"] += 1
        counts[status] += 1
        _require(len(observations) <= MAX_TOTAL_ITEMS, "total_observations_limit")
    counts["observations"] = len(observations)
    return {"schema": "sentinel.librenms.assessment", "schema_version": 1, "execution": "synthetic",
        "manifest_file_sha256": hashlib.sha256(raw_manifest).hexdigest(), "manifest": manifest,
        "upstream_authenticated": False, "synthetic_origin_verified": False,
        "coverage": {"population": "unknown", "transitions": "unknown", "cross_endpoint_snapshot": False},
        "incident_actions": [], "counts": counts, "receipts": receipts, "observations": observations}
