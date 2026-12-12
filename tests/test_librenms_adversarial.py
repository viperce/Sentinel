"""Independent adversarial tests for the frozen LibreNMS recording contract.

All payloads are generated synthetic examples.  These tests do not import the
fixture catalogue or exercise a live LibreNMS service.
"""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from sentinel.librenms import RecordingError, assess_recording, parse_manifest
from sentinel.librenms_cli import load_recording


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def device(identity=1):
    return {"device_id": identity, "hostname": "switch.example.test", "status": 1,
            "ignore": 0, "disabled": 0, "last_polled": "2026-12-13T07:59:50Z",
            "last_discovered": None, "last_ping": "2026-12-13T08:00:00Z",
            "last_poll_attempted": None, "community": None, "authpass": None,
            "cryptopass": None}


def fault(identity=1):
    return {"id": identity, "device_id": "1", "rule_id": "9", "entity_type": "port",
            "entity_id": "3", "entity_key": "port:3", "state": "0", "open": "1",
            "alerted": "5", "timestamp": "2026-12-13 07:59:00",
            "last_seen": "2026-12-13 07:59:50", "first_seen": "2026-12-13 07:00:00"}


def manifest():
    return {"schema": "sentinel.librenms.recording", "schema_version": 1,
            "execution": "synthetic", "provenance": {
                "fixture_author": "independent-tests", "declaration": "entirely_synthetic",
                "contains_real_data": False}, "upstream": {
                "release": "26.11.0", "commit": "49d74d08e636521ceeb4d78b672ddec2a5ea8fdb",
                "api_version": "v0"}, "scope": "synthetic-lab", "source_instance": "fixture-server",
            "configurations": [{"version": 1, "generation": "explicit-1",
                "visibility_profile": "declared-visible", "request_profile":
                "librenms-26.11.0-devices-faults-v1", "fault_time_basis": "UTC",
                "freshness_policy": {"profile": "poll-age-v1", "max_poll_age_seconds": 300}}],
            "lifecycle": [{"revision": 1, "operation": "register", "after_sequence": 0,
                           "configuration_version": 1}], "attempts": []}


def set_body(attempt, bodies, raw, path=None):
    path = path or (attempt["body"]["path"] if attempt["body"] else "response.json")
    bodies[path] = raw
    attempt["body"] = {"path": path, "bytes": len(raw),
                       "sha256": hashlib.sha256(raw).hexdigest()}


def append_attempt(doc, bodies, endpoint="devices", items=None, *, path=None, **changes):
    sequence = len({a["attempt_id"] for a in doc["attempts"]}) + 1
    item_array = "devices" if endpoint == "devices" else "alerts"
    if items is None:
        items = [device()] if endpoint == "devices" else [fault()]
    query = ({"type": "all", "order": "device_id asc"} if endpoint == "devices"
             else {"state": "0,1,2,3,4,5", "order": "id asc"})
    attempt = {"sequence": sequence, "attempt_id": f"attempt-{sequence}",
               "configuration_version": 1, "lifecycle_revision": 1, "endpoint": endpoint,
               "request": {"method": "GET", "path": "/api/v0/" + endpoint, "query": query},
               "started_at": "2026-12-13T08:00:00Z", "finished_at": "2026-12-13T08:00:01Z",
               "transport_status": "complete", "completion_provenance": "fixture-author-assertion",
               "http_status": 200, "failure_code": None, "retry_of": None, "body": None}
    set_body(attempt, bodies, encoded({"status": "ok", "count": len(items), item_array: items}),
             path or f"response-{sequence}.json")
    attempt.update(changes)
    doc["attempts"].append(attempt)
    return attempt


def recording(endpoint="devices", items=None):
    doc, bodies = manifest(), {}
    append_attempt(doc, bodies, endpoint, items)
    return doc, bodies


