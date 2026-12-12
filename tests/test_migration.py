"""Independent copy-migration tests using only generated schema-1 fixtures."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel import journal, journal_v1, migration
from sentinel.adapters import canonical_json, digest_json
from sentinel.collection import parse_config
from collection_support import collection_configuration, jsonl
from support import windows_record


NOW = datetime(2026, 1, 1, 8, 4, tzinfo=timezone.utc)


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.source = self.directory / "schema-one.sqlite"
        self.destination = self.directory / "schema-two.sqlite"

    def config(self, *, source="source-a", scope="lab-a"):
        return parse_config(collection_configuration(source=source, scope=scope))

    def input(self, records=None, *, raw=None):
        path = self.directory / "input.jsonl"
        path.write_bytes(raw if raw is not None else jsonl(records or [windows_record()]))
        return path

    def fixture(self):
        config = self.config()
        records = [windows_record(str(100 + index), "4624" if index == 3 else "4625",
                                  f"2026-01-01T08:0{index}:00.0000000Z") for index in range(4)]
        journal_v1.collect(self.source, config, self.input(records), now=NOW)
        journal_v1.collect(self.source, config, self.input(raw=b"{bad json}\n"), now=NOW + timedelta(seconds=1))
        journal_v1.collect(self.source, config, self.input(records), now=NOW + timedelta(seconds=2))
        journal_v1.collect(self.source, config, self.directory / "missing.jsonl", now=NOW + timedelta(seconds=3))
        journal_v1.register(self.source, self.config(source="never-seen"), now=NOW)
        journal_v1.collect(self.source, self.config(scope="lab-b"), self.input(), now=NOW)
        return {scope: journal_v1.snapshot(self.source, scope, now=NOW + timedelta(seconds=4))
                for scope in ("lab-a", "lab-b")}

    def single(self):
        journal_v1.collect(self.source, self.config(), self.input(), now=NOW)

    def raw_rows(self, path, *, migrated=False):
        with sqlite3.connect(path) as conn:
            return {table: conn.execute(
                f"SELECT {columns} FROM {'legacy_scope_state' if migrated and table == 'scope_state' else table} "
                f"ORDER BY {migration._TABLE_ORDER[table]}").fetchall()
                    for table, columns in migration._TABLE_COLUMNS.items()}

    def assert_no_staging(self):
        self.assertEqual(list(self.directory.glob(".sentinel-migration-*")), [])

    def refused_without_change(self, *, error=(ValueError, sqlite3.Error), **kwargs):
        original = self.source.read_bytes()
        with self.assertRaises(error):
            migration.migrate(self.source, self.destination, now=NOW, **kwargs)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse(self.destination.exists())
        self.assert_no_staging()

    def test_multiscope_migration_preserves_exact_rows_findings_receipts_and_unknowns(self):
        before = self.fixture()
        old_bytes, rows = self.source.read_bytes(), self.raw_rows(self.source)
        result = migration.migrate(self.source, self.destination, now=NOW + timedelta(seconds=4))
        self.assertEqual(result["status"], "migrated")
        self.assertEqual(result["migrated_scopes"], 2)
        self.assertEqual(result["source_open_mode"], "read_only")
        self.assertTrue(result["historical_rows_preserved"])
        self.assertTrue(result["staging_removed"])
        self.assertEqual(self.source.read_bytes(), old_bytes)
        self.assertEqual(self.raw_rows(self.destination, migrated=True), rows)
        for scope, old in before.items():
            new = journal.snapshot(self.destination, scope, now=NOW + timedelta(seconds=4))
            self.assertEqual(new["database_schema_version"], 2)
            for key in migration._PRESERVED_FIELDS:
                self.assertEqual(new[key], old[key], (scope, key))
            self.assertNotEqual(new["state_sha256"], old["state_sha256"])
            old_health = {row["source"]: row for row in old["health"]["sources"]}
            for health in new["health"]["sources"]:
                for key in ("state", "last_data_receipt_at", "last_failure_at", "last_failure_code"):
                    self.assertEqual(health[key], old_health[health["source"]][key])
        self.assert_no_staging()

    def test_manifest_references_complete_snapshot_and_archived_states_without_path_or_map(self):
        before = self.fixture()
        result = migration.migrate(self.source, self.destination, now=NOW)
        with sqlite3.connect(self.destination) as conn:
            conn.row_factory = sqlite3.Row
            manifest = journal._migration_record(conn)
        self.assertEqual(result["manifest_sha256"], digest_json(manifest))
        self.assertEqual(set(manifest["legacy_scopes"]), set(before))
        self.assertEqual(manifest["migrated_at"], NOW.isoformat())
        self.assertEqual(manifest["snapshot_database_sha256"], result["snapshot_database_sha256"])
        self.assertEqual(len(manifest["snapshot_database_sha256"]), 64)
        for scope, old in before.items():
            self.assertEqual(manifest["legacy_scopes"][scope], {
                "state_sha256": old["state_sha256"], "evaluation_id": old["evaluation_id"],
                "attempt_count": len(old["attempts"]),
            })
        encoded = canonical_json(manifest)
        for forbidden in (str(self.directory), "LAB\\Example", "synthetic-manager"):
            self.assertNotIn(forbidden, encoded)

    def test_registered_source_without_attempt_has_unknown_migration_time_and_no_fresh_evidence(self):
        journal_v1.register(self.source, self.config(), now=NOW)
        migration.migrate(self.source, self.destination, now=NOW + timedelta(days=1))
        view = journal.snapshot(self.destination, "lab-a", now=NOW + timedelta(days=1))
        self.assertEqual(view["attempts"], [])
        self.assertEqual(view["events"], [])
        self.assertEqual(view["health"]["sources"][0]["state"], "unknown")
        with sqlite3.connect(self.destination) as conn:
            conn.row_factory = sqlite3.Row
            lifecycle = journal._decode(conn.execute("SELECT * FROM lifecycle_events").fetchone())
        self.assertIsNone(lifecycle["recorded_at"])
        self.assertEqual(lifecycle["provenance"], "migration")
        self.assertEqual(lifecycle["after_attempt"], 0)

    def test_migrated_destination_accepts_new_attempt_without_changing_old_rows(self):
        self.single()
        before = self.raw_rows(self.source)
        migration.migrate(self.source, self.destination, now=NOW)
        result = journal.collect(self.destination, self.config(),
                                 self.input([windows_record("999", "4624", "2026-01-01T08:04:00.0000000Z")]), now=NOW)
        self.assertEqual(result["status"], "imported")
        self.assertEqual(result["sequence"], 2)
        after = self.raw_rows(self.destination, migrated=True)
        for table, old in before.items():
            self.assertTrue(all(row in after[table] for row in old), table)
        self.assertEqual(len(journal.snapshot(self.destination, "lab-a", now=NOW)["events"]), 2)

    def test_collection_v1_remains_readable_but_writes_require_explicit_migration(self):
        self.single()
        before = self.source.read_bytes()
        self.assertEqual(journal.snapshot(self.source, "lab-a", now=NOW)["database_schema_version"], 1)
        with self.assertRaises(journal.JournalError):
            journal.collect(self.source, self.config(), self.input(), now=NOW)
        self.assertEqual(self.source.read_bytes(), before)

    def test_wrong_application_id_is_not_treated_as_collection_schema_one(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("PRAGMA application_id=0")
        self.refused_without_change()

    def test_unknown_database_version_is_not_guessed_or_upgraded(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("PRAGMA user_version=99")
        self.refused_without_change()

    def test_schema_two_is_not_migrated_a_second_time(self):
        self.single()
        migration.migrate(self.source, self.destination, now=NOW)
        old = self.destination.read_bytes()
        second = self.directory / "again.sqlite"
        with self.assertRaises(journal.JournalError):
            migration.migrate(self.destination, second, now=NOW)
        self.assertEqual(self.destination.read_bytes(), old)
        self.assertFalse(second.exists())

    def test_corrupt_document_hash_is_refused_even_in_other_scope(self):
        self.fixture()
        with sqlite3.connect(self.source) as conn:
            conn.execute("UPDATE attempts SET sha256=? WHERE scope='lab-b'", ("0" * 64,))
        self.refused_without_change()

    def test_missing_attempt_cannot_migrate_unreceipted_evidence(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("DELETE FROM attempts")
        self.refused_without_change()

    def test_orphan_source_scope_cannot_disappear_from_migration_inventory(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("INSERT INTO sources SELECT 'hidden-scope',source,document,sha256 FROM sources")
        self.refused_without_change()

    def test_orphan_scope_state_is_refused(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("INSERT INTO scope_state SELECT 'hidden-scope',document,sha256 FROM scope_state")
        self.refused_without_change()

    def test_unexpected_copied_trigger_is_refused_before_upgrade_executes(self):
        self.single()
        with sqlite3.connect(self.source) as conn:
            conn.execute("CREATE TRIGGER unexpected AFTER UPDATE ON scope_state BEGIN DELETE FROM attempts; END")
        with patch.object(journal, "_upgrade_v1", side_effect=AssertionError("unsafe schema reached upgrade")):
            self.refused_without_change()

    def test_extra_table_or_index_is_not_silently_discarded(self):
        for ddl in ("CREATE TABLE extra(data TEXT)", "CREATE INDEX extra ON attempts(source)"):
            with self.subTest(ddl=ddl):
                if self.source.exists():
                    self.source.unlink()
                self.single()
                with sqlite3.connect(self.source) as conn:
                    conn.execute(ddl)
                self.refused_without_change()

    def test_empty_schema_one_database_is_explicitly_refused(self):
        conn = journal_v1._open(self.source, writable=True)
        conn.close()
        self.refused_without_change()

    def test_existing_destination_is_preserved_byte_for_byte(self):
        self.single()
        self.destination.write_bytes(b"existing unrelated output")
        old = self.source.read_bytes()
        with self.assertRaises(migration.MigrationError):
            migration.migrate(self.source, self.destination, now=NOW)
        self.assertEqual(self.destination.read_bytes(), b"existing unrelated output")
        self.assertEqual(self.source.read_bytes(), old)
        self.assert_no_staging()

    def test_source_alias_and_dangling_destination_symlink_are_refused(self):
        self.single()
        old = self.source.read_bytes()
        with self.assertRaises(migration.MigrationError):
            migration.migrate(self.source, self.source, now=NOW)
        self.destination.symlink_to(self.directory / "absent-target")
        with self.assertRaises(migration.MigrationError):
            migration.migrate(self.source, self.destination, now=NOW)
        self.assertTrue(self.destination.is_symlink())
        self.assertFalse((self.directory / "absent-target").exists())
        self.assertEqual(self.source.read_bytes(), old)

    def test_symlink_source_is_refused(self):
        self.single()
        alias = self.directory / "alias.sqlite"
        alias.symlink_to(self.source)
        with self.assertRaises(migration.MigrationError):
            migration.migrate(alias, self.destination, now=NOW)
        self.assertFalse(self.destination.exists())

    def test_publication_race_preserves_the_other_writers_destination(self):
        self.single()
        old = self.source.read_bytes()

        def race(*args, **kwargs):
            self.destination.write_bytes(b"another writer won")
            raise FileExistsError("synthetic race")

        with patch.object(migration.os, "link", side_effect=race):
            with self.assertRaises(migration.MigrationError):
                migration.migrate(self.source, self.destination, now=NOW)
        self.assertEqual(self.destination.read_bytes(), b"another writer won")
        self.assertEqual(self.source.read_bytes(), old)
        self.assert_no_staging()

    def test_unsupported_publication_filesystem_leaves_no_destination(self):
        self.single()
        with patch.object(migration.os, "link", side_effect=OSError("no hard links")):
            self.refused_without_change(error=migration.MigrationError)

    def test_failed_upgrade_does_not_publish_its_partial_transaction(self):
        self.single()
        upgrade = journal._upgrade_v1

        def fail(conn, views, **kwargs):
            upgrade(conn, views, **kwargs)
            raise migration.MigrationError("injected post-upgrade failure")

        with patch.object(journal, "_upgrade_v1", side_effect=fail):
            self.refused_without_change(error=migration.MigrationError)

    def test_semantic_verification_rejects_upgrade_that_changes_an_old_document(self):
        self.single()
        upgrade = journal._upgrade_v1

        def corrupt(conn, views, **kwargs):
            upgrade(conn, views, **kwargs)
            conn.execute("UPDATE attempts SET sha256=?", ("1" * 64,))

        with patch.object(journal, "_upgrade_v1", side_effect=corrupt):
            self.refused_without_change(error=migration.MigrationError)

    def test_post_commit_verification_failure_still_leaves_destination_absent(self):
        self.single()
        verify, calls = migration._verify_migrated, []

        def fail_second(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise migration.MigrationError("injected post-commit verification failure")
            return verify(*args, **kwargs)

        with patch.object(migration, "_verify_migrated", side_effect=fail_second):
            self.refused_without_change(error=migration.MigrationError)
        self.assertEqual(len(calls), 2)

    def test_whole_ledger_size_limit_is_enforced_before_output(self):
        self.single()
        with patch.object(migration, "MAX_DATABASE_BYTES", 1):
            self.refused_without_change(error=migration.MigrationError)

    def test_whole_ledger_scope_limit_includes_all_scopes(self):
        self.fixture()
        with patch.object(migration, "MAX_SCOPES", 1):
            self.refused_without_change(error=migration.MigrationError)

    def test_backup_progress_aborts_on_deadline(self):
        self.single()
        with patch.object(migration, "BACKUP_TIMEOUT_SECONDS", -1):
            self.refused_without_change(error=migration.MigrationError)

    def test_publication_reports_unsynced_directory_without_removing_completed_file(self):
        self.single()
        with patch.object(migration, "_sync_directory", return_value=False):
            result = migration.migrate(self.source, self.destination, now=NOW)
        self.assertFalse(result["directory_synced"])
        self.assertEqual(journal.snapshot(self.destination, "lab-a", now=NOW)["database_schema_version"], 2)
        self.assert_no_staging()

    def test_cleanup_failure_reports_retained_staging_without_removing_complete_destination(self):
        self.single()
        with patch.object(migration.shutil, "rmtree", side_effect=PermissionError("injected cleanup failure")):
            result = migration.migrate(self.source, self.destination, now=NOW)
        self.assertFalse(result["staging_removed"])
        self.assertEqual(journal.snapshot(self.destination, "lab-a", now=NOW)["database_schema_version"], 2)
        self.assertEqual(len(list(self.directory.glob(".sentinel-migration-*"))), 1)

    def test_destination_permissions_are_private_on_this_posix_host(self):
        if os.name != "posix":
            self.skipTest("POSIX mode bits are unavailable")
        self.single()
        migration.migrate(self.source, self.destination, now=NOW)
        self.assertEqual(self.destination.stat().st_mode & 0o777, 0o600)

    def test_committed_wal_evidence_is_included_without_copying_only_the_main_file(self):
        self.single()
        holder = sqlite3.connect(self.source)
        try:
            self.assertEqual(holder.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
            holder.execute("PRAGMA wal_autocheckpoint=0")
            journal_v1.collect(self.source, self.config(), self.input([windows_record("999")]), now=NOW)
            before = journal_v1.snapshot(self.source, "lab-a", now=NOW)
            self.assertTrue(Path(str(self.source) + "-wal").is_file())
            migration.migrate(self.source, self.destination, now=NOW)
            after = journal.snapshot(self.destination, "lab-a", now=NOW)
            self.assertEqual(after["events"], before["events"])
            self.assertEqual(after["attempts"], before["attempts"])
            self.assertEqual(len(after["events"]), 2)
        finally:
            holder.close()


if __name__ == "__main__":
    unittest.main()
