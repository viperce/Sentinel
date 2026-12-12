"""Independent schema-2 integrity checks using disposable synthetic ledgers.

Rehashing a modified row is intentional: the ledger must still check historical
bindings and the retained scope fingerprint. These checks do not claim signed
or externally authenticated audit history against an owner rewriting a file.
"""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from sentinel import journal
from sentinel.adapters import canonical_json, digest_json
from sentinel.collection import parse_config
from collection_support import collection_configuration, jsonl
from support import windows_record


NOW = datetime(2026, 1, 1, 8, 4, tzinfo=timezone.utc)


class LifecycleIndependentReview(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.database = self.directory / "collection.sqlite"
        self.input = self.directory / "synthetic.jsonl"
        self.input.write_bytes(jsonl([windows_record()]))
        self.raw = collection_configuration()
        self.config = parse_config(self.raw)

    def view(self):
        return journal.snapshot(self.database, "lab-a", now=NOW)

    def seed(self, *, retry=False):
        journal.collect(self.database, self.config, self.input, now=NOW)
        if retry:
            journal.collect(self.database, self.config, self.input, now=NOW)
        return self.view()

    def changed(self):
        raw = deepcopy(self.raw)
        raw["collection"]["stale_after_seconds"] = 600
        return parse_config(raw)

    def configure(self, config, revision):
        return journal.configure(self.database, config, expected_revision=revision,
                                 actor="synthetic-review", reason="Synthetic policy transition", now=NOW)

    def rollback(self):
        self.configure(self.changed(), 1)
        self.configure(self.config, 2)
        return self.view()

    def rehash_state_component(self, conn, field, values):
        state = json.loads(conn.execute("SELECT document FROM scope_state WHERE scope='lab-a'").fetchone()[0])
        state[field] = digest_json(values)
        conn.execute("UPDATE scope_state SET document=?,sha256=? WHERE scope='lab-a'",
                     (canonical_json(state), digest_json(state)))

    def assert_snapshot_refused_without_writes(self):
        before = self.database.read_bytes()
        with self.assertRaises(ValueError):
            self.view()
        self.assertEqual(self.database.read_bytes(), before)

    def test_old_version_duplicate_origin_is_not_normalized_away(self):
        self.seed()
        self.configure(self.changed(), 1)
        before = self.view()
        with sqlite3.connect(self.database) as conn:
            summary = json.loads(conn.execute(
                "SELECT document FROM source_versions WHERE version=1").fetchone()[0])
            summary["origins"].append(dict(summary["origins"][0]))
            conn.execute("UPDATE source_versions SET document=?,sha256=? WHERE version=1",
                         (canonical_json(summary), digest_json(summary)))
            saved_state = json.loads(conn.execute("SELECT document FROM scope_state").fetchone()[0])
        self.assertEqual(before["state_sha256"], digest_json(saved_state))
        self.assert_snapshot_refused_without_writes()

    def test_version_origin_order_is_checked_before_normalization(self):
        raw = deepcopy(self.raw)
        raw["agents"]["002"] = deepcopy(raw["agents"]["001"])
        raw["agents"]["002"]["origin"]["namespace"] = "another-synthetic-endpoint.security"
        journal.register(self.database, parse_config(raw), now=NOW)
        with sqlite3.connect(self.database) as conn:
            summary = json.loads(conn.execute("SELECT document FROM source_versions").fetchone()[0])
            self.assertEqual(len(summary["origins"]), 2)
            summary["origins"].reverse()
            conn.execute("UPDATE source_versions SET document=?,sha256=?",
                         (canonical_json(summary), digest_json(summary)))
        self.assert_snapshot_refused_without_writes()

    def test_returning_fingerprint_cannot_rebind_old_retry_to_new_revision(self):
        self.seed(retry=True)
        view = self.rollback()
        contexts = deepcopy(view["attempt_contexts"])
        contexts[1]["configuration_version"] = 3
        contexts[1]["lifecycle_revision"] = 3
        # The batch fingerprint is deliberately the same in versions 1 and 3.
        # Even matching row/scope hashes cannot make version 3 apply before its
        # attempt barrier. The original second receipt remains a version-1 retry.
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE attempts SET configuration_version=3,lifecycle_revision=3 WHERE sequence=2")
            self.rehash_state_component(conn, "attempt_context_sha256", contexts)
        self.assert_snapshot_refused_without_writes()

    def test_batch_cannot_move_to_a_later_version_with_the_same_fingerprint(self):
        self.seed()
        view = self.rollback()
        contexts = deepcopy(view["batch_contexts"])
        contexts[0]["configuration_version"] = 3
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE batches SET configuration_version=3")
            self.rehash_state_component(conn, "batch_context_sha256", contexts)
        self.assert_snapshot_refused_without_writes()

    def test_retirement_barrier_cannot_be_moved_before_a_committed_receipt(self):
        self.seed()
        journal.retire(self.database, "lab-a", "source-a", expected_revision=1,
                       actor="synthetic-review", reason="Synthetic retirement", now=NOW)
        events = deepcopy(self.view()["lifecycle_events"])
        events[1]["after_attempt"] = 0
        with sqlite3.connect(self.database) as conn:
            conn.execute("UPDATE lifecycle_events SET document=?,sha256=? WHERE sequence=2",
                         (canonical_json(events[1]), digest_json(events[1])))
            self.rehash_state_component(conn, "lifecycle_set_sha256", events)
        self.assert_snapshot_refused_without_writes()

    def test_operation_metadata_is_covered_by_the_scope_fingerprint(self):
        original = self.seed()
        with sqlite3.connect(self.database) as conn:
            event = json.loads(conn.execute("SELECT document FROM lifecycle_events").fetchone()[0])
            event["reason"] = "Changed synthetic registration explanation"
            conn.execute("UPDATE lifecycle_events SET document=?,sha256=?",
                         (canonical_json(event), digest_json(event)))
        self.assertEqual(len(original["events"]), 1)
        self.assert_snapshot_refused_without_writes()

    def test_failed_configuration_transaction_preserves_all_history(self):
        original = self.seed()
        failures = (
            "BEFORE INSERT ON lifecycle_events",
            "BEFORE UPDATE ON scope_state",
        )
        for failure in failures:
            with self.subTest(failure=failure):
                with sqlite3.connect(self.database) as conn:
                    conn.execute(f"CREATE TRIGGER synthetic_failure {failure} "
                                 "BEGIN SELECT RAISE(ABORT, 'synthetic lifecycle storage failure'); END")
                before = self.database.read_bytes()
                with self.assertRaises(sqlite3.Error):
                    self.configure(self.changed(), 1)
                self.assertEqual(self.database.read_bytes(), before)
                self.assertEqual(self.view(), original)
                with sqlite3.connect(self.database) as conn:
                    conn.execute("DROP TRIGGER synthetic_failure")


if __name__ == "__main__":
    unittest.main()
