"""Adversarial and chronology regressions for the bounded offline core."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel.replay import (
    Event, MAX_JSON_BYTES, MAX_LINE_BYTES, analyse, canonicalize_events, event_to_record,
    load_events, main, parse_event, parse_timestamp, strict_json_loads,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic-events.jsonl"


class ReplaySecurityTests(unittest.TestCase):
    def setUp(self):
        self.events = load_events(FIXTURE)
        self.row = event_to_record(self.events[0])

    def test_public_analyse_sorts_and_deduplicates(self):
        expected = analyse(self.events)
        self.assertEqual(analyse(list(reversed(self.events)) + self.events), expected)

    def test_public_analyse_rejects_conflicting_duplicates(self):
        with self.assertRaisesRegex(ValueError, "conflicting event identifier"):
            analyse([self.events[0], replace(self.events[0], asset="other")])

    def test_public_analyse_does_not_count_duplicates_as_distinct_failures(self):
        self.assertEqual(analyse([self.events[0]] * 3 + [self.events[3]]), [])

    def test_public_analyse_validates_directly_constructed_event(self):
        for invalid in (
            replace(self.events[0], scope=""),
            replace(self.events[0], timestamp=datetime(2026, 1, 1)),
            replace(self.events[0], kind="unknown"),
            replace(self.events[0], principal="user\nspoofed log line"),
        ):
            with self.subTest(invalid=invalid.kind):
                with self.assertRaises(ValueError):
                    analyse([invalid])

    def test_iterable_limit_counts_duplicates_and_stops_consumption(self):
        consumed = []
        def endless():
            while True:
                consumed.append(1)
                yield self.events[0]
        with patch("sentinel.replay.MAX_EVENTS", 3):
            with self.assertRaisesRegex(ValueError, "event limit"):
                analyse(endless())
        self.assertEqual(len(consumed), 4)

    def test_empty_batch(self):
        self.assertEqual(analyse([]), [])

    def test_timezone_normalization_preserves_equivalence(self):
        same = parse_event(dict(self.row, timestamp="2026-01-01T10:00:00+02:00"))
        self.assertEqual(canonicalize_events([same, self.events[0]]), [self.events[0]])
        self.assertEqual(event_to_record(same)["timestamp"], "2026-01-01T08:00:00+00:00")

    def test_direct_event_timezone_is_canonicalized(self):
        local = replace(self.events[0], timestamp=datetime(2026, 1, 1, 10, tzinfo=timezone(timedelta(hours=2))))
        self.assertEqual(canonicalize_events([local]), [self.events[0]])

    def test_timestamp_profile_rejects_silent_coercions(self):
        values = (
            "20260101T080000Z", "2026-01-01 08:00:00Z", "2026-01-01t08:00:00z",
            "2026-01-01T08:00Z", "2026-01-01T08:00:00", "2026-01-01T08:00:00+0200",
            "2026-01-01T08:00:00-00:00", "2026-01-01T08:00:00+00:99",
            "2026-01-01T08:00:00+24:00", "2026-01-01T08:00:00.1234567Z",
            "2026-01-01T08:00:00,123Z", "2026-02-30T08:00:00Z",
            "2026-01-01T08:00:60Z", "2026-01-01T24:00:00Z",
            "1969-12-31T23:59:59Z", "9999-12-31T23:59:59-01:00",
        )
        for timestamp in values:
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(ValueError):
                    parse_timestamp(timestamp)

    def test_timestamp_profile_accepts_epoch_and_microseconds(self):
        self.assertEqual(parse_timestamp("1970-01-01T00:00:00Z"), datetime(1970, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(parse_timestamp("2026-01-01T08:00:00.123456Z").microsecond, 123456)

    def test_text_fields_reject_ambiguous_and_control_text(self):
        for value in (" user", "user ", " ", "user\x1b[31m", "user\x00", "user\tvalue",
                      "user\u202evalue", "user\u200bvalue", "user\u2028value", "user\ud800", "x" * 257):
            with self.subTest(codepoints=len(value)):
                with self.assertRaises(ValueError):
                    parse_event(dict(self.row, principal=value))

    def test_legitimate_unicode_is_not_lost(self):
        event = parse_event(dict(self.row, principal="DOMAIN\\André 李"))
        self.assertEqual(event_to_record(event)["principal"], "DOMAIN\\André 李")

    def test_duplicate_json_keys_rejected_at_any_depth(self):
        for payload in ('{"scope":"a","scope":"b"}', '{"extra":{"x":1,"x":2}}'):
            with self.assertRaisesRegex(ValueError, "duplicate JSON"):
                strict_json_loads(payload)

    def test_nonfinite_json_numbers_rejected_at_any_depth(self):
        for payload in ('{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}', '{"x":[1e9999]}'):
            with self.assertRaisesRegex(ValueError, "non-finite JSON"):
                strict_json_loads(payload)

    def test_finite_json_numbers_still_decode_for_adapters(self):
        self.assertEqual(strict_json_loads('{"n":3,"d":1.25,"flag":true}'), {"n": 3, "d": 1.25, "flag": True})

    def test_json_decoder_enforces_utf8_and_bound(self):
        for payload in (b'\xff', '{"a":1}'.encode("utf-16"), "x" * (MAX_LINE_BYTES + 1), '"\ud800"'):
            with self.assertRaises(ValueError):
                strict_json_loads(payload)
        with self.assertRaises(ValueError):
            strict_json_loads('"a"', max_bytes=2)
        with self.assertRaises(ValueError):
            strict_json_loads("{}", max_bytes=MAX_JSON_BYTES + 1)
        with self.assertRaises(ValueError):
            strict_json_loads("{}", max_bytes=True)

    def test_adapter_can_request_explicit_larger_json_bound(self):
        value = "x" * (MAX_LINE_BYTES + 100)
        payload = json.dumps({"raw_adapter_value": value})
        with self.assertRaises(ValueError):
            strict_json_loads(payload)
        self.assertEqual(strict_json_loads(payload, max_bytes=65536)["raw_adapter_value"], value)

    def test_json_deep_nesting_is_bounded_and_errors_are_sanitized(self):
        with self.assertRaises(ValueError) as raised:
            strict_json_loads("[" * 2000 + "]" * 2000)
        self.assertEqual(str(raised.exception), "JSON nesting exceeds depth limit")
        with self.assertRaises(ValueError) as raised:
            strict_json_loads('{"secret":"do-not-echo", MALFORMED}')
        self.assertNotIn("do-not-echo", str(raised.exception))

    def test_json_nesting_guard_ignores_delimiters_inside_strings(self):
        value = 'brackets [' * 100 + ' escaped quote " and slash \\ end'
        self.assertEqual(strict_json_loads(json.dumps({"text": value})), {"text": value})

    def test_input_error_does_not_echo_payload(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            path.write_text(json.dumps(dict(self.row, timestamp="sensitive-identity-value")))
            with self.assertRaises(ValueError) as raised:
                load_events(path)
        self.assertIn("line 1", str(raised.exception))
        self.assertNotIn("sensitive-identity-value", str(raised.exception))

    def test_blank_lines_count_toward_file_limit(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.jsonl"
            path.write_bytes(b"\n" * 4)
            with patch("sentinel.replay.MAX_EVENTS", 3):
                with self.assertRaisesRegex(ValueError, "input limits"):
                    load_events(path)

    def test_missing_file_cli_message_omits_path(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sensitive-name.jsonl"
            stderr = io.StringIO()
            with patch("sys.argv", ["replay", str(path)]), patch("sys.stderr", stderr):
                self.assertEqual(main(), 2)
            self.assertNotIn("sensitive-name", stderr.getvalue())
            self.assertIn("cannot read fixture", stderr.getvalue())

    def test_window_includes_exact_boundary(self):
        success = replace(self.events[3], timestamp=self.events[0].timestamp + timedelta(minutes=10))
        self.assertEqual(len(analyse(self.events[:3] + [success])), 1)

    def test_window_excludes_microsecond_past_boundary(self):
        success = replace(self.events[3], timestamp=self.events[0].timestamp + timedelta(minutes=10, microseconds=1))
        self.assertEqual(analyse(self.events[:3] + [success]), [])

    def test_simultaneous_failures_wait_for_later_success(self):
        t = self.events[0].timestamp
        simultaneous = [replace(event, timestamp=t) for event in self.events[:4]]
        self.assertEqual(analyse(simultaneous), [])
        later = replace(self.events[3], event_id="later-success", timestamp=t + timedelta(seconds=1))
        findings = analyse(simultaneous + [later])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["evidence_refs"][-1]["event_id"], "later-success")
        self.assertEqual(analyse(list(reversed(simultaneous + [later]))), findings)

    def test_intervening_success_resets_failed_sequence(self):
        early_success = replace(self.events[3], event_id="early-success", timestamp=self.events[1].timestamp + timedelta(seconds=1))
        self.assertEqual(analyse(self.events[:4] + [early_success]), [])

    def test_finding_identity_is_deterministic_and_versioned(self):
        findings = analyse(self.events)
        self.assertEqual(findings, analyse(list(reversed(self.events))))
        for finding in findings:
            self.assertRegex(finding["finding_id"], r"^sha256:[a-f0-9]{64}$")
            self.assertEqual(finding["rule_version"], "0.0.3")
        self.assertNotEqual(findings[0]["finding_id"], findings[1]["finding_id"])

    def test_finding_identity_changes_if_evidence_content_changes(self):
        first = analyse(self.events[:4])[0]
        altered = [replace(event, principal="different-canonical-principal") for event in self.events[:4]]
        second = analyse(altered)[0]
        self.assertNotEqual(first["finding_id"], second["finding_id"])

    def test_cross_source_provenance_is_preserved_without_guessing(self):
        # Distinct source observations remain distinct until an adapter provides
        # trustworthy equivalence. The core must not merge matching display data.
        duplicated = replace(self.events[0], source="another-source")
        records = canonicalize_events([duplicated, self.events[0]])
        self.assertEqual(len(records), 2)
        self.assertEqual({record.source for record in records}, {"another-source", "synthetic-auth"})


if __name__ == "__main__":
    unittest.main()
