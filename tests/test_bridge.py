"""End-to-end synthetic ledger-to-capture integration and local CLI checks."""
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

from sentinel import bridge, capture, journal
from sentinel.__main__ import main
from sentinel.adapters import canonical_json, digest_json
from sentinel.bridge_contract import parse_request, validate_provenance
from bridge_support import NOW, make_ledger, request_for
from support import windows_record


class BridgeIntegrationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.database, self.config = make_ledger(self.root)
        self.view = journal.snapshot(self.database, "lab-a", now=NOW)
        self.request = request_for(self.view)

    def cli(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(list(arguments))
        return status, output.getvalue(), errors.getvalue()

    def request_file(self, request=None):
        path = self.root / "request.json"
        path.write_text(json.dumps(self.request if request is None else request))
        return path

    def test_whole_sample_preserves_envelopes_ticks_raw_references_and_unknown_stages(self):
        before = self.database.read_bytes()
        files = bridge.build_bundle(self.database, self.request)
        self.assertEqual(set(files), {"manifest.json", "measurements.jsonl", "provenance.json", "assessment.json"})
        provenance = validate_provenance(files["provenance.json"], manifest_bytes=files["manifest.json"],
                                        measurements=files["measurements.jsonl"], assessment_bytes=files["assessment.json"])
        rows = [json.loads(line) for line in files["measurements.jsonl"].splitlines()]
        self.assertEqual(len(rows), 3)
        self.assertEqual([row["submicrosecond_tick"] for row in rows], [7, 7, 0])
        self.assertEqual(provenance["accounting"]["selected_originals"], 2)
        self.assertEqual([item["envelope"] for item in provenance["measurements"]], self.view["envelopes"])
        self.assertEqual(provenance["source_history"]["attempts"], self.view["attempts"])
        assessment = json.loads(files["assessment.json"])
        self.assertEqual(assessment["coverage"], "unknown")
        self.assertFalse(assessment["real_capture_executed"])
        self.assertTrue(all(row["status"] == "unknown" for row in assessment["comparisons"]))
        for stage in ("native", "archive", "alerts"):
            self.assertIsNone(assessment["stages"][stage]["records"])
        self.assertEqual(self.database.read_bytes(), before)

    def test_request_is_detached_and_same_snapshot_is_byte_deterministic(self):
        original = deepcopy(self.request)
        first = bridge.build_bundle(self.database, self.request)
        self.assertEqual(self.request, original)
        self.assertEqual(first, bridge.build_bundle(self.database, self.request))
        parsed = parse_request(self.request)
        parsed["synthetic"]["reason"] = "Changed detached request"
        self.assertEqual(self.request, original)

    def test_cli_publishes_exact_completed_inventory_and_reassesses_artifact(self):
        output = self.root / "bundle"
        request = self.request_file()
        status, printed, errors = self.cli("capture", "from-ledger", "--database", str(self.database),
                                           "--request", str(request), "--output", str(output))
        self.assertEqual((status, errors), (0, ""))
        self.assertEqual(json.loads(printed)["status"], "published")
        completion = json.loads((output / "completion.json").read_bytes())
        for name, item in completion["members"].items():
            data = (output / name).read_bytes()
            self.assertEqual(item, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        status, rendered, errors = self.cli("capture", "assess", "--manifest", str(output / "manifest.json"),
                                            "--artifacts", str(output))
        self.assertEqual((status, errors), (0, ""))
        assessment = json.loads(rendered)
        assessment.pop("manifest_file_sha256")
        self.assertEqual(assessment, json.loads((output / "assessment.json").read_bytes()))

    def test_cli_works_with_socket_creation_blocked(self):
        request = self.request_file()
        with patch("socket.socket", side_effect=AssertionError("unexpected network access")):
            status, _, errors = self.cli("capture", "from-ledger", "--database", str(self.database),
                                         "--request", str(request), "--output", str(self.root / "offline"))
        self.assertEqual((status, errors), (0, ""))

    def test_invalid_or_incomplete_request_is_refused_before_a_database_read(self):
        cases = [self.view, {**self.request, "synthetic": None}, {**self.request, "unknown": True}]
        for request in cases:
            with self.subTest(request_keys=list(request)), patch.object(bridge.journal, "snapshot") as reader:
                with self.assertRaises(ValueError): bridge.build_bundle(self.database, request)
                reader.assert_not_called()

    def test_request_file_symlink_is_refused_without_creating_output(self):
        original = self.request_file()
        link = self.root / "linked-request.json"
        link.symlink_to(original)
        status, _, errors = self.cli("capture", "from-ledger", "--database", str(self.database),
                                     "--request", str(link), "--output", str(self.root / "output"))
        self.assertEqual(status, 2)
        self.assertNotIn(str(original), errors)
        self.assertFalse((self.root / "output").exists())

    def test_existing_empty_bundle_directory_and_database_destination_are_preserved(self):
        empty = self.root / "existing"
        empty.mkdir()
        before = self.database.read_bytes()
        for output in (empty, self.database):
            with self.subTest(output=output.name), patch.object(bridge.journal, "snapshot") as reader:
                with self.assertRaises(ValueError): bridge.convert_ledger(self.database, self.request, output)
                reader.assert_not_called()
        self.assertEqual(list(empty.iterdir()), [])
        self.assertEqual(self.database.read_bytes(), before)

    def test_cli_overwrite_refusal_preserves_every_existing_byte(self):
        request = self.request_file()
        output = self.root / "complete"
        self.assertEqual(self.cli("capture", "from-ledger", "--database", str(self.database),
                                  "--request", str(request), "--output", str(output))[0], 0)
        before = {path.name: path.read_bytes() for path in output.iterdir()}
        self.assertEqual(self.cli("capture", "from-ledger", "--database", str(self.database),
                                  "--request", str(request), "--output", str(output))[0], 2)
        self.assertEqual(before, {path.name: path.read_bytes() for path in output.iterdir()})

    def test_arbitrary_export_json_is_not_accepted_as_a_verified_database(self):
        path = self.root / "export.json"
        path.write_text(json.dumps({**self.view, "verified": True}))
        request = self.request_file()
        status, _, errors = self.cli("capture", "from-ledger", "--database", str(path),
                                     "--request", str(request), "--output", str(self.root / "output"))
        self.assertEqual(status, 2)
        self.assertFalse((self.root / "output").exists())
        self.assertNotIn("sqlite", errors.lower())

    def test_database_symlink_fifo_and_nonpath_inputs_are_refused(self):
        link = self.root / "ledger-link"
        link.symlink_to(self.database)
        candidates = [link, self.view, str(self.database)]
        if hasattr(os, "mkfifo"):
            fifo = self.root / "fifo"
            os.mkfifo(fifo)
            candidates.append(fifo)
        for candidate in candidates:
            with self.subTest(candidate_type=type(candidate).__name__), patch.object(bridge.journal, "snapshot") as reader:
                with self.assertRaises(ValueError): bridge.build_bundle(candidate, self.request)
                reader.assert_not_called()

    def test_main_and_wal_preflight_limits_refuse_before_a_read(self):
        with patch.object(bridge, "MAX_DATABASE_BYTES", self.database.stat().st_size - 1), patch.object(bridge.journal, "snapshot") as reader:
            with self.assertRaises(ValueError): bridge.build_bundle(self.database, self.request)
            reader.assert_not_called()
        wal = Path(str(self.database) + "-wal")
        wal.symlink_to(self.database)
        with patch.object(bridge.journal, "snapshot") as reader:
            with self.assertRaises(ValueError): bridge.build_bundle(self.database, self.request)
            reader.assert_not_called()

    def test_empty_window_is_explicit_and_keeps_all_source_history(self):
        self.request["window"] = {"start": "2026-12-12T09:00:00Z", "end": "2026-12-12T09:01:00Z"}
        files = bridge.build_bundle(self.database, self.request)
        self.assertEqual(files["measurements.jsonl"], b"")
        sidecar = json.loads(files["provenance.json"])
        self.assertEqual(sidecar["accounting"]["outside_window_envelopes"], 3)
        self.assertEqual(sidecar["source_history"]["attempts"], self.view["attempts"])
        self.assertEqual(json.loads(files["assessment.json"])["stages"]["sentinel"]["records"], 0)

    def test_all_missing_phases_have_no_declared_measured_artifact(self):
        self.request["window"] = {"start": "2026-12-12T09:00:00Z", "end": "2026-12-12T09:01:00Z"}
        self.request["phase_plan"] = {
            "segments": {"before": "missing", "during": "not_collected", "after": "missing"},
            "assignments": [{"attempt_sequence": 1, "segment": "before"}],
            "reason": "No independently measured phase in this empty observation window",
        }
        files = bridge.build_bundle(self.database, self.request)
        manifest = json.loads(files["manifest.json"])
        self.assertIsNone(manifest["stages"]["sentinel"]["artifact"])
        self.assertEqual(files["measurements.jsonl"], b"")
        self.assertIsNone(json.loads(files["assessment.json"])["stages"]["sentinel"]["records"])

    def test_measurement_byte_limit_refuses_without_truncating_or_publishing(self):
        with patch.object(capture, "MAX_ARTIFACT_BYTES", 10):
            with self.assertRaises(ValueError): bridge.convert_ledger(self.database, self.request, self.root / "output")
        self.assertFalse((self.root / "output").exists())

    def test_provenance_byte_limit_refuses_without_dropping_history(self):
        with patch.object(bridge, "MAX_PROVENANCE_BYTES", 100):
            with self.assertRaises(ValueError): bridge.convert_ledger(self.database, self.request, self.root / "output")
        self.assertFalse((self.root / "output").exists())

    def test_exact_measurement_count_boundary_and_larger_than_legacy_json_sidecar(self):
        for count in (1000, 1001):
            with self.subTest(count=count), TemporaryDirectory() as directory:
                rows = [windows_record(str(i), timestamp="2026-12-12T08:01:00.123456700Z")
                        for i in range(count)]
                database, _ = make_ledger(Path(directory), rows=rows)
                request = request_for(journal.snapshot(database, "lab-a", now=NOW))
                if count == 1000:
                    files = bridge.build_bundle(database, request)
                    self.assertEqual(len(files["measurements.jsonl"].splitlines()), 1000)
                    self.assertGreater(len(files["provenance.json"]), 1_048_576)
                    self.assertEqual(json.loads(files["provenance.json"])["accounting"]["selected_measurements"], 1000)
                else:
                    with self.assertRaises(ValueError): bridge.build_bundle(database, request)


if __name__ == "__main__":
    unittest.main()
