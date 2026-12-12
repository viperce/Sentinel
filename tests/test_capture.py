"""Synthetic capture measurement contracts; no real collector is exercised."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from sentinel import capture

ROOT = Path(__file__).resolve().parents[1]


def measurement(number="100", *, segment="whole", **changes):
    result = {"scope": "capture-lab", "source": "placeholder", "segment": segment,
              "origin": {"namespace": "synthetic-endpoint.security", "generation": "fixture-generation-1", "native_id": number},
              "source_time": "2026-12-12T08:01:00.073081Z", "submicrosecond_tick": 5,
              "event_type": "4625", "principal": "principal:synthetic", "asset": "asset:synthetic-endpoint",
              "logon_type": "3", "upstream_received_at": None, "local_attempt_at": None}
    result.update(changes)
    return result


def fixture(rows=None, *, segments=None):
    segments = segments or ["whole"]
    rows = rows if rows is not None else [measurement(), measurement("101", event_type="4624")]
    manifest = {"schema_version": 1, "case_id": "C1", "execution": "synthetic",
                "description": "Generated unit-test measurements, not live captures", "scope": "capture-lab",
                "window": {"start": "2026-12-12T08:00:00Z", "end": "2026-12-12T08:10:00Z"},
                "origins": [{"namespace": "synthetic-endpoint.security", "generation": "fixture-generation-1",
                             "reviewed_by": "synthetic-reviewer", "reason": "Explicit synthetic stream declaration"}],
                "segments": segments, "stages": {}}
    artifacts = {}
    for name in capture.STAGES:
        stage_rows = deepcopy(rows)
        source = "synthetic-" + name
        for row in stage_rows:
            row["source"] = source
        data = encode(stage_rows)
        identity = "unit_" + name
        artifacts[identity] = data
        manifest["stages"][name] = {"source": source, "selection": "bounded_sample", "captured_at": "2026-12-12T08:15:00Z",
            "segments": {segment: "present" for segment in segments}, "reason": None,
            "artifact": {"id": identity, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "records": len(stage_rows)}}
    return manifest, artifacts


def encode(rows):
    return b"".join(json.dumps(row, sort_keys=True, ensure_ascii=True).encode() + b"\n" for row in rows)


def replace_rows(manifest, artifacts, name, rows):
    for row in rows:
        row["source"] = manifest["stages"][name]["source"]
    data = encode(rows)
    artifact = manifest["stages"][name]["artifact"]
    artifacts[artifact["id"]] = data
    artifact.update({"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "records": len(rows)})


def comparison(result, reference="native", downstream="sentinel", segment="whole"):
    return next(item for item in result["comparisons"] if (item["reference"], item["downstream"], item["segment"])
                == (reference, downstream, segment))


class CaptureTests(unittest.TestCase):
    def test_equal_sample_sets_remain_unknown_coverage_without_real_capture_claim(self):
        manifest, artifacts = fixture()
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(result["status"], "synthetic_assessment")
        self.assertFalse(result["real_capture_executed"])
        self.assertEqual(result["coverage"], "unknown")
        self.assertEqual(comparison(result)["matched"]["count"], 2)
        self.assertEqual(comparison(result)["causal_classification"], "unknown")

    def test_duplicate_delivery_clocks_do_not_multiply_originals_or_change_semantics(self):
        manifest, artifacts = fixture([measurement()])
        rows = [measurement(upstream_received_at="2026-12-12T08:02:00Z", local_attempt_at="2026-12-12T08:03:00Z"),
                measurement(upstream_received_at="2026-12-12T08:04:00Z", local_attempt_at="2026-12-12T08:05:00Z")]
        replace_rows(manifest, artifacts, "sentinel", rows)
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(result["stages"]["sentinel"]["records"], 2)
        self.assertEqual(result["stages"]["sentinel"]["duplicate_measurements"], 1)
        self.assertEqual(comparison(result)["matched"]["count"], 1)
        self.assertEqual(result["stages"]["sentinel"]["timing"]["local_attempt_at"]["last"], "2026-12-12T08:05:00+00:00")
        self.assertEqual(result["stages"]["sentinel"]["timing"]["source_time"]["first"]["submicrosecond_tick"], 5)

    def test_late_delivery_matches_across_segments_without_relabelling_them(self):
        manifest, artifacts = fixture([measurement(segment="before")], segments=["before", "during", "after"])
        replace_rows(manifest, artifacts, "sentinel", [measurement(segment="after")])
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result, segment="all")["matched"]["count"], 1)
        self.assertEqual(comparison(result, segment="before")["reference_only"]["count"], 1)
        self.assertEqual(comparison(result, segment="after")["downstream_only"]["count"], 1)
        self.assertEqual(comparison(result, segment="before")["causal_classification"], "unknown")

    def test_missing_stage_is_unknown_not_an_empty_success(self):
        manifest, artifacts = fixture()
        stage = manifest["stages"]["archive"]
        del artifacts[stage["artifact"]["id"]]
        stage.update({"artifact": None, "captured_at": None, "segments": {"whole": "not_collected"}, "reason": "Synthetic archives unavailable"})
        result = capture.assess_capture(manifest, artifacts)
        row = comparison(result, downstream="archive")
        self.assertEqual(row["status"], "unknown")
        self.assertIsNone(row["matched"])
        self.assertIsNone(result["stages"]["archive"]["records"])

    def test_missing_segment_prevents_aggregate_completeness_claim(self):
        manifest, artifacts = fixture([measurement(segment="before")], segments=["before", "during", "after"])
        stage = manifest["stages"]["sentinel"]
        stage["segments"]["during"] = "missing"
        stage["reason"] = "No measurement of restart interval"
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result, segment="all")["status"], "unknown")
        self.assertEqual(comparison(result, segment="before")["matched"]["count"], 1)
        self.assertIsNone(result["stages"]["sentinel"]["segments"]["during"]["unique_originals"])

    def test_present_empty_sample_is_measured_and_selection_is_not_loss_attribution(self):
        manifest, artifacts = fixture()
        replace_rows(manifest, artifacts, "sentinel", [])
        manifest["stages"]["sentinel"]["selection"] = "filtered"
        result = capture.assess_capture(manifest, artifacts)
        row = comparison(result)
        self.assertEqual(row["status"], "compared")
        self.assertEqual(row["reference_only"]["count"], 2)
        self.assertEqual(row["downstream_selection"], "filtered")
        self.assertEqual(row["causal_classification"], "unknown")
        self.assertEqual(result["stages"]["sentinel"]["records"], 0)

    def test_original_content_conflict_is_reported_instead_of_matching_by_id(self):
        manifest, artifacts = fixture([measurement()])
        replace_rows(manifest, artifacts, "sentinel", [measurement(submicrosecond_tick=6)])
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result)["matched"]["count"], 0)
        self.assertEqual(comparison(result)["content_conflicts"]["count"], 1)
        self.assertEqual(result["coverage"], "unknown")

    def test_within_artifact_conflict_cannot_be_silently_overwritten(self):
        manifest, artifacts = fixture()
        replace_rows(manifest, artifacts, "archive", [measurement(), measurement(event_type="4624")])
        with self.assertRaises(ValueError):
            capture.assess_capture(manifest, artifacts)

    def test_explicit_generations_stay_distinct_without_automatic_inference(self):
        manifest, artifacts = fixture([measurement()])
        manifest["origins"].append({"namespace": "synthetic-endpoint.security", "generation": "fixture-generation-2",
                                  "reviewed_by": "synthetic-reviewer", "reason": "Explicit synthetic reset assertion"})
        row = measurement()
        row["origin"]["generation"] = "fixture-generation-2"
        replace_rows(manifest, artifacts, "sentinel", [row])
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result)["matched"]["count"], 0)
        self.assertEqual(comparison(result)["reference_only"]["count"], 1)
        self.assertEqual(comparison(result)["downstream_only"]["count"], 1)
        self.assertEqual(result["origins"], manifest["origins"])

    def test_out_of_scope_source_or_origin_measurement_is_refused(self):
        for change in ("scope", "source", "origin"):
            with self.subTest(change=change):
                manifest, artifacts = fixture([measurement()])
                row = json.loads(artifacts["unit_native"])
                if change == "origin":
                    row[change]["namespace"] = "unreviewed-stream"
                else:
                    row[change] = "different"
                data = encode([row])
                artifacts["unit_native"] = data
                manifest["stages"]["native"]["artifact"].update({"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
                with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_hash_size_count_and_artifact_inventory_must_match_exactly(self):
        for change in ("hash", "bytes", "records", "missing", "extra"):
            with self.subTest(change=change):
                manifest, artifacts = fixture()
                entry = manifest["stages"]["native"]["artifact"]
                if change == "hash":entry["sha256"] = "0" * 64
                elif change == "bytes":entry["bytes"] += 1
                elif change == "records":entry["records"] += 1
                elif change == "missing":del artifacts["unit_native"]
                else:artifacts["unused"] = b""
                with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_artifact_ids_are_never_paths_or_urls(self):
        for value in ("../source", "file.jsonl", "a/b", "a\\b", "/tmp/x", "https://example.invalid/data", ".hidden", "a b"):
            with self.subTest(value=value):
                manifest, _ = fixture()
                manifest["stages"]["native"]["artifact"]["id"] = value
                with self.assertRaises(ValueError):capture.parse_manifest(manifest)

    def test_source_window_has_half_open_100ns_boundaries(self):
        for stamp, tick, accepted in (("2026-12-12T08:00:00Z", 0, True),
                                      ("2026-12-12T08:09:59.999999Z", 9, True),
                                      ("2026-12-12T08:10:00Z", 0, False),
                                      ("2026-12-12T08:10:00Z", 1, False),
                                      ("2026-12-12T07:59:59.999999Z", 9, False)):
            with self.subTest(stamp=stamp, tick=tick):
                manifest, artifacts = fixture([measurement(source_time=stamp, submicrosecond_tick=tick)])
                if accepted:self.assertEqual(comparison(capture.assess_capture(manifest, artifacts))["matched"]["count"], 1)
                else:
                    with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_equivalent_time_offsets_match_but_normalized_profile_is_strict(self):
        manifest, artifacts = fixture([measurement()])
        replace_rows(manifest, artifacts, "sentinel", [measurement(source_time="2026-12-12T10:01:00.073081+02:00")])
        self.assertEqual(comparison(capture.assess_capture(manifest, artifacts))["matched"]["count"], 1)
        for change in ({"source_time": "2026-12-12T08:01:00.0730815Z"}, {"submicrosecond_tick": True},
                       {"submicrosecond_tick": 10}, {"upstream_received_at": "2026-12-12T08:03:00.0000000Z"}):
            manifest, artifacts = fixture([measurement(**change)])
            with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_manifest_is_detached_and_assessment_does_not_mutate_inputs(self):
        manifest, artifacts = fixture()
        before = deepcopy(manifest), dict(artifacts)
        parsed = capture.parse_manifest(manifest)
        parsed["origins"][0]["generation"] = "changed"
        parsed["stages"]["native"]["segments"]["whole"] = "missing"
        capture.assess_capture(manifest, artifacts)
        self.assertEqual((manifest, artifacts), before)

    def test_blank_extra_and_duplicate_json_fields_are_not_unmeasured_records(self):
        for data in (b"\n", b'{"scope":"a","scope":"b"}\n', b'{"value":NaN}\n'):
            manifest, artifacts = fixture()
            artifacts["unit_native"] = data
            manifest["stages"]["native"]["artifact"].update({"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "records": 1})
            with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)
        manifest, artifacts = fixture()
        rows = [measurement()]
        rows[0]["unknown_field"] = "not silently ignored"
        replace_rows(manifest, artifacts, "native", rows)
        with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_manifest_and_artifact_resource_bounds_are_enforced(self):
        manifest, artifacts = fixture()
        for constant, maximum in (("MAX_MANIFEST_BYTES", 50), ("MAX_ARTIFACT_BYTES", 20),
                                  ("MAX_TOTAL_ARTIFACT_BYTES", 20), ("MAX_RECORDS_PER_ARTIFACT", 1),
                                  ("MAX_TOTAL_RECORDS", 1), ("MAX_RECORD_BYTES", 20)):
            with self.subTest(constant=constant), patch.object(capture, constant, maximum):
                with self.assertRaises(ValueError):capture.assess_capture(manifest, artifacts)

    def test_difference_details_are_bounded_without_losing_total_counts(self):
        manifest, artifacts = fixture([measurement(str(index)) for index in range(5)])
        replace_rows(manifest, artifacts, "sentinel", [])
        with patch.object(capture, "MAX_DETAIL_IDENTITIES", 2):result = capture.assess_capture(manifest, artifacts)
        details = comparison(result)["reference_only"]
        self.assertEqual((details["count"], len(details["sample"]), details["omitted"]), (5, 2, 3))

    def test_committed_synthetic_cases_and_unexecuted_plans_remain_distinct(self):
        directory = ROOT / "fixtures/capture"
        for index in range(1, 11):
            with self.subTest(case=index):
                manifest = capture.parse_manifest((directory / f"C{index}.json").read_bytes())
                artifacts = {stage["artifact"]["id"]: (directory / "artifacts" / (stage["artifact"]["id"] + ".jsonl")).read_bytes()
                             for stage in manifest["stages"].values() if stage["artifact"] is not None}
                result = capture.assess_capture(manifest, artifacts)
                self.assertEqual(result["coverage"], "unknown")
                self.assertFalse(result["real_capture_executed"])
                if index <= 3:self.assertEqual(result["status"], "synthetic_assessment")
                else:
                    self.assertEqual(result["status"], "not_executed")
                    self.assertTrue(all(row["status"] == "unknown" for row in result["comparisons"]))
                    manifest["stages"]["native"]["segments"]["before"] = "present"
                    with self.assertRaises(ValueError):capture.parse_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