class LibreNMSAdversarialTests(unittest.TestCase):
    def assess(self, doc, bodies):
        before = copy.deepcopy(bodies)
        raw = encoded(doc)
        result = assess_recording(raw, bodies)
        self.assertEqual(bodies, before, "pure assessment changed evidence mapping")
        self.assertEqual(result["manifest"], doc)
        self.assertEqual(result["manifest_file_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["incident_actions"], [])
        self.assertEqual(result["coverage"], {"population": "unknown", "transitions": "unknown",
                                               "cross_endpoint_snapshot": False})
        self.assertIs(result["upstream_authenticated"], False)
        self.assertIs(result["synthetic_origin_verified"], False)
        return result

    def fatal(self, doc, bodies):
        before = copy.deepcopy(bodies)
        with self.assertRaises(RecordingError) as caught:
            assess_recording(encoded(doc), bodies)
        self.assertRegex(caught.exception.code, r"^[a-z][a-z0-9_]{0,95}$")
        self.assertEqual(bodies, before)
        return caught.exception

    def rejected(self, doc, bodies, code=None):
        result = self.assess(doc, bodies)
        self.assertEqual(result["observations"], [])
        self.assertEqual(result["receipts"][0]["status"], "rejected")
        if code is not None:
            self.assertEqual(result["receipts"][0]["code"], code)
        return result

    def test_exact_response_reference_and_original_scalar_representation(self):
        raw_item = fault("17")
        raw_item["opaque_extra"] = {"future_field": [1, "unchanged"]}
        doc, bodies = recording("faults", [raw_item])
        result = self.assess(doc, bodies)
        observation = result["observations"][0]
        declaration = doc["attempts"][0]["body"]
        self.assertEqual(observation["raw_reference"], {**declaration, "json_pointer": "/alerts/0"})
        self.assertEqual(observation["canonical_item_sha256"], hashlib.sha256(encoded(raw_item)).hexdigest())
        self.assertEqual(observation["fields"]["id"], "17")
        self.assertEqual(observation["values"]["id"], "17")
        self.assertEqual(observation["fields"]["alerted"], "5")
        self.assertEqual(observation["values"]["alerted"], 5)
        self.assertNotIn("opaque_extra", observation["fields"])
        self.assertEqual(result["receipts"][0]["attempt"], doc["attempts"][0])
        self.assertEqual(observation["device_reference"]["resolution"], "unknown")
        self.assertFalse(observation["device_reference"]["cross_endpoint_snapshot"])

    def test_all_state_notification_pairs_are_preserved_independently(self):
        rows = []
        for state in range(6):
            for alerted in range(6):
                row = fault(len(rows) + 1)
                row.update(state=str(state), alerted=alerted, open="1")
                rows.append(row)
        doc, bodies = recording("faults", rows)
        result = self.assess(doc, bodies)
        self.assertEqual(len(result["observations"]), 36)
        for row, observed in zip(rows, result["observations"], strict=True):
            self.assertEqual(observed["values"]["state"], int(row["state"]))
            self.assertEqual(observed["values"]["alerted"], row["alerted"])
            self.assertEqual(observed["values"]["open"], 1)
            self.assertEqual(observed["claim"]["physical_recovery"], "unknown")
            self.assertIs(observed["claim"]["upstream_clear"], int(row["state"]) == 0)

    def test_unsupported_source_values_reject_whole_body(self):
        cases = [("devices", "device_id", v) for v in (True, 1.0, 0, -1, "+1", "01", "1.0", 2**63)]
        cases += [("devices", field, v) for field in ("status", "ignore", "disabled")
                  for v in (True, "1", 1.0, 2)]
        cases += [("faults", field, v) for field in ("state", "alerted")
                  for v in (True, 1.0, 6, "06", "+1", -1)]
        cases += [("faults", "open", v) for v in (True, 1.0, 2, "01")]
        for endpoint, field, value in cases:
            with self.subTest(endpoint=endpoint, field=field, value=value):
                good = device(2) if endpoint == "devices" else fault(2)
                bad = device(3) if endpoint == "devices" else fault(3)
                bad[field] = value
                doc, bodies = recording(endpoint, [good, bad])
                self.rejected(doc, bodies)

    def test_native_int_string_duplicates_reject_both_endpoints_atomically(self):
        for endpoint, maker in (("devices", device), ("faults", fault)):
            with self.subTest(endpoint=endpoint):
                doc, bodies = recording(endpoint, [maker(1), maker("1")])
                self.rejected(doc, bodies)

    def test_missing_critical_field_and_last_poll_attempted_reject(self):
        for endpoint, maker, field in (("devices", device, "last_polled"),
                                       ("faults", fault, "entity_key")):
            with self.subTest(endpoint=endpoint):
                item = maker(); del item[field]
                doc, bodies = recording(endpoint, [item])
                self.rejected(doc, bodies)
        item = device(); item["last_poll_attempted"] = "2026-12-13T08:00:00Z"
        doc, bodies = recording(items=[item]); self.rejected(doc, bodies)

    def test_request_profiles_remain_receipted_without_projecting(self):
        changes = [("faults", "query", {"order": "id asc"}),
                   ("faults", "query", {"state": "1", "order": "id asc"}),
                   ("faults", "query", {"state": "0,1,2,3,4,5", "order": "id ASC"}),
                   ("faults", "query", {"state": "0,1,2,3,4,5", "order": "id asc", "severity": "critical"}),
                   ("faults", "path", "/api/v0/alerts"),
                   ("devices", "query", {"type": "all", "order": "device_id asc", "page": "2"}),
                   ("devices", "method", "POST")]
        for endpoint, key, value in changes:
            with self.subTest(endpoint=endpoint, key=key, value=value):
                doc, bodies = recording(endpoint)
                doc["attempts"][0]["request"][key] = value
                self.rejected(doc, bodies, "request_profile_unsupported")

    def test_manifest_credentials_urls_and_unknown_fields_are_fatal(self):
        for change in ("header", "query-token", "url", "unknown-root", "unknown-config"):
            with self.subTest(change=change):
                doc, bodies = recording()
                attempt = doc["attempts"][0]
                if change == "header": attempt["request"]["headers"] = {"X-Auth-Token": "synthetic-marker-SECRET"}
                elif change == "query-token": attempt["request"]["query"]["token"] = "synthetic-marker-SECRET"
                elif change == "url": attempt["request"]["path"] = "https://user:synthetic-marker-SECRET@example.test/api/v0/devices"
                elif change == "unknown-root": doc["auto_generation"] = True
                else: doc["configurations"][0]["auto_generation"] = True
                error = self.fatal(doc, bodies)
                self.assertNotIn("synthetic-marker-SECRET", str(error))

    def test_real_or_unspecified_provenance_is_not_relabelled(self):
        for change in ("real", "missing", "assertion", "bool-alias", "author"):
            with self.subTest(change=change):
                doc, bodies = recording()
                if change == "real": doc["execution"] = "real"
                elif change == "missing": del doc["execution"]
                elif change == "assertion": doc["provenance"]["contains_real_data"] = True
                elif change == "bool-alias": doc["provenance"]["contains_real_data"] = 0
                else: del doc["provenance"]["fixture_author"]
                self.fatal(doc, bodies)

    def test_manifest_numeric_aliases_and_clock_inversion_are_fatal(self):
        for field in ("schema_version", "sequence", "configuration_version", "lifecycle_revision", "http_status"):
            for alias in (True, 1.0):
                with self.subTest(field=field, alias=alias):
                    doc, bodies = recording()
                    (doc if field == "schema_version" else doc["attempts"][0])[field] = alias
                    self.fatal(doc, bodies)
        doc, bodies = recording()
        doc["attempts"][0]["finished_at"] = "2026-12-13T07:59:59Z"
        self.fatal(doc, bodies)

    def test_json_duplicate_keys_and_nonfinite_values_are_visible_rejections(self):
        invalids = [b'{"status":"ok","status":"ok","count":0,"devices":[]}',
                    b'{"status":"ok","count":0,"devices":[],"extra":NaN}',
                    b'{"status":"ok","count":0,"devices":[],"extra":1e9999}',
                    b'{"status":"ok","count":0,"devices":[',
                    b'<html>synthetic-marker-SECRET</html>', b'\xff']
        for raw in invalids:
            with self.subTest(raw_type=raw[:35]):
                doc, bodies = recording(); set_body(doc["attempts"][0], bodies, raw)
                result = self.rejected(doc, bodies, "body_json_invalid")
                self.assertNotIn("synthetic-marker-SECRET", json.dumps(result))

    def test_root_count_and_payload_status_do_not_admit_subsets(self):
        roots = [{"status": "ok", "count": True, "devices": [device()]},
                 {"status": "ok", "count": 1.0, "devices": [device()]},
                 {"status": "ok", "count": 0, "devices": [device()]},
                 {"status": "ok", "count": 1, "devices": "wrong"}, []]
        for root in roots:
            with self.subTest(root=root):
                doc, bodies = recording(); set_body(doc["attempts"][0], bodies, encoded(root))
                self.rejected(doc, bodies)
        doc, bodies = recording(); set_body(doc["attempts"][0], bodies, encoded({"status":"error", "message":"synthetic-error"}))
        result = self.assess(doc, bodies)
        self.assertNotEqual(result["receipts"][0]["status"], "accepted")
        self.assertEqual(result["observations"], [])

    def test_partial_unknown_empty_and_missing_bodies_preserve_unknown_coverage(self):
        for completion in ("partial", "unknown"):
            with self.subTest(completion=completion):
                doc, bodies = recording(); doc["attempts"][0]["transport_status"] = completion
                result = self.assess(doc, bodies)
                self.assertNotEqual(result["receipts"][0]["status"], "accepted")
                self.assertIsNot(result["receipts"][0]["request_completed"], True)
                self.assertEqual(result["observations"], [])
        doc, bodies = recording(items=[])
        result = self.assess(doc, bodies)
        self.assertEqual(result["receipts"][0]["status"], "accepted")
        self.assertEqual(result["observations"], [])
        doc, bodies = recording(); doc["attempts"][0]["body"] = None; bodies.clear()
        result = self.assess(doc, bodies)
        self.assertNotEqual(result["receipts"][0]["status"], "accepted")
        self.assertEqual(result["observations"], [])

    def test_http_and_transport_failures_keep_prior_independent_observations(self):
        for status in (401, 403, 429, 500):
            with self.subTest(http=status):
                doc, bodies = recording()
                append_attempt(doc, bodies, "faults", http_status=status)
                result = self.assess(doc, bodies)
                self.assertEqual(len(result["observations"]), 1)
                self.assertEqual(result["receipts"][0]["status"], "accepted")
                self.assertEqual(result["receipts"][1]["status"], "failed")
        doc, bodies = recording()
        append_attempt(doc, bodies, "faults", transport_status="failed", failure_code="timeout", http_status=None)
        result = self.assess(doc, bodies)
        self.assertEqual(len(result["observations"]), 1)
        self.assertEqual(result["receipts"][1]["status"], "failed")

    def test_retries_preserve_failures_and_first_success_without_rewriting(self):
        doc, bodies = recording(); first = doc["attempts"][0]
        first.update(http_status=503)
        second = append_attempt(doc, bodies, retry_of=first["attempt_id"])
        third = append_attempt(doc, bodies, retry_of=second["attempt_id"], http_status=429)
        fourth = append_attempt(doc, bodies, retry_of=third["attempt_id"])
        result = self.assess(doc, bodies)
        self.assertEqual([r["status"] for r in result["receipts"]], ["failed", "accepted", "failed", "accepted"])
        self.assertEqual([r["retry_root"] for r in result["receipts"]], [first["attempt_id"]] * 4)
        self.assertEqual([r["first_successful_attempt"] for r in result["receipts"]], [None, second["attempt_id"], second["attempt_id"], second["attempt_id"]])
        self.assertEqual([o["attempt_id"] for o in result["observations"]], [second["attempt_id"], fourth["attempt_id"]])

    def test_branched_retry_remembers_first_success_while_old_replay_stays_original(self):
        doc,bodies=recording();first=doc["attempts"][0];first["http_status"]=503
        second=append_attempt(doc,bodies,retry_of=first["attempt_id"])
        third=append_attempt(doc,bodies,retry_of=first["attempt_id"])
        doc["attempts"].append(copy.deepcopy(first))
        result=self.assess(doc,bodies)
        self.assertEqual([r["status"] for r in result["receipts"]],["failed","accepted","accepted","failed"])
        self.assertEqual([r["first_successful_attempt"] for r in result["receipts"]],
                         [None,second["attempt_id"],second["attempt_id"],None])
        self.assertEqual(result["receipts"][3]["replay_of_entry"],1)
        self.assertEqual(result["receipts"][3]["observation_ids"],[])
        self.assertEqual([o["attempt_id"] for o in result["observations"]],[second["attempt_id"],third["attempt_id"]])

    def test_exact_replay_retains_receipt_but_later_poll_is_new_observation(self):
        doc, bodies = recording(); original = copy.deepcopy(doc["attempts"][0])
        doc["attempts"].append(copy.deepcopy(original))
        later = append_attempt(doc, bodies, path=original["body"]["path"])
        result = self.assess(doc, bodies)
        self.assertEqual(len(result["observations"]), 2)
        self.assertEqual(result["counts"]["attempt_entries"], 3)
        self.assertEqual(result["counts"]["unique_attempts"], 2)
        self.assertEqual(result["counts"]["replays"], 1)
        self.assertEqual(result["receipts"][1]["replay_of_entry"], 1)
        self.assertEqual(result["receipts"][1]["observation_ids"], [])
        a, b = result["observations"]
        self.assertEqual(a["entity_id"], b["entity_id"])
        self.assertNotEqual(a["observation_id"], b["observation_id"])
        self.assertEqual(b["attempt_id"], later["attempt_id"])
        self.assertEqual(result, self.assess(doc, bodies))

    def test_reused_attempt_identity_conflicts_even_when_response_unchanged(self):
        for field, value in (("finished_at", "2026-12-13T08:00:02Z"), ("http_status", 201),
                             ("sequence", 2), ("lifecycle_revision", 2)):
            with self.subTest(field=field):
                doc, bodies = recording()
                duplicate = copy.deepcopy(doc["attempts"][0]); duplicate[field] = value
                doc["attempts"].append(duplicate)
                self.fatal(doc, bodies)
        doc, bodies = recording(); duplicate = copy.deepcopy(doc["attempts"][0])
        duplicate["request"]["query"]["page"] = "2"
        doc["attempts"].append(duplicate); self.fatal(doc, bodies)

    def test_retry_cannot_cross_config_endpoint_request_or_forward_reference(self):
        for change in ("endpoint", "request", "forward", "configuration"):
            with self.subTest(change=change):
                doc, bodies = recording(); first = doc["attempts"][0]
                second = append_attempt(doc, bodies, retry_of=first["attempt_id"])
                if change == "endpoint":
                    second["endpoint"] = "faults"
                elif change == "request":
                    second["request"]["query"]["page"] = "2"
                elif change == "forward":
                    first["retry_of"] = second["attempt_id"]
                else:
                    config = copy.deepcopy(doc["configurations"][0]); config["version"] = 2
                    doc["configurations"].append(config)
                    doc["lifecycle"].append({"revision":2,"operation":"configure","after_sequence":1,"configuration_version":2})
                    second.update(configuration_version=2, lifecycle_revision=2)
                self.fatal(doc, bodies)

    def test_rename_reorder_and_same_rule_faults_keep_native_entities(self):
        doc, bodies = recording(items=[device(1), device(2)])
        rows = [device(2), device(1)]; rows[1]["hostname"] = "renamed.example.test"
        append_attempt(doc, bodies, items=rows)
        result = self.assess(doc, bodies)
        a, b, c, d = result["observations"]
        self.assertEqual(a["entity_id"], d["entity_id"])
        self.assertEqual(b["entity_id"], c["entity_id"])
        self.assertNotEqual(a["observation_id"], d["observation_id"])
        self.assertEqual(d["raw_reference"]["json_pointer"], "/devices/1")
        self.assertEqual(d["fields"]["hostname"], "renamed.example.test")
        doc, bodies = recording("faults", [fault(1), fault(2)])
        result = self.assess(doc, bodies)
        self.assertNotEqual(result["observations"][0]["entity_id"], result["observations"][1]["entity_id"])
        self.assertEqual(result["observations"][0]["device_reference"], result["observations"][1]["device_reference"])

    def test_unicode_item_digest_is_canonical_but_response_reference_is_exact(self):
        row=device();row["hostname"]="switch-é.example.test";row["extra"]={"label":"synthetic-雪"}
        doc,bodies=recording(items=[row]);first=doc["attempts"][0]
        later=append_attempt(doc,bodies,items=[row])
        escaped=json.dumps({"status":"ok","count":1,"devices":[row]},sort_keys=True,
                           separators=(",",":"),ensure_ascii=True).encode("ascii")
        set_body(later,bodies,escaped)
        result=self.assess(doc,bodies);a,b=result["observations"]
        canonical=json.dumps(row,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")
        expected=hashlib.sha256(canonical).hexdigest()
        self.assertEqual(a["canonical_item_sha256"],expected)
        self.assertEqual(b["canonical_item_sha256"],expected)
        self.assertEqual(a["entity_id"],b["entity_id"])
        self.assertNotEqual(a["raw_reference"]["sha256"],b["raw_reference"]["sha256"])
        self.assertNotEqual(a["observation_id"],b["observation_id"])
        self.assertEqual(a["fields"]["hostname"],row["hostname"])
        self.assertEqual(a["raw_reference"]["sha256"],first["body"]["sha256"])

    def test_source_scope_and_explicit_generation_change_identity(self):
        doc, bodies = recording(); first = self.assess(doc, bodies)["observations"][0]
        for field in ("scope", "source_instance"):
            alternate = copy.deepcopy(doc); alternate[field] = "different-synthetic-context"
            second = self.assess(alternate, bodies)["observations"][0]
            self.assertNotEqual(first["entity_id"], second["entity_id"])
        alternate = copy.deepcopy(doc); alternate["configurations"][0]["generation"] = "explicit-2"
        second = self.assess(alternate, bodies)["observations"][0]
        self.assertNotEqual(first["entity_id"], second["entity_id"])
        alternate = copy.deepcopy(doc); alternate["configurations"][0]["visibility_profile"] = "different-visibility"
        second = self.assess(alternate, bodies)["observations"][0]
        self.assertEqual(first["entity_id"], second["entity_id"])
        self.assertNotEqual(first["observation_id"], second["observation_id"])

    def test_lifecycle_barriers_preserve_retired_attempt_and_explicit_changes(self):
        doc, bodies = recording(); first = doc["attempts"][0]
        doc["lifecycle"].extend([
            {"revision":2,"operation":"retire","after_sequence":1,"configuration_version":1},
            {"revision":3,"operation":"reactivate","after_sequence":2,"configuration_version":1},
            {"revision":4,"operation":"configure","after_sequence":3,"configuration_version":2}])
        config = copy.deepcopy(doc["configurations"][0]); config.update(version=2, generation="explicit-2", visibility_profile="changed-view")
        doc["configurations"].append(config)
        second = append_attempt(doc, bodies, lifecycle_revision=2)
        third = append_attempt(doc, bodies, lifecycle_revision=3, retry_of=first["attempt_id"])
        fourth = append_attempt(doc, bodies, lifecycle_revision=4, configuration_version=2)
        third.update(started_at="2026-12-13T07:00:00Z", finished_at="2026-12-13T07:00:01Z")
        result = self.assess(doc, bodies)
        self.assertEqual([r["status"] for r in result["receipts"]], ["accepted", "rejected", "accepted", "accepted"])
        self.assertEqual(result["receipts"][1]["code"], "source_retired")
        self.assertEqual(result["receipts"][1]["attempt"], second)
        a,b,c = result["observations"]
        self.assertEqual(a["entity_id"], b["entity_id"])
        self.assertNotEqual(a["entity_id"], c["entity_id"])
        self.assertEqual(b["poll_freshness"]["state"], "unknown")
        self.assertEqual(b["poll_freshness"]["reason"], "future_poll")
        self.assertEqual(c["visibility_profile"], "changed-view")
        self.assertEqual(result["manifest"]["configurations"], doc["configurations"])
        self.assertEqual(result["manifest"]["lifecycle"], doc["lifecycle"])
        self.assertEqual(c["attempt_id"], fourth["attempt_id"])

    def test_lifecycle_contradictions_are_fatal_without_clock_inference(self):
        for mutation in ("wrong-context", "future-barrier", "unintroduced-config", "double-retire", "backward-barrier"):
            with self.subTest(mutation=mutation):
                doc, bodies = recording()
                if mutation == "wrong-context": doc["attempts"][0]["lifecycle_revision"] = 2
                elif mutation == "future-barrier": doc["lifecycle"].append({"revision":2,"operation":"retire","after_sequence":2,"configuration_version":1})
                elif mutation == "unintroduced-config":
                    config = copy.deepcopy(doc["configurations"][0]); config["version"] = 2
                    doc["configurations"].append(config)
                elif mutation == "double-retire": doc["lifecycle"].extend([
                    {"revision":2,"operation":"retire","after_sequence":0,"configuration_version":1},
                    {"revision":3,"operation":"retire","after_sequence":0,"configuration_version":1}])
                else: doc["lifecycle"].extend([
                    {"revision":2,"operation":"retire","after_sequence":1,"configuration_version":1},
                    {"revision":3,"operation":"reactivate","after_sequence":0,"configuration_version":1}])
                self.fatal(doc, bodies)

    def test_timestamp_profiles_are_exact_and_distinct(self):
        device_bad = ["2026-12-13T07:59:50.1234567Z", "2026-12-13T07:59:50.12345600Z",
                      "2026-12-13T07:59:50-00:00", "2026-12-13T07:59:50+14:01",
                      "2026-12-13T07:59:50+00:60", "2026-12-13 07:59:50",
                      "2026-12-13t07:59:50z", "2026-02-30T07:59:50Z", "2026-12-13T07:59:60Z",
                      "1969-12-31T23:59:59Z"]
        for value in device_bad:
            with self.subTest(device_time=value):
                row = device(); row["last_polled"] = value
                doc,bodies = recording(items=[row]); self.rejected(doc,bodies)
        fault_bad = ["2026-12-13 07:59:50.1234567", "2026-12-13T07:59:50Z",
                     "2026-12-13 07:59:50+02:00", "2026-12-13 07:59:60", "1969-12-31 23:59:59"]
        for value in fault_bad:
            with self.subTest(fault_time=value):
                row = fault(); row["timestamp"] = value
                doc,bodies = recording("faults",[row]); self.rejected(doc,bodies)
        row=device(); row["last_polled"]="2026-12-13T09:59:50.123456+02:00"
        doc,bodies=recording(items=[row]); obs=self.assess(doc,bodies)["observations"][0]
        self.assertEqual(obs["times"]["last_polled"]["raw"],row["last_polled"])
        self.assertEqual(obs["times"]["last_polled"]["utc"],"2026-12-13T07:59:50.123456Z")
        self.assertEqual(obs["times"]["last_polled"]["profile"],"librenms-device-iso-v1")
        row=fault(); row["timestamp"]="2026-12-13 07:59:50.123456"
        doc,bodies=recording("faults",[row]); obs=self.assess(doc,bodies)["observations"][0]
        self.assertEqual(obs["times"]["timestamp"]["utc"],"2026-12-13T07:59:50.123456Z")
        self.assertEqual(obs["times"]["timestamp"]["profile"],"librenms-fault-naive-utc-v1")

    def test_missing_fault_basis_rejects_with_evidence_preserved(self):
        doc,bodies=recording("faults")
        doc["configurations"][0]["fault_time_basis"]=None
        result=self.rejected(doc,bodies,"fault_time_basis_unknown")
        self.assertEqual(result["receipts"][0]["attempt"]["body"],doc["attempts"][0]["body"])
        doc["configurations"][0]["fault_time_basis"]="Africa/Johannesburg"
        self.fatal(doc,bodies)

    def test_poll_freshness_keeps_capture_ping_and_missing_time_separate(self):
        for source_time,state,reason in (("2026-12-13T07:55:01Z","current","current_poll"),
                                         ("2026-12-13T07:55:00.999999Z","stale","old_poll"),
                                         (None,"unknown","missing_poll"),
                                         ("2026-12-13T08:00:01.000001Z","unknown","future_poll")):
            with self.subTest(source_time=source_time):
                row=device();row["last_polled"]=source_time;row["last_ping"]="2026-12-13T08:00:01Z"
                row["disabled"]=1;row["ignore"]=1
                doc,bodies=recording(items=[row]);result=self.assess(doc,bodies)
                obs=result["observations"][0]
                self.assertEqual(obs["poll_freshness"]["state"],state)
                self.assertEqual(obs["poll_freshness"]["reason"],reason)
                self.assertEqual(obs["poll_freshness"]["threshold_seconds"],300)
                self.assertIs(result["receipts"][0]["request_completed"],True)
                self.assertEqual(obs["fields"]["last_polled"],source_time)

    def test_fault_date_order_does_not_infer_generation_or_recovery(self):
        row=fault();row.update(timestamp="2026-12-14 12:00:00",last_seen="2026-12-12 12:00:00",first_seen=None,state=4)
        doc,bodies=recording("faults",[row]);result=self.assess(doc,bodies)
        obs=result["observations"][0]
        self.assertEqual(obs["claim"]["physical_recovery"],"unknown")
        self.assertFalse(obs["claim"]["upstream_clear"])
        self.assertEqual(obs["times"]["timestamp"]["raw"],row["timestamp"])
        self.assertEqual(obs["times"]["last_seen"]["raw"],row["last_seen"])

    def test_raw_hash_length_and_mapping_inventory_are_fatal_even_for_failed_attempt(self):
        for mutation in ("hash","size","missing","extra","path-conflict"):
            with self.subTest(mutation=mutation):
                doc,bodies=recording();attempt=doc["attempts"][0];attempt["http_status"]=503
                if mutation=="hash":attempt["body"]["sha256"]="0"*64
                elif mutation=="size":attempt["body"]["bytes"]+=1
                elif mutation=="missing":bodies.clear()
                elif mutation=="extra":bodies["unlisted.json"]=b"{}"
                else:
                    other=append_attempt(doc,bodies,path=attempt["body"]["path"])
                    other["body"]["sha256"]="1"*64
                self.fatal(doc,bodies)

    def test_nested_secret_fields_refuse_whole_recording_even_after_good_attempt(self):
        for secret_key in ("community","authpass","cryptopass","Authorization","X-Auth-Token","Cookie","password"):
            with self.subTest(key=secret_key):
                doc,bodies=recording()
                row=fault();row["future_extra"]={"nested":[{secret_key:"synthetic-marker-SECRET"}]}
                append_attempt(doc,bodies,"faults",[row],http_status=503)
                with redirect_stdout(io.StringIO()) as out,redirect_stderr(io.StringIO()) as err:
                    error=self.fatal(doc,bodies)
                combined=out.getvalue()+err.getvalue()+str(error)
                self.assertNotIn("synthetic-marker-SECRET",combined)
                self.assertEqual(out.getvalue()+err.getvalue(),"")

    def test_manifest_exact_byte_limit_and_duplicate_keys(self):
        doc,bodies=recording();raw=encoded(doc)
        padded=raw+b" "*(65536-len(raw))
        result=assess_recording(padded,bodies)
        self.assertEqual(result["manifest_file_sha256"],hashlib.sha256(padded).hexdigest())
        with self.assertRaises(RecordingError):assess_recording(padded+b" ",bodies)
        with self.assertRaises(RecordingError):parse_manifest(b'{"schema_version":1,"schema_version":1}')

    def test_body_size_and_body_count_boundaries_include_failed_attempts(self):
        base=encoded({"status":"ok","count":0,"devices":[]})
        maximum=base+b" "*(1048576-len(base))
        doc,bodies=recording(items=[]);set_body(doc["attempts"][0],bodies,maximum)
        result=self.assess(doc,bodies);self.assertEqual(result["counts"]["body_bytes"],1048576)
        set_body(doc["attempts"][0],bodies,maximum+b" ");doc["attempts"][0]["http_status"]=503
        self.fatal(doc,bodies)
        doc,bodies=manifest(),{}
        for _ in range(4):
            attempt=append_attempt(doc,bodies,items=[],http_status=503)
            set_body(attempt,bodies,maximum)
        result=self.assess(doc,bodies)
        self.assertEqual(result["counts"]["bodies"],4)
        self.assertEqual(result["counts"]["body_bytes"],4194304)
        append_attempt(doc,bodies,items=[],http_status=503)
        self.fatal(doc,bodies)

    def test_canonical_item_size_limit_is_checked_before_http_success(self):
        row=device();row["extra"]=""
        padding=65536-len(encoded(row));row["extra"]="x"*padding
        self.assertEqual(len(encoded(row)),65536)
        doc,bodies=recording(items=[row]);self.assertEqual(len(self.assess(doc,bodies)["observations"]),1)
        row["extra"]+="x"
        doc,bodies=recording(items=[row]);doc["attempts"][0]["http_status"]=503
        self.fatal(doc,bodies)

    def test_depth_boundary_applies_to_failed_and_malformed_json(self):
        def raw(depth):
            return b'{"status":"ok","count":0,"devices":[],"extra":'+b'['*depth+b'0'+b']'*depth+b'}'
        doc,bodies=recording(items=[]);set_body(doc["attempts"][0],bodies,raw(63))
        self.assertEqual(self.assess(doc,bodies)["observations"],[])
        set_body(doc["attempts"][0],bodies,raw(64));doc["attempts"][0]["http_status"]=503
        self.fatal(doc,bodies)
        set_body(doc["attempts"][0],bodies,b'['*65)
        self.fatal(doc,bodies)

    def test_item_count_bounds_and_reused_body_projection_limit(self):
        rows=[device(i) for i in range(1,1001)]
        doc,bodies=recording(items=rows);path=doc["attempts"][0]["body"]["path"]
        for _ in range(3):append_attempt(doc,bodies,items=rows,path=path)
        result=self.assess(doc,bodies)
        self.assertEqual(len(result["observations"]),4000)
        self.assertEqual(result["counts"]["bodies"],1)
        append_attempt(doc,bodies,items=rows,path=path,http_status=503)
        self.fatal(doc,bodies)
        doc,bodies=recording(items=rows+[device(1001)]);doc["attempts"][0]["http_status"]=503
        self.fatal(doc,bodies)
        doc,bodies=recording(items=rows)
        doc["attempts"]*=5
        result=self.assess(doc,bodies)
        self.assertEqual(len(result["observations"]),1000)
        self.assertEqual(result["counts"]["replays"],4)

    def test_attempt_configuration_and_lifecycle_capacity(self):
        doc,bodies=recording(items=[])
        doc["attempts"]*=64
        self.assertEqual(self.assess(doc,bodies)["counts"]["attempt_entries"],64)
        doc["attempts"].append(copy.deepcopy(doc["attempts"][0]));self.fatal(doc,bodies)
        doc,bodies=recording(items=[])
        for version in range(2,17):
            config=copy.deepcopy(doc["configurations"][0]);config["version"]=version
            doc["configurations"].append(config)
            doc["lifecycle"].append({"revision":version,"operation":"configure","after_sequence":0,"configuration_version":version})
        doc["attempts"][0].update(configuration_version=16,lifecycle_revision=16)
        self.assess(doc,bodies)
        config=copy.deepcopy(doc["configurations"][0]);config["version"]=17
        doc["configurations"].append(config);self.fatal(doc,bodies)
        doc,bodies=recording(items=[])
        for revision in range(2,33):
            doc["lifecycle"].append({"revision":revision,"operation":"retire" if revision%2==0 else "reactivate",
                                      "after_sequence":0,"configuration_version":1})
        doc["attempts"][0]["lifecycle_revision"]=32
        result=self.assess(doc,bodies);self.assertEqual(result["receipts"][0]["code"],"source_retired")
        doc["lifecycle"].append({"revision":33,"operation":"reactivate","after_sequence":0,"configuration_version":1})
        self.fatal(doc,bodies)

    def test_unsafe_body_names_cannot_become_paths_or_urls(self):
        for path in ("../outside.json","/tmp/outside.json","nested/response.json","nested\\response.json",
                     "https://example.test/response.json","response.json/../outside.json",".hidden.json","a%2fb.json","a.json\x00"):
            with self.subTest(path=path):
                doc,bodies=recording();raw=next(iter(bodies.values()));bodies={path:raw}
                doc["attempts"][0]["body"]["path"]=path
                self.fatal(doc,bodies)

    def test_local_loader_refuses_manifest_body_and_root_symlinks(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);artifacts=root/'artifacts';artifacts.mkdir()
            doc,bodies=recording();manifest_path=root/'recording.json';manifest_path.write_bytes(encoded(doc))
            body_path=artifacts/next(iter(bodies));body_path.write_bytes(next(iter(bodies.values())))
            self.assertEqual(len(load_recording(manifest_path,artifacts)["observations"]),1)
            original_manifest=manifest_path.read_bytes();original_body=body_path.read_bytes()
            linked_manifest=root/'manifest-link.json';linked_manifest.symlink_to(manifest_path)
            with self.assertRaises((RecordingError,ValueError,OSError)):load_recording(linked_manifest,artifacts)
            linked_root=root/'artifacts-link';linked_root.symlink_to(artifacts,target_is_directory=True)
            with self.assertRaises((RecordingError,ValueError,OSError)):load_recording(manifest_path,linked_root)
            external=root/'outside.json';body_path.rename(external);body_path.symlink_to(external)
            with self.assertRaises((RecordingError,ValueError,OSError)):load_recording(manifest_path,artifacts)
            self.assertEqual(manifest_path.read_bytes(),original_manifest)
            self.assertEqual(external.read_bytes(),original_body)

    def test_cli_refuses_existing_output_and_never_echoes_secret(self):
        from sentinel.__main__ import main
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);doc,bodies=recording();manifest_path=root/'recording.json'
            manifest_path.write_bytes(encoded(doc))
            for path,raw in bodies.items():(root/path).write_bytes(raw)
            output=root/'existing.json';output.write_bytes(b'preserve-me\n')
            args=['librenms','assess','--manifest',str(manifest_path),'--artifacts',str(root),'--output',str(output)]
            with redirect_stdout(io.StringIO()) as out,redirect_stderr(io.StringIO()) as err:
                code=main(args)
            self.assertEqual(code,2);self.assertEqual(output.read_bytes(),b'preserve-me\n')
            self.assertEqual(out.getvalue(),"")
            marker='synthetic-marker-SECRET'
            row=device();row['authpass']=marker
            set_body(doc['attempts'][0],bodies,encoded({'status':'ok','count':1,'devices':[row]}))
            manifest_path.write_bytes(encoded(doc))
            for path,raw in bodies.items():(root/path).write_bytes(raw)
            nonexistent=root/'refused.json';args[-1]=str(nonexistent)
            with redirect_stdout(io.StringIO()) as out,redirect_stderr(io.StringIO()) as err:
                code=main(args)
            self.assertEqual(code,2);self.assertFalse(nonexistent.exists())
            self.assertEqual(out.getvalue(),"")
            self.assertNotIn(marker,err.getvalue())

    def test_undefined_json_values_and_unsafe_unicode_never_escape_safe_failure(self):
        for raw in (b'{"status":"ok","count":1,"devices":[{"hostname":"\\ud800"}]}',
                    b'{"status":"ok","count":1,"devices":[{"hostname":"\\u0000"}]}'):
            with self.subTest(raw=raw):
                doc,bodies=recording();set_body(doc['attempts'][0],bodies,raw)
                try:
                    result=self.assess(doc,bodies)
                except RecordingError as error:
                    self.assertRegex(error.code,r'^[a-z][a-z0-9_]{0,95}$')
                else:
                    self.assertEqual(result['observations'],[])
                    self.assertNotEqual(result['receipts'][0]['status'],'accepted')


if __name__ == "__main__":
    unittest.main()
