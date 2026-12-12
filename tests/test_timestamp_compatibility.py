"""Independent collection-only Windows timestamp compatibility regressions.

All inputs are synthetic. Literal old IDs were observed at the reviewed 0.0.5
checkpoint fac2928ed9e4c1b55daa936e586a3c856124a48d before this change.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sentinel import adapters, journal
from sentinel.collection import CollectionInputError, _envelope_record, load_batch, parse_config
from sentinel.envelope import observation_key, project_events
from collection_support import collection_configuration, jsonl
from support import event_row, windows_record


NOW = datetime(2026, 1, 1, 8, 4, tzinfo=timezone.utc)
SEVEN = "2026-01-01T08:00:00.1234567Z"
EIGHT = "2026-01-01T08:00:00.12345670Z"
NINE = "2026-01-01T08:00:00.123456700Z"


class TimestampCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = parse_config(collection_configuration())
        self.database = self.root / "collection.sqlite"
        self.number = 0

    def input(self, rows=None, *, data=None):
        self.number += 1
        path = self.root / f"input-{self.number}.jsonl"
        path.write_bytes(jsonl(rows) if data is None else data)
        return path

    def batch(self, rows=None, *, config=None, data=None):
        return load_batch(self.input(rows, data=data), config or self.config)

    def one(self, stamp, *, config=None):
        batch = self.batch([windows_record(timestamp=stamp)], config=config)
        self.assertEqual((batch.counts["accepted"], batch.counts["rejected"]), (1, 0))
        return batch.envelopes[0]

    def collect(self, rows, *, config=None, now=NOW):
        return journal.collect(self.database, config or self.config, self.input(rows), now=now)

    def view(self, *, now=NOW):
        return journal.snapshot(self.database, "lab-a", now=now)

    def test_existing_literal_event_and_batch_fingerprints_do_not_change(self):
        baseline = (
            ("2026-01-01T08:00:00Z", "ac22bab8146253c28bb59823cbc60ae407e8070df36fbbe59634676fdc0755e1",
             "ea97c0d6707a9344a40bc539ff2bce32cc21cc3eb13f22f6d163938d9eedced7", 0),
            ("2026-01-01T08:00:00.0000000Z", "ac22bab8146253c28bb59823cbc60ae407e8070df36fbbe59634676fdc0755e1",
             "77be4bafe3aad86712918eb6ea5725887751d26274f5b9ffb67be3bc9908e53f", 0),
            (SEVEN, "351b7ad2837fa86a7b50b6aa99c2f382bf3689a94f84a8f8c2c4e2ea6ef1a5cd",
             "aa6673970d7e7ba3308d8424356066d4e13af01f01e1f338f4c97836e70f4286", 7),
            ("2026-01-01T08:00:00.9999999Z", "4a889590b8d9b4d23d64aee9ee7df03318706d71b6753e60e3b150d39a007e8c",
             "86a9c639d8ccd46bf510388260d3ca7a7cc874a48ca315a7fcb7826634911d40", 9),
        )
        for stamp, event_id, batch_id, tick in baseline:
            with self.subTest(stamp=stamp):
                batch = self.batch([windows_record(timestamp=stamp)])
                self.assertEqual(batch.batch_id, batch_id)
                self.assertEqual(batch.envelopes[0].event.event_id, "win:" + event_id)
                self.assertEqual(batch.envelopes[0].submicrosecond_tick, tick)

    def test_each_existing_fraction_width_retains_legacy_event_identity(self):
        for fraction in ("", ".1", ".12", ".123", ".1234", ".12345", ".123456", ".1234567"):
            with self.subTest(fraction=fraction):
                raw = windows_record(timestamp="2026-01-01T08:00:00" + fraction + "Z")
                legacy, reduced = adapters.normalize_wazuh(raw, self.config.legacy)
                batch = self.batch([raw])
                self.assertEqual(batch.envelopes[0].event, legacy)
                self.assertEqual(batch.counts["timestamp_precision_reductions"], int(reduced))

    def test_equivalent_eight_and_nine_digit_spellings_preserve_event_and_projection(self):
        original = self.one(SEVEN)
        for stamp in (EIGHT, NINE):
            with self.subTest(stamp=stamp):
                envelope = self.one(stamp)
                self.assertEqual(envelope.event, original.event)
                self.assertEqual(envelope.submicrosecond_tick, 7)
                self.assertEqual(observation_key(envelope), observation_key(original))
                self.assertEqual(project_events([envelope]), project_events([original]))

    def test_offsets_and_zero_fraction_variants_preserve_instants(self):
        groups = (
            (7, (SEVEN, EIGHT, NINE, "2026-01-01T10:00:00.123456700+02:00",
                 "2026-01-01T03:00:00.12345670-05:00", "2026-01-01T08:00:00.123456700+00:00")),
            (0, ("2026-01-01T08:00:00Z", "2026-01-01T08:00:00.0000000Z",
                 "2026-01-01T08:00:00.00000000Z", "2026-01-01T08:00:00.000000000Z")),
            (0, ("2026-01-01T08:00:00.1Z", "2026-01-01T08:00:00.1000000Z",
                 "2026-01-01T08:00:00.10000000Z", "2026-01-01T08:00:00.100000000Z")),
        )
        for tick, stamps in groups:
            expected = self.one(stamps[0])
            for stamp in stamps[1:]:
                with self.subTest(stamp=stamp):
                    actual = self.one(stamp)
                    self.assertEqual(actual.event, expected.event)
                    self.assertEqual(actual.submicrosecond_tick, tick)

    def test_smallest_and_largest_ticks_are_preserved_without_rounding(self):
        for fraction, microsecond, tick in (("000000100", 0, 1), ("999999900", 999999, 9)):
            with self.subTest(fraction=fraction):
                envelope = self.one("2026-01-01T08:00:00." + fraction + "Z")
                self.assertEqual(envelope.event.timestamp.second, 0)
                self.assertEqual(envelope.event.timestamp.microsecond, microsecond)
                self.assertEqual(envelope.submicrosecond_tick, tick)

    def test_equivalent_spellings_are_deliveries_of_one_original(self):
        rows = [windows_record(timestamp=stamp) for stamp in (SEVEN, EIGHT, NINE)]
        for index, row in enumerate(rows):
            row["id"] = f"distinct-synthetic-wrapper-{index}"
            row["rule"]["id"] = f"distinct-synthetic-rule-{index}"
        batch = self.batch(rows)
        self.assertEqual((batch.counts["accepted"], batch.counts["unique"], batch.counts["duplicates"]), (3, 1, 2))
        self.assertEqual(batch.counts["timestamp_precision_reductions"], 3)
        self.assertEqual(len(batch.envelopes), 3)
        self.assertEqual(len({envelope.event.event_id for envelope in batch.envelopes}), 1)
        self.assertEqual(len({envelope.raw_reference.raw_sha256 for envelope in batch.envelopes}), 3)

    def test_raw_input_and_line_hashes_keep_original_padded_bytes(self):
        first = jsonl([windows_record(timestamp=SEVEN)])
        padded = b"  " + jsonl([windows_record(timestamp=NINE)]).rstrip(b"\n") + b"\r\n"
        data = b"\n" + first + padded
        batch = self.batch(data=data)
        self.assertEqual(batch.input_sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual([e.raw_reference.line for e in batch.envelopes], [2, 3])
        for envelope, raw in zip(batch.envelopes, (first, padded)):
            self.assertEqual(envelope.raw_reference.raw_sha256, hashlib.sha256(raw).hexdigest())
            self.assertEqual(envelope.raw_reference.input_sha256, hashlib.sha256(data).hexdigest())
        self.assertNotEqual(batch.envelopes[0].raw_reference.raw_sha256, batch.envelopes[1].raw_reference.raw_sha256)
        self.assertEqual(batch.envelopes[0].event, batch.envelopes[1].event)

    def test_internal_normalization_does_not_mutate_supplied_record(self):
        for stamp in (SEVEN, EIGHT, NINE):
            with self.subTest(stamp=stamp):
                row = windows_record(timestamp=stamp)
                row["unrelated"] = {"nested": ["synthetic", {"value": 1}]}
                before = deepcopy(row)
                record, binding, reduced = _envelope_record(row, self.config, 1, "a" * 64)
                self.assertEqual(row, before)
                self.assertEqual(record["submicrosecond_tick"], 7)
                self.assertEqual(binding, self.config.origins["001"])
                self.assertTrue(reduced)

    def test_nonzero_finer_precision_is_rejected_without_rounding(self):
        for fraction in ("12345671", "123456701", "123456710", "000000001", "000000010", "999999999"):
            with self.subTest(fraction=fraction):
                batch = self.batch([windows_record(timestamp="2026-01-01T08:00:00." + fraction + "Z")])
                self.assertEqual((batch.counts["accepted"], batch.counts["rejected"]), (0, 1))
                self.assertEqual(batch.envelopes, ())
                self.assertEqual(dict(batch.rejections[0]), {"line": 1, "reason": "invalid_or_unmapped_record"})

    def test_ten_or_more_fraction_digits_are_not_trimmed_even_when_zero(self):
        for fraction in ("1234567000", "0000000000", "1234567" + "0" * 25, "0" * 260):
            with self.subTest(length=len(fraction)):
                batch = self.batch([windows_record(timestamp="2026-01-01T08:00:00." + fraction + "Z")])
                self.assertEqual(batch.counts["rejected"], 1)
                self.assertEqual(batch.envelopes, ())

    def test_nonascii_fraction_digits_are_rejected(self):
        for fraction in ("1234567٠", "12345670０", "１２３４５６７００", "١٢٣٤٥٦٧٠٠"):
            with self.subTest(fraction=fraction):
                batch = self.batch([windows_record(timestamp="2026-01-01T08:00:00." + fraction + "Z")])
                self.assertEqual(batch.counts["rejected"], 1)
                self.assertEqual(batch.envelopes, ())

    def test_malformed_padded_source_times_are_rejected(self):
        stamps = ("2026-02-29T08:00:00.123456700Z", "2026-13-01T08:00:00.123456700Z",
                  "2026-01-01T24:00:00.123456700Z", "2026-01-01T08:00:60.123456700Z",
                  "2026-01-01T08:00:00.123456700+25:00", "2026-01-01T08:00:00.123456700+02:60",
                  "2026-01-01T08:00:00.123456700-00:00", "1969-12-31T23:59:59.123456700Z",
                  "2026-01-01T08:00:00.123456700+0200",
                  "2026-01-01T08:00:00,123456700Z", "2026-01-01 08:00:00.123456700Z",
                  "2026-01-01T08:00:00.123456700", NINE + "\n", " " + NINE, NINE + "\u200b",
                  None, 123456700, [], {})
        for stamp in stamps:
            with self.subTest(stamp=stamp):
                batch = self.batch([windows_record(timestamp=stamp)])
                self.assertEqual(batch.counts["rejected"], 1)
                self.assertEqual(batch.envelopes, ())

    def test_upstream_receipt_timestamp_profile_is_not_broadened(self):
        for receipt in (SEVEN, EIGHT, NINE):
            with self.subTest(receipt=receipt):
                row = windows_record(timestamp=NINE)
                row["timestamp"] = receipt
                batch = self.batch([row])
                self.assertEqual(batch.counts["rejected"], 1)
        row = windows_record(timestamp=NINE)
        row["timestamp"] = "2026-01-01T10:00:10.123456+0200"
        envelope = self.batch([row]).envelopes[0]
        self.assertEqual(envelope.received_at.isoformat(), "2026-01-01T08:00:10.123456+00:00")

    def test_normalized_v2_event_timestamp_profile_is_not_broadened(self):
        config = parse_config(collection_configuration(adapter="normalized-v2"))
        for stamp in (SEVEN, EIGHT, NINE):
            with self.subTest(stamp=stamp):
                batch = self.batch([event_row(timestamp=stamp)], config=config)
                self.assertEqual(batch.counts["rejected"], 1)
                self.assertEqual(batch.envelopes, ())

    def test_legacy_adapter_rejects_padded_source_times(self):
        for stamp in (EIGHT, NINE):
            with self.subTest(stamp=stamp):
                row = windows_record(timestamp=stamp)
                with self.assertRaises(ValueError):
                    adapters.normalize_wazuh(row, self.config.legacy)
                batch = adapters.load_batch(self.input([row]), self.config.legacy)
                self.assertEqual((batch.counts["accepted"], batch.counts["rejected"]), (0, 1))
                self.assertEqual(batch.events, ())

    def test_unsupported_records_keep_skip_before_time_validation_behavior(self):
        rows = [windows_record(event_type="4688", timestamp=stamp) for stamp in (NINE, "invalid", None)]
        rows.extend(({"data": {}, "timestamp": NINE}, {"data": {}, "systemTime": NINE}))
        batch = self.batch(rows)
        self.assertEqual((batch.counts["accepted"], batch.counts["rejected"], batch.counts["skipped"]), (0, 0, 5))
        self.assertEqual(dict(batch.skipped), {"unsupported_windows_event": 3, "not_windows": 2})

    def test_padded_time_does_not_bypass_configured_identity_checks(self):
        rows = []
        for field, value in (("providerName", "synthetic-wrong-provider"), ("channel", "Application"),
                             ("computer", "OTHER.example.invalid")):
            row = windows_record(timestamp=NINE)
            row["data"]["win"]["system"][field] = value
            rows.append(row)
        row = windows_record(timestamp=NINE)
        row["manager"]["name"] = "wrong-manager"
        rows.append(row)
        row = windows_record(timestamp=NINE)
        row["agent"]["id"] = "999"
        rows.append(row)
        row = windows_record(timestamp=NINE)
        row["data"]["win"]["eventdata"]["targetUserName"] = "unmapped-synthetic"
        rows.append(row)
        batch = self.batch(rows)
        self.assertEqual(batch.counts["rejected"], len(rows))
        self.assertEqual(batch.envelopes, ())

    def test_seventh_tick_disagreement_still_conflicts_within_one_file(self):
        with self.assertRaises(CollectionInputError) as caught:
            self.batch([windows_record(timestamp=NINE),
                        windows_record(timestamp="2026-01-01T08:00:00.123456800Z")])
        self.assertEqual(caught.exception.code, "event_conflict")

    def test_forwarders_share_padded_original_without_sharing_collector_ids(self):
        first = self.one(SEVEN)
        raw = collection_configuration(source="source-b")
        raw["agents"]["007"] = raw["agents"].pop("001")
        config = parse_config(raw)
        record = windows_record(timestamp=NINE)
        record["agent"]["id"] = "007"
        second = self.batch([record], config=config).envelopes[0]
        self.assertNotEqual(first.event.source, second.event.source)
        self.assertNotEqual(first.event.event_id, second.event.event_id)
        self.assertEqual(observation_key(first), observation_key(second))
        self.assertEqual(len(project_events([first, second])), 1)

    def test_padded_retries_do_not_refresh_source_or_hide_failed_attempt(self):
        self.collect([windows_record(timestamp=SEVEN)])
        initial = self.view()
        journal.record_attempt(self.database, self.config, now=NOW + timedelta(seconds=1),
                               failure_code="input_unreadable")
        result = self.collect([windows_record(timestamp=NINE)], now=NOW + timedelta(seconds=2))
        view = self.view(now=NOW + timedelta(seconds=2))
        self.assertTrue(result["is_retry"])
        self.assertEqual(result["new_observations"], 0)
        self.assertEqual(result["new_source_observations"], 0)
        self.assertEqual(result["envelopes_added"], 1)
        self.assertEqual(initial["events"], view["events"])
        self.assertEqual(initial["evaluation_id"], view["evaluation_id"])
        health = view["health"]["sources"][0]
        self.assertEqual(health["unresolved_failure_sequence"], 2)
        self.assertEqual(health["last_data_receipt_at"], NOW.isoformat())
        self.assertEqual(health["state"], "degraded")

    def test_seventh_tick_conflict_keeps_old_evidence_and_records_failure(self):
        self.collect([windows_record(timestamp=SEVEN)])
        before = self.view()
        result = self.collect([windows_record(timestamp="2026-01-01T08:00:00.123456800Z")])
        after = self.view()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "event_conflict")
        for key in ("events", "envelopes", "findings", "evaluation_id"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(len(after["attempts"]), 2)

    def test_padded_duplicates_do_not_manufacture_an_authentication_sequence(self):
        rows = [windows_record(timestamp=stamp) for stamp in (SEVEN, EIGHT, NINE)]
        rows.append(windows_record("101", "4624", "2026-01-01T08:01:00.123456700Z"))
        result = self.collect(rows)
        self.assertEqual(result["new_observations"], 2)
        self.assertEqual(result["findings"], 0)
        self.assertEqual(len(self.view()["envelopes"]), 4)

    def test_configuration_return_keeps_original_retry_memory_for_new_spellings(self):
        self.collect([windows_record(timestamp=SEVEN)])
        before = self.view()
        raw = collection_configuration()
        raw["collection"]["stale_after_seconds"] = 600
        changed = parse_config(raw)
        journal.configure(self.database, changed, expected_revision=1, reason="Synthetic policy B", now=NOW)
        second = self.collect([windows_record(timestamp=NINE)], config=changed)
        self.assertTrue(second["is_retry"])
        self.assertNotEqual(second["health"]["state"], "current")
        journal.configure(self.database, self.config, expected_revision=2, reason="Synthetic return to A", now=NOW)
        third = self.collect([windows_record(timestamp=EIGHT)])
        self.assertTrue(third["is_retry"])
        self.assertNotEqual(third["health"]["state"], "current")
        after = self.view()
        self.assertEqual(before["events"], after["events"])
        self.assertEqual(before["evaluation_id"], after["evaluation_id"])
        self.assertEqual(after["current_sources"][0]["configuration_version"], 3)


if __name__ == "__main__":
    unittest.main()
