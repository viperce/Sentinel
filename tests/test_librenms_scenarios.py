"""Synthetic source-informed LibreNMS observation scenarios; no live API use."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sentinel.librenms import RecordingError, assess_recording, parse_manifest
from librenms_support import (FIXTURES, attempt, body_reference, canonical, configuration,
                              device, encoded, fault, lifecycle, manifest,
                              one_body_recording, read_fixture, replace_body, response)


def assessed(name):
    return assess_recording(*read_fixture(name))


def receipt(result, identity):
    return next(item for item in result["receipts"]
                if item["attempt_id"] == identity and item["replay_of_entry"] is None)


def observations(result, identity):
    return [item for item in result["observations"] if item["attempt_id"] == identity]


class LibreNMSScenarioTests(unittest.TestCase):
    def assert_unknown_boundaries(self, result):
        self.assertEqual(result["coverage"], {"population": "unknown", "transitions": "unknown",
                                               "cross_endpoint_snapshot": False})
        self.assertEqual(result["incident_actions"], [])
        self.assertFalse(result["upstream_authenticated"])
        self.assertFalse(result["synthetic_origin_verified"])

    def test_complete_visible_queries_preserve_seven_observations_and_unknowns(self):
        raw, bodies = read_fixture("complete")
        original_bodies = deepcopy(bodies)
        result = assess_recording(raw, bodies)
        self.assertEqual(result["manifest"], json.loads(raw))
        self.assertEqual(result["manifest_file_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["counts"], {"attempt_entries": 2, "unique_attempts": 2,
                         "replays": 0, "accepted": 2, "failed": 0, "rejected": 0,
                         "observations": 7, "bodies": 2, "body_bytes": sum(map(len, bodies.values()))})
        self.assertEqual(bodies, original_bodies)
        self.assertEqual(len({item["observation_id"] for item in result["observations"]}), 7)
        self.assert_unknown_boundaries(result)

    def test_every_observation_has_exact_body_pointer_and_separate_canonical_item_digest(self):
        raw, bodies = read_fixture("complete")
        result = assess_recording(raw, bodies)
        for item in result["observations"]:
            with self.subTest(item=item["observation_id"]):
                reference = item["raw_reference"]
                body = bodies[reference["path"]]
                self.assertEqual(reference["bytes"], len(body))
                self.assertEqual(reference["sha256"], hashlib.sha256(body).hexdigest())
                _, array, index = reference["json_pointer"].split("/")
                source_item = json.loads(body)[array][int(index)]
                self.assertEqual(item["canonical_item_sha256"], hashlib.sha256(canonical(source_item)).hexdigest())
                self.assertNotEqual(item["canonical_item_sha256"], reference["sha256"])
                self.assertIn("synthetic_extension", source_item)
                self.assertNotIn("synthetic_extension", item["fields"])
                self.assertEqual(item["configuration_sha256"],
                                 hashlib.sha256(canonical(result["manifest"]["configurations"][0])).hexdigest())

    def test_fault_states_and_independent_flags_are_original_claims_not_recovery(self):
        result = assessed("complete")
        faults = [item for item in result["observations"] if item["kind"] == "fault"]
        self.assertEqual([item["values"]["state"] for item in faults], list(range(6)))
        self.assertEqual([item["claim"]["state"] for item in faults],
                         ["clear", "active", "acknowledged", "worse", "better", "changed"])
        self.assertEqual([item["claim"]["upstream_clear"] for item in faults], [True] + [False] * 5)
        self.assertEqual(len({item["entity_id"] for item in faults}), 6)
        self.assertEqual({item["values"]["rule_id"] for item in faults}, {"7"})
        for state, item in enumerate(faults):
            self.assertEqual(item["values"]["open"], state % 2)
            self.assertEqual(item["values"]["alerted"], (state + 2) % 6)
            self.assertIs(type(item["fields"]["state"]), str if state % 2 else int)
            self.assertIs(type(item["fields"]["alerted"]), str)
            self.assertEqual(item["claim"]["physical_recovery"], "unknown")
        self.assert_unknown_boundaries(result)

    def test_fresh_download_and_ping_do_not_refresh_old_poll(self):
        result = assessed("complete")
        item = next(item for item in result["observations"] if item["kind"] == "device")
        self.assertEqual(item["poll_freshness"], {"state": "stale", "reason": "old_poll",
                         "age_microseconds": 3_601_000_000, "threshold_seconds": 300})
        self.assertEqual(item["times"]["last_ping"]["raw"], "2026-12-13T07:59:58.000000Z")
        self.assertEqual(item["capture"]["finished_at"], "2026-12-13T08:00:01Z")
        self.assertEqual(item["times"]["last_poll_attempted"]["raw"], None)
        self.assertEqual(item["times"]["last_poll_attempted"]["utc"], None)

    def test_separate_timestamp_profiles_keep_original_text_and_exact_microseconds(self):
        document, bodies = one_body_recording(items=[device(last_polled="2026-12-13T09:59:00.123456+02:00")])
        item = assess_recording(encoded(document), bodies)["observations"][0]
        self.assertEqual(item["times"]["last_polled"], {"raw": "2026-12-13T09:59:00.123456+02:00",
                         "utc": "2026-12-13T07:59:00.123456Z", "profile": "librenms-device-iso-v1",
                         "time_basis": "embedded_offset"})
        fault_item = next(item for item in assessed("complete")["observations"] if item["kind"] == "fault")
        self.assertEqual(fault_item["times"]["timestamp"], {"raw": "2026-12-13 07:59:00.123456",
                         "utc": "2026-12-13T07:59:00.123456Z", "profile": "librenms-fault-naive-utc-v1",
                         "time_basis": "UTC"})
        self.assertEqual(fault_item["times"]["first_seen"]["raw"], "2026-12-13 07:00:00")
        self.assertEqual(fault_item["times"]["last_seen"]["raw"], "2026-12-13 07:59:30")

    def test_missing_or_future_poll_stays_unknown_regardless_status_and_flags(self):
        for last_polled, reason in [(None, "missing_poll"), ("2026-12-13T08:00:01.000001Z", "future_poll")]:
            for status in (0, 1):
                with self.subTest(last_polled=last_polled, status=status):
                    document, bodies = one_body_recording(items=[device(last_polled=last_polled,
                                                          status=status, ignore=1, disabled=1)])
                    result = assess_recording(encoded(document), bodies)
                    item = result["observations"][0]
                    self.assertEqual(item["poll_freshness"], {"state": "unknown", "reason": reason,
                                     "age_microseconds": None, "threshold_seconds": 300})
                    self.assertEqual(item["values"]["status"], status)
                    self.assertEqual(item["values"]["disabled"], 1)
                    self.assert_unknown_boundaries(result)

    def test_poll_threshold_boundary_is_exact_and_policy_remains_versioned(self):
        for value, expected_age, expected_state in [("2026-12-13T07:55:01Z", 300_000_000, "current"),
                                                   ("2026-12-13T07:55:00.999999Z", 300_000_001, "stale")]:
            with self.subTest(value=value):
                document, bodies = one_body_recording(items=[device(last_polled=value)])
                item = assess_recording(encoded(document), bodies)["observations"][0]
                self.assertEqual(item["poll_freshness"]["state"], expected_state)
                self.assertEqual(item["poll_freshness"]["age_microseconds"], expected_age)
                self.assertEqual(item["configuration_version"], 1)

    def test_naive_fault_time_without_basis_rejects_body_but_null_times_stay_unknown(self):
        document, bodies = one_body_recording("faults", configurations=[configuration(fault_time_basis=None)])
        result = assess_recording(encoded(document), bodies)
        self.assertEqual(result["observations"], [])
        self.assertEqual(result["receipts"][0]["code"], "fault_time_basis_unknown")
        self.assertEqual(result["receipts"][0]["attempt"]["body"], document["attempts"][0]["body"])
        unknown = fault(timestamp=None, last_seen=None)
        unknown.pop("first_seen")
        replace_body(document, bodies, "faults.json", response("faults", [unknown]))
        result = assess_recording(encoded(document), bodies)
        self.assertEqual(result["receipts"][0]["status"], "accepted")
        self.assertNotIn("first_seen", result["observations"][0]["times"])
        self.assertTrue(all(value["utc"] is None for value in result["observations"][0]["times"].values()))
        self.assert_unknown_boundaries(result)

    def test_missing_state_narrow_filters_legacy_alias_and_paging_are_receipted(self):
        for change in ("missing-state", "narrow-state", "severity", "legacy", "paging"):
            with self.subTest(change=change):
                document, bodies = one_body_recording("faults")
                request = document["attempts"][0]["request"]
                if change == "missing-state":
                    del request["query"]["state"]
                elif change == "narrow-state":
                    request["query"]["state"] = "1"
                elif change == "severity":
                    request["query"]["severity"] = "critical"
                elif change == "legacy":
                    request["path"] = "/api/v0/alerts"
                else:
                    request["query"]["page"] = "2"
                result = assess_recording(encoded(document), bodies)
                self.assertEqual(result["counts"]["rejected"], 1)
                self.assertEqual(result["receipts"][0]["code"], "request_profile_unsupported")
                self.assertEqual(result["receipts"][0]["attempt"]["request"], request)
                self.assertEqual(result["observations"], [])
                self.assert_unknown_boundaries(result)

    def test_ordered_timeout_http_partial_unknown_and_source_failures_survive_retry(self):
        raw, bodies = read_fixture("attempts")
        result = assess_recording(raw, bodies)
        self.assertEqual(result["counts"], {"attempt_entries": 11, "unique_attempts": 10,
                         "replays": 1, "accepted": 4, "failed": 5, "rejected": 1,
                         "observations": 3, "bodies": 4, "body_bytes": sum(map(len, bodies.values()))})
        expected_codes = {"devices-1": "transport_timeout", "devices-2": "http_status_unsuccessful",
                          "faults-4": "transport_partial", "faults-8": "transport_unknown",
                          "devices-9": "source_error"}
        for identity, code in expected_codes.items():
            with self.subTest(identity=identity):
                row = receipt(result, identity)
                self.assertEqual(row["status"], "failed")
                self.assertEqual(row["code"], code)
                self.assertEqual(row["observation_ids"], [])
        self.assertEqual([row["attempt"] for row in result["receipts"]], json.loads(raw)["attempts"])
        self.assertIsNone(receipt(result, "devices-1")["first_successful_attempt"])
        self.assertIsNone(receipt(result, "devices-2")["first_successful_attempt"])
        self.assertEqual(receipt(result, "devices-3")["first_successful_attempt"], "devices-3")
        self.assertEqual(receipt(result, "devices-7")["first_successful_attempt"], "devices-3")
        self.assertEqual(receipt(result, "devices-7")["retry_root"], "devices-1")
        self.assertEqual(receipt(result, "faults-5")["retry_root"], "faults-4")
        self.assertIsNone(receipt(result, "faults-4")["first_successful_attempt"])
        self.assertEqual(receipt(result, "faults-5")["first_successful_attempt"], "faults-5")
        self.assert_unknown_boundaries(result)

    def test_completion_preserves_asserted_transport_independently_of_validation(self):
        result = assessed("attempts")
        self.assertIs(receipt(result, "devices-2")["request_completed"], True)
        self.assertIs(receipt(result, "devices-1")["request_completed"], False)
        self.assertIs(receipt(result, "faults-4")["request_completed"], False)
        self.assertIsNone(receipt(result, "faults-8")["request_completed"])
        self.assertIs(receipt(result, "devices-6")["request_completed"], True)
        self.assertEqual(receipt(result, "devices-6")["status"], "rejected")

    def test_exact_attempt_replay_is_retained_without_new_observations(self):
        raw, bodies = read_fixture("attempts")
        result = assess_recording(raw, bodies)
        original, replay = result["receipts"][2:4]
        self.assertEqual(replay["attempt"], original["attempt"])
        self.assertEqual(replay["replay_of_entry"], 3)
        self.assertEqual(replay["entry"], 4)
        self.assertEqual(replay["status"], original["status"])
        self.assertEqual(replay["code"], original["code"])
        self.assertEqual(replay["observation_ids"], [])
        self.assertEqual(len(observations(result, "devices-3")), 1)
        self.assertEqual(assess_recording(raw, bodies), result)

    def test_explicit_retirement_and_reactivation_preserve_prior_evidence_and_context(self):
        result = assessed("attempts")
        retired, resumed = receipt(result, "devices-6"), receipt(result, "devices-7")
        self.assertEqual(retired["code"], "source_retired")
        self.assertEqual(retired["context"]["state"], "retired")
        self.assertEqual(retired["context"]["lifecycle_revision"], 2)
        self.assertEqual(resumed["context"]["state"], "active")
        self.assertEqual(resumed["context"]["lifecycle_revision"], 3)
        self.assertEqual(retired["context"]["configuration_sha256"], resumed["context"]["configuration_sha256"])
        old, new = observations(result, "devices-3")[0], observations(result, "devices-7")[0]
        self.assertEqual(old["entity_id"], new["entity_id"])
        self.assertEqual(old["raw_reference"], new["raw_reference"])
        self.assertNotEqual(old["observation_id"], new["observation_id"])
        self.assertEqual(old["lifecycle_revision"], 1)
        self.assertEqual(new["lifecycle_revision"], 3)
        self.assert_unknown_boundaries(result)

    def test_empty_visible_success_emits_nothing_and_cannot_erase_earlier_observations(self):
        result = assessed("attempts")
        empty = receipt(result, "devices-10")
        self.assertEqual(empty["status"], "accepted")
        self.assertEqual(empty["observation_ids"], [])
        self.assertEqual(len(result["observations"]), 3)
        self.assertEqual(len(observations(result, "devices-3")), 1)
        self.assert_unknown_boundaries(result)

    def test_device_rename_visibility_and_new_fault_recurrence_keep_native_identity(self):
        result = assessed("history")
        self.assertEqual(result["counts"]["observations"], 9)
        before, renamed = observations(result, "devices-1")[0], observations(result, "devices-3")[0]
        self.assertEqual(before["entity_id"], renamed["entity_id"])
        self.assertNotEqual(before["fields"]["hostname"], renamed["fields"]["hostname"])
        self.assertNotEqual(before["visibility_profile"], renamed["visibility_profile"])
        self.assertEqual([before["configuration_version"], renamed["configuration_version"]], [1, 2])
        earlier, later = observations(result, "faults-2"), observations(result, "faults-4")
        self.assertEqual({item["values"]["id"] for item in earlier}, {"101", "102"})
        self.assertEqual({item["values"]["id"] for item in later}, {"101", "103"})
        self.assertEqual(earlier[0]["entity_id"], later[0]["entity_id"])
        self.assertNotEqual(earlier[0]["entity_id"], later[1]["entity_id"])
        self.assertEqual(earlier[0]["values"]["entity_id"], later[1]["values"]["entity_id"])
        self.assert_unknown_boundaries(result)

    def test_explicit_generation_switch_changes_identity_without_rewriting_previous_context(self):
        raw, bodies = read_fixture("history")
        document = json.loads(raw)
        result = assess_recording(raw, bodies)
        old, new = observations(result, "devices-3")[0], observations(result, "devices-5")[0]
        self.assertEqual(old["raw_reference"], new["raw_reference"])
        self.assertEqual(old["values"], new["values"])
        self.assertNotEqual(old["entity_id"], new["entity_id"])
        self.assertEqual(old["entity"]["generation"], "fixture-generation-1")
        self.assertEqual(new["entity"]["generation"], "fixture-generation-2")
        self.assertEqual(result["manifest"]["configurations"], document["configurations"])
        self.assertEqual(result["manifest"]["lifecycle"], document["lifecycle"])
        self.assertEqual([row["context"]["configuration_version"] for row in result["receipts"]], [1, 1, 2, 2, 3, 3])
        self.assert_unknown_boundaries(result)

    def test_sequence_boundaries_do_not_infer_lifecycle_from_capture_clock_order(self):
        raw, bodies = read_fixture("history")
        document = json.loads(raw)
        for item in document["attempts"]:
            minute = 10 - item["sequence"]
            item["started_at"] = f"2026-12-13T08:{minute:02}:00Z"
            item["finished_at"] = f"2026-12-13T08:{minute:02}:01Z"
        result = assess_recording(encoded(document), bodies)
        self.assertEqual([row["context"]["configuration_version"] for row in result["receipts"]], [1, 1, 2, 2, 3, 3])
        self.assertEqual([row["context"]["lifecycle_revision"] for row in result["receipts"]], [1, 1, 2, 2, 3, 3])
        self.assertEqual(result["counts"]["accepted"], 6)
        self.assert_unknown_boundaries(result)

    def test_unseen_fault_device_stays_an_unresolved_reference(self):
        result = assessed("attempts")
        fault_item = observations(result, "faults-5")[0]
        self.assertEqual(fault_item["device_reference"]["entity"]["native_id"], "999")
        self.assertEqual(fault_item["device_reference"]["resolution"], "unknown")
        self.assertFalse(fault_item["device_reference"]["cross_endpoint_snapshot"])
        self.assertNotIn(fault_item["device_reference"]["entity_id"],
                         {item["entity_id"] for item in result["observations"] if item["kind"] == "device"})
        self.assertEqual(receipt(result, "devices-1")["status"], "failed")
        self.assert_unknown_boundaries(result)

    def test_array_reordering_changes_evidence_positions_without_changing_entity_ids(self):
        rows = [device(1), device(2, hostname="second-router.example.test")]
        first = encoded(response("devices", rows))
        second = encoded(response("devices", list(reversed(rows))))
        document = manifest([attempt(1, path="first.json", raw=first),
                             attempt(2, path="second.json", raw=second)])
        result = assess_recording(encoded(document), {"first.json": first, "second.json": second})
        a = {item["entity"]["native_id"]: item for item in observations(result, "devices-1")}
        b = {item["entity"]["native_id"]: item for item in observations(result, "devices-2")}
        for native in a:
            self.assertEqual(a[native]["entity_id"], b[native]["entity_id"])
            self.assertNotEqual(a[native]["raw_reference"]["json_pointer"], b[native]["raw_reference"]["json_pointer"])
            self.assertNotEqual(a[native]["observation_id"], b[native]["observation_id"])
        self.assertEqual(result["counts"]["observations"], 4)

    def test_numeric_and_canonical_string_ids_normalize_but_original_scalars_survive(self):
        first = encoded(response("devices", [device(1)]))
        second = encoded(response("devices", [device("1")]))
        document = manifest([attempt(1, path="first.json", raw=first),
                             attempt(2, path="second.json", raw=second)])
        result = assess_recording(encoded(document), {"first.json": first, "second.json": second})
        a, b = result["observations"]
        self.assertEqual(a["entity_id"], b["entity_id"])
        self.assertEqual(a["values"]["device_id"], b["values"]["device_id"])
        self.assertIs(type(a["fields"]["device_id"]), int)
        self.assertIs(type(b["fields"]["device_id"]), str)

    def test_scope_source_and_generation_independently_separate_native_identity(self):
        document, bodies = one_body_recording()
        original = assess_recording(encoded(document), bodies)["observations"][0]
        for dimension in ("scope", "source_instance", "generation"):
            with self.subTest(dimension=dimension):
                changed = deepcopy(document)
                if dimension == "generation":
                    changed["configurations"][0][dimension] = "another-explicit-generation"
                else:
                    changed[dimension] = "another-fixture-context"
                result = assess_recording(encoded(changed), bodies)
                self.assertNotEqual(result["observations"][0]["entity_id"], original["entity_id"])
                self.assertEqual(result["observations"][0]["entity"]["native_id"], original["entity"]["native_id"])

    def test_failed_retry_replay_is_retained_and_never_becomes_retroactive_success(self):
        document, bodies = one_body_recording()
        good = document["attempts"][0]
        bad = attempt(1, transport_status="failed", http_status=None, failure_code="timeout")
        success = deepcopy(good)
        success.update(sequence=2, attempt_id="devices-2", retry_of="devices-1")
        document["attempts"] = [bad, success, deepcopy(bad)]
        result = assess_recording(encoded(document), bodies)
        first, successful, replay = result["receipts"]
        self.assertEqual(first["status"], "failed")
        self.assertEqual(replay["status"], "failed")
        self.assertEqual(replay["replay_of_entry"], 1)
        self.assertIsNone(first["first_successful_attempt"])
        self.assertIsNone(replay["first_successful_attempt"])
        self.assertEqual(successful["first_successful_attempt"], "devices-2")
        self.assertEqual(result["counts"]["observations"], 1)

    def test_branched_retry_preserves_first_success_known_for_its_root(self):
        document, bodies = one_body_recording()
        good = document["attempts"][0]
        bad = attempt(1, transport_status="failed", http_status=None, failure_code="timeout")
        b, c = deepcopy(good), deepcopy(good)
        b.update(sequence=2, attempt_id="devices-2", retry_of="devices-1")
        c.update(sequence=3, attempt_id="devices-3", retry_of="devices-1")
        document["attempts"] = [bad, b, c]
        result = assess_recording(encoded(document), bodies)
        self.assertIsNone(result["receipts"][0]["first_successful_attempt"])
        self.assertEqual(result["receipts"][1]["first_successful_attempt"], "devices-2")
        self.assertEqual(result["receipts"][2]["first_successful_attempt"], "devices-2")
        self.assertEqual(result["receipts"][2]["retry_root"], "devices-1")
        self.assertEqual(result["counts"]["observations"], 2)

    def test_incomplete_json_and_count_rejections_keep_other_attempt_evidence(self):
        for value, code in [(b'{"status": "ok",', "body_json_invalid"),
                            (encoded(response("devices", [device()], count=2)), "body_count_mismatch")]:
            with self.subTest(code=code):
                document, bodies = one_body_recording()
                document["attempts"].append(attempt(2, path="bad.json", raw=value))
                bodies["bad.json"] = value
                result = assess_recording(encoded(document), bodies)
                self.assertEqual(result["counts"]["observations"], 1)
                self.assertEqual(result["receipts"][1]["code"], code)
                self.assertEqual(result["receipts"][1]["attempt"]["body"], body_reference("bad.json", value))
                self.assert_unknown_boundaries(result)

    def test_file_loader_is_read_only_and_unrelated_files_are_not_loaded(self):
        from sentinel.librenms_cli import load_recording
        raw, bodies = read_fixture("complete")
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            manifest_path = directory / "manifest.json"
            manifest_path.write_bytes(raw)
            for path, value in bodies.items():
                (directory / path).write_bytes(value)
            (directory / "undeclared.txt").write_text("Entirely synthetic unrelated file", encoding="utf-8")
            before = {path.name: path.read_bytes() for path in directory.iterdir()}
            result = load_recording(manifest_path, directory)
            self.assertEqual(result, assess_recording(raw, bodies))
            self.assertEqual(before, {path.name: path.read_bytes() for path in directory.iterdir()})

    def test_all_committed_fixture_sources_remain_unchanged_after_assessment(self):
        for name in ("complete", "history", "attempts"):
            with self.subTest(name=name):
                directory = FIXTURES / name
                before = {path.name: path.read_bytes() for path in directory.iterdir()}
                raw, bodies = read_fixture(name)
                self.assertEqual(parse_manifest(raw), json.loads(raw))
                a = assess_recording(raw, bodies)
                b = assess_recording(raw, dict(reversed(list(bodies.items()))))
                self.assertEqual(a, b)
                self.assertEqual(before, {path.name: path.read_bytes() for path in directory.iterdir()})
                self.assert_unknown_boundaries(a)


if __name__ == "__main__":
    unittest.main()
