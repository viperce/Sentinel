"""Transactional persistence and corruption checks using disposable SQLite files.

Run independently from project root with:
python3 -m unittest discover -s tests -p test_evidence.py -v
"""
from copy import deepcopy
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel.evidence import EvidenceError, backup, ingest, snapshot
from support import auth_sequence, event_row, source_config, windows_record, write_batch


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.database = self.directory / "evidence.sqlite"

    def batch(self, rows, config=None, name="batch.jsonl"):
        return write_batch(self.directory, rows, config, name)

    def mutate(self, sql, parameters=()):
        # Deliberately model accidental local-file corruption. A database owner
        # can rewrite all hashes; these tests do not establish tamper resistance.
        with sqlite3.connect(self.database) as conn:
            conn.execute(sql, parameters)

    def test_repeat_import_is_idempotent(self):
        batch = self.batch(auth_sequence())
        first = ingest(self.database, batch)
        before = snapshot(self.database, "lab-a")
        second = ingest(self.database, batch)
        after = snapshot(self.database, "lab-a")
        self.assertEqual(first["new_events"], 4)
        self.assertEqual(first["findings"], 1)
        self.assertFalse(first["already_imported"])
        self.assertEqual(second["new_events"], 0)
        self.assertEqual(second["existing_events"], 4)
        self.assertTrue(second["already_imported"])
        self.assertEqual(first["evaluation_id"], second["evaluation_id"])
        for field in ("events", "findings", "imports", "provenance"):
            self.assertEqual(before[field], after[field])
        with sqlite3.connect(self.database) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM batches").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT count(*) FROM provenance").fetchone()[0], 4)

    def test_duplicate_failures_do_not_inflate_sequence(self):
        rows = [event_row()] * 3 + [event_row(4, kind="auth.success")]
        result = ingest(self.database, self.batch(rows))
        self.assertEqual(result["scope_events"], 2)
        self.assertEqual(result["findings"], 0)
        self.assertEqual(result["counts"]["duplicates"], 2)
        state = snapshot(self.database, "lab-a")
        self.assertEqual(len(state["events"]), 2)
        self.assertEqual(len(state["provenance"]), 4)

    def test_same_failure_reimported_in_new_batches_is_not_new_observation(self):
        # Different JSON formatting means distinct input batches, same event.
        import json
        from sentinel.adapters import load_batch, parse_config
        config = parse_config(source_config())
        path = self.directory / "input.jsonl"
        for spaces in (0, 1, 2):
            path.write_text(" " * spaces + json.dumps(event_row()) + "\n", encoding="utf-8")
            ingest(self.database, load_batch(path, config))
        result = ingest(self.database, self.batch([event_row(4, kind="auth.success")]))
        self.assertEqual(result["scope_events"], 2)
        self.assertEqual(result["findings"], 0)
        self.assertEqual(len(snapshot(self.database, "lab-a")["imports"]), 4)

    def test_conflicting_existing_identifier_rolls_back_entire_batch(self):
        ingest(self.database, self.batch([event_row()]))
        before = snapshot(self.database, "lab-a")
        conflict = self.batch([event_row(2), event_row(asset="different-asset")])
        with self.assertRaises(EvidenceError):
            ingest(self.database, conflict)
        after = snapshot(self.database, "lab-a")
        for field in ("events", "findings", "imports", "provenance"):
            self.assertEqual(before[field], after[field])
        self.assertEqual(len(after["events"]), 1)

    def test_import_quota_failure_rolls_back_new_events(self):
        ingest(self.database, self.batch([event_row()]))
        before = snapshot(self.database, "lab-a")
        with patch("sentinel.evidence.MAX_SCOPE_IMPORTS", 1):
            with self.assertRaises(EvidenceError):
                ingest(self.database, self.batch([event_row(2)]))
        after = snapshot(self.database, "lab-a")
        for field in ("events", "findings", "imports", "provenance"):
            self.assertEqual(before[field], after[field])

    def test_rejected_record_prevents_partial_first_import(self):
        config = source_config(adapter="wazuh-windows")
        unknown = windows_record(record_id="101")
        unknown["data"]["win"]["eventdata"]["targetUserName"] = "Unknown"
        batch = self.batch([windows_record(), unknown], config)
        self.assertEqual(batch.counts["accepted"], 1)
        self.assertEqual(batch.counts["rejected"], 1)
        with self.assertRaises(EvidenceError):
            ingest(self.database, batch)
        self.assertFalse(self.database.exists())

    def test_late_earlier_success_recomputes_and_retracts_old_finding(self):
        first = ingest(self.database, self.batch(auth_sequence()))
        self.assertEqual(first["findings"], 1)
        earlier_success = event_row(99, kind="auth.success", timestamp="2026-01-01T08:01:30Z")
        second = ingest(self.database, self.batch([earlier_success]))
        self.assertEqual(second["scope_events"], 5)
        self.assertEqual(second["findings"], 0)
        self.assertNotEqual(first["evaluation_id"], second["evaluation_id"])
        self.assertEqual(snapshot(self.database, "lab-a")["findings"], [])

    def test_identical_event_ids_in_distinct_scopes_remain_independent(self):
        ingest(self.database, self.batch(auth_sequence()[:3]))
        config_b = source_config(scope="lab-b")
        ingest(self.database, self.batch(auth_sequence(scope="lab-b")[3:], config_b))
        self.assertEqual(snapshot(self.database, "lab-a")["findings"], [])
        self.assertEqual(snapshot(self.database, "lab-b")["findings"], [])
        ingest(self.database, self.batch(auth_sequence()[3:]))
        ingest(self.database, self.batch(auth_sequence(scope="lab-b")[:3], config_b))
        first = snapshot(self.database, "lab-a")
        second = snapshot(self.database, "lab-b")
        self.assertEqual(len(first["findings"]), 1)
        self.assertEqual(len(second["findings"]), 1)
        self.assertEqual({event["scope"] for event in first["events"]}, {"lab-a"})
        self.assertEqual({ref["scope"] for finding in first["findings"] for ref in finding["evidence_refs"]}, {"lab-a"})
        self.assertNotEqual(first["findings"][0]["finding_id"], second["findings"][0]["finding_id"])

    def test_empty_skipped_import_evaluations_are_scoped(self):
        for scope in ("lab-a", "lab-b"):
            config = source_config(scope=scope, adapter="wazuh-windows")
            result = ingest(self.database, self.batch([{"data": {}}], config))
            self.assertEqual(result["scope_events"], 0)
            self.assertEqual(result["counts"]["skipped"], 1)
            state = snapshot(self.database, scope)
            self.assertIn("Unmeasured", state["coverage"])
            self.assertEqual(len(state["imports"]), 1)
        with sqlite3.connect(self.database) as conn:
            scopes = {row[0] for row in conn.execute("SELECT scope FROM evaluations")}
        self.assertEqual(scopes, {"lab-a", "lab-b"})

    def test_unknown_scope_does_not_return_empty_healthy_report(self):
        ingest(self.database, self.batch(auth_sequence()))
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "never-imported")

    def test_snapshot_rejects_changed_event_hash(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("UPDATE events SET record_sha256=? WHERE event_id=?", ("0" * 64, "event-1"))
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_changed_event_payload(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("UPDATE events SET record_json=replace(record_json,?,?) WHERE event_id=?",
                    ("asset:lab-pc", "asset:changed", "event-1"))
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_changed_finding_projection(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("UPDATE findings SET finding_json='{}'")
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_deleted_finding_projection(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("DELETE FROM findings")
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_detects_deleted_event_without_a_finding(self):
        ingest(self.database, self.batch([event_row()]))
        self.mutate("DELETE FROM provenance")
        self.mutate("DELETE FROM events")
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_bad_provenance_hash(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("UPDATE provenance SET raw_sha256='not-a-sha256' WHERE line=1")
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_changed_import_counts(self):
        import json
        ingest(self.database, self.batch(auth_sequence()))
        with sqlite3.connect(self.database) as conn:
            row = conn.execute("SELECT counts_json FROM batches").fetchone()
        counts = json.loads(row[0]); counts["accepted"] = 999
        self.mutate("UPDATE batches SET counts_json=?", (json.dumps(counts),))
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_snapshot_rejects_changed_input_fingerprint(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("UPDATE batches SET input_sha256=?", ("0" * 64,))
        with self.assertRaises(EvidenceError):
            snapshot(self.database, "lab-a")

    def test_import_does_not_mask_preexisting_corruption(self):
        ingest(self.database, self.batch(auth_sequence()))
        self.mutate("DELETE FROM findings")
        with self.assertRaises(EvidenceError):
            ingest(self.database, self.batch([event_row(5, kind="device.warning")]))
        with sqlite3.connect(self.database) as conn:
            count = conn.execute("SELECT COUNT(*) FROM events WHERE event_id='event-5'").fetchone()[0]
        self.assertEqual(count, 0)

    def test_sqlite_backup_restores_verified_snapshot(self):
        ingest(self.database, self.batch(auth_sequence()))
        expected = snapshot(self.database, "lab-a")
        destination = self.directory / "copies" / "evidence-backup.sqlite"
        backup(self.database, destination)
        restored = snapshot(destination, "lab-a")
        for field in ("events", "findings", "imports", "provenance"):
            self.assertEqual(expected[field], restored[field])
        with sqlite3.connect(destination) as conn:
            self.assertEqual(conn.execute("PRAGMA quick_check").fetchone()[0], "ok")
        if os.name == "posix":
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)

    def test_backup_never_overwrites_an_existing_file(self):
        ingest(self.database, self.batch(auth_sequence()))
        target = self.directory / "existing.txt"
        target.write_bytes(b"preserve these bytes")
        with self.assertRaises(EvidenceError):
            backup(self.database, target)
        self.assertEqual(target.read_bytes(), b"preserve these bytes")
        with self.assertRaises(EvidenceError):
            backup(self.database, self.database)

    @unittest.skipUnless(os.name == "posix", "symlink check requires POSIX")
    def test_database_and_backup_symlinks_are_rejected(self):
        ingest(self.database, self.batch(auth_sequence()))
        alias = self.directory / "alias.sqlite"
        alias.symlink_to(self.database)
        with self.assertRaises(EvidenceError):
            snapshot(alias, "lab-a")
        with self.assertRaises(EvidenceError):
            backup(self.database, alias)

    def test_unrelated_database_is_not_migrated_or_overwritten(self):
        with sqlite3.connect(self.database) as conn:
            conn.execute("CREATE TABLE unrelated (value TEXT)")
            conn.execute("INSERT INTO unrelated VALUES ('keep')")
        with self.assertRaises(EvidenceError):
            ingest(self.database, self.batch(auth_sequence()))
        with sqlite3.connect(self.database) as conn:
            self.assertEqual(conn.execute("SELECT value FROM unrelated").fetchone()[0], "keep")
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
