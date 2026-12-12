"""Independent adversarial checks of the synthetic capture fixture boundary."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel import capture, capture_cli
from sentinel.__main__ import main


def measurement(stage, native_id="100", *, segment="whole", stamp="2026-01-01T08:00:01Z", tick=7):
    return {"scope": "review-scope", "source": f"source-{stage}", "segment": segment,
            "origin": {"namespace": "synthetic.security", "generation": "reviewed-generation-a", "native_id": native_id},
            "source_time": stamp, "submicrosecond_tick": tick, "event_type": "4624",
            "principal": "principal:synthetic", "asset": "asset:synthetic", "logon_type": "3",
            "upstream_received_at": None, "local_attempt_at": None}


def seal(manifest, artifacts, stage, rows):
    data = b"".join(json.dumps(row, ensure_ascii=True).encode("utf-8") + b"\n" for row in rows)
    identity = f"artifact_{stage}"
    artifacts[identity] = data
    manifest["stages"][stage]["artifact"] = {"id": identity, "sha256": hashlib.sha256(data).hexdigest(),
                                              "bytes": len(data), "records": len(rows)}


def bundle(*, segments=("whole",), rows=None):
    manifest = {"schema_version": 1, "case_id": "C1", "execution": "synthetic",
                "description": "Independent synthetic capture review", "scope": "review-scope",
                "window": {"start": "2026-01-01T08:00:00Z", "end": "2026-01-01T08:01:00Z"},
                "origins": [{"namespace": "synthetic.security", "generation": "reviewed-generation-a",
                             "reviewed_by": "synthetic-reviewer", "reason": "Explicit fixture lineage"}],
                "segments": list(segments), "stages": {}}
    artifacts = {}
    for stage in capture.STAGES:
        manifest["stages"][stage] = {"source": f"source-{stage}", "selection": "bounded_sample",
                                     "captured_at": "2026-01-01T08:02:00Z",
                                     "segments": {segment: "present" for segment in segments},
                                     "artifact": None, "reason": None}
        selected = [measurement(stage, segment=segments[0])] if rows is None else rows.get(stage, [])
        seal(manifest, artifacts, stage, selected)
    return manifest, artifacts


def comparison(result, reference="native", downstream="sentinel", segment="whole"):
    return next(row for row in result["comparisons"]
                if (row["reference"], row["downstream"], row["segment"]) == (reference, downstream, segment))


class CaptureReviewTests(unittest.TestCase):
    def test_even_matching_or_empty_measurements_never_establish_live_coverage(self):
        for rows in (None, {}):
            with self.subTest(empty=rows is not None):
                manifest, artifacts = bundle(rows=rows)
                result = capture.assess_capture(manifest, artifacts)
                self.assertEqual(result["coverage"], "unknown")
                self.assertFalse(result["real_capture_executed"])
                self.assertEqual(result["lineage_assurance"], "operator_asserted")
                self.assertEqual(comparison(result)["status"], "compared")
                self.assertTrue(all(row["causal_classification"] == "unknown" for row in result["comparisons"]))

    def test_missing_stage_is_unknown_not_an_empty_measured_set(self):
        manifest, artifacts = bundle()
        stage = manifest["stages"]["sentinel"]
        del artifacts[stage["artifact"]["id"]]
        stage.update({"artifact": None, "captured_at": None, "segments": {"whole": "missing"},
                      "reason": "Synthetic stage was not captured"})
        result = capture.assess_capture(manifest, artifacts)
        missing = result["stages"]["sentinel"]
        self.assertIsNone(missing["records"])
        self.assertIsNone(missing["unique_originals"])
        self.assertIsNone(missing["segments"]["whole"]["records"])
        row = comparison(result)
        self.assertEqual(row["status"], "unknown")
        for field in ("matched", "reference_only", "downstream_only", "content_conflicts"):
            self.assertIsNone(row[field])

    def test_partial_restart_window_makes_aggregate_comparison_unknown(self):
        segments = ("before", "during", "after")
        manifest, artifacts = bundle(segments=segments)
        manifest["case_id"] = "C3"
        manifest["stages"]["alerts"]["segments"]["during"] = "not_collected"
        manifest["stages"]["alerts"]["reason"] = "During-restart artifact was not collected"
        result = capture.assess_capture(manifest, artifacts)
        row = comparison(result, "archive", "alerts", "all")
        self.assertEqual(row["status"], "unknown")
        self.assertIsNone(row["reference_only"])
        self.assertEqual(comparison(result, "archive", "alerts", "before")["status"], "compared")
        self.assertIsNone(result["stages"]["alerts"]["segments"]["during"]["records"])

    def test_delayed_delivery_matches_aggregate_without_a_loss_inference(self):
        rows = {stage: [measurement(stage, segment="before" if stage == "native" else "after")]
                for stage in capture.STAGES}
        manifest, artifacts = bundle(segments=("before", "during", "after"), rows=rows)
        manifest["case_id"] = "C3"
        result = capture.assess_capture(manifest, artifacts)
        row = comparison(result, segment="all")
        self.assertEqual(row["matched"]["count"], 1)
        self.assertEqual(row["reference_only"]["count"], 0)
        self.assertEqual(row["downstream_only"]["count"], 0)
        self.assertEqual(comparison(result, segment="before")["reference_only"]["count"], 1)
        self.assertEqual(comparison(result, segment="after")["downstream_only"]["count"], 1)
        self.assertEqual(row["causal_classification"], "unknown")

    def test_filtered_output_difference_is_not_classified_as_transport_loss(self):
        rows = {stage: [measurement(stage, str(index)) for index in range(4)]
                for stage in capture.STAGES}
        rows["alerts"] = [measurement("alerts", "0")]
        rows["sentinel"] = [measurement("sentinel", "0")]
        manifest, artifacts = bundle(rows=rows)
        manifest["stages"]["alerts"]["selection"] = "filtered"
        manifest["stages"]["sentinel"]["selection"] = "unknown"
        result = capture.assess_capture(manifest, artifacts)
        row = comparison(result, "archive", "alerts")
        self.assertEqual(row["reference_only"]["count"], 3)
        self.assertEqual(row["downstream_selection"], "filtered")
        self.assertEqual(row["causal_classification"], "unknown")
        self.assertNotIn("loss_rate", row)
        self.assertEqual(result["coverage"], "unknown")

    def test_unexecuted_plan_cannot_claim_present_artifacts(self):
        manifest, artifacts = bundle()
        manifest["execution"] = "not_executed"
        with self.assertRaises(ValueError):
            capture.assess_capture(manifest, artifacts)
        for stage in manifest["stages"].values():
            stage.update({"artifact": None, "captured_at": None, "segments": {"whole": "not_collected"},
                          "reason": "Plan only; no measurement executed"})
        result = capture.assess_capture(manifest, {})
        self.assertEqual(result["status"], "not_executed")
        self.assertTrue(all(row["status"] == "unknown" for row in result["comparisons"]))
        self.assertTrue(all(stage["records"] is None for stage in result["stages"].values()))

    def test_missing_measurement_cannot_keep_a_time_or_artifact_claim(self):
        for retained in ("artifact", "captured_at", "reason"):
            with self.subTest(retained=retained):
                manifest, _ = bundle()
                stage = manifest["stages"]["alerts"]
                stage["segments"]["whole"] = "missing"
                if retained != "artifact":
                    stage["artifact"] = None
                if retained != "captured_at":
                    stage["captured_at"] = None
                stage["reason"] = None if retained == "reason" else "Missing synthetic capture"
                with self.assertRaises(ValueError):
                    capture.parse_manifest(manifest)

    def test_declared_stage_and_phase_inventory_is_exact(self):
        for change in ("missing-stage", "extra-stage", "extra-segment", "unmeasured-row"):
            with self.subTest(change=change):
                manifest, artifacts = bundle()
                if change == "missing-stage":
                    del manifest["stages"]["alerts"]
                elif change == "extra-stage":
                    manifest["stages"]["invented"] = deepcopy(manifest["stages"]["alerts"])
                elif change == "extra-segment":
                    manifest["stages"]["alerts"]["segments"]["unknown-phase"] = "present"
                else:
                    seal(manifest, artifacts, "alerts", [measurement("alerts", segment="unknown-phase")])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)

    def test_scope_source_and_reviewed_origin_cannot_be_selected_by_measurement(self):
        for field in ("scope", "source", "namespace", "generation"):
            with self.subTest(field=field):
                manifest, artifacts = bundle()
                row = measurement("alerts")
                if field in {"namespace", "generation"}:
                    row["origin"][field] = "unreviewed-value"
                else:
                    row[field] = "different-value"
                seal(manifest, artifacts, "alerts", [row])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)

    def test_explicit_new_generation_keeps_reused_native_id_separate(self):
        manifest, artifacts = bundle()
        manifest["origins"].append({"namespace": "synthetic.security", "generation": "reviewed-generation-b",
                                    "reviewed_by": "synthetic-reviewer", "reason": "Explicit reset fixture review"})
        for stage in capture.STAGES:
            first, second = measurement(stage), measurement(stage)
            second["origin"]["generation"] = "reviewed-generation-b"
            second["principal"] = "principal:after-reset"
            seal(manifest, artifacts, stage, [first, second])
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result)["matched"]["count"], 2)
        self.assertEqual(result["stages"]["native"]["unique_originals"], 2)
        self.assertEqual(len(result["origins"]), 2)
        self.assertEqual(result["lineage_assurance"], "operator_asserted")

    def test_delivery_times_and_phase_labels_do_not_change_original_content(self):
        manifest, artifacts = bundle(segments=("before", "during", "after"))
        for stage in capture.STAGES:
            first = measurement(stage, segment="before", stamp="2026-01-01T08:00:01.123456Z")
            second = deepcopy(first)
            second["segment"] = "after"
            second["source_time"] = "2026-01-01T10:00:01.123456+02:00"
            second["upstream_received_at"] = "2026-01-01T08:00:50Z"
            second["local_attempt_at"] = "2026-01-01T08:01:30Z"
            seal(manifest, artifacts, stage, [first, second])
        result = capture.assess_capture(manifest, artifacts)
        self.assertEqual(comparison(result, segment="all")["matched"]["count"], 1)
        for stage in result["stages"].values():
            self.assertEqual((stage["records"], stage["unique_originals"], stage["duplicate_measurements"]), (2, 1, 1))

    def test_one_artifact_cannot_contain_conflicting_original_content(self):
        for field in ("principal", "asset", "event_type", "logon_type", "submicrosecond_tick", "source_time"):
            with self.subTest(field=field):
                manifest, artifacts = bundle()
                first, second = measurement("native"), measurement("native")
                second[field] = 8 if field == "submicrosecond_tick" else "2026-01-01T08:00:02Z" if field == "source_time" else "different"
                seal(manifest, artifacts, "native", [first, second])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)

    def test_across_stage_original_conflict_is_reported_not_counted_as_match_or_loss(self):
        manifest, artifacts = bundle()
        changed = measurement("sentinel")
        changed["submicrosecond_tick"] = 8
        seal(manifest, artifacts, "sentinel", [changed])
        row = comparison(capture.assess_capture(manifest, artifacts))
        self.assertEqual(row["content_conflicts"]["count"], 1)
        for field in ("matched", "reference_only", "downstream_only"):
            self.assertEqual(row[field]["count"], 0)
        self.assertEqual(row["causal_classification"], "unknown")

    def test_source_window_is_half_open_and_includes_seventh_tick(self):
        candidates = (("2026-01-01T08:00:00Z", 0, True),
                      ("2026-01-01T08:00:00Z", 9, True),
                      ("2026-01-01T08:00:00.999999Z", 9, True),
                      ("2026-01-01T08:00:01Z", 0, False),
                      ("2026-01-01T08:00:01Z", 1, False),
                      ("2026-01-01T07:59:59.999999Z", 9, False))
        for stamp, tick, accepted in candidates:
            with self.subTest(stamp=stamp, tick=tick):
                manifest, artifacts = bundle(rows={})
                manifest["window"]["end"] = "2026-01-01T08:00:01Z"
                seal(manifest, artifacts, "native", [measurement("native", stamp=stamp, tick=tick)])
                if accepted:
                    self.assertEqual(capture.assess_capture(manifest, artifacts)["stages"]["native"]["records"], 1)
                else:
                    with self.assertRaises(ValueError):
                        capture.assess_capture(manifest, artifacts)

    def test_measurement_time_uses_normalized_profile_and_strict_tick_type(self):
        changes = (("source_time", "2026-01-01T08:00:01.1234567Z"),
                   ("source_time", "2026-01-01T08:00:01.123456700Z"),
                   ("submicrosecond_tick", True), ("submicrosecond_tick", 1.0),
                   ("submicrosecond_tick", -1), ("submicrosecond_tick", 10))
        for field, value in changes:
            with self.subTest(field=field, value=value):
                manifest, artifacts = bundle()
                row = measurement("native")
                row[field] = value
                seal(manifest, artifacts, "native", [row])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)

    def test_timing_ranges_keep_source_tick_receipt_and_attempt_separate(self):
        rows = []
        for native_id, tick in (("100", 9), ("101", 1)):
            row = measurement("native", native_id, stamp="2026-01-01T08:00:01.123456Z", tick=tick)
            row["upstream_received_at"] = "2026-01-01T08:00:20Z"
            row["local_attempt_at"] = "2026-01-01T08:01:20Z"
            rows.append(row)
        manifest, artifacts = bundle(rows={"native": rows})
        timing = capture.assess_capture(manifest, artifacts)["stages"]["native"]["timing"]
        self.assertEqual(timing["source_time"]["first"]["submicrosecond_tick"], 1)
        self.assertEqual(timing["source_time"]["last"]["submicrosecond_tick"], 9)
        self.assertEqual(timing["upstream_received_at"]["first"], "2026-01-01T08:00:20+00:00")
        self.assertEqual(timing["local_attempt_at"]["first"], "2026-01-01T08:01:20+00:00")

    def test_native_ids_require_canonical_unsigned_decimal_values(self):
        for native_id in ("-1", "+1", "01", "1.0", "18446744073709551616", "١", 1, True):
            with self.subTest(native_id=native_id):
                manifest, artifacts = bundle()
                seal(manifest, artifacts, "native", [measurement("native", native_id)])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)
        for native_id in ("0", "18446744073709551615"):
            manifest, artifacts = bundle()
            seal(manifest, artifacts, "native", [measurement("native", native_id)])
            self.assertEqual(capture.assess_capture(manifest, artifacts)["stages"]["native"]["records"], 1)

    def test_artifact_inventory_hash_size_and_record_count_are_all_checked(self):
        for change in ("missing", "extra", "hash", "size", "records", "mutable-bytes"):
            with self.subTest(change=change):
                manifest, artifacts = bundle()
                identity = manifest["stages"]["native"]["artifact"]["id"]
                if change == "missing":
                    del artifacts[identity]
                elif change == "extra":
                    artifacts["undeclared"] = b""
                elif change == "hash":
                    data = artifacts[identity]
                    artifacts[identity] = data.replace(b"principal:synthetic", b"principal:synthetix")
                elif change == "size":
                    manifest["stages"]["native"]["artifact"]["bytes"] += 1
                elif change == "records":
                    manifest["stages"]["native"]["artifact"]["records"] += 1
                else:
                    artifacts[identity] = bytearray(artifacts[identity])
                with self.assertRaises(ValueError):
                    capture.assess_capture(manifest, artifacts)

    def test_declared_record_count_does_not_allow_blank_or_oversized_lines(self):
        manifest, artifacts = bundle()
        identity = manifest["stages"]["native"]["artifact"]["id"]
        artifacts[identity] = b"\n"
        manifest["stages"]["native"]["artifact"].update({"bytes": 1, "sha256": hashlib.sha256(b"\n").hexdigest(), "records": 1})
        with self.assertRaises(ValueError):
            capture.assess_capture(manifest, artifacts)
        manifest, artifacts = bundle()
        with patch.object(capture, "MAX_RECORD_BYTES", 10):
            with self.assertRaises(ValueError):
                capture.assess_capture(manifest, artifacts)

    def test_manifest_and_aggregate_resource_limits_fail_without_partial_assessment(self):
        for name, limit in (("MAX_MANIFEST_BYTES", 100), ("MAX_ARTIFACT_BYTES", 100),
                            ("MAX_TOTAL_ARTIFACT_BYTES", 100), ("MAX_TOTAL_RECORDS", 3)):
            with self.subTest(bound=name):
                manifest, artifacts = bundle()
                with patch.object(capture, name, limit):
                    with self.assertRaises(ValueError):
                        capture.assess_capture(manifest, artifacts)
        manifest, artifacts = bundle(rows={"native": [measurement("native", "100"), measurement("native", "101")]})
        with patch.object(capture, "MAX_RECORDS_PER_ARTIFACT", 1):
            with self.assertRaises(ValueError):
                capture.assess_capture(manifest, artifacts)

    def test_difference_details_are_bounded_while_counts_remain_exact(self):
        rows = [measurement("native", str(index)) for index in range(31)]
        manifest, artifacts = bundle(rows={"native": rows})
        difference = comparison(capture.assess_capture(manifest, artifacts))["reference_only"]
        self.assertEqual(difference["count"], 31)
        self.assertEqual(len(difference["sample"]), 20)
        self.assertEqual(difference["omitted"], 11)

    def test_parsed_manifest_is_detached_and_revalidated_on_assessment(self):
        manifest, artifacts = bundle()
        parsed = capture.parse_manifest(manifest)
        parsed["stages"]["alerts"]["segments"]["whole"] = "missing"
        parsed["origins"][0]["generation"] = "changed"
        self.assertEqual(manifest["stages"]["alerts"]["segments"]["whole"], "present")
        self.assertEqual(manifest["origins"][0]["generation"], "reviewed-generation-a")
        with self.assertRaises(ValueError):
            capture.assess_capture(parsed, artifacts)


class CaptureLoaderReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.artifact_directory = self.root / "artifacts"
        self.artifact_directory.mkdir()
        self.manifest, self.artifacts = bundle()
        self.path = self.root / "manifest.json"
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8")
        for identity, data in self.artifacts.items():
            (self.artifact_directory / (identity + ".jsonl")).write_bytes(data)

    def cli(self, *extra):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(["capture", "assess", "--manifest", str(self.path),
                           "--artifacts", str(self.artifact_directory), *map(str, extra)])
        return result, stdout.getvalue(), stderr.getvalue()

    def test_loader_opens_only_declared_ids_and_retains_raw_manifest_hash(self):
        (self.artifact_directory / "unreferenced-do-not-read.jsonl").write_text("not a measurement", encoding="utf-8")
        reader = capture_cli._read_regular
        with patch.object(capture_cli, "_read_regular", wraps=reader) as read:
            result = capture_cli.load_assessment(self.path, self.artifact_directory)
        expected = {self.path, *(self.artifact_directory / (identity + ".jsonl") for identity in self.artifacts)}
        self.assertEqual({call.args[0] for call in read.call_args_list}, expected)
        self.assertEqual(result["manifest_file_sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_path_like_artifact_ids_are_refused_before_artifact_open(self):
        for value in ("../outside", "nested/file", "nested\\file", ".hidden", "/absolute", "https://example.invalid/x"):
            with self.subTest(value=value):
                self.manifest["stages"]["native"]["artifact"]["id"] = value
                self.save()
                reader = capture_cli._read_regular
                with patch.object(capture_cli, "_read_regular", wraps=reader) as read:
                    with self.assertRaises(ValueError):
                        capture_cli.load_assessment(self.path, self.artifact_directory)
                self.assertEqual(len(read.call_args_list), 1)

    def test_leaf_and_artifact_directory_symlinks_are_refused(self):
        for target in ("manifest", "artifact", "directory"):
            with self.subTest(target=target), TemporaryDirectory() as directory:
                link = Path(directory) / "link"
                if target == "manifest":
                    link.symlink_to(self.path)
                    args = link, self.artifact_directory
                elif target == "directory":
                    link.symlink_to(self.artifact_directory, target_is_directory=True)
                    args = self.path, link
                else:
                    other = Path(directory) / "artifacts"
                    other.mkdir()
                    for identity in self.artifacts:
                        (other / (identity + ".jsonl")).symlink_to(self.artifact_directory / (identity + ".jsonl"))
                    args = self.path, other
                with self.assertRaises((OSError, ValueError)):
                    capture_cli.load_assessment(*args)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO check requires a POSIX-style runtime")
    def test_fifo_input_is_refused_without_waiting_for_a_writer(self):
        fifo = self.root / "fifo.json"
        os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            capture_cli._read_regular(fifo, 100)

    def test_oversized_or_missing_input_does_not_create_an_output(self):
        output = self.root / "assessment.json"
        artifact = self.artifact_directory / "artifact_native.jsonl"
        artifact.write_bytes(artifact.read_bytes() + b"\n")
        code, stdout, stderr = self.cli("--output", output)
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertFalse(output.exists())
        self.assertNotIn(str(self.root), stderr)
        artifact.unlink()
        code, _, _ = self.cli("--output", output)
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())

    def test_cli_is_offline_and_refuses_existing_or_symlink_outputs(self):
        output = self.root / "assessment.json"
        with patch("socket.socket", side_effect=AssertionError("capture CLI must not connect")):
            code, stdout, stderr = self.cli("--output", output)
        self.assertEqual((code, stderr), (0, ""))
        self.assertEqual(json.loads(stdout), json.loads(output.read_text()))
        self.assertEqual(json.loads(stdout)["coverage"], "unknown")
        before = output.read_bytes()
        code, stdout, _ = self.cli("--output", output)
        self.assertEqual((code, stdout), (2, ""))
        self.assertEqual(output.read_bytes(), before)
        alias = self.root / "output-link.json"
        alias.symlink_to(output)
        self.assertEqual(self.cli("--output", alias)[0], 2)
        self.assertEqual(output.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
