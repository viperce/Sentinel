"""Collection contract tests use raw files and explicit synthetic bindings."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sentinel.collection import (
    CollectionInputError, batch_summary, config_summary, load_batch, load_config,
    parse_config, validate_batch_summary, validate_summary,
)
from sentinel.envelope import envelope_to_record, observation_key, project_events
from collection_support import collection_configuration, jsonl
from support import event_row, windows_record


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)

    def collect(self, rows=None, config=None, *, raw_bytes=None, filename="input.jsonl"):
        if raw_bytes is None:
            raw_bytes = jsonl([windows_record()] if rows is None else rows)
        path = self.path / filename
        path.write_bytes(raw_bytes)
        return load_batch(path, parse_config(config or collection_configuration()))

    def test_original_times_receipts_and_precision_are_distinct(self):
        row = windows_record(timestamp="2026-01-01T10:00:00.1234567+02:00")
        row["timestamp"] = "2026-01-01T10:00:10.500+0200"
        row["data"]["win"]["eventdata"]["logonType"] = "003"
        envelope = self.collect([row]).envelopes[0]
        record = envelope_to_record(envelope)
        self.assertEqual(record["event"]["timestamp"], "2026-01-01T08:00:00.123456+00:00")
        self.assertEqual(record["received_at"], "2026-01-01T08:00:10.500000+00:00")
        self.assertEqual(record["submicrosecond_tick"], 7)
        self.assertEqual(record["logon_type"], "3")
        self.assertEqual(record["upstream"], {"event_type": "4625", "rule_ids": ["synthetic-rule"]})
        self.assertEqual(record["completeness"], "partial")
        self.assertEqual(record["identity_assurance"], "configured")

    def test_raw_hashes_cover_exact_lines_and_entire_completed_file(self):
        first = jsonl([windows_record()])
        invalid = b'{"invalid":"synthetic-secret"}\n'
        blank = b" \t\r\n"
        data = first + blank + invalid
        batch = self.collect(raw_bytes=data)
        self.assertEqual(batch.input_sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual(batch.envelopes[0].raw_reference.raw_sha256, hashlib.sha256(first).hexdigest())
        self.assertEqual(batch.envelopes[0].raw_reference.input_sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual(batch.envelopes[0].raw_reference.line, 1)
        self.assertEqual(batch.counts["blank"], 1)
        self.assertEqual(batch.counts["rejected"], 0)  # No Windows object: explicit unsupported type.
        self.assertEqual(batch.skipped["not_windows"], 1)

    def test_mixed_file_accounting_retains_lineage_for_duplicate_wrappers(self):
        first = windows_record()
        copied = deepcopy(first)
        copied["id"] = "different-wrapper-id"
        copied["rule"]["id"] = "different-upstream-rule"
        unsupported = windows_record("101", "4688")
        unmapped = windows_record("102")
        unmapped["data"]["win"]["eventdata"]["targetUserName"] = "unmapped-secret-user"
        data = jsonl([first]) + b"\n" + jsonl([copied, unsupported, {"data": {}}, unmapped])
        batch = self.collect(raw_bytes=data)
        self.assertEqual(dict(batch.counts), {
            "lines": 6, "blank": 1, "records": 5, "accepted": 2, "unique": 1,
            "duplicates": 1, "skipped": 2, "rejected": 1, "timestamp_precision_reductions": 2,
        })
        self.assertEqual(len(batch.envelopes), 2)
        self.assertEqual([x.raw_reference.line for x in batch.envelopes], [1, 3])
        self.assertEqual(dict(batch.skipped), {"unsupported_windows_event": 1, "not_windows": 1})
        summary = batch_summary(batch)
        self.assertEqual(summary["rejections"], [{"line": 6, "reason": "invalid_or_unmapped_record"}])
        self.assertNotIn("unmapped-secret-user", json.dumps(summary))

    def test_rejection_details_are_bounded_but_total_is_exact(self):
        rows = []
        for number in range(27):
            row = windows_record(str(number))
            row["data"]["win"]["eventdata"]["targetUserName"] = f"private-unmapped-{number}"
            rows.append(row)
        batch = self.collect(rows)
        summary = batch_summary(batch)
        self.assertEqual(summary["counts"]["rejected"], 27)
        self.assertEqual(len(summary["rejections"]), 20)
        self.assertEqual(summary["rejection_details_omitted"], 7)
        self.assertEqual(summary["rejections"][-1]["line"], 20)
        self.assertNotIn("private-unmapped", json.dumps(summary))
        self.assertEqual(batch.envelopes, ())

    def test_payload_cannot_choose_original_stream_or_canonical_identity(self):
        row = windows_record()
        row.update({"scope": "attacker-scope", "source": "attacker-source", "origin": {
            "namespace": "attacker-origin", "generation": "attacker-generation", "native_id": "forged-id"},
                    "principal": "attacker-principal", "asset": "attacker-asset"})
        row["data"]["win"]["system"]["origin"] = row["origin"]
        envelope = self.collect([row]).envelopes[0]
        self.assertEqual(observation_key(envelope), ("lab-a", "synthetic-endpoint.security", "fixture-generation-1", "100"))
        self.assertEqual(envelope.event.principal, "principal:example")
        self.assertEqual(envelope.event.asset, "asset:lab-pc")
        self.assertEqual(envelope.event.source, "source-a")

    def test_distinct_collector_agent_ids_share_only_configured_original_stream(self):
        first = self.collect().envelopes[0]
        config = collection_configuration(source="collector-b")
        config["agents"]["009"] = config["agents"].pop("001")
        row = windows_record(record_id="00100")
        row["agent"]["id"] = "009"
        row["timestamp"] = "2026-01-01T09:00:00+0000"
        second = self.collect([row], config).envelopes[0]
        self.assertNotEqual(first.event.event_id, second.event.event_id)
        self.assertEqual(observation_key(first), observation_key(second))
        self.assertEqual(len(project_events([first, second])), 1)

    def test_agent_mapping_distinguishes_original_endpoints_at_identical_native_ids(self):
        config = collection_configuration()
        config["agents"]["002"] = {
            "computer": "SECOND.example.invalid", "asset": "asset:second",
            "origin": {"namespace": "second-endpoint.security", "generation": "fixture-generation-1"},
        }
        row = windows_record()
        row["agent"]["id"] = "002"
        row["data"]["win"]["system"]["computer"] = "SECOND.example.invalid"
        batch = self.collect([windows_record(), row], config)
        self.assertEqual(batch.counts["unique"], 2)
        self.assertEqual({x.event.asset for x in batch.envelopes}, {"asset:lab-pc", "asset:second"})

    def test_reused_native_number_with_changed_time_aborts_batch(self):
        rows = [windows_record(), windows_record(timestamp="2026-01-01T08:01:00.0000000Z")]
        with self.assertRaises(CollectionInputError) as caught:
            self.collect(rows)
        self.assertEqual(caught.exception.code, "event_conflict")

    def test_seventh_tick_disagreement_is_a_conflict_not_extra_failure(self):
        rows = [windows_record(timestamp=f"2026-01-01T08:00:00.000000{tick}Z") for tick in (1, 2)]
        with self.assertRaises(CollectionInputError) as caught:
            self.collect(rows)
        self.assertEqual(caught.exception.code, "event_conflict")

    def test_new_configured_generation_retains_record_reuse_as_distinct(self):
        first = self.collect().envelopes[0]
        config = collection_configuration()
        config["agents"]["001"]["origin"]["generation"] = "after-clear-2"
        second = self.collect(config=config).envelopes[0]
        self.assertEqual(len(project_events([first, second])), 2)

    def test_native_windows_record_id_unsigned_64_boundary(self):
        maximum = (1 << 64) - 1
        batch = self.collect([windows_record(str(maximum))])
        self.assertEqual(batch.envelopes[0].native_id, str(maximum))
        for value in (str(maximum + 1), -1, True, "1.5", "١", "9" * 21):
            with self.subTest(value=value):
                invalid = self.collect([windows_record(value)])
                self.assertEqual(invalid.counts["rejected"], 1)

    def test_unknown_optional_metadata_is_not_invented(self):
        row = windows_record()
        del row["timestamp"]
        del row["rule"]
        envelope = self.collect([row]).envelopes[0]
        self.assertIsNone(envelope.received_at)
        self.assertIsNone(envelope.logon_type)
        self.assertEqual(envelope.upstream_rule_ids, ())

    def test_invalid_receipt_does_not_replace_original_time_or_leak_value(self):
        for receipt in ("private-malformed-time", "2026-01-01T08:00:00-0000", "2026-01-01T08:00:00+2460", 123, True):
            with self.subTest(receipt=receipt):
                row = windows_record()
                row["timestamp"] = receipt
                batch = self.collect([row])
                self.assertEqual(batch.counts["rejected"], 1)
                self.assertEqual(batch.envelopes, ())
                self.assertNotIn(str(receipt), json.dumps(batch_summary(batch)))

    def test_receipt_with_negative_noncolon_offset_normalizes_to_utc(self):
        row = windows_record()
        row["timestamp"] = "2026-01-01T03:00:10-0500"
        envelope = self.collect([row]).envelopes[0]
        self.assertEqual(envelope_to_record(envelope)["received_at"], "2026-01-01T08:00:10+00:00")

    def test_invalid_optional_metadata_rejects_without_raw_details(self):
        cases = []
        for value in ({}, True, "x\u202e", "1" * 129):
            row = windows_record()
            row["rule"]["id"] = value
            cases.append(row)
        for value in (True, {}, "-1", "٣", "1000"):
            row = windows_record()
            row["data"]["win"]["eventdata"]["logonType"] = value
            cases.append(row)
        for row in cases:
            with self.subTest(row=row):
                self.assertEqual(self.collect([row]).counts["rejected"], 1)

    def test_unsupported_types_are_counted_without_claiming_complete_coverage(self):
        batch = self.collect([windows_record("20", "4688"), {"data": {"another": "source"}}])
        self.assertEqual(batch.counts["accepted"], 0)
        self.assertEqual(batch.counts["skipped"], 2)
        self.assertEqual(batch.counts["rejected"], 0)

    def test_malformed_json_and_invalid_utf8_keep_complete_file_accounting(self):
        data = b'{"data":{},"data":{}}\n' + b"\xff\n" + jsonl([windows_record()])
        batch = self.collect(raw_bytes=data)
        self.assertEqual(batch.counts["rejected"], 2)
        self.assertEqual(batch.counts["accepted"], 1)
        self.assertEqual(batch.input_sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual(batch.envelopes[0].raw_reference.line, 3)

    def test_large_valid_wazuh_record_with_unused_fields_stays_within_adapter_profile(self):
        row = windows_record()
        row["unused-secret-field"] = "private-test-value-" * 1200
        batch = self.collect([row])
        self.assertEqual(batch.counts["accepted"], 1)
        self.assertNotIn("private-test-value", json.dumps(envelope_to_record(batch.envelopes[0])))

    def test_nonzero_finer_and_nonascii_fraction_are_explicitly_outside_profile(self):
        for stamp in ("2026-01-01T08:00:00.000000001Z", "2026-01-01T08:00:00.000000٠Z"):
            with self.subTest(stamp=stamp):
                batch = self.collect([windows_record(timestamp=stamp)])
                self.assertEqual(batch.counts["rejected"], 1)

    def test_normalized_v2_reader_preserves_unknown_receipt_and_completeness(self):
        config = collection_configuration(adapter="normalized-v2")
        batch = self.collect([event_row()], config)
        envelope = batch.envelopes[0]
        self.assertEqual(envelope.native_id, "event-1")
        self.assertIsNone(envelope.received_at)
        self.assertEqual(envelope.completeness, "unknown")
        self.assertEqual(envelope.identity_assurance, "unverified")
        self.assertEqual(envelope.upstream_event_type, "auth.failure")
        self.assertEqual(envelope.submicrosecond_tick, 0)

    def test_normalized_scope_or_source_mismatch_is_rejected(self):
        config = collection_configuration(adapter="normalized-v2")
        for row in (event_row(scope="other-scope"), event_row(source="other-source")):
            with self.subTest(row=row):
                self.assertEqual(self.collect([row], config).counts["rejected"], 1)

    def test_configuration_roundtrip_and_summary_exclude_identity_lookup_values(self):
        raw = collection_configuration()
        path = self.path / "source.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        config = load_config(path)
        summary = config_summary(config)
        self.assertEqual(validate_summary(summary), summary)
        self.assertNotIn("LAB\\Example", json.dumps(summary))
        self.assertNotIn("LAB-PC.example.invalid", json.dumps(summary))
        self.assertNotIn("synthetic-manager", json.dumps(summary))
        raw["agents"]["001"]["origin"]["namespace"] = "mutated"
        self.assertEqual(config.origins["001"].namespace, "synthetic-endpoint.security")
        with self.assertRaises(TypeError):
            config.origins["001"] = config.origins["001"]

    def test_batch_accounting_and_rejections_are_immutable(self):
        row = windows_record()
        row["agent"]["id"] = "999"
        batch = self.collect([row])
        with self.assertRaises(TypeError):
            batch.counts["rejected"] = 0
        with self.assertRaises(TypeError):
            batch.rejections[0]["reason"] = "secret"

    def test_retries_have_identical_batch_id_changed_bytes_or_configuration_do_not(self):
        first = self.collect()
        retry = self.collect()
        self.assertEqual(first.batch_id, retry.batch_id)
        changed_bytes = self.collect(raw_bytes=jsonl([windows_record()]) + b"\n")
        self.assertNotEqual(first.batch_id, changed_bytes.batch_id)
        config = collection_configuration()
        config["collection"]["stale_after_seconds"] = 901
        changed_policy = self.collect(config=config)
        self.assertNotEqual(first.batch_id, changed_policy.batch_id)

    def test_input_limits_abort_instead_of_exposing_partial_digests(self):
        data = jsonl([windows_record()])
        settings = (("MAX_RECORD_BYTES", len(data) - 1, data),
                    ("MAX_INPUT_BYTES", len(data) - 1, data),
                    ("MAX_RECORDS", 1, data + b"\n"))
        for setting, limit, content in settings:
            with self.subTest(setting=setting), patch("sentinel.collection." + setting, limit):
                with self.assertRaises(CollectionInputError) as caught:
                    self.collect(raw_bytes=content)
                self.assertEqual(caught.exception.code, "input_limits")
                self.assertEqual(str(caught.exception), "input_limits")
                self.assertFalse(hasattr(caught.exception, "input_sha256"))

    def test_unreadable_input_reports_fixed_code_without_path(self):
        config = parse_config(collection_configuration())
        with self.assertRaises(CollectionInputError) as caught:
            load_batch(self.path / "private-missing-file.jsonl", config)
        self.assertEqual(caught.exception.code, "input_unreadable")
        self.assertNotIn("private-missing", str(caught.exception))

    def test_empty_file_is_complete_but_does_not_invent_evidence(self):
        batch = self.collect(raw_bytes=b"")
        self.assertEqual(batch.input_sha256, hashlib.sha256(b"").hexdigest())
        self.assertEqual(batch.envelopes, ())
        self.assertTrue(all(value == 0 for value in batch.counts.values()))
        self.assertEqual(batch_summary(batch)["rejection_details_omitted"], 0)

    def test_invalid_configurations_fail_before_input_read(self):
        cases = []
        for value in (1, 3, True, "2"):
            raw = collection_configuration()
            raw["schema_version"] = value
            cases.append(raw)
        raw = collection_configuration()
        raw["collection"]["heartbeat_after_seconds"] = 300
        cases.append(raw)
        raw = collection_configuration()
        raw["agents"]["001"]["origin"]["unexpected"] = True
        cases.append(raw)
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_config(raw)

    def test_source_summary_rejects_origin_from_different_scope_or_collector(self):
        summary = config_summary(parse_config(collection_configuration()))
        for key in ("scope", "source"):
            changed = deepcopy(summary)
            changed["origins"][0][key] = "another"
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_summary(changed)

    def test_batch_summary_rejects_inconsistent_count_or_line_fingerprints(self):
        row = windows_record()
        row["agent"]["id"] = "999"
        summary = batch_summary(self.collect([row]))
        cases = []
        changed = deepcopy(summary)
        changed["batch_id"] = "0" * 64
        cases.append(changed)
        changed = deepcopy(summary)
        changed["counts"]["accepted"] = 1
        cases.append(changed)
        changed = deepcopy(summary)
        changed["rejections"][0]["line"] = 0
        cases.append(changed)
        changed = deepcopy(summary)
        changed["rejection_details_omitted"] = 1
        cases.append(changed)
        changed = deepcopy(summary)
        changed["rejections"][0]["reason"] = "payload-secret"
        cases.append(changed)
        for changed in cases:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate_batch_summary(changed)


if __name__ == "__main__":
    unittest.main()
