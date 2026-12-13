"""P01-P03/P05: synthetic optional provenance; original evidence stays exact."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from sentinel.execution_provenance import (
    ProvenanceError, canonical_reference, file_reference, parse_descriptor,
    validate_provenance,
)
from sentinel.librenms import assess_recording
from librenms_support import canonical, one_body_recording, read_fixture
from provenance_support import declared_build, descriptor, encoded


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/execution-provenance"


def golden(name="complete", *, compact=False):
    raw_manifest, bodies = read_fixture(name)
    stem = name + (".compact" if compact else "")
    raw_assessment = (FIXTURES / (stem + ".assessment.json")).read_bytes()
    raw_descriptor = (FIXTURES / (stem + ".unknown.json")).read_bytes()
    return raw_descriptor, raw_assessment, raw_manifest, bodies


def identity_context(value):
    return [{key: item[key] for key in
             ("observation_id", "entity_id", "entity", "configuration_sha256",
              "configuration_version", "lifecycle_revision", "raw_reference",
              "canonical_item_sha256", "attempt_id", "attempt_sequence")}
            for item in value["observations"]]


class ExecutionProvenanceScenarioTests(unittest.TestCase):
    def assert_unknown_boundaries(self, result):
        self.assertEqual(result["schema"], "sentinel.execution-provenance.validation")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["current_verifier"]["build"], {"status": "unknown"})
        self.assertIs(result["current_verifier"]["automatic_build_capture"], False)
        self.assertEqual(result["historical_ingestion_build"], {"status": "unknown"})
        self.assertEqual(result["coverage"], {"population": "unknown", "transitions": "unknown",
                                               "cross_endpoint_snapshot": False})
        self.assertEqual(result["incident_actions"], [])
        self.assertEqual(set(result["assurance"]), {"source_authenticated", "synthetic_origin_verified",
            "execution_attested", "historical_ingestion_attributed", "ledger_reverified"})
        for value in result["assurance"].values():
            self.assertIs(value, False)

    def test_p01_omitted_descriptor_measures_exact_subject_with_unknown_build(self):
        _, assessment, manifest, bodies = golden()
        result = validate_provenance(None, assessment, manifest, bodies)
        self.assertEqual(result["descriptor_status"], "absent")
        self.assertIsNone(result["descriptor_file"])
        self.assertEqual(result["producer_build"], {"status": "unknown"})
        self.assertEqual(result["validation"], {"artifact_binding": "measured",
            "assessment_semantics": "not_reassessed", "module_inventory": "not_declared"})
        self.assertEqual(result["subject"], descriptor(assessment, manifest, bodies)["subject"])
        self.assertEqual(result["current_verifier"]["operation"], "artifact_inspection")
        self.assert_unknown_boundaries(result)

    def test_p01_explicit_unknown_descriptor_matches_without_guessing_a_version(self):
        raw_descriptor, assessment, manifest, bodies = golden()
        result = validate_provenance(raw_descriptor, assessment, manifest, bodies, reassess=True)
        self.assertEqual(result["descriptor_status"], "validated")
        self.assertEqual(result["descriptor_file"], file_reference(raw_descriptor))
        self.assertEqual(result["producer_build"], {"status": "unknown"})
        self.assertEqual(result["validation"], {"artifact_binding": "matched",
            "assessment_semantics": "reproduced_by_current_verifier", "module_inventory": "not_declared"})
        self.assertEqual(result["current_verifier"]["operation"], "librenms_reassessment")
        self.assert_unknown_boundaries(result)

    def test_p01_no_descriptor_and_explicit_unknown_keep_identical_subject(self):
        arguments = golden()
        explicit = validate_provenance(*arguments, reassess=True)
        omitted = validate_provenance(None, *arguments[1:], reassess=True)
        self.assertEqual(explicit["subject"], omitted["subject"])
        self.assertEqual(explicit["assessment_canonical"], omitted["assessment_canonical"])
        self.assertEqual(explicit["producer_build"], omitted["producer_build"])

    def test_p02_two_declared_builds_change_provenance_only(self):
        _, assessment, manifest, bodies = golden()
        before = identity_context(json.loads(assessment))
        results = []
        for marker in ("a", "b"):
            raw = (FIXTURES / ("complete.declared-" + marker + ".json")).read_bytes()
            result = validate_provenance(raw, assessment, manifest, bodies, reassess=True)
            self.assertEqual(result["producer_build"], declared_build(marker))
            self.assertEqual(result["validation"]["module_inventory"], "declared_only")
            self.assert_unknown_boundaries(result)
            results.append(result)
        self.assertNotEqual(results[0]["producer_build"]["inventory_sha256"],
                            results[1]["producer_build"]["inventory_sha256"])
        self.assertNotEqual(results[0]["descriptor_file"], results[1]["descriptor_file"])
        self.assertEqual(results[0]["assessment_canonical"], results[1]["assessment_canonical"])
        self.assertEqual(results[0]["subject"], results[1]["subject"])
        self.assertEqual(identity_context(assess_recording(manifest, bodies)), before)

    def test_p02_matching_fictional_module_files_does_not_attest_the_process(self):
        _, assessment, manifest, bodies = golden()
        raw = (FIXTURES / "complete.declared-a.json").read_bytes()
        build = json.loads(raw)["build"]
        files = {item["path"]: ("# synthetic declared module a " + item["path"] + "\n").encode()
                 for item in build["inventory"]["modules"]}
        original = deepcopy(files)
        result = validate_provenance(raw, assessment, manifest, bodies, module_files=files,
                                     reassess=True)
        self.assertEqual(result["validation"]["module_inventory"], "supplied_files_match")
        self.assertEqual(result["producer_build"]["status"], "declared")
        self.assertEqual(files, original)
        self.assert_unknown_boundaries(result)

    def test_p02_declared_labels_and_times_never_backfill_historical_builds(self):
        _, assessment, manifest, bodies = golden()
        build = declared_build()
        build.update(package_version="0.0.10", git_commit="a" * 40, git_dirty=True,
            distribution={"kind": "wheel", "bytes": 1234, "sha256": "b" * 64},
            environment={"implementation": "CPython", "python_version": "3.11.8", "platform": "synthetic-lab"})
        document = descriptor(assessment, manifest, bodies, build)
        document["observation"]["recorded_at"] = "2099-12-31T23:59:59.999999Z"
        result = validate_provenance(encoded(document), assessment, manifest, bodies, reassess=True)
        self.assertEqual(result["producer_build"], build)
        self.assertEqual(result["subject"], json.loads(golden()[0])["subject"])
        self.assert_unknown_boundaries(result)

    def test_p03_static_assessment_fixtures_reproduce_original_parser_bytes(self):
        for name in ("complete", "history", "attempts"):
            with self.subTest(recording=name):
                raw_descriptor, assessment, manifest, bodies = golden(name)
                self.assertEqual(encoded(assess_recording(manifest, bodies)), assessment)
                self.assertEqual(parse_descriptor(raw_descriptor), descriptor(assessment, manifest, bodies))
                self.assertEqual(json.loads(assessment)["manifest_file_sha256"],
                                 hashlib.sha256(manifest).hexdigest())

    def test_p03_all_fixture_references_accounting_and_context_survive_both_modes(self):
        for name in ("complete", "history", "attempts"):
            for reassess in (False, True):
                with self.subTest(recording=name, reassess=reassess):
                    arguments = golden(name)
                    before = deepcopy(arguments)
                    result = validate_provenance(*arguments, reassess=reassess)
                    self.assertEqual(arguments, before)
                    self.assertEqual(result["subject"], json.loads(arguments[0])["subject"])
                    self.assertEqual(result["assessment_canonical"], canonical_reference(json.loads(arguments[1])))
                    self.assertEqual(result["subject"]["accounting"], json.loads(arguments[1])["counts"])
                    self.assert_unknown_boundaries(result)

    def test_p03_history_retains_configuration_versions_generations_and_exact_receipts(self):
        arguments = golden("history")
        original = json.loads(arguments[1])
        validate_provenance(*arguments, reassess=True)
        reproduced = assess_recording(arguments[2], arguments[3])
        self.assertEqual(canonical(reproduced), canonical(original))
        self.assertEqual(identity_context(reproduced), identity_context(original))
        self.assertEqual(reproduced["receipts"], original["receipts"])
        self.assertEqual(len(original["manifest"]["configurations"]), 3)
        self.assertEqual({item["configuration_version"] for item in original["observations"]}, {1, 2, 3})
        self.assertEqual({item["entity"]["generation"] for item in original["observations"]},
                         {"fixture-generation-1", "fixture-generation-2"})

    def test_p03_failure_retry_replay_retirement_and_reactivation_remain_complete(self):
        arguments = golden("attempts")
        original = json.loads(arguments[1])
        result = validate_provenance(*arguments, reassess=True)
        self.assertEqual(result["subject"]["accounting"], {"attempt_entries": 11,
            "unique_attempts": 10, "replays": 1, "accepted": 4, "failed": 5,
            "rejected": 1, "observations": 3, "bodies": 4, "body_bytes": 1326})
        rows = {row["attempt_id"]: row for row in original["receipts"] if row["replay_of_entry"] is None}
        self.assertIsNone(rows["devices-1"]["first_successful_attempt"])
        self.assertIsNone(rows["devices-2"]["first_successful_attempt"])
        self.assertEqual(rows["devices-7"]["first_successful_attempt"], "devices-3")
        self.assertEqual(rows["devices-6"]["code"], "source_retired")
        self.assertEqual(original["receipts"][3]["replay_of_entry"], 3)
        self.assertEqual(original["receipts"][3]["observation_ids"], [])
        self.assertEqual(original["manifest"]["lifecycle"][1]["operation"], "retire")
        self.assertEqual(original["manifest"]["lifecycle"][2]["operation"], "reactivate")
        self.assertEqual(encoded(assess_recording(arguments[2], arguments[3])), arguments[1])
        self.assert_unknown_boundaries(result)

    def test_p03_all_failed_assessment_is_a_valid_subject_without_fabricated_output(self):
        document, bodies = one_body_recording()
        document["attempts"][0].update(transport_status="failed", failure_code="timeout", http_status=None)
        manifest = encoded(document)
        assessment = encoded(assess_recording(manifest, bodies))
        raw_descriptor = encoded(descriptor(assessment, manifest, bodies))
        result = validate_provenance(raw_descriptor, assessment, manifest, bodies, reassess=True)
        self.assertEqual(result["subject"]["accounting"]["failed"], 1)
        self.assertEqual(result["subject"]["accounting"]["observations"], 0)
        self.assertEqual(json.loads(assessment)["observations"], [])
        self.assert_unknown_boundaries(result)

    def test_p03_binding_only_does_not_claim_semantic_verification_of_changed_fields(self):
        _, assessment, manifest, bodies = golden()
        altered = json.loads(assessment)
        device = next(item for item in altered["observations"] if item["kind"] == "device")
        device["fields"]["hostname"] = "synthetic-altered.example.test"
        device["values"]["hostname"] = "synthetic-altered.example.test"
        supplied = encoded(altered)
        raw_descriptor = encoded(descriptor(supplied, manifest, bodies))
        binding = validate_provenance(raw_descriptor, supplied, manifest, bodies)
        self.assertEqual(binding["validation"]["assessment_semantics"], "not_reassessed")
        self.assert_unknown_boundaries(binding)
        with self.assertRaises(ProvenanceError) as raised:
            validate_provenance(raw_descriptor, supplied, manifest, bodies, reassess=True)
        self.assertEqual(raised.exception.code, "reassessment_mismatch")

    def test_p03_returned_metadata_is_detached_from_future_calls(self):
        arguments = golden("attempts")
        first = validate_provenance(*arguments)
        first["subject"]["accounting"]["failed"] = 0
        first["coverage"]["population"] = "complete"
        first["assurance"]["source_authenticated"] = True
        second = validate_provenance(*arguments)
        self.assertEqual(second["subject"]["accounting"]["failed"], 5)
        self.assert_unknown_boundaries(second)

    def test_p05_pretty_and_compact_artifacts_keep_distinct_raw_references(self):
        pretty = golden()
        compact = golden(compact=True)
        self.assertNotEqual(pretty[1], compact[1])
        first = validate_provenance(*pretty, reassess=True)
        second = validate_provenance(*compact, reassess=True)
        self.assertNotEqual(first["subject"]["assessment"], second["subject"]["assessment"])
        self.assertEqual(first["assessment_canonical"], second["assessment_canonical"])
        for key in ("manifest", "bodies", "recording_canonical_sha256", "accounting"):
            self.assertEqual(first["subject"][key], second["subject"][key])
        self.assertEqual(identity_context(json.loads(pretty[1])), identity_context(json.loads(compact[1])))

    def test_p05_original_manifest_whitespace_changes_raw_binding_not_event_identity(self):
        _, assessment, manifest, bodies = golden()
        changed_manifest = b"\n" + manifest + b" "
        changed_assessment = encoded(assess_recording(changed_manifest, bodies))
        changed_descriptor = encoded(descriptor(changed_assessment, changed_manifest, bodies))
        result = validate_provenance(changed_descriptor, changed_assessment, changed_manifest, bodies,
                                     reassess=True)
        self.assertNotEqual(result["subject"]["manifest"], file_reference(manifest))
        self.assertEqual(result["subject"]["recording_canonical_sha256"],
                         canonical_reference(json.loads(manifest))["sha256"])
        self.assertEqual(identity_context(json.loads(changed_assessment)), identity_context(json.loads(assessment)))
        self.assert_unknown_boundaries(result)

    def test_p05_canonical_reference_preserves_boolean_integer_float_distinctions(self):
        for values in ((False, 0, 0.0), (True, 1, 1.0)):
            with self.subTest(values=repr(values)):
                references = [canonical_reference({"selected": value}) for value in values]
                self.assertEqual(len({value["sha256"] for value in references}), 3)


if __name__ == "__main__":
    unittest.main()
