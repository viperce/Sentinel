"""Local bundle publication failure boundaries; no telemetry or network I/O."""
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel import bundle


class BundlePublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.output = self.parent / "bundle"
        # Semantic validation is the caller's job; this module inventories bytes.
        self.members = {
            "manifest.json": b'{"example":"synthetic"}\n',
            "measurements.jsonl": b'{"record":1}\n',
            "provenance.json": b'{"history":[]}\n',
            "assessment.json": b'{"coverage":"unknown"}\n',
        }

    def assert_valid_completion(self, path=None, members=None):
        path, members = path or self.output, members or self.members
        raw = (path / bundle.COMPLETION_FILE).read_bytes()
        marker = json.loads(raw)
        self.assertEqual(marker, {
            "schema_version": 1,
            "bundle_format": "sentinel-capture-bridge",
            "status": "complete",
            "members": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                        for name, data in members.items()},
            "total_member_bytes": sum(map(len, members.values())),
            "byte_inventory_only": True,
        })
        for name, data in members.items():
            self.assertEqual((path / name).read_bytes(), data)
        return raw

    def test_complete_new_bundle_retains_exact_bytes_and_marker_inventory(self):
        result = bundle.publish_bundle(self.output, self.members)
        marker = self.assert_valid_completion()
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["bundle_schema_version"], 1)
        self.assertEqual(result["completion_sha256"], hashlib.sha256(marker).hexdigest())
        self.assertTrue(result["staging_removed"])
        self.assertEqual({path.name for path in self.output.iterdir()}, set(self.members) | {"completion.json"})

    def test_empty_measurements_are_preserved_as_declared_bytes(self):
        self.members["measurements.jsonl"] = b""
        bundle.publish_bundle(self.output, self.members)
        self.assert_valid_completion()

    @unittest.skipUnless(os.name == "posix", "POSIX creation modes")
    def test_private_modes_even_under_restrictive_umask(self):
        prior = os.umask(0o777)
        try:
            bundle.publish_bundle(self.output, self.members)
        finally:
            os.umask(prior)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o700)
        for path in self.output.iterdir():
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_exact_inventory_refuses_missing_extra_marker_and_path_names_before_writing(self):
        variants = [
            {},
            {key: value for key, value in self.members.items() if key != "manifest.json"},
            {**self.members, "unexpected.json": b"x"},
            {**self.members, "completion.json": b"x"},
            {**self.members, "../escaped": b"x"},
            {**self.members, str(self.parent / "absolute"): b"x"},
        ]
        for members in variants:
            with self.subTest(keys=list(members)):
                with self.assertRaises(bundle.BundleError):
                    bundle.publish_bundle(self.output, members)
                self.assertFalse(self.output.exists())
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_only_immutable_bytes_are_accepted(self):
        for value in ("text", bytearray(b"mutable"), memoryview(b"view"), None, 1):
            with self.subTest(type=type(value).__name__):
                members = {**self.members, "measurements.jsonl": value}
                with self.assertRaises(bundle.BundleError):
                    bundle.publish_bundle(self.output, members)
                self.assertFalse(self.output.exists())

    def test_each_member_byte_bound_is_enforced_before_output(self):
        for name, maximum in bundle.MEMBER_LIMITS.items():
            with self.subTest(name=name):
                with self.assertRaises(bundle.BundleError):
                    bundle.publish_bundle(self.output, {**self.members, name: b"x" * (maximum + 1)})
                self.assertFalse(self.output.exists())

    def test_combined_byte_bound_refuses_without_partial_output(self):
        with patch.object(bundle, "MAX_TOTAL_BYTES", sum(map(len, self.members.values())) - 1):
            with self.assertRaises(bundle.BundleError):
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(self.output.exists())

    def test_parent_must_exist_without_creating_parent_chains(self):
        missing = self.parent / "missing" / "nested"
        with self.assertRaises(bundle.BundleError):
            bundle.publish_bundle(missing / "output", self.members)
        self.assertFalse((self.parent / "missing").exists())

    def test_regular_file_parent_is_refused_and_preserved(self):
        parent = self.parent / "file-parent"
        parent.write_bytes(b"preserve")
        with self.assertRaises(bundle.BundleError):
            bundle.publish_bundle(parent / "output", self.members)
        self.assertEqual(parent.read_bytes(), b"preserve")

    def test_existing_empty_and_nonempty_directories_are_never_reused(self):
        self.output.mkdir()
        with self.assertRaises(bundle.BundleError) as error:
            bundle.publish_bundle(self.output, self.members)
        self.assertTrue(error.exception.cleanup_complete)
        self.assertEqual(list(self.output.iterdir()), [])
        (self.output / "foreign").write_bytes(b"keep")
        with self.assertRaises(bundle.BundleError):
            bundle.publish_bundle(self.output, self.members)
        self.assertEqual((self.output / "foreign").read_bytes(), b"keep")

    def test_existing_regular_destination_is_preserved(self):
        self.output.write_bytes(b"preserve")
        with self.assertRaises(bundle.BundleError):
            bundle.publish_bundle(self.output, self.members)
        self.assertEqual(self.output.read_bytes(), b"preserve")

    @unittest.skipUnless(hasattr(os, "symlink"), "symlink support")
    def test_existing_and_dangling_symlink_destinations_are_preserved(self):
        for exists in (False, True):
            with self.subTest(target_exists=exists):
                target = self.parent / ("target-" + str(exists))
                if exists:
                    target.mkdir()
                    (target / "foreign").write_bytes(b"keep")
                self.output.symlink_to(target, target_is_directory=True)
                with self.assertRaises(bundle.BundleError):
                    bundle.publish_bundle(self.output, self.members)
                self.assertTrue(self.output.is_symlink())
                if exists:
                    self.assertEqual((target / "foreign").read_bytes(), b"keep")
                self.output.unlink()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO support")
    def test_fifo_destination_is_refused_without_opening_it(self):
        os.mkfifo(self.output)
        with self.assertRaises(bundle.BundleError):
            bundle.publish_bundle(self.output, self.members)
        self.assertTrue(stat.S_ISFIFO(self.output.lstat().st_mode))

    def test_destination_created_by_competing_publisher_is_preserved(self):
        original = Path.mkdir

        def competitor(path, *args, **kwargs):
            original(path, *args, **kwargs)
            (path / "foreign").write_bytes(b"competing publisher")
            raise FileExistsError("competing reservation")

        with patch.object(Path, "mkdir", competitor):
            with self.assertRaises(bundle.BundleError):
                bundle.publish_bundle(self.output, self.members)
        self.assertEqual({path.name for path in self.output.iterdir()}, {"foreign"})
        self.assertEqual((self.output / "foreign").read_bytes(), b"competing publisher")

    def test_failure_before_each_member_or_marker_write_removes_only_owned_output(self):
        original = bundle._write_owned
        for failed in list(self.members) + [bundle._PENDING_COMPLETION]:
            with self.subTest(stage=failed):
                def fail(path, data, owned):
                    if path.name == failed:
                        raise OSError("injected")
                    original(path, data, owned)

                with patch.object(bundle, "_write_owned", fail):
                    with self.assertRaises(bundle.BundleError) as error:
                        bundle.publish_bundle(self.output, self.members)
                self.assertTrue(error.exception.cleanup_complete)
                self.assertFalse(self.output.exists())

    def test_partial_write_failure_cleans_the_registered_file(self):
        original = os.write
        calls = 0

        def fail(descriptor, data):
            nonlocal calls
            calls += 1
            if calls == 1:
                return original(descriptor, data[:1])
            raise OSError("injected partial write")

        with patch.object(bundle.os, "write", fail):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertTrue(error.exception.cleanup_complete)
        self.assertFalse(self.output.exists())

    def test_zero_byte_write_does_not_loop_or_publish(self):
        with patch.object(bundle.os, "write", return_value=0):
            with self.assertRaises(bundle.BundleError):
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(self.output.exists())

    def test_short_successful_writes_preserve_complete_bytes(self):
        original = os.write
        with patch.object(bundle.os, "write", lambda descriptor, data: original(descriptor, data[:3])):
            bundle.publish_bundle(self.output, self.members)
        self.assert_valid_completion()

    def test_file_sync_failure_prevents_completion(self):
        with patch.object(bundle.os, "fsync", side_effect=OSError("injected sync failure")):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertTrue(error.exception.cleanup_complete)
        self.assertFalse(self.output.exists())

    def test_marker_is_linked_only_after_every_complete_member_and_pending_marker(self):
        original = os.link
        written = []
        write = bundle._write_owned

        def tracked(path, data, owned):
            write(path, data, owned)
            written.append(path.name)

        def observe(source, destination, **kwargs):
            self.assertEqual(written, list(self.members) + [bundle._PENDING_COMPLETION])
            self.assertFalse(Path(destination).exists())
            for name, data in self.members.items():
                self.assertEqual((self.output / name).read_bytes(), data)
            self.assertEqual(json.loads(Path(source).read_bytes())["status"], "complete")
            return original(source, destination, **kwargs)

        with patch.object(bundle, "_write_owned", tracked), patch.object(bundle.os, "link", observe):
            bundle.publish_bundle(self.output, self.members)
        self.assert_valid_completion()

    def test_unsupported_link_publication_fails_closed_and_cleans(self):
        for failure in (OSError("unsupported"), NotImplementedError("unsupported")):
            with self.subTest(error=type(failure).__name__):
                with patch.object(bundle.os, "link", side_effect=failure):
                    with self.assertRaises(bundle.BundleError) as error:
                        bundle.publish_bundle(self.output, self.members)
                self.assertTrue(error.exception.cleanup_complete)
                self.assertFalse(self.output.exists())

    def test_link_error_after_actual_creation_keeps_completed_result_with_warning(self):
        original = os.link

        def reported_error(source, destination, **kwargs):
            original(source, destination, **kwargs)
            raise OSError("link was created before reported failure")

        with patch.object(bundle.os, "link", reported_error):
            result = bundle.publish_bundle(self.output, self.members)
        self.assertEqual(result["status"], "published")
        self.assertIn("completion_link_status_recovered", result["warnings"])
        self.assert_valid_completion()

    def test_interrupt_after_actual_marker_creation_preserves_complete_files(self):
        original = os.link

        def interrupted(source, destination, **kwargs):
            original(source, destination, **kwargs)
            raise KeyboardInterrupt

        with patch.object(bundle.os, "link", interrupted):
            with self.assertRaises(KeyboardInterrupt) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertTrue(getattr(error.exception, "bundle_published", False))
        self.assert_valid_completion()

    def test_competing_completion_name_is_not_overwritten_or_removed(self):
        def competitor(source, destination, **kwargs):
            Path(destination).write_bytes(b"foreign completion")
            raise FileExistsError("competing completion")

        with patch.object(bundle.os, "link", competitor):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertEqual({path.name for path in self.output.iterdir()}, {bundle.COMPLETION_FILE})
        self.assertEqual((self.output / bundle.COMPLETION_FILE).read_bytes(), b"foreign completion")

    def test_competing_member_is_preserved_during_failure_cleanup(self):
        original = bundle._write_owned

        def competitor(path, data, owned):
            if path.name == "assessment.json":
                path.write_bytes(b"foreign assessment")
            original(path, data, owned)

        with patch.object(bundle, "_write_owned", competitor):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertEqual({path.name for path in self.output.iterdir()}, {"assessment.json"})
        self.assertEqual((self.output / "assessment.json").read_bytes(), b"foreign assessment")

    def test_replaced_owned_file_is_not_deleted_during_cleanup(self):
        original = bundle._write_owned

        def replace(path, data, owned):
            if path.name == "assessment.json":
                (self.output / "manifest.json").rename(self.parent / "moved-original")
                (self.output / "manifest.json").write_bytes(b"replacement")
                raise OSError("replacement occurred")
            original(path, data, owned)

        with patch.object(bundle, "_write_owned", replace):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertEqual((self.output / "manifest.json").read_bytes(), b"replacement")
        self.assertEqual((self.parent / "moved-original").read_bytes(), self.members["manifest.json"])

    def test_replaced_output_directory_is_not_recursively_cleaned(self):
        original = bundle._write_owned

        def replace(path, data, owned):
            if path.name == "measurements.jsonl":
                self.output.rename(self.parent / "moved-output")
                self.output.mkdir()
                (self.output / "foreign").write_bytes(b"replacement directory")
                raise OSError("directory replaced")
            original(path, data, owned)

        with patch.object(bundle, "_write_owned", replace):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertEqual((self.output / "foreign").read_bytes(), b"replacement directory")
        self.assertEqual((self.parent / "moved-output/manifest.json").read_bytes(), self.members["manifest.json"])

    def test_unverified_reserved_directory_reports_incomplete_cleanup(self):
        with patch.object(bundle, "_identity", return_value=None):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertTrue(self.output.is_dir())
        self.assertFalse((self.output / bundle.COMPLETION_FILE).exists())

    def test_failed_prepublication_cleanup_is_reported_without_marker(self):
        original = bundle._write_owned

        def fail(path, data, owned):
            if path.name == "measurements.jsonl":
                raise OSError("injected write failure")
            original(path, data, owned)

        with patch.object(bundle, "_write_owned", fail), patch.object(bundle, "_unlink_owned", return_value=False):
            with self.assertRaises(bundle.BundleError) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(error.exception.cleanup_complete)
        self.assertIn("incomplete output remains", str(error.exception))
        self.assertEqual((self.output / "manifest.json").read_bytes(), self.members["manifest.json"])
        self.assertFalse((self.output / bundle.COMPLETION_FILE).exists())

    def test_postpublication_sync_failure_returns_warnings_and_keeps_valid_bundle(self):
        with patch.object(bundle, "_sync_directory", return_value=False):
            result = bundle.publish_bundle(self.output, self.members)
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["warnings"], ["bundle_directory_sync_unavailable", "parent_directory_sync_unavailable"])
        self.assertFalse(result["directory_synced"])
        self.assertFalse(result["parent_directory_synced"])
        self.assert_valid_completion()

    def test_postpublication_parent_sync_failure_is_separately_reported(self):
        with patch.object(bundle, "_sync_directory", side_effect=[True, False]):
            result = bundle.publish_bundle(self.output, self.members)
        self.assertTrue(result["directory_synced"])
        self.assertFalse(result["parent_directory_synced"])
        self.assertEqual(result["warnings"], ["parent_directory_sync_unavailable"])
        self.assert_valid_completion()

    def test_housekeeping_interrupt_reports_published_status_and_keeps_files(self):
        with patch.object(bundle, "_sync_directory", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt) as error:
                bundle.publish_bundle(self.output, self.members)
        self.assertTrue(error.exception.bundle_published)
        self.assert_valid_completion()

    def test_postpublication_staging_cleanup_failure_preserves_completed_result(self):
        with patch.object(bundle, "_unlink_owned", return_value=False):
            result = bundle.publish_bundle(self.output, self.members)
        self.assertEqual(result["status"], "published")
        self.assertFalse(result["staging_removed"])
        self.assertIn("completion_staging_cleanup_failed", result["warnings"])
        self.assertEqual((self.output / bundle._PENDING_COMPLETION).read_bytes(), self.assert_valid_completion())

    def test_keyboard_interrupt_before_publication_cleans_and_remains_an_interrupt(self):
        with patch.object(bundle.os, "link", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                bundle.publish_bundle(self.output, self.members)
        self.assertFalse(self.output.exists())

    def test_input_mapping_is_detached_before_file_writes(self):
        expected = dict(self.members)
        original = bundle._write_owned

        def mutate(path, data, owned):
            if path.name == "manifest.json":
                self.members["assessment.json"] = b"reassigned after preparation"
            original(path, data, owned)

        with patch.object(bundle, "_write_owned", mutate):
            bundle.publish_bundle(self.output, self.members)
        self.assert_valid_completion(members=expected)


if __name__ == "__main__":
    unittest.main()
