"""Independent adversarial review of verified ledger-to-capture conversion.

Only synthetic temporary ledgers are used. These checks exercise the public
database boundary rather than trusting a hand-constructed export snapshot.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import patch

from sentinel import journal, journal_v1
from sentinel.adapters import canonical_json, digest_json
from sentinel.collection import load_batch, parse_config
from sentinel.replay import parse_timestamp

from collection_support import collection_configuration, jsonl
from support import event_row, windows_record


def at(value: str):
    return parse_timestamp("2026-01-01T" + value + "Z")


class BridgeIndependentReview(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.database = self.root / "synthetic.sqlite"
        self.config_raw = collection_configuration()
        self.config = parse_config(self.config_raw)
        self.serial = 0

    def ingest(self, rows, *, config=None, when="09:00:00", path=None):
        self.serial += 1
        path = path or self.root / f"synthetic-{self.serial}.jsonl"
        path.write_bytes(jsonl(rows))
        result = journal.collect(self.database, config or self.config, path, now=at(when))
        self.assertEqual(result["status"], "imported")
        return path, result

    def view(self):
        return journal.snapshot(self.database, self.config.legacy.scope, now=at("10:00:00"))

    def request(self, *, phase_plan=None, window=None, view=None):
        view = self.view() if view is None else view
        origins = {}
        for version in view.get("configuration_versions", view["sources"]):
            if version["source"] != self.config.legacy.source:
                continue
            for item in version["origins"]:
                key = item["namespace"], item["generation"]
                origins[key] = {"namespace": key[0], "generation": key[1],
                                "reviewed_by": "independent-synthetic-review",
                                "reason": "Explicit fictional stream; no production data or inferred generation"}
        return {
            "schema_version": 1, "case_id": "C3" if phase_plan else "C1",
            "description": "Synthetic ledger bridge independent review",
            "scope": self.config.legacy.scope, "source": self.config.legacy.source,
            "window": window or {"start": "2026-01-01T08:00:00Z", "end": "2026-01-01T08:10:00Z"},
            "synthetic": {"statement": "synthetic_fixture_only", "declared_by": "independent-review",
                          "reason": "Created only from the committed synthetic fixture builders"},
            "origins": [origins[key] for key in sorted(origins)],
            "snapshot_at": "2026-01-01T10:00:00Z",
            "expected_state_sha256": view["state_sha256"],
            "expected_evaluation_id": view["evaluation_id"],
            "phase_plan": phase_plan,
        }

    def build(self, request=None):
        from sentinel.bridge import build_bundle
        files = build_bundle(self.database, self.request() if request is None else request)
        self.assertEqual(set(files), {"manifest.json", "measurements.jsonl", "provenance.json", "assessment.json"})
        self.assertTrue(all(type(value) is bytes for value in files.values()))
        rows = [json.loads(line) for line in files["measurements.jsonl"].splitlines()]
        return files, rows, json.loads(files["provenance.json"]), json.loads(files["assessment.json"])

    def test_one_source_stage_keeps_every_comparison_unknown(self):
        self.ingest([windows_record(timestamp="2026-01-01T08:00:00.000000700Z")])
        before = self.database.read_bytes()
        files, rows, _, assessment = self.build()
        manifest = json.loads(files["manifest.json"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["submicrosecond_tick"], 7)
        self.assertEqual(assessment["coverage"], "unknown")
        self.assertIs(assessment["real_capture_executed"], False)
        for name in ("native", "archive", "alerts"):
            self.assertIsNone(manifest["stages"][name]["artifact"])
            self.assertIsNone(assessment["stages"][name]["records"])
        self.assertTrue(assessment["comparisons"])
        for comparison in assessment["comparisons"]:
            self.assertEqual(comparison["status"], "unknown")
            self.assertIsNone(comparison["matched"])
            self.assertEqual(comparison["causal_classification"], "unknown")
        self.assertEqual(self.database.read_bytes(), before)

    def test_identical_batch_retry_cannot_retime_a_delivery(self):
        path, _ = self.ingest([windows_record()], when="09:00:00")
        result = journal.collect(self.database, self.config, path, now=at("09:45:00"))
        self.assertTrue(result["is_retry"])
        _, rows, _, _ = self.build()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["local_attempt_at"], at("09:00:00").isoformat())

    def test_first_committed_repackaged_batch_can_already_be_retry(self):
        first = windows_record()
        self.ingest([first], when="09:00:00")
        repackaged = deepcopy(first)
        repackaged["id"] = "second-synthetic-delivery"
        _, result = self.ingest([repackaged], when="09:05:00")
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["envelopes_added"], 1)
        _, rows, _, assessment = self.build()
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["local_attempt_at"] for row in rows},
                         {at("09:00:00").isoformat(), at("09:05:00").isoformat()})
        self.assertEqual(assessment["stages"]["sentinel"]["unique_originals"], 1)
        self.assertEqual(assessment["stages"]["sentinel"]["duplicate_measurements"], 1)

    def test_rejected_same_batch_id_does_not_become_commit_time(self):
        path = self.root / "padded-synthetic.jsonl"
        path.write_bytes(jsonl([windows_record(timestamp="2026-01-01T08:00:00.000000700Z")]))
        accepted = load_batch(path, self.config)
        counts = dict(accepted.counts)
        counts.update(accepted=0, unique=0, duplicates=0, rejected=1, timestamp_precision_reductions=0)
        rejected = replace(accepted, envelopes=(), counts=MappingProxyType(counts),
                           rejections=(MappingProxyType({"line": 1, "reason": "invalid_or_unmapped_record"}),))
        self.assertEqual(journal.record_attempt(self.database, self.config, now=at("08:30:00"), batch=rejected)["status"], "rejected")
        self.assertEqual(journal.record_attempt(self.database, self.config, now=at("09:00:00"), batch=accepted)["status"], "imported")
        view = self.view()
        self.assertEqual(view["attempts"][0]["batch"]["batch_id"], view["attempts"][1]["batch"]["batch_id"])
        _, rows, provenance, _ = self.build()
        self.assertEqual(rows[0]["local_attempt_at"], at("09:00:00").isoformat())
        self.assertEqual(provenance["measurements"][0]["first_commit"]["attempt_sequence"], 2)
        self.assertEqual([item["receipt"]["outcome"] for item in provenance["source_history"]["attempts"]],
                         ["rejected", "imported"])

    def test_interleaved_other_source_does_not_renumber_commit_sequences(self):
        self.ingest([windows_record(record_id="100")], when="09:00:00")
        other = parse_config(collection_configuration(source="other-source"))
        self.ingest([windows_record(record_id="200")], config=other, when="09:01:00")
        self.ingest([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")], when="09:02:00")
        plan = {"segments": {"before": "present", "during": "missing", "after": "present"},
                "assignments": [{"attempt_sequence": 1, "segment": "before"},
                                {"attempt_sequence": 3, "segment": "after"}],
                "reason": "Explicit fictional global attempt mapping; during is unmeasured"}
        _, rows, provenance, assessment = self.build(self.request(phase_plan=plan))
        self.assertEqual({(row["origin"]["native_id"], row["segment"]) for row in rows},
                         {("100", "before"), ("101", "after")})
        self.assertIsNone(assessment["stages"]["sentinel"]["segments"]["during"]["records"])
        self.assertEqual([item["receipt"]["sequence"] for item in provenance["source_history"]["attempts"]], [1, 3])
        self.assertEqual([item["attempt_sequence"] for item in provenance["source_history"]["attempt_contexts"]], [1, 3])
        self.assertEqual(provenance["snapshot"]["fingerprint_scope"], "entire_selected_scope")
        self.assertEqual(provenance["accounting"]["scope_attempts"], 3)
        self.assertEqual(provenance["accounting"]["attempts_total"], 2)

    def test_phase_assignment_cannot_omit_failed_attempt_without_event_time(self):
        self.ingest([windows_record()])
        result = journal.record_attempt(self.database, self.config, now=at("09:02:00"), failure_code="input_unreadable")
        self.assertEqual(result["status"], "failed")
        plan = {"segments": {"before": "present", "during": "missing", "after": "present"},
                "assignments": [{"attempt_sequence": 1, "segment": "before"}],
                "reason": "This incomplete mapping deliberately omits the failed attempt"}
        with self.assertRaises(ValueError):
            self.build(self.request(phase_plan=plan))

    def test_phase_marked_missing_cannot_hold_selected_evidence(self):
        self.ingest([windows_record()])
        plan = {"segments": {"before": "present", "during": "missing", "after": "present"},
                "assignments": [{"attempt_sequence": 1, "segment": "during"}],
                "reason": "Deliberately contradictory synthetic measurement phase"}
        with self.assertRaises(ValueError):
            self.build(self.request(phase_plan=plan))

    def test_tied_regressed_clocks_do_not_override_explicit_phase_plan(self):
        first_path, _ = self.ingest([windows_record(record_id="100")], when="09:05:00")
        second_raw = deepcopy(self.config_raw)
        second_raw["collection"]["stale_after_seconds"] = 1800
        second = parse_config(second_raw)
        journal.configure(self.database, second, expected_revision=1,
                                 reason="Synthetic policy B", now=at("09:04:00"))
        self.ingest([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")],
                    config=second, when="09:03:00")
        journal.retire(self.database, "lab-a", "source-a", expected_revision=2,
                       reason="Synthetic retirement", now=at("09:02:00"))
        journal.reactivate(self.database, "lab-a", "source-a", expected_revision=3,
                           reason="Synthetic reactivation", now=at("09:02:00"))
        journal.configure(self.database, self.config, expected_revision=4,
                                 reason="Synthetic return to A", now=at("09:01:00"))
        retry = journal.collect(self.database, self.config, first_path, now=at("09:00:00"))
        self.assertTrue(retry["is_retry"])
        self.ingest([windows_record(record_id="102", timestamp="2026-01-01T08:02:00Z")], when="08:59:00")
        plan = {"segments": {"before": "present", "during": "present", "after": "present"},
                "assignments": [{"attempt_sequence": 1, "segment": "before"},
                                {"attempt_sequence": 2, "segment": "during"},
                                {"attempt_sequence": 3, "segment": "after"},
                                {"attempt_sequence": 4, "segment": "after"}],
                "reason": "Explicit synthetic phases despite deliberately regressed operation clocks"}
        _, rows, provenance, _ = self.build(self.request(phase_plan=plan))
        by_id = {row["origin"]["native_id"]: row for row in rows}
        self.assertEqual(len(rows), 3)
        self.assertEqual(by_id["100"]["segment"], "before")
        self.assertEqual(by_id["100"]["local_attempt_at"], at("09:05:00").isoformat())
        self.assertEqual(by_id["101"]["segment"], "during")
        self.assertEqual(by_id["102"]["segment"], "after")
        versions = provenance["source_history"]["configuration_versions"]
        self.assertEqual([item["configuration_version"] for item in versions], [1, 2, 3])
        self.assertEqual(versions[0]["configuration_sha256"], versions[2]["configuration_sha256"])
        commits = {item["envelope"]["origin"]["native_id"]: item["first_commit"]
                   for item in provenance["measurements"]}
        self.assertEqual(commits["100"], {"attempt_sequence": 1, "lifecycle_revision": 1, "configuration_version": 1})
        self.assertEqual(commits["101"], {"attempt_sequence": 2, "lifecycle_revision": 2, "configuration_version": 2})
        self.assertEqual(commits["102"], {"attempt_sequence": 4, "lifecycle_revision": 5, "configuration_version": 3})

    def test_explicit_generation_change_preserves_same_native_id_twice(self):
        self.ingest([windows_record(record_id="100")])
        changed = deepcopy(self.config_raw)
        changed["agents"]["001"]["origin"]["generation"] = "fixture-generation-2"
        changed = parse_config(changed)
        journal.configure(self.database, changed, expected_revision=1,
                                 reason="Explicit synthetic reset decision", now=at("09:01:00"))
        self.ingest([windows_record(record_id="100", timestamp="2026-01-01T08:01:00Z")],
                    config=changed, when="09:02:00")
        _, rows, _, assessment = self.build()
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["origin"]["native_id"] for row in rows}, {"100"})
        self.assertEqual({row["origin"]["generation"] for row in rows},
                         {"fixture-generation-1", "fixture-generation-2"})
        self.assertEqual(assessment["stages"]["sentinel"]["unique_originals"], 2)

    def test_historical_normalized_adapter_is_refused_even_when_current_is_wazuh(self):
        normalized = parse_config(collection_configuration(adapter="normalized-v2"))
        self.ingest([event_row()], config=normalized)
        journal.configure(self.database, self.config, expected_revision=1,
                                 reason="Synthetic switch to Wazuh", now=at("09:01:00"))
        self.ingest([windows_record()], when="09:02:00")
        self.assertEqual(self.view()["current_sources"][0]["adapter"], "wazuh-windows")
        with self.assertRaises(ValueError):
            self.build()

    def test_stale_state_binding_refused_after_failure_only_append(self):
        self.ingest([windows_record()])
        request = self.request()
        old_evaluation = request["expected_evaluation_id"]
        journal.record_attempt(self.database, self.config, now=at("09:01:00"), failure_code="input_unreadable")
        self.assertEqual(self.view()["evaluation_id"], old_evaluation)
        with self.assertRaises(ValueError):
            self.build(request)

    def test_evaluation_binding_is_required_even_when_state_hash_matches(self):
        self.ingest([windows_record()])
        request = self.request()
        request["expected_evaluation_id"] = "0" * 64
        with self.assertRaises(ValueError):
            self.build(request)

    def test_synthetic_declaration_cannot_be_missing_or_truthy_substitute(self):
        self.ingest([windows_record()])
        for value in (None, True, {}, {"statement": "real_capture", "declared_by": "reviewer", "reason": "Real data is not allowed"}):
            with self.subTest(value=value):
                request = self.request()
                request["synthetic"] = value
                with self.assertRaises(ValueError):
                    self.build(request)

    def test_request_object_is_not_mutated(self):
        self.ingest([windows_record()])
        request = self.request()
        before = deepcopy(request)
        self.build(request)
        self.assertEqual(request, before)

    def test_json_export_is_not_a_verified_database_input(self):
        from sentinel.bridge import build_bundle
        self.ingest([windows_record()])
        export = self.root / "untrusted-export.json"
        export.write_text(json.dumps(self.view()))
        original = export.read_bytes()
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            build_bundle(export, self.request())
        self.assertEqual(export.read_bytes(), original)

    def test_schema_one_is_not_silently_upgraded_or_converted(self):
        from sentinel.bridge import build_bundle
        self.ingest([windows_record()])
        request = self.request()
        old = self.root / "old-format.sqlite"
        path = self.root / "old-format-input.jsonl"
        path.write_bytes(jsonl([windows_record()]))
        journal_v1.record_attempt(old, self.config, now=at("09:00:00"), batch=load_batch(path, self.config))
        before = old.read_bytes()
        with self.assertRaises(ValueError):
            build_bundle(old, request)
        self.assertEqual(old.read_bytes(), before)

    def test_half_open_window_uses_the_retained_seventh_tick(self):
        self.ingest([
            windows_record(record_id="100", timestamp="2026-01-01T08:00:00.999999900Z"),
            windows_record(record_id="101", timestamp="2026-01-01T08:00:01.000000000Z"),
            windows_record(record_id="102", timestamp="2026-01-01T08:00:01.000000100Z"),
            windows_record(record_id="103", timestamp="2026-01-01T08:00:01.000001000Z"),
        ])
        request = self.request(window={"start": "2026-01-01T08:00:01Z", "end": "2026-01-01T08:00:01.000001Z"})
        _, rows, _, _ = self.build(request)
        self.assertEqual({(row["origin"]["native_id"], row["submicrosecond_tick"]) for row in rows},
                         {("101", 0), ("102", 1)})

    def test_more_than_one_thousand_selected_deliveries_refuses_without_output(self):
        from sentinel.bridge import convert_ledger
        self.ingest([windows_record(record_id=str(number)) for number in range(1001)])
        request = self.request()
        output = self.root / "too-large"
        before = hashlib.sha256(self.database.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):
            convert_ledger(self.database, request, output)
        self.assertFalse(output.exists())
        self.assertEqual(hashlib.sha256(self.database.read_bytes()).hexdigest(), before)

    def test_tampered_ledger_refuses_before_output_creation(self):
        from sentinel.bridge import convert_ledger
        self.ingest([windows_record()])
        request = self.request()
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE envelopes SET sha256=?", ("0" * 64,))
        output = self.root / "tampered"
        before = self.database.read_bytes()
        with self.assertRaises(ValueError):
            convert_ledger(self.database, request, output)
        self.assertFalse(output.exists())
        self.assertEqual(self.database.read_bytes(), before)

    def test_exact_history_and_raw_references_survive_window_selection(self):
        first_path, _ = self.ingest([windows_record(record_id="100", timestamp="2026-01-01T08:00:00.000000700Z")])
        self.ingest([windows_record(record_id="101", timestamp="2026-01-01T08:20:00Z")], when="09:01:00")
        journal.record_attempt(self.database, self.config, now=at("09:30:00"), failure_code="input_unreadable")
        rejected = self.root / "rejected-synthetic.jsonl"
        rejected.write_bytes(jsonl([windows_record(record_id="102", timestamp="unsupported-time")]))
        self.assertEqual(journal.collect(self.database, self.config, rejected, now=at("09:40:00"))["status"], "rejected")
        journal.collect(self.database, self.config, first_path, now=at("09:50:00"))
        before = self.view()
        files, rows, provenance, _ = self.build()
        history = provenance["source_history"]
        for key in ("attempts", "attempt_contexts", "batches", "batch_contexts", "configuration_versions", "lifecycle_events"):
            self.assertEqual(history[key], before[key], key)
        self.assertEqual(history["current_source"], before["current_sources"][0])
        self.assertEqual(len(rows), 1)
        self.assertEqual(provenance["accounting"]["retained_source_envelopes"], 2)
        self.assertEqual(provenance["accounting"]["outside_window_envelopes"], 1)
        self.assertEqual(provenance["accounting"]["attempts_total"], 5)
        self.assertEqual(provenance["accounting"]["failed_attempts"], 1)
        self.assertEqual(provenance["accounting"]["rejected_attempts"], 1)
        self.assertEqual(provenance["accounting"]["retry_attempts"], 1)
        mapping = provenance["measurements"][0]
        original = next(item for item in before["envelopes"] if item["origin"]["native_id"] == "100")
        self.assertEqual(mapping["envelope"], original)
        self.assertEqual(mapping["envelope_sha256"], digest_json(original))
        self.assertEqual(mapping["measurement_sha256"], hashlib.sha256(files["measurements.jsonl"]).hexdigest())
        self.assertEqual(original["raw_reference"]["input_sha256"], hashlib.sha256(first_path.read_bytes()).hexdigest())
        self.assertEqual(original["raw_reference"]["raw_sha256"], hashlib.sha256(first_path.read_bytes()).hexdigest())

    def test_rehashed_measurement_still_must_match_retained_envelope(self):
        from sentinel.bridge_contract import validate_provenance
        from sentinel.capture import assess_capture
        self.ingest([windows_record()])
        files, rows, provenance, _ = self.build()
        rows[0]["principal"] = "principal:invented"
        changed = (canonical_json(rows[0]) + "\n").encode()
        manifest = json.loads(files["manifest.json"])
        descriptor = {"sha256": hashlib.sha256(changed).hexdigest(), "bytes": len(changed), "records": 1}
        manifest["stages"]["sentinel"]["artifact"].update(descriptor)
        manifest_bytes = (canonical_json(manifest) + "\n").encode()
        assessment_bytes = (canonical_json(assess_capture(manifest, {"measurements": changed})) + "\n").encode()
        provenance["measurements"][0]["measurement_sha256"] = descriptor["sha256"]
        provenance["files"]["measurements.jsonl"] = descriptor
        provenance["files"]["manifest.json"] = {"bytes": len(manifest_bytes), "sha256": hashlib.sha256(manifest_bytes).hexdigest()}
        provenance["files"]["assessment.json"] = {"bytes": len(assessment_bytes), "sha256": hashlib.sha256(assessment_bytes).hexdigest()}
        with self.assertRaises(ValueError):
            validate_provenance(provenance, manifest_bytes=manifest_bytes, measurements=changed,
                                assessment_bytes=assessment_bytes)

    def test_measurement_byte_limit_is_independent_of_record_limit(self):
        from sentinel.bridge import convert_ledger
        self.config_raw = collection_configuration(scope="s" * 128, source="c" * 128)
        self.config_raw["agents"]["001"]["asset"] = "a" * 128
        self.config_raw["agents"]["001"]["origin"] = {"namespace": "n" * 128, "generation": "g" * 128}
        self.config_raw["principals"]["LAB\\Example"] = "p" * 128
        self.config = parse_config(self.config_raw)
        self.ingest([windows_record(record_id=str(number)) for number in range(1000)])
        output = self.root / "too-many-bytes"
        with self.assertRaisesRegex(ValueError, "byte bound"):
            convert_ledger(self.database, self.request(), output)
        self.assertFalse(output.exists())

    def test_sidecar_bound_refuses_instead_of_dropping_history(self):
        from sentinel.bridge import convert_ledger
        self.ingest([windows_record()])
        journal.record_attempt(self.database, self.config, now=at("09:01:00"), failure_code="input_unreadable")
        request = self.request()
        output = self.root / "bounded-history"
        before = self.view()
        with patch("sentinel.bridge.MAX_PROVENANCE_BYTES", 1024), self.assertRaisesRegex(ValueError, "history is never truncated"):
            convert_ledger(self.database, request, output)
        self.assertFalse(output.exists())
        self.assertEqual(self.view(), before)

    def test_oversized_sparse_main_is_refused_before_sqlite_open(self):
        from sentinel.bridge import MAX_DATABASE_BYTES, build_bundle
        self.ingest([windows_record()])
        request = self.request()
        oversized = self.root / "oversized.sqlite"
        with oversized.open("wb") as stream:
            stream.truncate(MAX_DATABASE_BYTES + 1)
        with patch.object(journal, "snapshot", side_effect=AssertionError("oversized input reached SQLite")):
            with self.assertRaisesRegex(ValueError, "byte bound"):
                build_bundle(oversized, request)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO creation is unavailable on this runtime")
    def test_fifo_main_is_refused_before_sqlite_open(self):
        from sentinel.bridge import build_bundle
        self.ingest([windows_record()])
        request = self.request()
        fifo = self.root / "fifo.sqlite"
        os.mkfifo(fifo)
        with patch.object(journal, "snapshot", side_effect=AssertionError("FIFO reached SQLite")):
            with self.assertRaises(ValueError):
                build_bundle(fifo, request)

    def test_database_leaf_symlink_is_refused(self):
        from sentinel.bridge import build_bundle
        self.ingest([windows_record()])
        alias = self.root / "alias.sqlite"
        alias.symlink_to(self.database)
        with self.assertRaises(ValueError):
            build_bundle(alias, self.request())

    def test_dangling_wal_symlink_is_refused(self):
        self.ingest([windows_record()])
        request = self.request()
        Path(str(self.database) + "-wal").symlink_to(self.root / "absent")
        with self.assertRaises(ValueError):
            self.build(request)

    def test_wal_committed_evidence_is_not_replaced_by_main_file_hash(self):
        self.ingest([windows_record(record_id="100")])
        connection = sqlite3.connect(self.database)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        connection.execute("PRAGMA wal_autocheckpoint=0")
        connection.execute("BEGIN")
        connection.execute("SELECT COUNT(*) FROM envelopes").fetchone()
        main_before = self.database.read_bytes()
        self.ingest([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")], when="09:01:00")
        self.assertGreater(Path(str(self.database) + "-wal").stat().st_size, 0)
        self.assertEqual(self.database.read_bytes(), main_before)
        _, rows, _, _ = self.build()
        self.assertEqual({row["origin"]["native_id"] for row in rows}, {"100", "101"})

    def test_concurrent_wal_append_does_not_mix_two_verified_snapshots(self):
        self.ingest([windows_record(record_id="100")])
        request = self.request()
        connection = sqlite3.connect(self.database)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        connection.execute("PRAGMA wal_autocheckpoint=0")
        original_inspect = journal._inspect
        inserted = False

        def append_after_snapshot_started(conn, scope, now, **kwargs):
            nonlocal inserted
            if not inserted:
                conn.execute("SELECT sha256 FROM scope_state WHERE scope=?", (scope,)).fetchone()
                inserted = True
                self.ingest([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")], when="09:01:00")
            return original_inspect(conn, scope, now, **kwargs)

        with patch.object(journal, "_inspect", side_effect=append_after_snapshot_started):
            _, rows, _, _ = self.build(request)
        self.assertTrue(inserted)
        self.assertEqual([row["origin"]["native_id"] for row in rows], ["100"])
        self.assertEqual(len(self.view()["envelopes"]), 2)


if __name__ == "__main__":
    unittest.main()
