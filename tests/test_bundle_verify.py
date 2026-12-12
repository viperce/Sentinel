"""Read-only completed-bundle checks; all data and filesystem races are synthetic."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from sentinel import journal
from sentinel.adapters import canonical_json
from sentinel.bridge import build_bundle
from sentinel.bundle import COMPLETION_FILE, MEMBER_LIMITS, publish_bundle
from sentinel import bundle_verify
from sentinel.capture import assess_capture

from bridge_support import NOW, make_ledger, request_for


def encoded(value):
    return (canonical_json(value) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BundleVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_directory = tempfile.TemporaryDirectory()
        directory = Path(cls.fixture_directory.name)
        cls.database, _ = make_ledger(directory)
        view = journal.snapshot(cls.database, "lab-a", now=NOW)
        cls.expected_snapshot = view
        cls.members = build_bundle(cls.database, request_for(view))

    @classmethod
    def tearDownClass(cls):
        cls.fixture_directory.cleanup()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.path = self.directory / "completed"
        self.published = publish_bundle(self.path, self.members)

    def marker(self):
        return json.loads((self.path / COMPLETION_FILE).read_bytes())

    def write_marker(self, marker):
        (self.path / COMPLETION_FILE).write_bytes(encoded(marker))

    def rehash_marker(self):
        marker = self.marker()
        total = 0
        for name in MEMBER_LIMITS:
            data = (self.path / name).read_bytes()
            marker["members"][name] = {"bytes": len(data), "sha256": digest(data)}
            total += len(data)
        marker["total_member_bytes"] = total
        self.write_marker(marker)

    def persist_rehashed_members(self, members):
        for name, data in members.items():
            (self.path / name).write_bytes(data)
        self.rehash_marker()

    def linked_members(self, *, phase_reason=None, attempt_time=None):
        members = dict(self.members)
        provenance = json.loads(members["provenance.json"])
        manifest = json.loads(members["manifest.json"])
        if phase_reason is not None:
            manifest["stages"]["sentinel"]["reason"] = phase_reason
        if attempt_time is not None:
            lines = members["measurements.jsonl"].splitlines(keepends=True)
            row = json.loads(lines[0])
            row["local_attempt_at"] = attempt_time
            lines[0] = encoded(row)
            members["measurements.jsonl"] = b"".join(lines)
            provenance["measurements"][0]["measurement_sha256"] = digest(lines[0])
        artifact = manifest["stages"]["sentinel"]["artifact"]
        artifact.update(sha256=digest(members["measurements.jsonl"]),
                        bytes=len(members["measurements.jsonl"]),
                        records=len(members["measurements.jsonl"].splitlines()))
        members["manifest.json"] = encoded(manifest)
        members["assessment.json"] = encoded(assess_capture(manifest, {"measurements": members["measurements.jsonl"]}))
        for name in ("manifest.json", "measurements.jsonl", "assessment.json"):
            provenance["files"][name]["sha256"] = digest(members[name])
            provenance["files"][name]["bytes"] = len(members[name])
        members["provenance.json"] = encoded(provenance)
        return members

    def test_completed_bundle_returns_only_internal_consistency_without_byte_changes(self):
        before = {name: (self.path / name).read_bytes() for name in (*MEMBER_LIMITS, COMPLETION_FILE)}
        source_before = self.database.read_bytes()
        result = bundle_verify.verify_bundle(self.path)
        self.assertEqual(result, {
            "status": "bundle_consistent", "verification": "internal_consistency", "ledger_reverified": False,
            "scope": "lab-a", "source": "source-a", "measurements": 3, "retained_attempts": 1,
            "state_sha256": self.expected_snapshot["state_sha256"],
            "evaluation_id": self.expected_snapshot["evaluation_id"],
            "coverage": "unknown", "real_capture_executed": False,
            "completion_sha256": self.published["completion_sha256"],
        })
        self.assertEqual(before, {name: (self.path / name).read_bytes() for name in before})
        self.assertEqual(source_before, self.database.read_bytes())

    def test_only_declared_files_are_read_without_network_ledger_or_directory_scan(self):
        (self.path / "unlisted.json").write_bytes(b"not assessed\n")
        read = bundle_verify._read_regular
        names = []

        def observed(path, maximum):
            names.append(path.name)
            return read(path, maximum)

        with patch.object(bundle_verify, "_read_regular", side_effect=observed), \
                patch.object(Path, "iterdir", side_effect=AssertionError("no discovery")), \
                patch("os.scandir", side_effect=AssertionError("no directory scan")), \
                patch.object(journal, "snapshot", side_effect=AssertionError("no ledger read")), \
                patch.object(socket, "socket", side_effect=AssertionError("no socket")):
            result = bundle_verify.verify_bundle(self.path)
        self.assertEqual(names, [COMPLETION_FILE, *MEMBER_LIMITS, COMPLETION_FILE])
        self.assertFalse(result["ledger_reverified"])
        self.assertEqual((self.path / "unlisted.json").read_bytes(), b"not assessed\n")

    def test_missing_completion_marker_preserves_incomplete_members(self):
        (self.path / COMPLETION_FILE).unlink()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        for name, data in self.members.items():
            self.assertEqual((self.path / name).read_bytes(), data)
        self.assertTrue(self.path.is_dir())

    def test_invalid_or_incomplete_marker_json_is_refused(self):
        for raw in (b"", b'{"schema_version":', b"[]", b"\xff",
                    b'{"schema_version":1,"schema_version":1}', b'{"schema_version":NaN}'):
            with self.subTest(raw=raw):
                (self.path / COMPLETION_FILE).write_bytes(raw)
                with self.assertRaises(ValueError):
                    bundle_verify.verify_bundle(self.path)

    def test_marker_contract_fields_types_and_completion_status_are_exact(self):
        original = self.marker()
        cases = []
        for key in original:
            altered = deepcopy(original)
            del altered[key]
            cases.append(altered)
        for key, value in (("extra", True), ("schema_version", True), ("schema_version", 2),
                           ("bundle_format", "arbitrary-export"), ("status", "pending"),
                           ("byte_inventory_only", 1), ("byte_inventory_only", False)):
            altered = deepcopy(original)
            altered[key] = value
            cases.append(altered)
        for marker in cases:
            self.write_marker(marker)
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                bundle_verify.verify_bundle(self.path)

    def test_marker_inventory_cannot_name_paths_or_add_or_omit_members(self):
        original = self.marker()
        for key in ("../outside", "extra.json", "completion.json", str(self.directory / "absolute.json")):
            marker = deepcopy(original)
            marker["members"][key] = {"bytes": 0, "sha256": digest(b"")}
            self.write_marker(marker)
            with self.subTest(key=key), self.assertRaises(ValueError):
                bundle_verify.verify_bundle(self.path)
        marker = deepcopy(original)
        del marker["members"]["provenance.json"]
        self.write_marker(marker)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_member_descriptors_require_typed_sizes_and_exact_lowercase_hashes(self):
        original = self.marker()
        for key, value in (("bytes", True), ("bytes", -1), ("bytes", 1.0),
                           ("sha256", "F" * 64), ("sha256", "f" * 63), ("sha256", None),
                           ("unexpected", 0)):
            marker = deepcopy(original)
            marker["members"]["manifest.json"][key] = value
            self.write_marker(marker)
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                bundle_verify.verify_bundle(self.path)

    def test_marker_bound_and_per_member_declaration_bounds_precede_member_reads(self):
        (self.path / COMPLETION_FILE).write_bytes(b" " * (bundle_verify.MAX_COMPLETION_BYTES + 1))
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        self.recreate()
        original = self.marker()
        for name, maximum in MEMBER_LIMITS.items():
            marker = deepcopy(original)
            marker["members"][name]["bytes"] = maximum + 1
            marker["total_member_bytes"] = sum(item["bytes"] for item in marker["members"].values())
            self.write_marker(marker)
            read = bundle_verify._read_regular
            names = []

            def observed(path, limit):
                names.append(path.name)
                return read(path, limit)

            with self.subTest(name=name), patch.object(bundle_verify, "_read_regular", side_effect=observed):
                with self.assertRaises(ValueError):
                    bundle_verify.verify_bundle(self.path)
            self.assertEqual(names, [COMPLETION_FILE])

    def recreate(self):
        # Only this test's known files are replaced; no recursive deletion.
        for name in (*MEMBER_LIMITS, COMPLETION_FILE):
            (self.path / name).unlink()
        self.path.rmdir()
        self.published = publish_bundle(self.path, self.members)

    def test_aggregate_bound_and_declared_total_are_enforced(self):
        marker = self.marker()
        total = marker["total_member_bytes"]
        with patch.object(bundle_verify, "MAX_TOTAL_BYTES", total - 1), self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        for value in (total + 1, True, -1):
            marker["total_member_bytes"] = value
            self.write_marker(marker)
            with self.subTest(value=value), self.assertRaises(ValueError):
                bundle_verify.verify_bundle(self.path)

    def test_missing_member_and_same_size_hash_change_are_refused(self):
        target = self.path / "measurements.jsonl"
        original = target.read_bytes()
        target.unlink()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        target.write_bytes(b"x" + original[1:])
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_actual_oversized_regular_file_is_rejected_before_loading_payload(self):
        marker = self.marker()
        marker["members"]["manifest.json"]["bytes"] = MEMBER_LIMITS["manifest.json"]
        marker["total_member_bytes"] = sum(item["bytes"] for item in marker["members"].values())
        self.write_marker(marker)
        with (self.path / "manifest.json").open("wb") as stream:
            stream.truncate(MEMBER_LIMITS["manifest.json"] + 1)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_directory_must_be_explicit_existing_and_non_symbolic(self):
        for value in (str(self.path), None, self.directory / "absent", self.path / "manifest.json"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                bundle_verify.verify_bundle(value)
        link = self.directory / "linked"
        link.symlink_to(self.path, target_is_directory=True)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(link)

    def test_completion_symlink_or_directory_is_refused(self):
        target = self.path / COMPLETION_FILE
        original = target.read_bytes()
        copy = self.directory / "copied-completion.json"
        copy.write_bytes(original)
        target.unlink()
        target.symlink_to(copy)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        target.unlink()
        target.mkdir()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_member_symlinks_and_directories_are_refused(self):
        target = self.path / "assessment.json"
        copy = self.directory / "copied-assessment.json"
        copy.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(copy)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        target.unlink()
        target.mkdir()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO behavior requires mkfifo")
    def test_completion_and_member_fifos_are_refused_without_writer(self):
        marker_path = self.path / COMPLETION_FILE
        marker = marker_path.read_bytes()
        marker_path.unlink()
        os.mkfifo(marker_path)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        marker_path.unlink()
        marker_path.write_bytes(marker)
        target = self.path / "manifest.json"
        target.unlink()
        os.mkfifo(target)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO behavior requires mkfifo")
    def test_unlisted_fifo_is_not_discovered_or_opened(self):
        extra = self.path / "unlisted-pipe"
        os.mkfifo(extra)
        result = bundle_verify.verify_bundle(self.path)
        self.assertEqual(result["status"], "bundle_consistent")

    def test_rehashed_marker_does_not_approve_false_provenance_claims(self):
        provenance = json.loads(self.members["provenance.json"])
        provenance["coverage"] = "complete"
        (self.path / "provenance.json").write_bytes(encoded(provenance))
        self.rehash_marker()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_rehashed_marker_does_not_approve_request_binding_mismatch(self):
        provenance = json.loads(self.members["provenance.json"])
        provenance["request"]["expected_state_sha256"] = "0" * 64
        (self.path / "provenance.json").write_bytes(encoded(provenance))
        self.rehash_marker()
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_rehashed_semantic_phase_mismatch_still_fails(self):
        members = self.linked_members(phase_reason="Different from the declared null whole-phase reason.")
        self.persist_rehashed_members(members)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_rehashed_later_attempt_time_still_fails_original_commit_binding(self):
        members = self.linked_members(attempt_time="2026-12-12T08:21:00+00:00")
        self.persist_rehashed_members(members)
        with self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)

    def test_completion_marker_change_during_verification_is_refused(self):
        read = bundle_verify._read_regular
        reads = 0

        def changed(path, maximum):
            nonlocal reads
            if path.name == COMPLETION_FILE:
                reads += 1
                if reads == 2:
                    path.write_bytes(path.read_bytes() + b"\n")
            return read(path, maximum)

        with patch.object(bundle_verify, "_read_regular", side_effect=changed), self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        self.assertEqual(reads, 2)

    def test_completion_marker_removed_during_verification_is_refused(self):
        validate = bundle_verify.validate_provenance

        def removed(*args, **kwargs):
            result = validate(*args, **kwargs)
            (self.path / COMPLETION_FILE).unlink()
            return result

        with patch.object(bundle_verify, "validate_provenance", side_effect=removed), self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        self.assertTrue((self.path / "provenance.json").is_file())

    def test_same_bytes_in_replaced_directory_are_refused(self):
        validate = bundle_verify.validate_provenance
        original_directory = self.directory / "original-directory"

        def replaced(*args, **kwargs):
            result = validate(*args, **kwargs)
            self.path.rename(original_directory)
            publish_bundle(self.path, self.members)
            return result

        with patch.object(bundle_verify, "validate_provenance", side_effect=replaced), self.assertRaises(ValueError):
            bundle_verify.verify_bundle(self.path)
        self.assertTrue((original_directory / COMPLETION_FILE).is_file())
        self.assertTrue((self.path / COMPLETION_FILE).is_file())


if __name__ == "__main__":
    unittest.main()
