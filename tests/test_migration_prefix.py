"""Independent black-box checks of retained migration-prefix consistency.

All data and paths are synthetic temporary fixtures. Historical writes use the
already frozen internal schema-1 fixture writer; the separately executed pinned
historical oracle remains the cross-version compatibility evidence.
"""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import patch

from sentinel import bridge, journal, journal_v1, migration
from sentinel.adapters import canonical_json, digest_json
from sentinel.collection import load_batch, parse_config
from bridge_support import request_for
from collection_support import collection_configuration, jsonl
from prefix_support import (archive_replacement, archived_rows,
                            replace_state_component, rewrite_archive, row_document)
from support import event_row, windows_record


NOW = datetime(2026, 1, 1, 8, 20, tzinfo=timezone.utc)


class MigrationPrefixTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.old = self.directory / "schema-one.sqlite"
        self.database = self.directory / "schema-two.sqlite"
        self.raw = collection_configuration()
        self.config = parse_config(self.raw)
        self.input_sequence = 0

    def input(self, rows=None, *, data=None):
        self.input_sequence += 1
        path = self.directory / f"generated-{self.input_sequence}.jsonl"
        path.write_bytes(data if data is not None else jsonl([windows_record()] if rows is None else rows))
        return path

    def view(self, scope="lab-a", *, now=NOW):
        return journal.snapshot(self.database, scope, now=now)

    def seed(self, *, empty=False, scope="lab-a", source="source-a"):
        config = parse_config(collection_configuration(scope=scope, source=source))
        if empty:
            journal_v1.register(self.old, config, now=NOW)
        else:
            journal_v1.collect(self.old, config, self.input(), now=NOW)
        return config

    def upgrade(self):
        old_bytes = self.old.read_bytes()
        migration.migrate(self.old, self.database, now=NOW)
        self.assertEqual(self.old.read_bytes(), old_bytes)
        return self.view()

    def seeded(self):
        self.seed()
        return self.upgrade()

    def assert_refused_without_writes(self, *, scope="lab-a"):
        before = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            self.view(scope)
        self.assertEqual(self.database.read_bytes(), before)

    def bridge_request(self, view):
        return request_for(view, window={"start": "2026-01-01T08:00:00Z", "end": "2026-01-01T08:10:00Z"},
                           snapshot_at=NOW.isoformat())

    def test_multiscope_mixed_sources_preserve_exact_archived_rows_and_initial_views(self):
        self.seed()
        other = parse_config(collection_configuration(adapter="normalized-v2", source="normalized"))
        journal_v1.collect(self.old, other, self.input([event_row(source="normalized")]), now=NOW)
        journal_v1.register(self.old, parse_config(collection_configuration(source="never-seen")), now=NOW)
        journal_v1.collect(self.old, self.config, self.input(data=b"{invalid}\n"), now=NOW)
        journal_v1.collect(self.old, self.config, self.directory / "absent.jsonl", now=NOW)
        self.seed(scope="lab-b")
        with sqlite3.connect(self.old) as conn:
            expected = conn.execute("SELECT scope,document,sha256 FROM scope_state ORDER BY scope").fetchall()
        before = {scope: journal_v1.snapshot(self.old, scope, now=NOW) for scope in ("lab-a", "lab-b")}
        self.upgrade()
        self.assertEqual(archived_rows(self.database), expected)
        for scope, old in before.items():
            current = self.view(scope)
            for field in migration._PRESERVED_FIELDS:
                self.assertEqual(current[field], old[field], (scope, field))
            self.assertEqual(current["coverage"], "unknown")
        self.assertEqual(archived_rows(self.database), expected)

    def test_zero_attempt_originals_survive_later_zero_barrier_registrations(self):
        self.seed(empty=True)
        self.seed(empty=True, source="original-unused")
        self.upgrade()
        archive = archived_rows(self.database)
        journal.register(self.database, parse_config(collection_configuration(source="later-unused")), now=NOW)
        view = self.view()
        self.assertEqual(view["attempts"], [])
        self.assertEqual([x["after_attempt"] for x in view["lifecycle_events"]], [0, 0, 0])
        self.assertEqual([x["provenance"] for x in view["lifecycle_events"]], ["migration", "migration", "local"])
        self.assertEqual(archived_rows(self.database), archive)

    def test_scope_wide_prefix_keeps_interleaved_sources_and_failed_attempts(self):
        self.seed()
        other = parse_config(collection_configuration(source="other"))
        journal_v1.collect(self.old, other, self.input([windows_record("201")]), now=NOW)
        journal_v1.collect(self.old, self.config, self.directory / "absent.jsonl", now=NOW)
        journal_v1.collect(self.old, other, self.input(data=b"{invalid}\n"), now=NOW)
        original = journal_v1.snapshot(self.old, "lab-a", now=NOW)
        self.upgrade()
        journal.collect(self.database, self.config, self.input([windows_record("301")]), now=NOW - timedelta(hours=1))
        current = self.view()
        self.assertEqual(current["attempts"][:4], original["attempts"])
        self.assertEqual([x["receipt"]["sequence"] for x in current["attempts"]], [1, 2, 3, 4, 5])
        self.assertEqual(current["migration"]["legacy_scopes"]["lab-a"]["attempt_count"], 4)

    def test_empty_and_unsupported_successful_batches_remain_in_original_prefix(self):
        empty, skipped = self.input(data=b""), self.input(data=b"{}\n")
        journal_v1.collect(self.old, self.config, empty, now=NOW)
        journal_v1.collect(self.old, self.config, skipped, now=NOW)
        before = journal_v1.snapshot(self.old, "lab-a", now=NOW)
        self.assertEqual(len(before["batches"]), 2)
        self.assertEqual(before["envelopes"], [])
        self.upgrade()
        journal.collect(self.database, self.config, self.input(), now=NOW)
        after = self.view()
        self.assertEqual(after["attempts"][:2], before["attempts"])
        self.assertTrue(all(batch in after["batches"] for batch in before["batches"]))

    def test_first_committed_semantic_retry_inside_prefix_is_retained(self):
        first = windows_record()
        journal_v1.collect(self.old, self.config, self.input([first]), now=NOW)
        second = deepcopy(first)
        second["id"] = "repackaged-synthetic-alert"
        result = journal_v1.collect(self.old, self.config, self.input([second]), now=NOW)
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["envelopes_added"], 1)
        before = journal_v1.snapshot(self.old, "lab-a", now=NOW)
        self.upgrade()
        journal.collect(self.database, self.config, self.input([windows_record("302")]), now=NOW)
        after = self.view()
        self.assertEqual(after["attempts"][:2], before["attempts"])
        self.assertEqual(len(after["envelopes"]), 3)

    def test_rejected_prefix_batch_first_accepted_after_cutoff_is_excluded_from_archive(self):
        path = self.input([windows_record(timestamp="2026-01-01T08:00:00.123456700Z")])
        accepted = load_batch(path, self.config)
        counts = dict(accepted.counts)
        counts.update(accepted=0, unique=0, duplicates=0, rejected=1, timestamp_precision_reductions=0)
        rejected = replace(accepted, envelopes=(), counts=MappingProxyType(counts),
                           rejections=(MappingProxyType({"line": 1, "reason": "invalid_or_unmapped_record"}),))
        result = journal_v1.record_attempt(self.old, self.config, now=NOW, batch=rejected)
        self.assertEqual(result["status"], "rejected")
        old = journal_v1.snapshot(self.old, "lab-a", now=NOW)
        self.assertEqual(old["batches"], [])
        self.upgrade()
        archive = archived_rows(self.database)
        journal.record_attempt(self.database, self.config, now=NOW, batch=accepted)
        after = self.view()
        self.assertEqual(after["attempts"][0], old["attempts"][0])
        self.assertEqual(after["attempts"][0]["batch"]["batch_id"], after["attempts"][1]["batch"]["batch_id"])
        self.assertEqual(after["envelopes"][0]["submicrosecond_tick"], 7)
        self.assertEqual(archived_rows(self.database), archive)

    def test_later_lifecycle_generation_and_new_scope_keep_original_history(self):
        original = self.seeded()
        archive = archived_rows(self.database)
        changed = deepcopy(self.raw)
        changed["collection"]["stale_after_seconds"] = 600
        config_b = parse_config(changed)
        journal.configure(self.database, config_b, expected_revision=1, reason="Synthetic B", now=NOW)
        journal.collect(self.database, config_b, self.input(), now=NOW - timedelta(hours=1))
        journal.retire(self.database, "lab-a", "source-a", expected_revision=2, reason="Synthetic retirement", now=NOW)
        journal.reactivate(self.database, "lab-a", "source-a", expected_revision=3, reason="Synthetic reactivation", now=NOW)
        journal.configure(self.database, self.config, expected_revision=4, reason="Synthetic A again", now=NOW)
        new_generation = deepcopy(self.raw)
        new_generation["agents"]["001"]["origin"]["generation"] = "explicit-next-generation"
        config_c = parse_config(new_generation)
        journal.configure(self.database, config_c, expected_revision=5, reason="Explicit fixture generation", now=NOW)
        journal.collect(self.database, config_c, self.input([windows_record("100", "4624")]), now=NOW)
        journal.register(self.database, parse_config(collection_configuration(source="later-source")), now=NOW)
        new_scope = parse_config(collection_configuration(scope="new-scope"))
        journal.collect(self.database, new_scope, self.input([windows_record("401")]), now=NOW)
        after = self.view()
        self.assertEqual(after["attempts"][0], original["attempts"][0])
        self.assertEqual(after["configuration_versions"][-1]["configuration_version"], 4)
        self.assertEqual(archived_rows(self.database), archive)
        self.assertEqual(self.view("new-scope")["coverage"], "unknown")

    def test_normalized_prefix_is_not_limited_by_capture_measurement_cap(self):
        config = parse_config(collection_configuration(adapter="normalized-v2"))
        rows = [event_row(1, kind="auth.success", event_id=f"native-{i}") for i in range(1001)]
        journal_v1.collect(self.old, config, self.input(rows), now=NOW)
        self.upgrade()
        view = self.view()
        self.assertEqual(len(view["events"]), 1001)
        self.assertEqual(view["sources"][0]["adapter"], "normalized-v2")

    def test_original_configuration_can_have_more_than_capture_origin_cap(self):
        raw = deepcopy(self.raw)
        prototype = raw["agents"].pop("001")
        for i in range(33):
            binding = deepcopy(prototype)
            binding["origin"]["namespace"] = f"synthetic-origin-{i}.security"
            raw["agents"][f"{i + 1:03d}"] = binding
        config = parse_config(raw)
        journal_v1.register(self.old, config, now=NOW)
        self.upgrade()
        self.assertEqual(len(self.view()["sources"][0]["origins"]), 33)

    def test_fresh_schema_two_without_migration_retains_existing_read_path(self):
        journal.collect(self.database, self.config, self.input(), now=NOW)
        with patch.object(journal_v1, "_state", side_effect=AssertionError("fresh scope reconstructed as migrated")):
            view = self.view()
        self.assertIsNone(view["migration"])
        self.assertEqual(len(view["events"]), 1)

    def test_new_scope_does_not_semantically_revalidate_another_scopes_prefix(self):
        self.seeded()
        other = parse_config(collection_configuration(scope="new-scope"))
        journal.register(self.database, other, now=NOW)
        rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="a" * 64))
        self.assertEqual(self.view("new-scope")["sources"][0]["scope"], "new-scope")
        self.assert_refused_without_writes()

    def test_backup_restored_view_and_bundle_keep_exact_prefix_and_provenance(self):
        view = self.seeded()
        journal.collect(self.database, self.config, self.input([windows_record("301")]), now=NOW)
        view = self.view()
        request = self.bridge_request(view)
        before = bridge.build_bundle(self.database, request)
        saved = self.directory / "backup.sqlite"
        journal.backup(self.database, saved)
        self.assertEqual(journal.snapshot(saved, "lab-a", now=NOW), view)
        self.assertEqual(archived_rows(saved), archived_rows(self.database))
        self.assertEqual(bridge.build_bundle(saved, request), before)
        provenance = json.loads(before["provenance.json"])
        self.assertEqual(provenance["source_history"]["attempts"], view["attempts"])
        self.assertEqual(provenance["coverage"], "unknown")

    def test_rehashed_archived_component_must_match_retained_prefix(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="a" * 64))
        self.assert_refused_without_writes()

    def test_archive_boolean_schema_version_is_not_equal_to_integer_one(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(schema_version=True))
        self.assert_refused_without_writes()

    def test_archive_unknown_field_cannot_hide_behind_repaired_hashes(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(unexpected_assertion="synthetic"))
        self.assert_refused_without_writes()

    def test_archive_rule_version_change_is_not_reinterpreted(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(rule_version="synthetic-different-rule"))
        self.assert_refused_without_writes()

    def test_manifest_identity_numbers_require_exact_integer_types(self):
        self.seeded()
        with sqlite3.connect(self.database) as conn:
            original = json.loads(conn.execute("SELECT document FROM migration_manifest").fetchone()[0])
        for field, value in (("from_database_version", True), ("from_database_version", 1.0),
                             ("to_database_version", 2.0), ("application_id", float(journal.APPLICATION_ID))):
            with self.subTest(field=field, value=value):
                manifest = deepcopy(original)
                manifest[field] = value
                with sqlite3.connect(self.database) as conn:
                    conn.execute("UPDATE migration_manifest SET document=?,sha256=?",
                                 (canonical_json(manifest), digest_json(manifest)))
                    replace_state_component(conn, "lab-a", "migration_sha256", manifest)
                self.assert_refused_without_writes()

    def test_unselected_archive_schema_type_is_still_checked_globally(self):
        self.seed()
        self.seed(scope="lab-b")
        self.upgrade()
        rewrite_archive(self.database, "lab-b", lambda old: old.update(schema_version=True))
        self.assert_refused_without_writes(scope="lab-a")

    def test_changed_cutoff_cannot_drop_original_success(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", change_entry=lambda entry: entry.update(attempt_count=0))
        self.assert_refused_without_writes()

    def test_cutoff_cannot_claim_more_attempts_than_retained(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", change_entry=lambda entry: entry.update(attempt_count=2))
        self.assert_refused_without_writes()

    def test_relabelled_migrated_registration_cannot_erase_original_source(self):
        view = self.seeded()
        events = deepcopy(view["lifecycle_events"])
        events[0].update(provenance="local", recorded_at=NOW.isoformat(), actor="synthetic-author", reason="Synthetic local claim")
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE lifecycle_events SET document=?,sha256=? WHERE sequence=1",
                         (canonical_json(events[0]), digest_json(events[0])))
            replace_state_component(conn, "lab-a", "lifecycle_set_sha256", events)
        self.assert_refused_without_writes()

    def test_rehashed_retained_raw_reference_must_match_archived_evidence(self):
        view = self.seeded()
        envelopes = deepcopy(view["envelopes"])
        envelopes[0]["raw_reference"]["raw_sha256"] = "a" * 64
        context = view["envelope_contexts"][0]
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE envelopes SET document=?,sha256=? WHERE batch_id=? AND line=?",
                         (canonical_json(envelopes[0]), digest_json(envelopes[0]), context["batch_id"], context["line"]))
            replace_state_component(conn, "lab-a", "envelope_set_sha256", envelopes)
        self.assert_refused_without_writes()

    def test_rehashed_failed_attempt_metadata_must_match_original_receipt(self):
        self.seed()
        journal_v1.collect(self.old, self.config, self.directory / "absent.jsonl", now=NOW)
        view = self.upgrade()
        attempts = deepcopy(view["attempts"])
        attempts[1]["receipt"]["recorded_at"] = (NOW - timedelta(seconds=1)).isoformat()
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE attempts SET document=?,sha256=? WHERE sequence=2",
                         (canonical_json(attempts[1]), digest_json(attempts[1])))
            replace_state_component(conn, "lab-a", "attempt_set_sha256", attempts)
        self.assert_refused_without_writes()

    def test_corrupt_prefix_blocks_all_public_write_kinds_without_mutation(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="b" * 64))
        changed = deepcopy(self.raw)
        changed["collection"]["stale_after_seconds"] = 600
        calls = [
            lambda: journal.collect(self.database, self.config, self.input(), now=NOW),
            lambda: journal.register(self.database, parse_config(collection_configuration(source="later")), now=NOW),
            lambda: journal.configure(self.database, parse_config(changed), expected_revision=1, reason="Synthetic change", now=NOW),
            lambda: journal.retire(self.database, "lab-a", "source-a", expected_revision=1, reason="Synthetic retire", now=NOW),
            lambda: journal.record_attempt(self.database, self.config, now=NOW, failure_code="input_unreadable"),
        ]
        for operation in calls:
            before = self.database.read_bytes()
            with self.assertRaises(journal.JournalError):
                operation()
            self.assertEqual(self.database.read_bytes(), before)

    def test_write_time_inspection_rolls_back_archive_corruption_introduced_in_transaction(self):
        original = self.seeded()
        archived, manifest = archive_replacement(self.database, "lab-a", lambda old: old.update(source_set_sha256="c" * 64))
        def quoted(value):
            return "'" + value.replace("'", "''") + "'"
        statements = [
            "UPDATE legacy_scope_state SET document=" + quoted(canonical_json(archived)) + ",sha256=" + quoted(digest_json(archived)) + " WHERE scope='lab-a';",
            "UPDATE migration_manifest SET document=" + quoted(canonical_json(manifest)) + ",sha256=" + quoted(digest_json(manifest)) + ";",
        ]
        with sqlite3.connect(self.database) as conn:
            conn.execute("CREATE TRIGGER synthetic_prefix_corruption AFTER INSERT ON attempts "
                         "WHEN NEW.scope='lab-a' AND NEW.sequence=2 BEGIN " + " ".join(statements) + " END")
        before = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            journal.collect(self.database, self.config, self.input([windows_record("302")]), now=NOW)
        self.assertEqual(self.database.read_bytes(), before)
        self.assertEqual(self.view(), original)

    def test_corrupt_prefix_bridge_refusal_uses_actual_verification_even_with_new_hash_pin(self):
        view = self.seeded()
        request = self.bridge_request(view)
        rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="d" * 64))
        with sqlite3.connect(self.database) as conn:
            request["expected_state_sha256"] = conn.execute("SELECT sha256 FROM scope_state WHERE scope='lab-a'").fetchone()[0]
        output = self.directory / "refused-bundle"
        before = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            bridge.convert_ledger(self.database, request, output)
        self.assertFalse(output.exists())
        self.assertEqual(self.database.read_bytes(), before)

    def test_ordinary_backup_keeps_its_separate_semantic_verification_contract(self):
        self.seeded()
        rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="e" * 64))
        before = self.database.read_bytes()
        target = self.directory / "unverified-backup.sqlite"
        journal.backup(self.database, target)
        self.assertEqual(self.database.read_bytes(), before)
        with self.assertRaises(journal.JournalError):
            journal.snapshot(target, "lab-a", now=NOW)

    def test_snapshot_uses_one_sqlite_connection_for_current_and_archived_state(self):
        self.seeded()
        connect = sqlite3.connect
        with patch.object(sqlite3, "connect", wraps=connect) as observed:
            self.view()
        self.assertEqual(observed.call_count, 1)

    def test_committed_wal_append_preserves_original_prefix(self):
        self.seeded()
        holder = sqlite3.connect(self.database)
        self.addCleanup(holder.close)
        self.assertEqual(holder.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        holder.execute("PRAGMA wal_autocheckpoint=0")
        holder.execute("BEGIN")
        holder.execute("SELECT COUNT(*) FROM attempts").fetchone()
        main_before = self.database.read_bytes()
        journal.collect(self.database, self.config, self.input([windows_record("303")]), now=NOW)
        self.assertGreater(Path(str(self.database) + "-wal").stat().st_size, 0)
        self.assertEqual(self.database.read_bytes(), main_before)
        self.assertEqual(len(self.view()["attempts"]), 2)

    def test_concurrent_wal_append_keeps_one_verified_read_snapshot(self):
        before = self.seeded()
        holder = sqlite3.connect(self.database)
        self.addCleanup(holder.close)
        self.assertEqual(holder.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        original_inspect = journal._inspect
        appended = False
        def concurrent(conn, scope, now, **kwargs):
            nonlocal appended
            if not appended:
                conn.execute("SELECT sha256 FROM scope_state WHERE scope=?", (scope,)).fetchone()
                appended = True
                journal.collect(self.database, self.config, self.input([windows_record("304")]), now=NOW)
            return original_inspect(conn, scope, now, **kwargs)
        with patch.object(journal, "_inspect", side_effect=concurrent):
            self.assertEqual(self.view(), before)
        self.assertTrue(appended)
        self.assertEqual(len(self.view()["attempts"]), 2)

    def test_concurrent_archive_edit_cannot_mix_new_archive_with_old_snapshot(self):
        before = self.seeded()
        holder = sqlite3.connect(self.database)
        self.addCleanup(holder.close)
        self.assertEqual(holder.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        original_inspect = journal._inspect
        altered = False
        def concurrent(conn, scope, now, **kwargs):
            nonlocal altered
            if not altered:
                conn.execute("SELECT sha256 FROM scope_state WHERE scope=?", (scope,)).fetchone()
                altered = True
                rewrite_archive(self.database, "lab-a", lambda old: old.update(source_set_sha256="f" * 64))
            return original_inspect(conn, scope, now, **kwargs)
        with patch.object(journal, "_inspect", side_effect=concurrent):
            self.assertEqual(self.view(), before)
        self.assertTrue(altered)
        with self.assertRaises(journal.JournalError):
            self.view()


if __name__ == "__main__":
    unittest.main()
