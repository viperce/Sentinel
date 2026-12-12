"""Independent adversarial checks for the opt-in collection ledger.

Synthetic records only. These exercise externally visible invariants rather
than mirroring the implementation's internal helper functions.
"""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import MappingProxyType
import unittest
from unittest.mock import patch

from sentinel.__main__ import main
from sentinel.adapters import canonical_json, digest_json
from sentinel.collection import load_batch, parse_config
from sentinel.collection_report import render
from sentinel.journal import collect, record_attempt, snapshot
from support import source_config, windows_record


NOW = datetime(2026, 1, 1, 8, 1, tzinfo=timezone.utc)


class ParsedReport(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)


def configuration(source="source-a", scope="lab-a"):
    raw = source_config(scope=scope, source=source, adapter="wazuh-windows")
    raw["schema_version"] = 2
    raw["collection"] = {"stale_after_seconds": 600, "allowed_clock_skew_seconds": 30}
    raw["agents"]["001"]["origin"] = {"namespace": "endpoint.security", "generation": "generation-1"}
    return raw


class CollectionIndependentReview(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = self.root / "collection.sqlite"
        self.input = self.root / "source.jsonl"
        self.raw_config = configuration()
        self.config = parse_config(self.raw_config)

    def write(self, rows):
        self.input.write_text("".join(canonical_json(row) + "\n" for row in rows), encoding="utf-8")
        return self.input

    def seed(self):
        self.write([windows_record()])
        collect(self.database, self.config, self.input, now=NOW)
        return snapshot(self.database, "lab-a", now=NOW)

    def alter(self, statements):
        with sqlite3.connect(self.database) as conn:
            for statement, params in statements:
                conn.execute(statement, params)

    def cli(self, command, *args, database=None):
        output, error = io.StringIO(), io.StringIO()
        parameters = ["collection", command, "--database", str(database or self.database), *map(str, args)]
        if command != "backup":
            parameters.extend(["--at", "2026-01-01T08:01:00Z"])
        with redirect_stdout(output), redirect_stderr(error):
            result = main(parameters)
        return result, output.getvalue(), error.getvalue()

    def config_file(self, raw=None):
        path = self.root / "config.json"
        path.write_text(canonical_json(self.raw_config if raw is None else raw), encoding="utf-8")
        return path

    def test_direct_configuration_replacement_cannot_reuse_old_fingerprint(self):
        self.seed()
        before = self.database.read_bytes()
        altered = replace(self.config, legacy=replace(
            self.config.legacy, principals=MappingProxyType({"lab\\example": "principal:rebound"})))
        self.write([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")])
        with self.assertRaises(ValueError):
            collect(self.database, altered, self.input, now=NOW + timedelta(seconds=10))
        self.assertEqual(self.database.read_bytes(), before)

    def test_batch_cannot_claim_another_configured_origin(self):
        self.write([windows_record()])
        batch = load_batch(self.input, self.config)
        envelope = batch.envelopes[0]
        forged = replace(batch, envelopes=(replace(
            envelope, origin=replace(envelope.origin, namespace="unconfigured.stream")),))
        with self.assertRaises(ValueError):
            record_attempt(self.database, self.config, now=NOW, batch=forged)
        self.assertFalse(self.database.exists())

    def test_batch_cannot_reuse_rejected_line_as_accepted_evidence(self):
        rejected = windows_record(record_id="101")
        rejected["data"]["win"]["eventdata"]["targetDomainName"] = "UNMAPPED"
        self.write([windows_record(), rejected])
        batch = load_batch(self.input, self.config)
        envelope = batch.envelopes[0]
        forged = replace(batch, envelopes=(replace(
            envelope, raw_reference=replace(envelope.raw_reference, line=2)),))
        with self.assertRaises(ValueError):
            record_attempt(self.database, self.config, now=NOW, batch=forged)
        self.assertFalse(self.database.exists())

    def test_failed_storage_transaction_does_not_leave_receipt_or_evidence(self):
        original = self.seed()
        self.alter([("CREATE TRIGGER synthetic_failure BEFORE INSERT ON attempts "
                     "BEGIN SELECT RAISE(ABORT, 'synthetic-sensitive-database-detail'); END", ())])
        before = self.database.read_bytes()
        self.write([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")])
        with self.assertRaises(sqlite3.Error):
            collect(self.database, self.config, self.input, now=NOW + timedelta(seconds=10))
        after = snapshot(self.database, "lab-a", now=NOW)
        self.assertEqual(after, original)
        self.assertEqual(self.database.read_bytes(), before)

    def test_failed_storage_cannot_register_an_extra_source(self):
        original = self.seed()
        self.alter([("CREATE TRIGGER synthetic_failure BEFORE INSERT ON envelopes "
                     "BEGIN SELECT RAISE(ABORT, 'synthetic-failure'); END", ())])
        other = parse_config(configuration(source="source-b"))
        self.write([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")])
        with self.assertRaises(sqlite3.Error):
            collect(self.database, other, self.input, now=NOW + timedelta(seconds=10))
        self.assertEqual(snapshot(self.database, "lab-a", now=NOW), original)

    def test_deleted_unused_envelope_is_detected_and_never_repaired_on_retry(self):
        view = self.seed()
        self.assertEqual(view["findings"], [])
        self.alter([("DELETE FROM envelopes", ())])
        before = self.database.read_bytes()
        with self.assertRaises(ValueError):
            snapshot(self.database, "lab-a", now=NOW)
        with self.assertRaises(ValueError):
            collect(self.database, self.config, self.input, now=NOW)
        self.assertEqual(self.database.read_bytes(), before)

    def test_deleted_attempt_with_no_findings_is_detected(self):
        self.seed()
        self.alter([("DELETE FROM attempts", ())])
        with self.assertRaises(ValueError):
            snapshot(self.database, "lab-a", now=NOW)

    def test_rehashed_false_retry_does_not_pass_structural_verification(self):
        self.seed()
        with sqlite3.connect(self.database) as conn:
            document = json.loads(conn.execute("SELECT document FROM attempts WHERE sequence=1").fetchone()[0])
            document["receipt"]["is_retry"] = True
            conn.execute("UPDATE attempts SET document=?,sha256=? WHERE sequence=1",
                         (canonical_json(document), digest_json(document)))
        with self.assertRaises(ValueError):
            snapshot(self.database, "lab-a", now=NOW)

    def test_scope_state_hash_cannot_mask_individual_document_corruption(self):
        self.seed()
        with sqlite3.connect(self.database) as conn:
            document = json.loads(conn.execute("SELECT document FROM envelopes").fetchone()[0])
            document["event"]["principal"] = "principal:changed"
            conn.execute("UPDATE envelopes SET document=?", (canonical_json(document),))
        with self.assertRaises(ValueError):
            snapshot(self.database, "lab-a", now=NOW)

    def test_journal_limit_fails_without_silent_history_deletion(self):
        self.seed()
        collect(self.database, self.config, self.input, now=NOW + timedelta(seconds=1))
        before = self.database.read_bytes()
        with patch("sentinel.journal.MAX_RECEIPTS", 2):
            with self.assertRaises(ValueError):
                collect(self.database, self.config, self.input, now=NOW + timedelta(seconds=2))
        self.assertEqual(self.database.read_bytes(), before)
        self.assertEqual(len(snapshot(self.database, "lab-a", now=NOW)["attempts"]), 2)

    def test_raw_extra_fields_and_rejection_details_are_not_persisted(self):
        secret = "synthetic-extra-payload-secret-never-retain"
        accepted = windows_record()
        accepted["ignored_extra"] = secret
        self.write([accepted])
        collect(self.database, self.config, self.input, now=NOW)
        rejected = windows_record(record_id="101")
        rejected["data"]["win"]["eventdata"]["targetDomainName"] = "UNMAPPED"
        rejected["secret"] = secret
        self.write([rejected])
        result = collect(self.database, self.config, self.input, now=NOW + timedelta(seconds=1))
        self.assertEqual(result["status"], "rejected")
        self.assertNotIn(secret.encode(), self.database.read_bytes())
        self.assertNotIn(secret, json.dumps(snapshot(self.database, "lab-a", now=NOW)))

    def test_all_new_library_operations_are_offline(self):
        self.write([windows_record()])
        with patch("socket.socket", side_effect=AssertionError("network use is forbidden in offline library")):
            result = collect(self.database, self.config, self.input, now=NOW)
            view = snapshot(self.database, "lab-a", now=NOW)
        self.assertEqual(result["status"], "imported")
        self.assertEqual(len(view["events"]), 1)

    def test_all_collection_cli_commands_succeed_without_network(self):
        path = self.config_file()
        self.write([windows_record()])
        backup = self.root / "backup.sqlite"
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            for command, args in (
                ("register", ["--config", path]),
                ("import", ["--config", path, "--input", self.input]),
                ("status", ["--scope", "lab-a"]),
                ("verify", ["--scope", "lab-a"]),
                ("report", ["--scope", "lab-a", "--output", self.root / "report.html"]),
                ("export", ["--scope", "lab-a", "--output", self.root / "export.json"]),
                ("backup", ["--output", backup]),
            ):
                with self.subTest(command=command):
                    code, output, error = self.cli(command, *args)
                    self.assertEqual(code, 0, error)
                    self.assertIsInstance(json.loads(output), dict)
            code, _, error = self.cli("verify", "--scope", "lab-a", database=backup)
            self.assertEqual(code, 0, error)
        self.assertEqual(snapshot(backup, "lab-a", now=NOW)["state_sha256"],
                         snapshot(self.database, "lab-a", now=NOW)["state_sha256"])

    def test_cli_rejection_has_durable_receipt_and_no_payload_details(self):
        secret = "synthetic-private-account-name"
        row = windows_record()
        row["data"]["win"]["eventdata"]["targetUserName"] = secret
        self.write([row])
        code, output, error = self.cli("import", "--config", self.config_file(), "--input", self.input)
        self.assertEqual(code, 2)
        result = json.loads(output)
        self.assertTrue(result["receipt_persisted"])
        self.assertEqual(result["status"], "rejected")
        self.assertNotIn(secret, output + error)
        view = snapshot(self.database, "lab-a", now=NOW)
        self.assertEqual(view["events"], [])
        self.assertEqual(len(view["attempts"]), 1)

    def test_cli_invalid_adapter_types_have_safe_failure(self):
        for adapter in ([], {}, 1, True, None):
            with self.subTest(adapter=adapter):
                raw = configuration()
                raw["adapter"] = adapter
                code, output, error = self.cli("register", "--config", self.config_file(raw))
                self.assertEqual(code, 2)
                self.assertEqual(output, "")
                self.assertNotIn(str(self.root), error)
                self.assertFalse(self.database.exists())

    def test_cli_storage_failure_does_not_claim_persistence_or_echo_sql(self):
        original = self.seed()
        detail = "synthetic-sensitive-sql-error"
        self.alter([("CREATE TRIGGER synthetic_failure BEFORE INSERT ON attempts "
                     f"BEGIN SELECT RAISE(ABORT, '{detail}'); END", ())])
        self.write([windows_record(record_id="101", timestamp="2026-01-01T08:01:00Z")])
        code, output, error = self.cli("import", "--config", self.config_file(), "--input", self.input)
        self.assertEqual(code, 2)
        self.assertEqual(output, "")
        self.assertNotIn(detail, error)
        self.assertNotIn(str(self.root), error)
        self.assertEqual(snapshot(self.database, "lab-a", now=NOW), original)

    def test_cli_export_report_backup_refuse_existing_output(self):
        self.seed()
        for command in ("export", "report", "backup"):
            with self.subTest(command=command):
                output = self.root / (command + ".existing")
                output.write_bytes(b"keep this existing content")
                args = [] if command == "backup" else ["--scope", "lab-a"]
                code, _, _ = self.cli(command, *args, "--output", output)
                self.assertEqual(code, 2)
                self.assertEqual(output.read_bytes(), b"keep this existing content")

    def test_cli_unknown_scope_creates_no_report_and_leaves_database_unchanged(self):
        self.seed()
        before = self.database.read_bytes()
        output = self.root / "unknown.html"
        code, _, _ = self.cli("report", "--scope", "different-scope", "--output", output)
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())
        self.assertEqual(self.database.read_bytes(), before)

    def test_report_escapes_untrusted_fields_and_links_to_existing_evidence(self):
        raw = configuration()
        attack = '\"><img src=x onerror="synthetic()">'
        raw["agents"]["001"]["asset"] = attack
        raw["principals"]["LAB\\Example"] = '<script>synthetic()</script>'
        rows = []
        for number in range(4):
            row = windows_record(record_id=str(100 + number),
                                 event_type="4624" if number == 3 else "4625",
                                 timestamp=f"2026-01-01T08:00:{number * 10:02d}Z")
            row["rule"]["id"] = attack
            rows.append(row)
        self.write(rows)
        collect(self.database, parse_config(raw), self.input, now=NOW)
        view = snapshot(self.database, "lab-a", now=NOW)
        self.assertEqual(len(view["findings"]), 1)
        html = render(view)
        report = ParsedReport()
        report.feed(html)
        self.assertFalse(set(report.tags) & {"img", "script", "iframe", "form", "object", "embed", "link"})
        self.assertFalse(any(name.lower().startswith("on") for name, _ in report.attributes))
        ids = {value for name, value in report.attributes if name == "id"}
        targets = [value[1:] for name, value in report.attributes if name == "href" and value.startswith("#")]
        self.assertEqual(len(targets), 4)
        self.assertTrue(set(targets) <= ids)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Live monitoring coverage is unknown", html)


if __name__ == "__main__":
    unittest.main()
