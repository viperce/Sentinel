"""Entirely fictional local LibreNMS responses and schema-1 recordings.

No helper reads a service, fills in missing provenance or sanitizes real data.
The committed examples are generated from the explicit constructors below.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/librenms"
UPSTREAM = {"release": "26.11.0", "commit": "49d74d08e636521ceeb4d78b672ddec2a5ea8fdb",
            "api_version": "v0"}
PROFILE = "librenms-26.11.0-devices-faults-v1"
REQUESTS = {
    "devices": {"method": "GET", "path": "/api/v0/devices",
                "query": {"type": "all", "order": "device_id asc"}},
    "faults": {"method": "GET", "path": "/api/v0/faults",
               "query": {"state": "0,1,2,3,4,5", "order": "id asc"}},
}


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def device(device_id=1, **changes):
    result = {"device_id": device_id, "hostname": "synthetic-router.example.test",
              "status": 1, "ignore": 0, "disabled": 0,
              "last_polled": "2026-12-13T07:00:00.000000Z",
              "last_discovered": "2026-12-12T08:00:00Z",
              "last_ping": "2026-12-13T07:59:58.000000Z",
              "last_poll_attempted": None,
              "community": None, "authpass": None, "cryptopass": None,
              "synthetic_extension": {"retained_in_raw_only": "fixture-value"}}
    result.update(changes)
    return result


def fault(native_id=101, **changes):
    result = {"id": native_id, "device_id": "1", "rule_id": "7",
              "entity_type": "port", "entity_id": str(native_id),
              "entity_key": "synthetic-port-" + str(native_id),
              "state": "1", "open": "1", "alerted": "1",
              "timestamp": "2026-12-13 07:59:00.123456",
              "last_seen": "2026-12-13 07:59:30",
              "first_seen": "2026-12-13 07:00:00",
              "synthetic_extension": {"retained_in_raw_only": "fixture-value"}}
    result.update(changes)
    return result


def response(endpoint, items, **changes):
    result = {"status": "ok", "message": "Entirely synthetic response",
              "count": len(items), "devices" if endpoint == "devices" else "alerts": items}
    result.update(changes)
    return result


def body_reference(path, raw):
    return {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def configuration(version=1, **changes):
    result = {"version": version, "generation": "fixture-generation-1",
              "visibility_profile": "fixture-visible",
              "request_profile": PROFILE, "fault_time_basis": "UTC",
              "freshness_policy": {"profile": "poll-age-v1", "max_poll_age_seconds": 300}}
    result.update(changes)
    return result


def lifecycle(revision=1, operation="register", after_sequence=0, configuration_version=1):
    return {"revision": revision, "operation": operation, "after_sequence": after_sequence,
            "configuration_version": configuration_version}


def attempt(sequence=1, *, endpoint="devices", path="devices.json", raw=None, **changes):
    start = datetime(2026, 12, 13, 8, tzinfo=timezone.utc) + timedelta(minutes=sequence - 1)
    finish = start + timedelta(seconds=1)
    result = {"sequence": sequence, "attempt_id": f"{endpoint}-{sequence}",
              "configuration_version": 1, "lifecycle_revision": 1,
              "endpoint": endpoint, "request": deepcopy(REQUESTS[endpoint]),
              "started_at": start.isoformat().replace("+00:00", "Z"),
              "finished_at": finish.isoformat().replace("+00:00", "Z"),
              "transport_status": "complete",
              "completion_provenance": "fixture-author-assertion", "http_status": 200,
              "failure_code": None, "retry_of": None,
              "body": None if raw is None else body_reference(path, raw)}
    result.update(changes)
    return result


def manifest(attempts=None, **changes):
    result = {"schema": "sentinel.librenms.recording", "schema_version": 1,
              "execution": "synthetic",
              "provenance": {"fixture_author": "sentinel-development",
                             "declaration": "entirely_synthetic", "contains_real_data": False},
              "upstream": deepcopy(UPSTREAM), "scope": "example-lab",
              "source_instance": "librenms-lab", "configurations": [configuration()],
              "lifecycle": [lifecycle()], "attempts": [] if attempts is None else attempts}
    result.update(changes)
    return result


def one_body_recording(endpoint="devices", items=None, **manifest_changes):
    if items is None:
        items = [device()] if endpoint == "devices" else [fault()]
    path = endpoint + ".json"
    raw = encoded(response(endpoint, items))
    return manifest([attempt(endpoint=endpoint, path=path, raw=raw)], **manifest_changes), {path: raw}


def replace_body(document, bodies, path, value):
    raw = value if isinstance(value, bytes) else encoded(value)
    bodies[path] = raw
    for item in document["attempts"]:
        if item["body"] is not None and item["body"]["path"] == path:
            item["body"] = body_reference(path, raw)
    return raw


def complete_fixture():
    devices = encoded(response("devices", [device()]))
    faults = encoded(response("faults", [
        fault(101 + state, state=str(state) if state % 2 else state,
              open=state % 2, alerted=str((state + 2) % 6)) for state in range(6)]))
    bodies = {"devices.json": devices, "faults.json": faults}
    return manifest([attempt(raw=devices),
                     attempt(2, endpoint="faults", path="faults.json", raw=faults)]), bodies


def history_fixture():
    before = encoded(response("devices", [device(last_polled="2026-12-13T07:59:00Z")]))
    renamed = encoded(response("devices", [device(hostname="renamed-router.example.test",
                      last_polled="2026-12-13T08:01:00Z")]))
    old_faults = encoded(response("faults", [fault(101, entity_id="11"),
                                           fault(102, entity_id="12", state="2")]))
    later_faults = encoded(response("faults", [fault(101, entity_id="11", state="0", open="0"),
                        fault(103, entity_id="11", timestamp="2026-12-13 08:02:00")]))
    bodies = {"devices-before.json": before, "devices-renamed.json": renamed,
              "faults-before.json": old_faults, "faults-later.json": later_faults}
    records = [attempt(1, path="devices-before.json", raw=before),
               attempt(2, endpoint="faults", path="faults-before.json", raw=old_faults),
               attempt(3, path="devices-renamed.json", raw=renamed, configuration_version=2, lifecycle_revision=2),
               attempt(4, endpoint="faults", path="faults-later.json", raw=later_faults,
                       configuration_version=2, lifecycle_revision=2),
               attempt(5, path="devices-renamed.json", raw=renamed, configuration_version=3, lifecycle_revision=3),
               attempt(6, endpoint="faults", path="faults-later.json", raw=later_faults,
                       configuration_version=3, lifecycle_revision=3)]
    configs = [configuration(), configuration(2, visibility_profile="fixture-restricted"),
               configuration(3, generation="fixture-generation-2", visibility_profile="fixture-restricted")]
    operations = [lifecycle(), lifecycle(2, "configure", 2, 2), lifecycle(3, "configure", 4, 3)]
    return manifest(records, configurations=configs, lifecycle=operations), bodies


def attempts_fixture():
    devices = encoded(response("devices", [device()]))
    faults = encoded(response("faults", [fault(301, device_id="999")]))
    error = encoded({"status": "error", "message": "Entirely synthetic permission/source failure"})
    empty = encoded(response("devices", []))
    bodies = {"devices.json": devices, "faults.json": faults, "error.json": error, "empty.json": empty}
    records = [attempt(1, transport_status="failed", http_status=None, failure_code="timeout"),
               attempt(2, path="error.json", raw=error, http_status=403, retry_of="devices-1"),
               attempt(3, raw=devices, retry_of="devices-2")]
    records.append(deepcopy(records[-1]))
    records.extend([
        attempt(4, endpoint="faults", path="faults.json", raw=faults, transport_status="partial"),
        attempt(5, endpoint="faults", path="faults.json", raw=faults, retry_of="faults-4"),
        attempt(6, raw=devices, lifecycle_revision=2, retry_of="devices-3"),
        attempt(7, raw=devices, lifecycle_revision=3, retry_of="devices-6"),
        attempt(8, endpoint="faults", path="faults.json", raw=faults,
                lifecycle_revision=3, transport_status="unknown"),
        attempt(9, path="error.json", raw=error, lifecycle_revision=3),
        attempt(10, path="empty.json", raw=empty, lifecycle_revision=3),
    ])
    operations = [lifecycle(), lifecycle(2, "retire", 5), lifecycle(3, "reactivate", 6)]
    return manifest(records, lifecycle=operations), bodies


def read_fixture(name):
    directory = FIXTURES / name
    raw = (directory / "manifest.json").read_bytes()
    document = json.loads(raw)
    paths = {item["body"]["path"] for item in document["attempts"] if item["body"] is not None}
    return raw, {path: (directory / path).read_bytes() for path in paths}
