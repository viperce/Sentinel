"""Strict request/provenance contract regressions using synthetic ledger history."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sentinel import journal
from sentinel.adapters import canonical_json, digest_json
from sentinel.bridge import build_bundle
from sentinel.bridge_contract import (MAX_PROVENANCE_BYTES, MAX_REQUEST_BYTES,
                                      parse_request, validate_provenance)
from sentinel.capture import assess_capture
from sentinel.collection import parse_config
from sentinel.replay import parse_timestamp, strict_json_loads

from collection_support import collection_configuration, jsonl
from support import windows_record


def encoded(value):
    return (canonical_json(value) + "\n").encode()


def request_record(view=None):
    return {
        "schema_version": 1, "case_id": "C3", "description": "Declared synthetic conversion fixture.",
        "scope": "lab-a", "source": "source-a",
        "window": {"start": "2026-01-01T08:00:00Z", "end": "2026-01-01T08:10:00Z"},
        "synthetic": {"statement": "synthetic_fixture_only", "declared_by": "fixture-author",
                      "reason": "All observations were constructed by a local test."},
        "origins": [{"namespace": "synthetic-endpoint.security", "generation": "fixture-generation-1",
                     "reviewed_by": "fixture-author", "reason": "Explicit synthetic stream generation."}],
        "phase_plan": None, "snapshot_at": "2026-01-01T08:30:00Z",
        "expected_state_sha256": "a" * 64 if view is None else view["state_sha256"],
        "expected_evaluation_id": "b" * 64 if view is None else view["evaluation_id"],
    }


def make_history(directory):
    database = directory / "history.sqlite"
    config_a = parse_config(collection_configuration())
    config_other = parse_config(collection_configuration(source="source-b"))
    serial = 0

    def collect(config, rows, minute, raw=None):
        nonlocal serial
        serial += 1
        path = directory / f"input-{serial}.jsonl"
        path.write_bytes(jsonl(rows) if raw is None else raw)
        result = journal.collect(database, config, path,
                                 now=parse_timestamp(f"2026-01-01T08:{minute:02d}:00Z"))
        return path, result

    collect(config_other, [windows_record("90", timestamp="2026-01-01T07:59:00Z")], 0)
    original = windows_record("100", timestamp="2026-01-01T08:00:00.123456700Z")
    outside = windows_record("101", timestamp="2026-01-01T09:00:00.0000001Z")
    first_path, _ = collect(config_a, [original, outside], 10)
    journal.collect(database, config_a, first_path, now=parse_timestamp("2026-01-01T08:11:00Z"))
    journal.collect(database, config_a, directory / "absent.jsonl", now=parse_timestamp("2026-01-01T08:12:00Z"))
    collect(config_a, [], 12, raw=b"not-json\n")
    collect(config_other, [windows_record("91", timestamp="2026-01-01T07:58:00Z")], 12)
    repackaged = deepcopy(original)
    repackaged["id"] = "a-separate-wrapper"
    repackaged["data"]["win"]["system"]["systemTime"] = "2026-01-01T08:00:00.12345670Z"
    collect(config_a, [repackaged], 13)
    changed = collection_configuration()
    changed["collection"]["stale_after_seconds"] += 1
    config_b = parse_config(changed)
    journal.configure(database, config_b, expected_revision=1, reason="Synthetic policy B.",
                      now=parse_timestamp("2026-01-01T08:13:00Z"))
    collect(config_b, [windows_record("102", timestamp="2026-01-01T08:02:00.000000200Z")], 14)
    journal.configure(database, config_a, expected_revision=2, reason="Return to synthetic policy A.",
                      now=parse_timestamp("2026-01-01T08:14:00Z"))
    journal.collect(database, config_a, first_path, now=parse_timestamp("2026-01-01T08:15:00Z"))
    journal.retire(database, "lab-a", "source-a", expected_revision=3, reason="Synthetic pause.",
                   now=parse_timestamp("2026-01-01T08:15:00Z"))
    journal.reactivate(database, "lab-a", "source-a", expected_revision=4, reason="Synthetic resume.",
                       now=parse_timestamp("2026-01-01T08:15:00Z"))
    journal.collect(database, config_a, directory / "still-absent.jsonl", now=parse_timestamp("2026-01-01T08:16:00Z"))
    journal.retire(database, "lab-a", "source-a", expected_revision=5, reason="Synthetic final retirement.",
                   now=parse_timestamp("2026-01-01T08:17:00Z"))
    view = journal.snapshot(database, "lab-a", now=parse_timestamp("2026-01-01T08:30:00Z"))
    return database, view, request_record(view)


class BridgeRequestTests(unittest.TestCase):
    def test_canonical_offsets_and_detached_request(self):
        raw = request_record()
        raw["snapshot_at"] = "2026-01-01T10:30:00+02:00"
        original = deepcopy(raw)
        result = parse_request(raw)
        self.assertEqual(result["snapshot_at"], "2026-01-01T08:30:00+00:00")
        self.assertEqual(result["window"]["start"], "2026-01-01T08:00:00+00:00")
        self.assertEqual(raw, original)
        result["origins"][0]["reason"] = "Separate mutable result."
        self.assertEqual(raw, original)

    def test_every_request_field_is_required_and_unknown_fields_fail(self):
        for key in request_record():
            with self.subTest(key=key):
                raw = request_record()
                del raw[key]
                with self.assertRaises(ValueError):
                    parse_request(raw)
        raw = request_record()
        raw["verified"] = True
        with self.assertRaises(ValueError):
            parse_request(raw)

    def test_synthetic_declaration_is_explicit_and_exact(self):
        for value in (None, True, {}, {"statement": "synthetic_fixture_only"},
                      {"statement": "real_or_synthetic", "declared_by": "operator", "reason": "Local file."}):
            with self.subTest(value=value):
                raw = request_record()
                raw["synthetic"] = value
                with self.assertRaises(ValueError):
                    parse_request(raw)

    def test_request_types_identifiers_and_control_text_fail_closed(self):
        for key, value in (("schema_version", True), ("case_id", []), ("case_id", "C11"),
                           ("scope", "../lab"), ("source", "source/a"), ("source", "é-source"),
                           ("description", " secret"), ("description", "hidden\u202econtrol")):
            with self.subTest(key=key, value=value):
                raw = request_record()
                raw[key] = value
                with self.assertRaises(ValueError):
                    parse_request(raw)

    def test_hashes_require_lowercase_exact_sha256(self):
        for key in ("expected_state_sha256", "expected_evaluation_id"):
            for value in ("A" * 64, "a" * 63, "a" * 65, "g" * 64, None):
                with self.subTest(key=key, value=value):
                    raw = request_record()
                    raw[key] = value
                    with self.assertRaises(ValueError):
                        parse_request(raw)

    def test_window_and_snapshot_keep_core_precision_contract(self):
        for start, end in (("2026-01-01T08:00:00.0000001Z", "2026-01-01T08:10:00Z"),
                           ("2026-01-01T08:00:00Z", "2026-01-01T08:00:00Z"),
                           ("2026-01-01T08:00:00Z", "2026-01-02T08:00:01Z"),
                           ("2026-01-01T08:00:00-00:00", "2026-01-01T08:10:00Z")):
            raw = request_record()
            raw["window"] = {"start": start, "end": end}
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                parse_request(raw)
        raw = request_record()
        raw["snapshot_at"] = "2026-01-01T08:30:00.000000100Z"
        with self.assertRaises(ValueError):
            parse_request(raw)

    def test_origins_require_unique_bounded_explicit_reviews(self):
        for origins in ([], tuple(request_record()["origins"]), request_record()["origins"] * 2,
                        request_record()["origins"] * 33):
            raw = request_record()
            raw["origins"] = origins
            with self.subTest(origins=type(origins)), self.assertRaises(ValueError):
                parse_request(raw)

    def test_phase_plan_preserves_explicit_empty_availability_and_sequence_gaps(self):
        raw = request_record()
        raw["phase_plan"] = {"segments": {"before": "present", "during": "missing", "after": "not_collected"},
                             "assignments": [{"attempt_sequence": 2, "segment": "before"},
                                             {"attempt_sequence": 9, "segment": "after"}],
                             "reason": "Explicit synthetic phase plan."}
        result = parse_request(raw)
        self.assertEqual(result["phase_plan"], raw["phase_plan"])
        result["phase_plan"]["assignments"][0]["segment"] = "after"
        self.assertEqual(raw["phase_plan"]["assignments"][0]["segment"], "before")

    def test_phase_plan_refuses_implicit_unknown_duplicate_or_unordered_assignments(self):
        base = {"segments": {"before": "present", "during": "missing", "after": "present"},
                "assignments": [{"attempt_sequence": 1, "segment": "before"}], "reason": "Explicit."}
        cases = []
        for assignments in ([{"attempt_sequence": True, "segment": "before"}],
                            [{"attempt_sequence": 0, "segment": "before"}],
                            [{"attempt_sequence": 1001, "segment": "before"}],
                            [{"attempt_sequence": 1, "segment": "inferred"}],
                            [{"attempt_sequence": 1, "segment": "before"}] * 2,
                            [{"attempt_sequence": 2, "segment": "before"}, {"attempt_sequence": 1, "segment": "after"}]):
            plan = deepcopy(base)
            plan["assignments"] = assignments
            cases.append(plan)
        plan = deepcopy(base)
        plan["segments"]["during"] = "unknown"
        cases.append(plan)
        plan = deepcopy(base)
        del plan["segments"]["during"]
        cases.append(plan)
        for plan in cases:
            raw = request_record()
            raw["phase_plan"] = plan
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                parse_request(raw)

    def test_request_decoder_rejects_duplicates_nonfinite_utf8_and_depth(self):
        raw = canonical_json(request_record())
        cases = [raw.replace('"schema_version":1', '"schema_version":1,"schema_version":1'),
                 raw.replace('"schema_version":1', '"schema_version":NaN'),
                 b"\xff", "[" * 65 + "0" + "]" * 65]
        for value in cases:
            with self.subTest(value=str(value)[:30]), self.assertRaises(ValueError):
                parse_request(value)

    def test_request_byte_limit_applies_to_valid_bounded_inventory_shapes(self):
        raw = request_record()
        raw["description"] = "d" * 512
        raw["synthetic"]["reason"] = "r" * 512
        raw["origins"] = [{"namespace": f"stream-{i}", "generation": "g1", "reviewed_by": "r" * 128,
                           "reason": "r" * 512} for i in range(32)]
        raw["phase_plan"] = {"segments": dict.fromkeys(("before", "during", "after"), "present"),
                             "assignments": [{"attempt_sequence": i, "segment": "before"} for i in range(1, 1001)],
                             "reason": "r" * 512}
        self.assertGreater(len(encoded(raw)), MAX_REQUEST_BYTES)
        with self.assertRaises(ValueError):
            parse_request(raw)
        with self.assertRaises(ValueError):
            parse_request(encoded(raw))


class BridgeProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name)
        cls.database, cls.view, cls.request = make_history(cls.directory)
        cls.files = build_bundle(cls.database, cls.request)
        cls.provenance = json.loads(cls.files["provenance.json"])

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def check(self, raw=None, files=None):
        files = self.files if files is None else files
        return validate_provenance(self.provenance if raw is None else raw,
                                   manifest_bytes=files["manifest.json"], measurements=files["measurements.jsonl"],
                                   assessment_bytes=files["assessment.json"])

    def resync_files(self, provenance, files, recompute_assessment=False):
        if recompute_assessment:
            manifest = json.loads(files["manifest.json"])
            artifact = manifest["stages"]["sentinel"]["artifact"]
            artifact.update(sha256=hashlib.sha256(files["measurements.jsonl"]).hexdigest(),
                            bytes=len(files["measurements.jsonl"]), records=len(files["measurements.jsonl"].splitlines()))
            files["manifest.json"] = encoded(manifest)
            files["assessment.json"] = encoded(assess_capture(manifest, {"measurements": files["measurements.jsonl"]}))
        for name in ("manifest.json", "measurements.jsonl", "assessment.json"):
            provenance["files"][name]["sha256"] = hashlib.sha256(files[name]).hexdigest()
            provenance["files"][name]["bytes"] = len(files[name])

    def test_retains_exact_gapped_history_failed_attempts_and_retired_state(self):
        result = self.check(self.files["provenance.json"])
        history = result["source_history"]
        self.assertEqual(history["attempts"], [row for row in self.view["attempts"] if row["receipt"]["source"] == "source-a"])
        self.assertEqual([row["receipt"]["sequence"] for row in history["attempts"]], [2, 3, 4, 5, 7, 8, 9, 10])
        self.assertEqual(result["accounting"], {"scope_attempts": 10, "scope_lifecycle_events": 7,
            "retained_source_envelopes": 4, "outside_window_envelopes": 1, "selected_measurements": 3,
            "selected_originals": 2, "attempts_total": 8, "imported_attempts": 5, "rejected_attempts": 1,
            "failed_attempts": 2, "retry_attempts": 3, "committed_batches": 3})
        self.assertFalse(history["current_source"]["active"])
        self.assertEqual(history["current_source"]["configuration_version"], 3)
        self.assertEqual([row["configuration_version"] for row in history["configuration_versions"]], [1, 2, 3])

    def test_first_commit_includes_repackaged_retry_and_ignores_later_identical_retry(self):
        first = [row["first_commit"]["attempt_sequence"] for row in self.provenance["measurements"]]
        self.assertEqual(first, [2, 7, 8])
        receipts = {row["receipt"]["sequence"]: row["receipt"] for row in self.provenance["source_history"]["attempts"]}
        self.assertTrue(receipts[7]["is_retry"])
        measurements = [json.loads(line) for line in self.files["measurements.jsonl"].splitlines()]
        self.assertEqual(measurements[0]["local_attempt_at"], receipts[2]["recorded_at"])
        self.assertNotEqual(measurements[0]["local_attempt_at"], receipts[9]["recorded_at"])
        self.assertEqual([row["submicrosecond_tick"] for row in measurements], [7, 7, 2])

    def test_provenance_result_is_detached(self):
        raw = deepcopy(self.provenance)
        result = self.check(raw)
        result["source_history"]["attempts"][0]["receipt"]["recorded_at"] = "changed"
        self.assertEqual(raw, self.provenance)

    def test_unknown_coverage_and_other_stages_remain_unmeasured(self):
        assessment = json.loads(self.files["assessment.json"])
        self.assertEqual(assessment["coverage"], "unknown")
        self.assertFalse(assessment["real_capture_executed"])
        self.assertTrue(all(row["status"] == "unknown" and row["matched"] is None for row in assessment["comparisons"]))
        for name in ("native", "archive", "alerts"):
            self.assertIsNone(assessment["stages"][name]["records"])
            self.assertIsNone(assessment["stages"][name]["artifact"])

    def test_top_level_fields_versions_and_assertions_are_exact(self):
        for key in self.provenance:
            raw = deepcopy(self.provenance)
            del raw[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                self.check(raw)
        for key, value in (("extra", True), ("schema_version", True), ("bridge_version", "latest"),
                           ("coverage", "complete"), ("real_capture_executed", 0),
                           ("lineage_assurance", "authenticated"), ("accounting_scope", "selected_window_only")):
            raw = deepcopy(self.provenance)
            raw[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(raw)

    def test_snapshot_and_request_binding_cannot_drift(self):
        for key, value in (("state_sha256", "0" * 64), ("evaluation_id", "1" * 64),
                           ("scope", "other"), ("evaluated_at", "2026-01-01T08:30:00Z"),
                           ("database_schema_version", True), ("fingerprint_scope", "selected_source")):
            raw = deepcopy(self.provenance)
            raw["snapshot"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(raw)
        raw = deepcopy(self.provenance)
        raw["request"]["snapshot_at"] = "2026-01-01T08:30:00Z"
        raw["request_sha256"] = digest_json(raw["request"])
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_historical_nonwazuh_version_is_refused(self):
        raw = deepcopy(self.provenance)
        raw["source_history"]["configuration_versions"][0]["adapter"] = "normalized-v2"
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_configuration_normalization_or_current_state_rebinding_is_refused(self):
        raw = deepcopy(self.provenance)
        raw["source_history"]["configuration_versions"][0]["origins"] *= 2
        with self.assertRaises(ValueError):
            self.check(raw)
        raw = deepcopy(self.provenance)
        raw["source_history"]["current_source"]["active"] = True
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_historical_attempt_context_and_lifecycle_barriers_are_bound(self):
        for mutation in ("configuration_version", "lifecycle_revision"):
            raw = deepcopy(self.provenance)
            raw["source_history"]["attempt_contexts"][0][mutation] += 1
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.check(raw)
        raw = deepcopy(self.provenance)
        raw["source_history"]["lifecycle_events"][1]["after_attempt"] = 8
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_failure_records_cannot_be_dropped_without_accounting_mismatch(self):
        raw = deepcopy(self.provenance)
        del raw["source_history"]["attempts"][2]
        del raw["source_history"]["attempt_contexts"][2]
        with self.assertRaises(ValueError):
            self.check(raw)
        raw = deepcopy(self.provenance)
        raw["source_history"]["attempts"][2]["envelopes_added"] = 1
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_batch_context_and_first_committing_receipt_are_preserved(self):
        raw = deepcopy(self.provenance)
        raw["measurements"][0]["first_commit"]["attempt_sequence"] = 9
        with self.assertRaises(ValueError):
            self.check(raw)
        raw = deepcopy(self.provenance)
        raw["source_history"]["batch_contexts"][0]["configuration_version"] = 3
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_retry_receipt_flags_and_committed_counts_remain_consistent(self):
        raw = deepcopy(self.provenance)
        raw["source_history"]["attempts"][4]["receipt"]["is_retry"] = False
        with self.assertRaises(ValueError):
            self.check(raw)
        raw = deepcopy(self.provenance)
        raw["source_history"]["attempts"][1]["envelopes_added"] = 2
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_all_accounting_fields_are_typed_and_reconciled(self):
        for key in self.provenance["accounting"]:
            raw = deepcopy(self.provenance)
            raw["accounting"][key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(raw)
        for key in ("selected_originals", "outside_window_envelopes", "attempts_total", "failed_attempts"):
            raw = deepcopy(self.provenance)
            raw["accounting"][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(raw)

    def test_mapping_digest_raw_reference_and_seventh_tick_mismatches_fail(self):
        for target in ("envelope_sha256", "measurement_sha256"):
            raw = deepcopy(self.provenance)
            raw["measurements"][0][target] = "0" * 64
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.check(raw)
        for field, value in (("submicrosecond_tick", 8), ("raw_reference", {"input_sha256": "0" * 64, "line": 1, "raw_sha256": "1" * 64})):
            raw = deepcopy(self.provenance)
            raw["measurements"][0]["envelope"][field] = value
            raw["measurements"][0]["envelope_sha256"] = digest_json(raw["measurements"][0]["envelope"])
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(raw)

    def test_duplicate_envelope_reference_cannot_manufacture_measurements(self):
        raw = deepcopy(self.provenance)
        item = deepcopy(raw["measurements"][0])
        item["measurement_line"] = 2
        item["measurement_sha256"] = raw["measurements"][1]["measurement_sha256"]
        raw["measurements"][1] = item
        with self.assertRaises(ValueError):
            self.check(raw)

    def test_later_retry_time_in_measurement_fails_even_with_all_file_hashes_updated(self):
        raw = deepcopy(self.provenance)
        files = dict(self.files)
        rows = [json.loads(line) for line in files["measurements.jsonl"].splitlines()]
        rows[0]["local_attempt_at"] = "2026-01-01T08:15:00+00:00"
        lines = [encoded(row) for row in rows]
        files["measurements.jsonl"] = b"".join(lines)
        raw["measurements"][0]["measurement_sha256"] = hashlib.sha256(lines[0]).hexdigest()
        self.resync_files(raw, files, recompute_assessment=True)
        with self.assertRaises(ValueError):
            self.check(raw, files)

    def test_file_inventory_hash_size_and_canonical_bytes_are_enforced(self):
        for name in ("manifest.json", "measurements.jsonl", "assessment.json"):
            raw = deepcopy(self.provenance)
            raw["files"][name]["bytes"] += 1
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.check(raw)
        raw, files = deepcopy(self.provenance), dict(self.files)
        files["manifest.json"] = json.dumps(json.loads(files["manifest.json"]), indent=2).encode() + b"\n"
        self.resync_files(raw, files)
        with self.assertRaises(ValueError):
            self.check(raw, files)

    def test_assessment_is_recomputed_not_trusted_by_its_hash(self):
        raw, files = deepcopy(self.provenance), dict(self.files)
        assessment = json.loads(files["assessment.json"])
        assessment["comparisons"][0]["status"] = "compared"
        files["assessment.json"] = encoded(assessment)
        self.resync_files(raw, files)
        with self.assertRaises(ValueError):
            self.check(raw, files)

    def test_phase_reason_is_bound_even_when_file_hashes_and_assessment_are_updated(self):
        raw, files = deepcopy(self.provenance), dict(self.files)
        manifest = json.loads(files["manifest.json"])
        manifest["stages"]["sentinel"]["reason"] = "A different explanation than the explicit request."
        files["manifest.json"] = encoded(manifest)
        self.resync_files(raw, files, recompute_assessment=True)
        with self.assertRaises(ValueError):
            self.check(raw, files)

    def test_large_decoder_keeps_duplicate_nonfinite_depth_and_encoding_refusal(self):
        text = self.files["provenance.json"].decode()
        cases = [text.replace('"schema_version":1', '"schema_version":1,"schema_version":1', 1),
                 text.replace('"schema_version":1', '"schema_version":NaN', 1),
                 text.replace('"schema_version":1', '"schema_version":1e9999', 1),
                 b"\xff", "[" * 65 + "0" + "]" * 65]
        for value in cases:
            with self.subTest(value=str(value)[:25]), self.assertRaises(ValueError):
                self.check(value)

    def test_provenance_real_byte_limit_and_missing_byte_types_fail(self):
        with self.assertRaises(ValueError):
            self.check(b" " * (MAX_PROVENANCE_BYTES + 1))
        files = dict(self.files)
        files["manifest.json"] = files["manifest.json"].decode()
        with self.assertRaises(ValueError):
            self.check(files=files)

    def test_phases_cover_failures_retries_and_keep_empty_unavailable_phases(self):
        request = deepcopy(self.request)
        sequences = [row["receipt"]["sequence"] for row in self.provenance["source_history"]["attempts"]]
        request["phase_plan"] = {
            "segments": {"before": "present", "during": "missing", "after": "present"},
            "assignments": [{"attempt_sequence": sequence, "segment": "before" if sequence <= 5 else "after"}
                            for sequence in sequences], "reason": "Explicit phase assignment including failure history."}
        files = build_bundle(self.database, request)
        result = self.check(json.loads(files["provenance.json"]), files)
        self.assertEqual(len(result["request"]["phase_plan"]["assignments"]), 8)
        assessment = json.loads(files["assessment.json"])
        self.assertIsNone(assessment["stages"]["sentinel"]["segments"]["during"]["records"])
        self.assertEqual([json.loads(line)["segment"] for line in files["measurements.jsonl"].splitlines()],
                         ["before", "after", "after"])
        raw = json.loads(files["provenance.json"])
        del raw["request"]["phase_plan"]["assignments"][2]
        raw["request_sha256"] = digest_json(raw["request"])
        with self.assertRaises(ValueError):
            self.check(raw, files)

    def test_all_unavailable_empty_window_retains_no_false_measurement(self):
        request = deepcopy(self.request)
        request["window"] = {"start": "2026-01-02T08:00:00Z", "end": "2026-01-02T08:10:00Z"}
        request["phase_plan"] = {
            "segments": {"before": "missing", "during": "not_collected", "after": "missing"},
            "assignments": [{"attempt_sequence": row["receipt"]["sequence"], "segment": "before"}
                            for row in self.provenance["source_history"]["attempts"]],
            "reason": "All phases unavailable in this explicit empty window."}
        files = build_bundle(self.database, request)
        self.check(json.loads(files["provenance.json"]), files)
        self.assertEqual(files["measurements.jsonl"], b"")
        self.assertIsNone(json.loads(files["manifest.json"])["stages"]["sentinel"]["artifact"])

    def test_valid_sidecar_over_one_mib_uses_only_bridge_decoder(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            source = path / "many.jsonl"
            record = windows_record("100", timestamp="2026-01-01T08:00:00.123456700Z")
            source.write_bytes(jsonl([record] * 1000))
            database = path / "many.sqlite"
            journal.collect(database, parse_config(collection_configuration()), source,
                            now=parse_timestamp("2026-01-01T08:10:00Z"))
            view = journal.snapshot(database, "lab-a", now=parse_timestamp("2026-01-01T08:30:00Z"))
            files = build_bundle(database, request_record(view))
            self.assertGreater(len(files["provenance.json"]), 1_048_576)
            self.assertLess(len(files["provenance.json"]), MAX_PROVENANCE_BYTES)
            checked = self.check(files["provenance.json"], files)
            self.assertEqual(checked["accounting"]["selected_measurements"], 1000)
            self.assertEqual(checked["accounting"]["selected_originals"], 1)
            with self.assertRaises(ValueError):
                strict_json_loads(files["provenance.json"], max_bytes=MAX_PROVENANCE_BYTES)


if __name__ == "__main__":
    unittest.main()
