"""Public source-lifecycle acceptance tests using synthetic local observations.

These tests keep the historical evidence contract distinct from current source
expectations. They neither contact upstream services nor modify production.
"""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel import journal
from sentinel.__main__ import main
from sentinel.collection import parse_config
from sentinel.collection_report import render
from collection_support import collection_configuration, jsonl
from support import windows_record


NOW = datetime(2026, 1, 1, 8, 4, tzinfo=timezone.utc)


class ReportStructure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []
        self.words = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)

    def handle_data(self, value):
        self.words.append(value)


class LifecycleIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = self.root / "collection.sqlite"
        self.raw = collection_configuration()
        self.config = parse_config(self.raw)
        self.input_number = 0

    def file(self, rows=None, *, data=None):
        self.input_number += 1
        path = self.root / f"input-{self.input_number}.jsonl"
        path.write_bytes(data if data is not None else jsonl([windows_record()] if rows is None else rows))
        return path

    def collect(self, rows=None, *, config=None, now=NOW, data=None):
        return journal.collect(self.database, config or self.config, self.file(rows, data=data), now=now)

    def view(self, *, scope="lab-a", now=NOW):
        return journal.snapshot(self.database, scope, now=now)

    def health(self, *, source="source-a", scope="lab-a", now=NOW):
        return next(item for item in self.view(scope=scope, now=now)["health"]["sources"]
                    if item["source"] == source)

    def changed(self, **policy):
        raw = deepcopy(self.raw)
        raw["collection"].update(policy)
        return parse_config(raw)

    def configure(self, config, *, revision=1, now=NOW, reason="Synthetic policy revision"):
        return journal.configure(self.database, config, expected_revision=revision,
                                 reason=reason, actor="synthetic-operator", now=now)

    def retire(self, *, revision=1, now=NOW, scope="lab-a", source="source-a", reason="Synthetic retirement"):
        return journal.retire(self.database, scope, source, expected_revision=revision,
                              reason=reason, actor="synthetic-operator", now=now)

    def reactivate(self, *, revision=2, now=NOW, scope="lab-a", source="source-a"):
        return journal.reactivate(self.database, scope, source, expected_revision=revision,
                                  reason="Synthetic reactivation", actor="synthetic-operator", now=now)

    def config_file(self, raw=None):
        path = self.root / "config.json"
        path.write_text(json.dumps(self.raw if raw is None else raw), encoding="utf-8")
        return path

    def cli(self, command, *args, database=None):
        output, error = io.StringIO(), io.StringIO()
        parameters = ["collection", command, "--database", str(database or self.database), *map(str, args)]
        if command != "backup":
            parameters.extend(["--at", NOW.isoformat()])
        with redirect_stdout(output), redirect_stderr(error):
            result = main(parameters)
        return result, output.getvalue(), error.getvalue()

    def assert_evidence_unchanged(self, before, after):
        for field in ("events", "envelopes", "batches", "attempts", "findings", "evaluation_id"):
            self.assertEqual(before[field], after[field], field)

    def test_configuration_change_requires_explicit_operation(self):
        self.collect()
        before = self.view()
        content = self.database.read_bytes()
        changed = self.changed(stale_after_seconds=600)
        with self.assertRaises(journal.JournalError):
            journal.register(self.database, changed, now=NOW)
        with self.assertRaises(journal.JournalError):
            self.collect(config=changed)
        self.assertEqual(content, self.database.read_bytes())
        self.assertEqual(before, self.view())

    def test_policy_revision_preserves_history_and_requires_new_originals(self):
        self.collect()
        before = self.view()
        changed = self.changed(stale_after_seconds=600)
        self.configure(changed)
        self.assert_evidence_unchanged(before, self.view())
        self.assertNotEqual(self.health()["state"], "current")
        retry = self.collect(config=changed)
        self.assertTrue(retry["is_retry"])
        self.assertEqual(retry["new_source_observations"], 0)
        self.assertEqual(retry["new_observations"], 0)
        self.assertNotEqual(self.health()["state"], "current")
        new = self.collect([windows_record("101", timestamp="2026-01-01T08:01:00Z")], config=changed)
        self.assertEqual(new["new_source_observations"], 1)
        self.assertEqual(self.health()["state"], "current")
        self.assertEqual(self.view()["attempts"][0], before["attempts"][0])

    def test_retirement_preserves_findings_and_failed_attempts(self):
        rows = [windows_record(str(100 + i), event_type="4624" if i == 3 else "4625",
                               timestamp=f"2026-01-01T08:0{i}:00Z") for i in range(4)]
        self.collect(rows)
        self.collect(data=b"{invalid-synthetic-json\n")
        before = self.view()
        self.assertEqual(len(before["findings"]), 1)
        self.retire()
        after = self.view()
        self.assert_evidence_unchanged(before, after)
        self.assertIn("rejected_records", json.dumps(after["health"]))
        self.assertEqual(after["coverage"], "unknown")
        self.assertEqual(after["health"]["active_source_count"], 0)
        self.assertEqual(after["health"]["retired_source_count"], 1)
        self.assertEqual(sum(after["health"]["states"].values()), 0)
        self.assertEqual(after["health"]["sources"][0]["state"], "retired")
        self.assertEqual(after["health"]["sources"][0]["historical_health"]["rejected_attempts"], 1)

    def test_registration_of_retired_source_is_not_reactivation(self):
        self.collect()
        self.retire()
        before = self.view()
        result = journal.register(self.database, self.config, now=NOW)
        self.assertFalse(result["source_added"])
        self.assertEqual(before, self.view())
        with self.assertRaises(journal.JournalError):
            self.collect([windows_record("101")])
        self.assertEqual(before, self.view())

    def test_retired_import_and_configuration_change_leave_store_unchanged(self):
        self.collect()
        self.retire()
        before = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            self.collect([windows_record("101")])
        with self.assertRaises(journal.JournalError):
            self.configure(self.changed(stale_after_seconds=600), revision=2)
        self.assertEqual(before, self.database.read_bytes())

    def test_reactivation_never_refreshes_old_evidence_or_clears_failure(self):
        self.collect()
        self.collect(data=b"{synthetic-rejected-json\n")
        before = self.view()
        self.retire()
        self.reactivate()
        self.assert_evidence_unchanged(before, self.view())
        self.assertNotEqual(self.health()["state"], "current")
        self.assertIn("rejected_records", json.dumps(self.view()["health"]))
        result = self.collect()
        self.assertTrue(result["is_retry"])
        self.assertNotEqual(self.health()["state"], "current")
        self.collect([windows_record("101", timestamp="2026-01-01T08:01:00Z")])
        self.assertEqual(self.health()["state"], "current")
        self.assertEqual(len([a for a in self.view()["attempts"] if a["receipt"]["outcome"] == "rejected"]), 1)

    def test_reconfigure_does_not_hide_a_prior_failure(self):
        self.collect()
        self.collect(data=b"{synthetic-rejected-json\n")
        before = self.view()
        changed = self.changed(stale_after_seconds=600)
        self.configure(changed)
        self.assert_evidence_unchanged(before, self.view())
        self.assertIn("rejected_records", json.dumps(self.view()["health"]))
        self.assertNotEqual(self.health()["state"], "current")
        self.collect(config=changed)
        self.assertNotEqual(self.health()["state"], "current")
        self.collect([windows_record("101", timestamp="2026-01-01T08:01:00Z")], config=changed)
        self.assertEqual(self.health()["state"], "current")
        self.assertEqual(self.view()["attempts"][1], before["attempts"][1])

    def test_loosening_freshness_policy_does_not_make_old_input_current(self):
        self.collect()
        later = NOW + timedelta(hours=1)
        changed = self.changed(stale_after_seconds=86_400)
        self.configure(changed, now=later)
        self.assertNotEqual(self.health(now=later)["state"], "current")
        self.collect(config=changed, now=later)
        self.assertNotEqual(self.health(now=later)["state"], "current")

    def test_tied_action_timestamps_still_enforce_revision_fence(self):
        self.collect(now=NOW)
        self.retire(now=NOW)
        self.reactivate(now=NOW)
        self.assertNotEqual(self.health()["state"], "current")
        self.collect(now=NOW)
        self.assertNotEqual(self.health()["state"], "current")
        self.collect([windows_record("101", timestamp="2026-01-01T08:01:00Z")], now=NOW)
        self.assertEqual(self.health()["state"], "current")

    def test_stale_revision_cannot_overwrite_current_configuration(self):
        self.collect()
        self.configure(self.changed(stale_after_seconds=600))
        before = self.view()
        content = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            self.configure(self.changed(stale_after_seconds=300), revision=1)
        with self.assertRaises(journal.JournalError):
            self.retire(revision=1)
        self.assertEqual(content, self.database.read_bytes())
        self.assertEqual(before, self.view())

    def test_configuring_same_fingerprint_does_not_create_a_fake_revision(self):
        self.collect()
        before = self.database.read_bytes()
        with self.assertRaises(journal.JournalError):
            self.configure(self.config)
        self.assertEqual(before, self.database.read_bytes())

    def test_returning_to_prior_configuration_keeps_global_retry_memory(self):
        self.collect()
        changed = self.changed(stale_after_seconds=600)
        self.configure(changed)
        self.collect([windows_record("101", timestamp="2026-01-01T08:01:00Z")], config=changed)
        self.configure(self.config, revision=2)
        self.assertNotEqual(self.health()["state"], "current")
        repeated = self.collect()
        self.assertTrue(repeated["is_retry"])
        self.assertEqual(repeated["new_observations"], 0)
        self.assertNotEqual(self.health()["state"], "current")
        self.assertEqual(len(self.view()["events"]), 2)

    def test_changed_identity_cannot_rewrite_old_native_observation(self):
        self.collect()
        before = self.view()
        raw = deepcopy(self.raw)
        raw["principals"]["LAB\\Example"] = "principal:revised"
        changed = parse_config(raw)
        self.configure(changed)
        result = self.collect(config=changed)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "event_conflict")
        after = self.view()
        for key in ("events", "envelopes", "findings", "evaluation_id"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(after["events"][0]["principal"], "principal:example")
        self.assertEqual(after["attempts"][-1]["receipt"]["outcome"], "failed")

    def test_explicit_new_generation_retains_old_provenance_and_report(self):
        self.collect()
        before = self.view()
        raw = deepcopy(self.raw)
        raw["agents"]["001"]["origin"]["generation"] = "fixture-generation-2"
        changed = parse_config(raw)
        self.configure(changed)
        self.collect([windows_record("100", timestamp="2026-01-01T08:01:00Z")], config=changed)
        after = self.view()
        self.assertEqual(len(after["events"]), 2)
        self.assertIn(before["envelopes"][0], after["envelopes"])
        html = render(after)
        self.assertIn("fixture-generation-1", html)
        self.assertIn("fixture-generation-2", html)

    def test_scope_lifecycle_change_cannot_affect_matching_source_elsewhere(self):
        self.collect()
        other = parse_config(collection_configuration(scope="lab-b"))
        self.collect(config=other)
        before_other = self.view(scope="lab-b")
        self.retire(scope="lab-a")
        self.assertEqual(before_other, self.view(scope="lab-b"))
        self.assertEqual(self.health(scope="lab-b")["state"], "current")

    def test_retiring_unknown_expected_source_preserves_its_registration(self):
        journal.register(self.database, self.config, now=NOW)
        before = self.view()
        self.retire()
        after = self.view()
        self.assertEqual(before["sources"], after["sources"])
        self.assert_evidence_unchanged(before, after)
        self.reactivate()
        self.assertEqual(self.health()["state"], "unknown")

    def test_configuration_versions_and_operation_revisions_are_distinct(self):
        self.collect()
        self.configure(self.changed(stale_after_seconds=600))
        self.retire(revision=2)
        self.reactivate(revision=3)
        view = self.view()
        self.assertEqual([item["configuration_version"] for item in view["configuration_versions"]], [1, 2])
        self.assertEqual([item["revision"] for item in view["lifecycle_events"]], [1, 2, 3, 4])
        self.assertEqual([item["action"] for item in view["lifecycle_events"]],
                         ["register", "reconfigure", "retire", "reactivate"])
        source = view["current_sources"][0]
        self.assertEqual((source["configuration_version"], source["revision"], source["active"]), (2, 4, True))
        self.assertEqual(source["activation_revision"], 4)
        self.assertEqual(source["activation_after_attempt"], 1)

    def test_policy_only_reimport_retains_distinct_historical_delivery_contexts(self):
        self.collect()
        changed = self.changed(stale_after_seconds=600)
        self.configure(changed)
        self.collect(config=changed)
        view = self.view()
        self.assertEqual(len(view["events"]), 1)
        self.assertEqual(len(view["envelopes"]), 2)
        self.assertEqual(view["envelopes"][0], view["envelopes"][1])
        self.assertEqual({row["configuration_version"] for row in view["envelope_contexts"]}, {1, 2})
        self.assertEqual(len({row["batch_id"] for row in view["envelope_contexts"]}), 2)
        self.assertIn("Source configuration history", render(view))

    def test_report_does_not_guess_a_missing_or_wrong_historical_context(self):
        self.collect()
        raw = deepcopy(self.raw)
        raw["agents"]["001"]["origin"]["generation"] = "fixture-generation-2"
        changed = parse_config(raw)
        self.configure(changed)
        self.collect([windows_record("100", timestamp="2026-01-01T08:01:00Z")], config=changed)
        original = self.view()
        altered = deepcopy(original)
        altered["envelope_contexts"] = []
        with self.assertRaises(ValueError):
            render(altered)
        altered = deepcopy(original)
        altered["envelope_contexts"][0]["configuration_version"] = 999
        with self.assertRaises(ValueError):
            render(altered)
        altered = deepcopy(original)
        altered["configuration_versions"][0]["scope"] = "lab-b"
        with self.assertRaises(ValueError):
            render(altered)

    def test_retired_report_keeps_failure_and_finding_links_and_escapes_audit_text(self):
        rows = [windows_record(str(100 + i), event_type="4624" if i == 3 else "4625",
                               timestamp=f"2026-01-01T08:0{i}:00Z") for i in range(4)]
        self.collect(rows)
        self.collect(data=b"{synthetic-rejected-json\n")
        actor = '<img src="offline" onerror="alert(1)">'
        reason = '<script>alert("synthetic")</script> & retained failure'
        journal.retire(self.database, "lab-a", "source-a", expected_revision=1,
                       actor=actor, reason=reason, now=NOW)
        html = render(self.view())
        report = ReportStructure()
        report.feed(html)
        self.assertNotIn("script", report.tags)
        self.assertNotIn("img", report.tags)
        self.assertTrue(all(not key.startswith("on") for key, _ in report.attributes))
        text = " ".join(report.words)
        for expected in (actor, reason, "retired", "rejected_records", "Source lifecycle audit"):
            self.assertIn(expected, text)
        ids = {value for key, value in report.attributes if key == "id"}
        links = [value for key, value in report.attributes if key == "href"]
        self.assertEqual(len(links), 4)
        self.assertTrue(all(link.startswith("#") and link[1:] in ids for link in links))

    def test_lifecycle_cli_is_offline_and_sources_expose_required_revisions(self):
        config_path = self.config_file()
        with patch("socket.socket", side_effect=AssertionError("offline lifecycle must not connect")):
            code, _, error = self.cli("register", "--config", config_path)
            self.assertEqual(code, 0, error)
            code, output, error = self.cli("sources", "--scope", "lab-a")
            self.assertEqual(code, 0, error)
            listing = json.loads(output)
            self.assertTrue(listing["lifecycle_supported"])
            self.assertEqual(listing["current_sources"][0]["revision"], 1)
            raw = deepcopy(self.raw)
            raw["collection"]["stale_after_seconds"] = 600
            config_path = self.config_file(raw)
            for command, args in (
                ("configure", ["--config", config_path, "--expected-revision", "1"]),
                ("retire", ["--scope", "lab-a", "--source", "source-a", "--expected-revision", "2"]),
                ("reactivate", ["--scope", "lab-a", "--source", "source-a", "--expected-revision", "3"]),
            ):
                with self.subTest(command=command):
                    code, output, error = self.cli(command, *args, "--actor", "synthetic-cli",
                                                   "--reason", f"Synthetic {command} experiment")
                    self.assertEqual(code, 0, error)
                    self.assertIsInstance(json.loads(output), dict)
            code, output, error = self.cli("sources", "--scope", "lab-a")
            self.assertEqual(code, 0, error)
            listing = json.loads(output)
            self.assertEqual(listing["current_sources"][0]["revision"], 4)
            self.assertEqual(listing["current_sources"][0]["configuration_version"], 2)
            self.assertEqual(len(listing["lifecycle_events"]), 4)
            for command, args in (
                ("report", ["--output", self.root / "report.html"]),
                ("export", ["--output", self.root / "export.json"]),
                ("status", []), ("verify", []),
            ):
                code, output, error = self.cli(command, "--scope", "lab-a", *args)
                self.assertEqual(code, 0, error)
                self.assertIsInstance(json.loads(output), dict)
        self.assertIn("Source lifecycle audit", (self.root / "report.html").read_text())
        self.assertEqual(json.loads((self.root / "export.json").read_text())["current_sources"][0]["revision"], 4)

    def test_cli_stale_revision_is_a_safe_failure_and_does_not_change_history(self):
        self.collect()
        self.configure(self.changed(stale_after_seconds=600))
        before = self.view()
        code, output, error = self.cli("retire", "--scope", "lab-a", "--source", "source-a",
                                      "--expected-revision", "1", "--reason", "Synthetic stale operator attempt")
        self.assertEqual(code, 2)
        self.assertEqual(output, "")
        self.assertIn("Operation failed", error)
        self.assertNotIn(str(self.database), error)
        self.assertEqual(before, self.view())

    def test_cli_requires_an_explicit_reason_and_revision(self):
        self.collect()
        before = self.view()
        for missing in ("--expected-revision", "--reason"):
            args = ["collection", "retire", "--database", str(self.database), "--scope", "lab-a", "--source", "source-a"]
            args += ["--reason", "Synthetic reason"] if missing == "--expected-revision" else ["--expected-revision", "1"]
            with self.subTest(missing=missing), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    main(args)
                self.assertEqual(caught.exception.code, 2)
        self.assertEqual(before, self.view())

    def test_cli_legacy_sources_and_report_do_not_invent_lifecycle_history(self):
        from sentinel import journal_v1
        journal_v1.collect(self.database, self.config, self.file(), now=NOW)
        before = self.database.read_bytes()
        code, output, error = self.cli("sources", "--scope", "lab-a")
        self.assertEqual(code, 0, error)
        listing = json.loads(output)
        self.assertFalse(listing["lifecycle_supported"])
        self.assertEqual(listing["current_sources"], [])
        self.assertEqual(listing["configuration_versions"], [])
        self.assertEqual(listing["lifecycle_events"], [])
        self.assertEqual(len(listing["sources"]), 1)
        code, _, error = self.cli("report", "--scope", "lab-a", "--output", self.root / "legacy.html")
        self.assertEqual(code, 0, error)
        self.assertIn("no lifecycle audit or configuration versions", (self.root / "legacy.html").read_text())
        self.assertEqual(before, self.database.read_bytes())

    def test_cli_upgrade_preserves_legacy_source_and_makes_lifecycle_copy(self):
        from sentinel import journal_v1
        journal_v1.collect(self.database, self.config, self.file(), now=NOW)
        source_before = self.database.read_bytes()
        destination = self.root / "upgraded.sqlite"
        with patch("socket.socket", side_effect=AssertionError("offline upgrade must not connect")):
            code, output, error = self.cli("upgrade", "--output", destination)
        self.assertEqual(code, 0, error)
        self.assertIsInstance(json.loads(output), dict)
        self.assertEqual(source_before, self.database.read_bytes())
        migrated = journal.snapshot(destination, "lab-a", now=NOW)
        self.assertEqual(migrated["database_schema_version"], 2)
        self.assertEqual(migrated["current_sources"][0]["revision"], 1)
        self.assertIsNone(migrated["lifecycle_events"][0]["recorded_at"])
        code, _, error = self.cli("retire", "--scope", "lab-a", "--source", "source-a",
                                  "--expected-revision", "1", "--reason", "Synthetic migrated retirement", database=destination)
        self.assertEqual(code, 0, error)
        self.assertEqual(journal.snapshot(destination, "lab-a", now=NOW)["health"]["sources"][0]["state"], "retired")
        self.assertEqual(source_before, self.database.read_bytes())


if __name__ == "__main__":
    unittest.main()
