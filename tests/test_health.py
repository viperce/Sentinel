"""Injected-clock collection-health contracts; all evidence is synthetic."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from sentinel.health import (
    ImportReceipt, SourceExpectation, evaluate_health, expectation_to_record,
    parse_expectation, parse_receipt, receipt_to_record,
)


NOW = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)


def expectation(scope="lab-a", source="collector-a", **changes):
    return replace(SourceExpectation(scope, source, 300, 30), **changes)


def receipt(sequence=1, **changes):
    return replace(ImportReceipt(sequence, "lab-a", "collector-a", NOW, "imported",
                                 accepted=1, latest_event_at=NOW), **changes)


def health(rows=(), *, expected=None, now=NOW):
    return evaluate_health([expected or expectation()], rows, now=now)["sources"][0]


class HealthTests(unittest.TestCase):
    def test_unseen_expected_source_is_unknown(self):
        result = health()
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["coverage"], "unknown")
        self.assertEqual(result["attempt_freshness"], "unknown")
        self.assertEqual(result["heartbeat_freshness"], "not_configured")
        self.assertIsNone(result["parser_error_rate"])
        self.assertIn("no_supported_evidence", result["issues"])

    def test_current_only_describes_offline_evidence(self):
        result = health([receipt()])
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["coverage"], "unknown")
        self.assertEqual(result["issues"], [])

    def test_exact_stale_threshold_is_inclusive(self):
        rows = [receipt(recorded_at=NOW - timedelta(seconds=300),
                        latest_event_at=NOW - timedelta(seconds=300))]
        self.assertEqual(health(rows)["state"], "current")
        result = health(rows, now=NOW + timedelta(microseconds=1))
        self.assertEqual(result["state"], "stale")
        self.assertIn("stale_event_evidence", result["issues"])
        self.assertIn("stale_successful_import", result["issues"])

    def test_recent_import_of_old_events_is_stale(self):
        result = health([receipt(latest_event_at=NOW - timedelta(days=1))])
        self.assertEqual(result["state"], "stale")
        self.assertEqual(result["data_freshness"], "stale")
        self.assertEqual(result["attempt_freshness"], "current")

    def test_empty_or_skipped_only_import_never_establishes_coverage(self):
        for skipped in (0, 8):
            with self.subTest(skipped=skipped):
                result = health([receipt(accepted=0, skipped=skipped, latest_event_at=None)])
                self.assertEqual(result["state"], "unknown")
                self.assertIsNone(result["latest_event_at"])
                self.assertIn("latest_import_has_no_supported_evidence", result["issues"])

    def test_mixed_unsupported_records_are_counted_separately(self):
        result = health([receipt(accepted=4, skipped=6)])
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["coverage"], "unknown")
        self.assertEqual(result["parsed_non_retry_counts"], {"accepted": 4, "skipped": 6, "rejected": 0})
        self.assertEqual(result["parser_error_rate"], 0)

    def test_rejected_partial_batch_cannot_supply_current_evidence(self):
        result = health([receipt(outcome="rejected", accepted=3, rejected=1,
                                 latest_event_at=None, failure_code="rejected_records")])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["parser_error_rate"], 0.25)
        self.assertEqual(result["last_failure_code"], "rejected_records")
        self.assertIn("latest_import_rejected", result["issues"])

    def test_storage_failure_cannot_supply_current_evidence(self):
        result = health([receipt(outcome="failed", accepted=4, latest_event_at=None,
                                 failure_code="storage_failure")])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["failed_attempts"], 1)
        self.assertIn("latest_import_failed", result["issues"])

    def test_current_data_with_latest_parser_failure_is_degraded(self):
        rows = [receipt(), receipt(2, outcome="rejected", accepted=0, rejected=1,
                                   latest_event_at=None, failure_code="rejected_records")]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertEqual(result["data_freshness"], "current")
        self.assertEqual(result["parser_error_rate"], 0.5)

    def test_successful_new_evidence_recovers_but_preserves_failure_history(self):
        rows = [receipt(1, outcome="failed", accepted=0, latest_event_at=None,
                        failure_code="input_unreadable"), receipt(2)]
        result = health(rows)
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["failed_attempts"], 1)
        self.assertEqual(result["last_failure_code"], "input_unreadable")

    def test_retry_does_not_refresh_old_evidence_or_count_again(self):
        old = NOW - timedelta(hours=1)
        rows = [receipt(recorded_at=old, latest_event_at=old),
                receipt(2, is_retry=True, latest_event_at=old)]
        result = health(rows)
        self.assertEqual(result["state"], "stale")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["retries"], 1)
        self.assertEqual(result["parsed_non_retry_counts"]["accepted"], 1)
        self.assertEqual(result["last_data_receipt_at"], old.isoformat())

    def test_retry_does_not_clear_latest_failure(self):
        rows = [receipt(), receipt(2, outcome="failed", accepted=0,
                                   latest_event_at=None, failure_code="input_limits"),
                receipt(3, is_retry=True)]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertIn("latest_import_failed", result["issues"])

    def test_failed_retry_is_not_hidden_by_retry_flag(self):
        rows = [receipt(), receipt(2, outcome="failed", accepted=0,
                                   latest_event_at=None, failure_code="input_limits", is_retry=True)]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertIn("latest_import_failed", result["issues"])

    def test_retry_alone_does_not_manufacture_new_source_freshness(self):
        result = health([receipt(is_retry=True)])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["parsed_non_retry_counts"]["accepted"], 0)

    def test_heartbeat_is_only_required_when_explicitly_configured(self):
        result = health([receipt()], expected=expectation(heartbeat_after_seconds=120))
        self.assertEqual(result["state"], "degraded")
        self.assertEqual(result["heartbeat_freshness"], "unknown")
        self.assertIn("missing_heartbeat", result["issues"])
        self.assertEqual(health([receipt()])["state"], "current")

    def test_heartbeat_freshness_boundary_and_retry(self):
        expected = expectation(heartbeat_after_seconds=120)
        original = receipt(heartbeat_at=NOW - timedelta(seconds=120))
        self.assertEqual(health([original], expected=expected)["heartbeat_freshness"], "current")
        retry = receipt(2, is_retry=True, heartbeat_at=NOW)
        result = health([original, retry], expected=expected, now=NOW + timedelta(seconds=1))
        self.assertEqual(result["state"], "stale")
        self.assertIn("stale_heartbeat", result["issues"])

    def test_heartbeat_without_supported_data_keeps_data_unknown(self):
        result = health([receipt(accepted=0, latest_event_at=None, heartbeat_at=NOW)],
                        expected=expectation(heartbeat_after_seconds=120))
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["heartbeat_freshness"], "current")

    def test_future_event_time_exceeds_skew_is_degraded(self):
        result = health([receipt(latest_event_at=NOW + timedelta(seconds=31))])
        self.assertEqual(result["state"], "degraded")
        self.assertIn("event_clock_ahead", result["issues"])
        self.assertIn("event_after_receipt", result["issues"])
        self.assertEqual(result["event_age_seconds"], 0)

    def test_skew_boundary_accepts_small_future_offset(self):
        result = health([receipt(latest_event_at=NOW + timedelta(seconds=30))])
        self.assertEqual(result["state"], "current")

    def test_corrected_relative_clock_recovers_and_retains_anomaly_counts(self):
        early_receipt = NOW - timedelta(seconds=60)
        first = receipt(recorded_at=early_receipt, heartbeat_at=NOW)
        second = receipt(2, heartbeat_at=NOW)
        result = health([first, second], expected=expectation(heartbeat_after_seconds=120))
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["event_receipt_skew_anomalies"], 1)
        self.assertEqual(result["heartbeat_receipt_skew_anomalies"], 1)
        self.assertNotIn("event_after_receipt", result["issues"])
        self.assertNotIn("heartbeat_after_receipt", result["issues"])

    def test_retry_cannot_clear_relative_clock_anomaly(self):
        rows = [receipt(recorded_at=NOW - timedelta(seconds=60)), receipt(2, is_retry=True)]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertIn("event_after_receipt", result["issues"])

    def test_new_receipt_with_older_event_cannot_hide_retained_future_time(self):
        rows = [receipt(latest_event_at=NOW + timedelta(seconds=60)), receipt(2)]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertIn("event_clock_ahead", result["issues"])
        self.assertNotIn("event_after_receipt", result["issues"])

    def test_injected_clock_before_receipt_is_flagged(self):
        result = health([receipt()], now=NOW - timedelta(seconds=31))
        self.assertEqual(result["state"], "degraded")
        self.assertIn("receipt_clock_ahead", result["issues"])

    def test_receipt_sequence_exposes_backwards_clock_despite_input_order(self):
        earlier = NOW - timedelta(seconds=60)
        rows = [receipt(2, recorded_at=earlier, latest_event_at=earlier), receipt(1)]
        result = health(rows)
        self.assertEqual(result["state"], "degraded")
        self.assertIn("receipt_clock_regressed", result["issues"])
        self.assertEqual(result["latest_attempt_sequence"], 2)
        self.assertEqual(result["receipt_clock_regressions"], 1)

    def test_corrected_clock_resolves_active_regression_but_keeps_history(self):
        earlier = NOW - timedelta(seconds=60)
        result = health([receipt(1), receipt(2, recorded_at=earlier, latest_event_at=earlier), receipt(3)])
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["receipt_clock_regressions"], 1)

    def test_same_named_sources_in_distinct_scopes_stay_separate(self):
        result = evaluate_health([expectation(), expectation(scope="lab-b")], [receipt()], now=NOW)
        self.assertEqual(result["states"], {"unknown": 1, "stale": 0, "degraded": 0, "current": 1})
        self.assertEqual(result["sources"][1]["attempts"], 0)

    def test_unknown_source_or_reused_sequence_is_rejected(self):
        for rows in ([receipt(source="unconfigured")], [receipt(), receipt()]):
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError):
                    health(rows)

    def test_duplicate_expectations_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_health([expectation(), expectation()], [], now=NOW)

    def test_serialization_is_strict_and_canonical_utc(self):
        offset_time = NOW.astimezone(timezone(timedelta(hours=2)))
        original = receipt(recorded_at=offset_time, latest_event_at=offset_time)
        raw = receipt_to_record(original)
        self.assertEqual(raw["recorded_at"], NOW.isoformat())
        self.assertEqual(parse_receipt(raw), receipt())
        self.assertEqual(parse_expectation(expectation_to_record(expectation())), expectation())
        for value in (dict(raw, extra="ignored?"), dict(raw, schema_version=True),
                      dict(raw, is_retry=0), dict(raw, sequence=True), dict(raw, accepted=True)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_receipt(value)

    def test_direct_dataclass_callers_cannot_skip_validation(self):
        bad_rows = [receipt(accepted=-1), receipt(sequence=0), receipt(sequence=True),
                    receipt(recorded_at=NOW.replace(tzinfo=None)), receipt(latest_event_at=None),
                    receipt(outcome="rejected", rejected=1, failure_code="rejected_records"),
                    receipt(outcome="failed", latest_event_at=None, failure_code="secret raw error"),
                    receipt(accepted=10_000, skipped=1), receipt(outcome="unknown"), receipt(outcome=[])]
        for row in bad_rows:
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    health([row])
        for item in (expectation(stale_after_seconds=True), expectation(stale_after_seconds=0),
                     expectation(allowed_clock_skew_seconds=-1), expectation(heartbeat_after_seconds=0),
                     expectation(source="bad\nsource")):
            with self.subTest(item=item):
                with self.assertRaises(ValueError):
                    health(expected=item)

    def test_bounded_iterators_stop_without_exhausting_them(self):
        with patch("sentinel.health.MAX_RECEIPTS", 1):
            with self.assertRaises(ValueError):
                health((receipt(i) for i in range(1, 4)))
        with patch("sentinel.health.MAX_SOURCES", 1):
            with self.assertRaises(ValueError):
                evaluate_health((expectation(source=f"source-{i}") for i in range(3)), [], now=NOW)

    def test_evaluation_clock_must_be_valid_and_aware(self):
        for value in ("2026-12-12T09:00:00Z", NOW.replace(tzinfo=None),
                      datetime(1969, 12, 31, tzinfo=timezone.utc)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    health(now=value)


if __name__ == "__main__":
    unittest.main()
