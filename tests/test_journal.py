"""Transactional collection-lifecycle and health tests using local synthetic data."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel.collection import load_batch, parse_config
from sentinel.evidence import ingest as legacy_ingest
from sentinel.journal import APPLICATION_ID, JournalError, backup, collect, record_attempt, register, snapshot
from collection_support import collection_configuration, jsonl
from support import event_row, windows_record, write_batch


NOW = datetime(2026, 1, 1, 8, 4, tzinfo=timezone.utc)


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.database = self.directory / "collection.sqlite"

    def config(self, source="source-a", scope="lab-a", **changes):
        raw = collection_configuration(source=source, scope=scope)
        raw.update(changes)
        return parse_config(raw)

    def input(self, rows=None, *, raw_bytes=None, filename="input.jsonl"):
        path = self.directory / filename
        path.write_bytes(jsonl([windows_record()] if rows is None else rows) if raw_bytes is None else raw_bytes)
        return path

    def collect(self, rows=None, *, config=None, now=NOW, raw_bytes=None, filename="input.jsonl"):
        return collect(self.database, config or self.config(),
                       self.input(rows, raw_bytes=raw_bytes, filename=filename), now=now)

    def snapshot(self, *, scope="lab-a", now=NOW):
        return snapshot(self.database, scope, now=now)

    def test_registered_expected_source_is_unknown_without_any_attempt(self):
        result = register(self.database, self.config(), now=NOW)
        self.assertTrue(result["source_added"])
        state = self.snapshot()
        self.assertEqual(state["events"], [])
        self.assertEqual(state["attempts"], [])
        self.assertEqual(state["health"]["states"]["unknown"], 1)
        self.assertEqual(state["health"]["sources"][0]["coverage"], "unknown")

    def test_repeated_registration_is_idempotent(self):
        first = register(self.database, self.config(), now=NOW)
        second = register(self.database, self.config(), now=NOW + timedelta(hours=1))
        self.assertFalse(second["source_added"])
        self.assertEqual(first["state_sha256"], second["state_sha256"])
        self.assertEqual(len(self.snapshot()["sources"]), 1)

    def test_registered_source_configuration_cannot_change_silently(self):
        register(self.database, self.config(), now=NOW)
        before = self.snapshot()
        changed = collection_configuration()
        changed["collection"]["stale_after_seconds"] = 600
        with self.assertRaises(JournalError):
            register(self.database, parse_config(changed), now=NOW)
        self.assertEqual(before, self.snapshot())

    def test_first_collection_atomically_records_source_batch_envelope_and_receipt(self):
        result = self.collect()
        self.assertEqual(result["status"], "imported")
        self.assertTrue(result["receipt_persisted"])
        self.assertFalse(result["is_retry"])
        self.assertEqual(result["new_observations"], 1)
        self.assertEqual(result["new_source_observations"], 1)
        self.assertEqual(result["envelopes_added"], 1)
        self.assertEqual(result["health"]["state"], "current")
        state = self.snapshot()
        for key in ("sources", "batches", "envelopes", "attempts", "events"):
            self.assertEqual(len(state[key]), 1)
        self.assertEqual(state["attempts"][0]["receipt"]["sequence"], 1)
        with sqlite3.connect(self.database) as conn:
            self.assertEqual(conn.execute("PRAGMA application_id").fetchone()[0], APPLICATION_ID)

    def test_identical_retry_preserves_evidence_and_retains_a_new_attempt(self):
        self.collect()
        before = self.snapshot()
        result = self.collect(now=NOW + timedelta(minutes=1))
        after = self.snapshot()
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["new_observations"], 0)
        self.assertEqual(result["new_source_observations"], 0)
        self.assertEqual(result["envelopes_added"], 0)
        self.assertEqual(before["evaluation_id"], after["evaluation_id"])
        self.assertNotEqual(before["state_sha256"], after["state_sha256"])
        for key in ("events", "envelopes", "batches"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(len(after["attempts"]), 2)

    def test_different_file_bytes_with_same_source_observation_are_still_a_retry(self):
        self.collect()
        later = NOW + timedelta(hours=1)
        result = self.collect(raw_bytes=jsonl([windows_record()]) + b"\n", now=later)
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["envelopes_added"], 1)
        self.assertEqual(result["new_observations"], 0)
        self.assertEqual(result["new_source_observations"], 0)
        self.assertEqual(result["health"]["state"], "stale")
        self.assertEqual(result["health"]["last_data_receipt_at"], NOW.isoformat())
        state = self.snapshot(now=later)
        self.assertEqual(len(state["events"]), 1)
        self.assertEqual(len(state["batches"]), 2)
        self.assertEqual(len(state["envelopes"]), 2)
        self.assertEqual(state["health"]["sources"][0]["parsed_non_retry_counts"]["accepted"], 1)

    def test_three_collectors_one_failure_does_not_create_a_failed_login_sequence(self):
        for index, source in enumerate(("source-a", "source-b", "source-c")):
            result = self.collect(config=self.config(source=source))
            self.assertEqual(result["new_observations"], 1 if index == 0 else 0)
            self.assertEqual(result["new_source_observations"], 1)
            self.assertFalse(result["is_retry"])
            self.assertEqual(result["health"]["state"], "current")
        result = self.collect([windows_record("101", "4624", "2026-01-01T08:01:00.0000000Z")])
        self.assertEqual(result["scope_observations"], 2)
        self.assertEqual(result["findings"], 0)
        state = self.snapshot()
        self.assertEqual(len(state["envelopes"]), 4)
        self.assertEqual(state["health"]["states"]["current"], 3)
        self.assertEqual(state["health"]["coverage"], "unknown")

    def test_retry_in_second_collector_does_not_refresh_its_health(self):
        self.collect()
        self.collect(config=self.config(source="source-b"))
        later = NOW + timedelta(hours=1)
        result = self.collect(config=self.config(source="source-b"), now=later,
                              raw_bytes=jsonl([windows_record()]) + b" \n")
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["new_source_observations"], 0)
        self.assertEqual(result["health"]["state"], "stale")

    def test_first_rejected_attempt_creates_only_bounded_failure_evidence(self):
        row = windows_record()
        row["data"]["win"]["eventdata"]["targetUserName"] = "synthetic-private-unmapped-user"
        result = self.collect([row])
        self.assertEqual(result["status"], "rejected")
        self.assertTrue(result["receipt_persisted"])
        self.assertEqual(result["failure_code"], "rejected_records")
        self.assertTrue(self.database.exists())
        state = self.snapshot()
        self.assertEqual(state["events"], [])
        self.assertEqual(state["envelopes"], [])
        self.assertEqual(state["batches"], [])
        self.assertEqual(len(state["attempts"]), 1)
        self.assertEqual(state["health"]["sources"][0]["state"], "unknown")
        self.assertEqual(state["attempts"][0]["batch"]["counts"]["rejected"], 1)
        self.assertNotIn("synthetic-private-unmapped-user", json.dumps(state))
        self.assertNotIn(b"synthetic-private-unmapped-user", self.database.read_bytes())

    def test_partial_parsed_batch_is_rejected_atomically(self):
        rejected = windows_record("101")
        rejected["agent"]["id"] = "999"
        result = self.collect([windows_record(), rejected])
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["counts"]["accepted"], 1)
        self.assertEqual(result["counts"]["rejected"], 1)
        self.assertEqual(result["scope_observations"], 0)
        state = self.snapshot()
        self.assertEqual(state["batches"], [])
        self.assertEqual(state["envelopes"], [])
        self.assertEqual(state["attempts"][0]["receipt"]["latest_event_at"], None)
        self.assertEqual(state["health"]["sources"][0]["parser_error_rate"], 0.5)

    def test_rejected_attempt_then_new_success_recovers_while_retaining_failure(self):
        self.collect(raw_bytes=b"{invalid json\n")
        result = self.collect()
        self.assertEqual(result["status"], "imported")
        self.assertEqual(result["health"]["state"], "current")
        self.assertEqual(result["health"]["rejected_attempts"], 1)
        self.assertEqual(result["health"]["last_failure_code"], "rejected_records")
        self.assertEqual(len(self.snapshot()["attempts"]), 2)

    def test_successful_retry_cannot_hide_latest_failed_import(self):
        self.collect()
        failed = collect(self.database, self.config(), self.directory / "missing.jsonl", now=NOW)
        self.assertEqual(failed["status"], "failed")
        result = self.collect(raw_bytes=jsonl([windows_record()]) + b"\n")
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["health"]["state"], "degraded")
        self.assertIn("latest_import_failed", result["health"]["issues"])
        recovered = self.collect([windows_record("101", timestamp="2026-01-01T08:02:00.0000000Z")])
        self.assertEqual(recovered["health"]["state"], "current")
        self.assertEqual(recovered["health"]["failed_attempts"], 1)

    def test_missing_input_records_safe_failure_without_partial_file_hash(self):
        result = collect(self.database, self.config(), self.directory / "private-missing-name.jsonl", now=NOW)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "input_unreadable")
        self.assertIsNone(result["counts"])
        attempt = self.snapshot()["attempts"][0]
        self.assertIsNone(attempt["batch"])
        self.assertEqual(attempt["receipt"]["accepted"], 0)
        self.assertNotIn("input_sha256", json.dumps(attempt))
        self.assertNotIn("private-missing-name", json.dumps(attempt))

    def test_oversize_input_records_safe_failure_without_partial_file_hash(self):
        content = jsonl([windows_record()])
        with patch("sentinel.collection.MAX_RECORD_BYTES", len(content) - 1):
            result = self.collect(raw_bytes=content)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "input_limits")
        attempt = self.snapshot()["attempts"][0]
        self.assertIsNone(attempt["batch"])
        self.assertEqual(attempt["receipt"]["accepted"], 0)
        self.assertNotIn("input_sha256", json.dumps(attempt))

    def test_stored_original_identity_conflict_adds_failure_but_no_new_evidence(self):
        self.collect()
        before = self.snapshot()
        conflicting = windows_record(timestamp="2026-01-01T08:01:00.0000000Z")
        result = self.collect([conflicting])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "event_conflict")
        self.assertTrue(result["receipt_persisted"])
        self.assertEqual(result["new_observations"], 0)
        self.assertEqual(result["envelopes_added"], 0)
        after = self.snapshot()
        for key in ("events", "envelopes", "batches", "findings", "evaluation_id"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(len(after["attempts"]), 2)
        self.assertEqual(result["health"]["state"], "degraded")

    def test_conflicts_inside_input_file_do_not_create_partial_ledger_evidence(self):
        result = self.collect([windows_record(), windows_record(timestamp="2026-01-01T08:01:00.0000000Z")])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "event_conflict")
        self.assertEqual(self.snapshot()["events"], [])
        self.assertIsNone(self.snapshot()["attempts"][0]["batch"])

    def test_late_earlier_success_recomputes_and_retracts_finding(self):
        rows = [windows_record(str(i + 1), "4624" if i == 3 else "4625",
                               f"2026-01-01T08:0{i}:00.0000000Z") for i in range(4)]
        first = self.collect(rows)
        self.assertEqual(first["findings"], 1)
        second = self.collect([windows_record("5", "4624", "2026-01-01T08:01:30.0000000Z")])
        self.assertEqual(second["findings"], 0)
        self.assertNotEqual(first["evaluation_id"], second["evaluation_id"])
        self.assertEqual(len(self.snapshot()["events"]), 5)

    def test_record_reuse_in_new_explicit_generation_keeps_both_observations(self):
        self.collect()
        raw = collection_configuration(source="source-after-reset")
        raw["agents"]["001"]["origin"]["generation"] = "after-explicit-reset-2"
        result = self.collect(config=parse_config(raw))
        self.assertEqual(result["new_observations"], 1)
        self.assertEqual(result["scope_observations"], 2)

    def test_identical_original_ids_in_distinct_scopes_do_not_merge(self):
        self.collect()
        result = self.collect(config=self.config(scope="lab-b"))
        self.assertEqual(result["new_observations"], 1)
        self.assertEqual(result["scope_observations"], 1)
        first, second = self.snapshot(), self.snapshot(scope="lab-b")
        self.assertNotEqual(first["evaluation_id"], second["evaluation_id"])
        self.assertEqual(first["health"]["receipt_count"], 1)
        self.assertEqual(second["health"]["receipt_count"], 1)

    def test_unknown_scope_read_does_not_modify_existing_store(self):
        self.collect()
        before = self.database.read_bytes()
        with self.assertRaises(JournalError):
            self.snapshot(scope="unknown-scope")
        self.assertEqual(before, self.database.read_bytes())

    def test_missing_store_read_does_not_create_a_file(self):
        with self.assertRaises(JournalError):
            self.snapshot()
        self.assertFalse(self.database.exists())

    def test_legacy_evidence_database_is_refused_without_modification(self):
        batch = write_batch(self.directory, [event_row()])
        legacy_ingest(self.database, batch)
        before = self.database.read_bytes()
        with self.assertRaises(JournalError):
            register(self.database, self.config(), now=NOW)
        with self.assertRaises(JournalError):
            self.snapshot()
        self.assertEqual(before, self.database.read_bytes())

    def test_existing_unrelated_empty_file_is_not_claimed_as_a_new_ledger(self):
        self.database.write_bytes(b"")
        with self.assertRaises(JournalError):
            register(self.database, self.config(), now=NOW)
        self.assertEqual(self.database.read_bytes(), b"")

    def test_ledger_symbolic_link_is_refused(self):
        real = self.directory / "real.sqlite"
        register(real, self.config(), now=NOW)
        before = real.read_bytes()
        self.database.symlink_to(real)
        with self.assertRaises(JournalError):
            register(self.database, self.config(), now=NOW)
        with self.assertRaises(JournalError):
            self.snapshot()
        self.assertEqual(before, real.read_bytes())

    def test_input_cannot_be_its_own_ledger(self):
        self.collect()
        before = self.database.read_bytes()
        with self.assertRaises(JournalError):
            collect(self.database, self.config(), self.database, now=NOW)
        self.assertEqual(before, self.database.read_bytes())

    def test_backup_restores_the_same_evaluation_state_and_health(self):
        self.collect()
        self.collect(raw_bytes=b"{synthetic-bad-json\n")
        copied = self.directory / "backup.sqlite"
        backup(self.database, copied)
        self.assertEqual(self.snapshot(), snapshot(copied, "lab-a", now=NOW))
        if os.name == "posix":
            self.assertEqual(copied.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.database.stat().st_mode & 0o777, 0o600)

    def test_backup_refuses_existing_self_or_symbolic_destination(self):
        self.collect()
        target = self.directory / "already-present.sqlite"
        target.write_bytes(b"preserve this content")
        symlink = self.directory / "linked.sqlite"
        symlink.symlink_to(self.directory / "does-not-exist.sqlite")
        for destination in (self.database, target, symlink):
            with self.subTest(destination=destination), self.assertRaises(JournalError):
                backup(self.database, destination)
        self.assertEqual(target.read_bytes(), b"preserve this content")
        self.assertFalse((self.directory / "does-not-exist.sqlite").exists())

    def test_empty_and_skipped_only_batches_do_not_create_healthy_coverage(self):
        for rows in ([], [windows_record(event_type="4688")]):
            result = self.collect(rows)
            self.assertEqual(result["status"], "imported")
            self.assertEqual(result["scope_observations"], 0)
            self.assertEqual(result["health"]["state"], "unknown")
            self.assertEqual(result["health"]["coverage"], "unknown")
        self.assertEqual(len(self.snapshot()["attempts"]), 2)

    def test_manual_failure_record_has_the_same_durable_health_path(self):
        result = record_attempt(self.database, self.config(), now=NOW, failure_code="input_invalid")
        self.assertTrue(result["receipt_persisted"])
        self.assertEqual(result["failure_code"], "input_invalid")
        self.assertIsNone(self.snapshot()["attempts"][0]["batch"])

    def test_parsed_batch_from_different_source_is_rejected_before_creating_store(self):
        batch = load_batch(self.input(), self.config(source="different-source"))
        with self.assertRaises(JournalError):
            record_attempt(self.database, self.config(), now=NOW, batch=batch)
        self.assertFalse(self.database.exists())

    def test_full_batch_envelope_or_observation_ledger_preserves_existing_history(self):
        # Small injected limits exercise a real full-ledger condition without
        # manufacturing thousands of fixtures. No silent pruning or success.
        for constant in ("MAX_BATCHES", "MAX_ENVELOPES", "MAX_EVENTS"):
            database = self.directory / (constant.lower() + ".sqlite")
            config = self.config()
            collect(database, config, self.input(), now=NOW)
            before = snapshot(database, "lab-a", now=NOW)
            content = database.read_bytes()
            incoming = self.input([windows_record("101", timestamp="2026-01-01T08:01:00.0000000Z")])
            with self.subTest(constant=constant), patch("sentinel.journal." + constant, 1):
                with self.assertRaises(JournalError):
                    collect(database, config, incoming, now=NOW)
            self.assertEqual(content, database.read_bytes())
            self.assertEqual(before, snapshot(database, "lab-a", now=NOW))


if __name__ == "__main__":
    unittest.main()
