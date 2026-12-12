"""Pure source-lifecycle invariants and health barriers with synthetic clocks."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

from sentinel.adapters import canonical_json
from sentinel.collection import config_summary, parse_config
from sentinel.health import ImportReceipt
from sentinel.lifecycle import (MIGRATION_REASON, ConfigurationVersion, ContextualReceipt,
                                context_to_record, evaluate_lifecycle_health, event_to_record,
                                parse_context, parse_event, replay_lifecycle, state_to_record, transition)
from collection_support import collection_configuration


NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


def summary(source="source-a", scope="lab-a", threshold=900, generation="fixture-generation-1"):
    raw = collection_configuration(source=source, scope=scope)
    raw["collection"]["stale_after_seconds"] = threshold
    raw["agents"]["001"]["origin"]["generation"] = generation
    return config_summary(parse_config(raw))


def operation(history=(), action="register", *, source="source-a", scope="lab-a", barrier=0,
              at=NOW, configuration=None, expected_revision=None, **changes):
    state = replay_lifecycle(history).get((scope, source))
    revision = (0 if state is None else state.revision) if expected_revision is None else expected_revision
    if configuration is None and action == "register":
        configuration = summary(source, scope)
    options = {"scope": scope, "source": source, "action": action, "expected_revision": revision,
               "after_attempt": barrier, "at": at, "actor": "synthetic-operator", "reason": "Synthetic lifecycle experiment",
               "configuration_summary": configuration}
    options.update(changes)
    return transition(history, **options)


def receipt(sequence=1, *, version=1, revision=1, source="source-a", scope="lab-a", **changes):
    fields = {"sequence": sequence, "scope": scope, "source": source, "recorded_at": NOW,
              "outcome": "imported", "accepted": 1, "latest_event_at": NOW}
    fields.update(changes)
    return ContextualReceipt(ImportReceipt(**fields), version, revision)


def row(history, receipts=(), *, now=NOW):
    return evaluate_lifecycle_health(history, receipts, now=now)["sources"][0]


class LifecycleTests(unittest.TestCase):
    def test_registration_creates_version_one_with_no_fabricated_evidence(self):
        event = operation()
        state = replay_lifecycle([event])["lab-a", "source-a"]
        self.assertTrue(state.active)
        self.assertEqual((state.revision, state.configuration_version, state.activation_revision), (1, 1, 1))
        self.assertEqual(len(state.versions), 1)
        self.assertEqual(state_to_record(state)["registration_recorded_at"], NOW.isoformat())
        health = row([event])
        self.assertEqual(health["state"], "unknown")
        self.assertEqual(health["coverage"], "unknown")
        self.assertIn("awaiting_current_period_evidence", health["issues"])

    def test_reconfiguration_versions_preserve_all_earlier_summaries(self):
        first = operation()
        old = event_to_record(first)
        second = operation([first], "reconfigure", barrier=1, configuration=summary(threshold=1200))
        state = replay_lifecycle([first, second])["lab-a", "source-a"]
        self.assertEqual((state.revision, state.configuration_version, state.activation_after_attempt), (2, 2, 1))
        self.assertEqual(json.loads(state.versions[0].summary_json), old["configuration_summary"])
        self.assertEqual(json.loads(state.versions[1].summary_json)["expectation"]["stale_after_seconds"], 1200)
        self.assertEqual(event_to_record(first), old)

    def test_rollback_to_old_configuration_is_a_new_version(self):
        first = operation()
        second = operation([first], "reconfigure", configuration=summary(threshold=1200))
        third = operation([first, second], "reconfigure", configuration=summary())
        state = replay_lifecycle([first, second, third])["lab-a", "source-a"]
        self.assertEqual(state.configuration_version, 3)
        self.assertEqual(state.versions[0].summary_json, state.versions[2].summary_json)
        self.assertEqual([v.version for v in state.versions], [1, 2, 3])

    def test_same_current_configuration_is_not_a_new_version(self):
        first = operation()
        with self.assertRaises(ValueError):
            operation([first], "reconfigure", configuration=summary())

    def test_reused_fingerprint_cannot_change_old_configuration_content(self):
        first = operation()
        second = operation([first], "reconfigure", configuration=summary(threshold=1200))
        changed_old = summary()
        changed_old["expectation"]["stale_after_seconds"] = 1800
        with self.assertRaises(ValueError):
            operation([first, second], "reconfigure", configuration=changed_old)

    def test_retirement_preserves_configuration_and_activation_boundary(self):
        first = operation()
        retired = operation([first], "retire", barrier=1, at=NOW + timedelta(minutes=1))
        state = replay_lifecycle([first, retired])["lab-a", "source-a"]
        self.assertFalse(state.active)
        self.assertEqual(state.configuration_version, 1)
        self.assertEqual(state.activation_revision, 1)
        self.assertEqual(len(state.versions), 1)
        self.assertEqual(state.revision, 2)

    def test_reactivation_renews_obligation_without_creating_config(self):
        first = operation()
        retired = operation([first], "retire", barrier=1)
        active = operation([first, retired], "reactivate", barrier=2)
        state = replay_lifecycle([first, retired, active])["lab-a", "source-a"]
        self.assertTrue(state.active)
        self.assertEqual(state.configuration_version, 1)
        self.assertEqual((state.activation_revision, state.activation_after_attempt), (3, 2))

    def test_invalid_status_transitions_are_rejected(self):
        first = operation()
        retired = operation([first], "retire")
        for history, action, config in (([], "retire", None), ([first], "register", summary()),
                                       ([first], "reactivate", None), ([first, retired], "retire", None),
                                       ([first, retired], "reconfigure", summary(threshold=1000))):
            with self.subTest(action=action, size=len(history)):
                with self.assertRaises(ValueError):
                    operation(history, action, configuration=config)

    def test_compare_and_swap_prevents_stale_state_decisions(self):
        first = operation()
        for value in (0, 2, True, -1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    operation([first], "retire", expected_revision=value)

    def test_source_revisions_are_independent_of_scope_operation_sequence(self):
        first = operation()
        other = operation([first], source="source-b")
        retired = operation([first, other], "retire")
        state = replay_lifecycle([first, other, retired])
        self.assertEqual((retired.sequence, retired.revision), (3, 2))
        self.assertEqual(state["lab-a", "source-b"].revision, 1)
        self.assertEqual(state_to_record(state["lab-a", "source-a"])["lifecycle_state"], "retired")

    def test_clock_order_is_not_journal_order(self):
        first = operation(at=NOW + timedelta(minutes=10))
        second = operation([first], "reconfigure", at=NOW, configuration=summary(threshold=1000))
        self.assertEqual(replay_lifecycle([first, second])["lab-a", "source-a"].configuration_version, 2)
        health = row([first, second])
        self.assertIn("lifecycle_clock_regressed", health["issues"])
        self.assertIn("lifecycle_clock_ahead", health["issues"])

    def test_sequence_gaps_duplicates_reverse_barriers_or_mixed_scope_fail(self):
        first = operation()
        second = operation([first], "retire", barrier=2)
        invalid = ([replace(first, sequence=2)], [first, first],
                   [replace(first, after_attempt=3), second],
                   [first, replace(second, scope="lab-b")], [first, replace(second, revision=3)])
        for events in invalid:
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    replay_lifecycle(events)
        with self.assertRaises(ValueError):
            replay_lifecycle([first, second], attempt_count=1)

    def test_migration_registration_has_explicitly_unknown_time(self):
        first = operation(at=None, actor="migration", reason=MIGRATION_REASON, provenance="migration")
        state = state_to_record(replay_lifecycle([first])["lab-a", "source-a"])
        self.assertIsNone(state["registration_recorded_at"])
        self.assertEqual(state["registration_provenance"], "migration")
        self.assertIsNone(event_to_record(first)["recorded_at"])
        self.assertEqual(row([first], [receipt()])["state"], "current")

    def test_migration_metadata_cannot_invent_or_replace_registration(self):
        for changes in ({"at": NOW}, {"actor": "operator"}, {"reason": "arbitrary"}, {"barrier": 1}):
            values = {"at": None, "actor": "migration", "reason": MIGRATION_REASON, "provenance": "migration"}
            values.update(changes)
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    operation(**values)
        with self.assertRaises(ValueError):
            operation(at=None)

    def test_configuration_scope_source_and_fingerprint_are_bound(self):
        for config in (summary(scope="lab-b"), summary(source="source-b")):
            with self.assertRaises(ValueError):
                operation(configuration=config)
        raw = event_to_record(operation())
        raw["configuration_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            parse_event(raw)

    def test_local_metadata_rejects_unsafe_or_excessive_text(self):
        for actor in ("", " padded", "bidi\u202e", "a" * 129, 4):
            with self.subTest(actor=actor):
                with self.assertRaises(ValueError):
                    operation(actor=actor)
        for reason in ("\n", "terminal\x1b", "r" * 513, None):
            with self.assertRaises(ValueError):
                operation(reason=reason)

    def test_serialized_events_and_contexts_are_strict_and_canonical(self):
        original = operation(at=NOW.astimezone(timezone(timedelta(hours=2))))
        wire = event_to_record(original)
        self.assertEqual(wire["recorded_at"], NOW.isoformat())
        self.assertEqual(parse_event(wire).recorded_at, NOW)
        for field, value in (("schema_version", True), ("sequence", True), ("after_attempt", -1),
                             ("revision", 0), ("action", []), ("provenance", {}), ("configuration_version", True)):
            with self.subTest(field=field):
                raw = dict(wire, **{field: value})
                with self.assertRaises(ValueError):
                    parse_event(raw)
        with self.assertRaises(ValueError):
            parse_event(dict(wire, extra="ignored?"))
        context = receipt()
        self.assertEqual(parse_context(context_to_record(context)), context)
        for field in ("configuration_version", "lifecycle_revision"):
            with self.assertRaises(ValueError):
                parse_context(dict(context_to_record(context), **{field: True}))

    def test_direct_objects_cannot_spoof_validated_events_or_states(self):
        event = operation()
        for invalid in (replace(event, revision=True), replace(event, actor=[]),
                        replace(event, recorded_at=NOW.replace(tzinfo=None)),
                        replace(event, configuration_json=event.configuration_json + " ")):
            with self.assertRaises(ValueError):
                event_to_record(invalid)
        state = replay_lifecycle([event])["lab-a", "source-a"]
        for invalid in (replace(state, active=1), replace(state, revision=True),
                        replace(state, configuration_version=2), replace(state, operations=[]),
                        replace(state, versions=(replace(state.versions[0], version=True),))):
            with self.assertRaises(ValueError):
                state_to_record(invalid)
        with self.assertRaises(FrozenInstanceError):
            event.revision = 4

    def test_resource_bounds_fail_before_consuming_unbounded_input(self):
        first = operation()
        second = operation([first], "retire")
        consumed = []
        def stream():
            for event in (first, second, first):
                consumed.append(event)
                yield event
        with patch("sentinel.lifecycle.MAX_OPERATIONS", 1):
            with self.assertRaises(ValueError):
                replay_lifecycle(stream())
        self.assertEqual(len(consumed), 2)
        with patch("sentinel.lifecycle.MAX_SOURCES", 1):
            with self.assertRaises(ValueError):
                operation([first], source="source-b")
        with patch("sentinel.lifecycle.MAX_CONFIGURATIONS", 1):
            with self.assertRaises(ValueError):
                operation([first], "reconfigure", configuration=summary(threshold=1200))
        with patch("sentinel.lifecycle.MAX_VERSIONS_PER_SOURCE", 1):
            with self.assertRaises(ValueError):
                operation([first], "reconfigure", configuration=summary(threshold=1200))

    def test_changed_policy_cannot_relabel_old_evidence_as_current(self):
        first = operation(configuration=summary(threshold=60))
        second = operation([first], "reconfigure", barrier=1, at=NOW + timedelta(minutes=5), configuration=summary(threshold=3600))
        result = row([first, second], [receipt()], now=NOW + timedelta(minutes=5))
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["latest_event_at"])
        self.assertEqual(result["historical_health"]["state"], "current")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["current_period_receipts"], 0)

    def test_reimport_under_new_config_cannot_create_freshness(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=1, configuration=summary(threshold=1200))
        result = row([first, second], [receipt(), receipt(2, version=2, revision=2, is_retry=True)])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["retries"], 1)
        self.assertEqual(result["current_period_receipts"], 1)

    def test_new_original_under_current_config_can_establish_freshness(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=1, configuration=summary(threshold=1200))
        result = row([first, second], [receipt(), receipt(2, version=2, revision=2)])
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["configuration_version"], 2)
        self.assertEqual(result["attempts"], 2)

    def test_retired_source_leaves_active_counts_but_keeps_failure_and_health(self):
        first = operation()
        retired = operation([first], "retire", barrier=2)
        failed = receipt(2, outcome="failed", accepted=0, latest_event_at=None, failure_code="input_unreadable")
        result = evaluate_lifecycle_health([first, retired], [receipt(), failed], now=NOW)
        self.assertEqual(result["active_source_count"], 0)
        self.assertEqual(result["retired_source_count"], 1)
        self.assertEqual(sum(result["states"].values()), 0)
        self.assertEqual(result["sources"][0]["state"], "retired")
        self.assertEqual(result["sources"][0]["retained_state"], "degraded")
        self.assertEqual(result["sources"][0]["failed_attempts"], 1)
        self.assertEqual(result["sources"][0]["last_failure_code"], "input_unreadable")

    def test_reactivation_and_retry_cannot_clear_an_unresolved_failure(self):
        first = operation()
        retired = operation([first], "retire", barrier=2)
        active = operation([first, retired], "reactivate", barrier=2)
        failed = receipt(2, outcome="failed", accepted=0, latest_event_at=None, failure_code="input_limits")
        rows = [receipt(), failed, receipt(3, revision=3, is_retry=True)]
        result = row([first, retired, active], rows)
        self.assertEqual(result["state"], "unknown")
        self.assertIn("unresolved_import_failure", result["issues"])
        self.assertEqual(result["unresolved_failure_sequence"], 2)
        result = row([first, retired, active], rows + [receipt(4, revision=3)])
        self.assertEqual(result["state"], "current")
        self.assertIsNone(result["unresolved_failure_sequence"])
        self.assertEqual(result["failed_attempts"], 1)

    def test_reconfiguration_cannot_clear_failure_and_empty_import_cannot_recover(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=2, configuration=summary(threshold=1200))
        failed = receipt(2, outcome="rejected", accepted=0, rejected=1, latest_event_at=None, failure_code="rejected_records")
        rows = [receipt(), failed, receipt(3, version=2, revision=2, accepted=0, skipped=1, latest_event_at=None)]
        result = row([first, second], rows)
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["unresolved_failure_sequence"], 2)
        self.assertEqual(result["rejected_attempts"], 1)

    def test_previously_recovered_failure_is_not_reactivated_by_config_change(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=3, configuration=summary(threshold=1200))
        failed = receipt(2, outcome="failed", accepted=0, latest_event_at=None, failure_code="input_limits")
        result = row([first, second], [receipt(), failed, receipt(3)])
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["unresolved_failure_sequence"])
        self.assertNotIn("unresolved_import_failure", result["issues"])
        self.assertEqual(result["failed_attempts"], 1)

    def test_clock_ties_and_rollback_do_not_change_applicable_configuration(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=1, at=NOW - timedelta(minutes=1), configuration=summary(threshold=1200))
        result = row([first, second], [receipt(), receipt(2, version=2, revision=2)])
        self.assertEqual(result["configuration_version"], 2)
        self.assertEqual(result["current_period_receipts"], 1)
        self.assertIn("lifecycle_clock_regressed", result["issues"])
        with self.assertRaises(ValueError):
            row([first, second], [receipt(version=2, revision=2)])

    def test_multiple_operations_at_same_barrier_use_last_committed_revision(self):
        first = operation()
        retired = operation([first], "retire")
        active = operation([first, retired], "reactivate")
        self.assertEqual(row([first, retired, active], [receipt(revision=3)])["state"], "current")
        with self.assertRaises(ValueError):
            row([first, retired, active], [receipt(revision=1)])

    def test_receipts_cannot_reference_missing_old_future_or_retired_state(self):
        first = operation()
        retired = operation([first], "retire", barrier=1)
        for events, rows in (([], [receipt()]), ([first], [receipt(source="source-b")]),
                             ([first], [receipt(version=2)]), ([first], [receipt(revision=2)]),
                             ([first], [receipt(2)]), ([first, retired], [receipt(), receipt(2, revision=2)])):
            with self.subTest(events=len(events), rows=rows):
                with self.assertRaises(ValueError):
                    evaluate_lifecycle_health(events, rows, now=NOW)
        with self.assertRaises(ValueError):
            row([first, operation([first], "retire", barrier=2)], [receipt()])

    def test_future_event_watermark_cannot_be_hidden_by_reconfigure(self):
        first = operation()
        second = operation([first], "reconfigure", barrier=1, configuration=summary(threshold=1200))
        result = row([first, second], [receipt(latest_event_at=NOW + timedelta(hours=1)), receipt(2, version=2, revision=2)])
        self.assertEqual(result["state"], "degraded")
        self.assertIn("event_clock_ahead", result["issues"])

    def test_retirement_does_not_turn_stale_evidence_current(self):
        first = operation()
        retired = operation([first], "retire", barrier=1)
        result = row([first, retired], [receipt()], now=NOW + timedelta(hours=1))
        self.assertEqual(result["state"], "retired")
        self.assertEqual(result["retained_state"], "stale")
        self.assertEqual(result["historical_health"]["state"], "stale")

    def test_empty_scope_and_direct_context_bounds_remain_explicit(self):
        result = evaluate_lifecycle_health([], [], now=NOW)
        self.assertEqual(result["source_count"], 0)
        self.assertEqual(result["coverage"], "unknown")
        with self.assertRaises(ValueError):
            context_to_record(replace(receipt(), lifecycle_revision=True))
        first = operation()
        with patch("sentinel.lifecycle.MAX_RECEIPTS", 1):
            with self.assertRaises(ValueError):
                row([first], [receipt(), receipt(2)])


if __name__ == "__main__":
    unittest.main()
