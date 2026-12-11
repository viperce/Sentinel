"""Integration regressions for the bounded Wazuh/normalized file adapters.

Run independently from project root with:
python3 -m unittest discover -s tests -p test_adapters.py -v
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel.adapters import (
    MAX_RECORD_BYTES, SkipRecord, load_batch, load_config, normalize_wazuh, parse_config,
)
from support import auth_sequence, event_row, source_config, windows_record, write_batch


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.raw_config = source_config(adapter="wazuh-windows")
        self.config = parse_config(self.raw_config)

    def test_windows_auth_outcome_comes_from_event_not_alert_level(self):
        for event_type, expected in (("4625", "auth.failure"), (4624, "auth.success")):
            row = windows_record(event_type=event_type)
            row["rule"]["level"] = 0 if event_type == "4625" else 15
            event, reduced = normalize_wazuh(row, self.config)
            self.assertEqual(event.kind, expected)
            self.assertEqual(event.principal, "principal:example")
            self.assertTrue(reduced)

    def test_equivalent_windows_timestamp_spellings_share_identity(self):
        groups = (
            ("2026-01-01T08:00:00Z", "2026-01-01T08:00:00+00:00", "2026-01-01T10:00:00.0000000+02:00"),
            ("2026-01-01T08:00:00.1Z", "2026-01-01T08:00:00.100000Z", "2026-01-01T08:00:00.1000000+00:00"),
            ("2026-01-01T08:00:00.1234567Z", "2026-01-01T10:00:00.1234567+02:00"),
        )
        for timestamps in groups:
            events = [normalize_wazuh(windows_record(timestamp=value), self.config)[0] for value in timestamps]
            with self.subTest(timestamps=timestamps):
                self.assertEqual(len({event.event_id for event in events}), 1)
                self.assertEqual(len(set(events)), 1)

    def test_seventh_windows_tick_is_preserved_in_identity(self):
        first, first_reduced = normalize_wazuh(windows_record(timestamp="2026-01-01T08:00:00.1234567Z"), self.config)
        second, second_reduced = normalize_wazuh(windows_record(timestamp="2026-01-01T08:00:00.1234568Z"), self.config)
        self.assertEqual(first.timestamp, second.timestamp)
        self.assertNotEqual(first.event_id, second.event_id)
        self.assertTrue(first_reduced and second_reduced)

    def test_duplicate_upstream_alert_wrappers_do_not_multiply_observation(self):
        first = windows_record()
        second = deepcopy(first)
        second["id"] = "different-alert-wrapper"
        second["rule"] = {"id": "another-rule", "level": 12}
        batch = write_batch(self.directory, [first, second], self.raw_config)
        self.assertEqual(batch.counts["accepted"], 2)
        self.assertEqual(batch.counts["unique"], 1)
        self.assertEqual(batch.counts["duplicates"], 1)
        self.assertEqual(len(batch.provenance), 2)
        self.assertNotEqual(batch.provenance[0].raw_sha256, batch.provenance[1].raw_sha256)

    def test_configuration_is_copied_and_deeply_immutable(self):
        initial_fingerprint = self.config.fingerprint
        self.raw_config["agents"]["001"]["asset"] = "changed-outside"
        self.raw_config["principals"]["LAB\\Example"] = "changed-outside"
        self.assertEqual(self.config.agents["001"]["asset"], "asset:lab-pc")
        self.assertEqual(self.config.principals["lab\\example"], "principal:example")
        self.assertEqual(self.config.fingerprint, initial_fingerprint)
        with self.assertRaises(TypeError):
            self.config.agents["001"]["asset"] = "changed-inside"
        with self.assertRaises(TypeError):
            self.config.agents["999"] = {"computer": "x", "asset": "y"}
        with self.assertRaises(TypeError):
            self.config.principals["lab\\example"] = "changed-inside"

    def test_null_sid_does_not_defeat_explicit_domain_user_mapping(self):
        row = windows_record()
        row["data"]["win"]["eventdata"]["targetUserSid"] = None
        event, _ = normalize_wazuh(row, self.config)
        self.assertEqual(event.principal, "principal:example")
        row["data"]["win"]["eventdata"]["targetUserName"] = "Unmapped"
        row["data"]["win"]["eventdata"]["targetUserSid"] = "S-1-5-21-synthetic"
        with self.assertRaisesRegex(ValueError, "unmapped"):
            normalize_wazuh(row, self.config)

    def test_scope_source_and_canonical_asset_come_from_configuration(self):
        row = windows_record()
        row.update({"scope": "forged-scope", "source": "forged-source", "asset": "forged-asset"})
        row["agent"]["name"] = "misleading-name"
        event, _ = normalize_wazuh(row, self.config)
        self.assertEqual((event.scope, event.source, event.asset), ("lab-a", "source-a", "asset:lab-pc"))

    def test_unconfigured_or_mismatched_origin_is_rejected(self):
        rows = []
        row = windows_record(); row["manager"]["name"] = "unknown"; rows.append(row)
        row = windows_record(); row["agent"]["id"] = "999"; rows.append(row)
        row = windows_record(); row["data"]["win"]["system"]["computer"] = "other.example.invalid"; rows.append(row)
        row = windows_record(); row["data"]["win"]["system"]["providerName"] = "forged-provider"; rows.append(row)
        row = windows_record(); row["data"]["win"]["system"]["channel"] = "Application"; rows.append(row)
        for row in rows:
            with self.assertRaises(ValueError):
                normalize_wazuh(row, self.config)

    def test_mapping_ambiguity_is_rejected(self):
        config = source_config(adapter="wazuh-windows")
        config["principals"]["lab\\example"] = "second-identity"
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            parse_config(config)
        config = source_config(adapter="wazuh-windows")
        config["principals"] = {"unqualified": "identity"}
        with self.assertRaises(ValueError):
            parse_config(config)

    def test_unicode_control_characters_in_configuration_rejected(self):
        for field in ("manager", "canonical principal", "computer"):
            config = source_config(adapter="wazuh-windows")
            if field == "manager": config["manager"] = "manager\u202evalue"
            elif field == "computer": config["agents"]["001"]["computer"] = "pc\u200bvalue"
            else: config["principals"]["LAB\\Example"] = "principal\ud800"
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    parse_config(config)

    def test_skipped_rejected_duplicate_blank_and_accepted_counts_reconcile(self):
        valid = windows_record()
        duplicate = deepcopy(valid); duplicate["id"] = "copy"
        unsupported = windows_record(event_type="4648")
        unmapped = windows_record(); unmapped["data"]["win"]["eventdata"]["targetUserName"] = "Unknown"
        path = self.directory / "mixed.jsonl"
        lines = [json.dumps(valid), json.dumps(duplicate), json.dumps(unsupported), json.dumps({"data": {}}), json.dumps(unmapped), ""]
        data = "\n".join(lines) + "\n"
        path.write_text(data, encoding="utf-8")
        batch = load_batch(path, self.config)
        expected = {"lines": 6, "blank": 1, "records": 5, "accepted": 2, "unique": 1,
                    "duplicates": 1, "skipped": 2, "rejected": 1, "timestamp_precision_reductions": 2}
        self.assertEqual(batch.counts, expected)
        self.assertEqual(batch.skipped, {"unsupported_windows_event": 1, "not_windows": 1})
        self.assertEqual(batch.rejections, ({"line": 5, "reason": "invalid_or_unmapped_record"},))
        self.assertEqual(batch.input_sha256, hashlib.sha256(data.encode()).hexdigest())
        self.assertEqual([p.line for p in batch.provenance], [1, 2])

    def test_adapter_accepts_more_than_16k_but_bounds_at_64k(self):
        row = windows_record(); row["full_log"] = "x" * 20000
        batch = write_batch(self.directory, [row], self.raw_config)
        self.assertEqual(len(batch.events), 1)
        row["full_log"] = "x" * MAX_RECORD_BYTES
        with self.assertRaisesRegex(ValueError, "limits"):
            write_batch(self.directory, [row], self.raw_config)

    def test_large_valid_configuration_uses_explicit_64k_limit(self):
        config = source_config(adapter="wazuh-windows")
        config["principals"] = {f"LAB\\User{i}": f"principal:{i}:" + "x" * 200 for i in range(100)}
        path = self.directory / "config.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        self.assertGreater(path.stat().st_size, 16384)
        self.assertEqual(len(load_config(path).principals), 100)

    def test_duplicate_json_keys_are_rejections_not_overwrites(self):
        path = self.directory / "duplicate.jsonl"
        payload = json.dumps(windows_record())
        payload = '{"manager":{"name":"forged"},' + payload[1:]
        path.write_text(payload + "\n", encoding="utf-8")
        batch = load_batch(path, self.config)
        self.assertEqual(batch.counts["rejected"], 1)
        self.assertEqual(batch.events, ())
        self.assertNotIn("forged", repr(batch.rejections))

    def test_normalized_scope_source_mismatch_is_rejected(self):
        config = source_config()
        rows = [event_row(scope="untrusted"), event_row(source="untrusted")]
        batch = write_batch(self.directory, rows, config)
        self.assertEqual(batch.counts["rejected"], 2)
        self.assertEqual(batch.events, ())

    def test_conflicting_normalized_identifier_aborts_batch(self):
        rows = [event_row(), event_row(asset="different")]
        with self.assertRaisesRegex(ValueError, "conflicting event identifier"):
            write_batch(self.directory, rows)

    def test_same_bytes_with_different_config_have_different_batch_ids(self):
        first = write_batch(self.directory, [windows_record()], self.raw_config)
        config = deepcopy(self.raw_config); config["scope"] = "lab-b"
        second = write_batch(self.directory, [windows_record()], config)
        self.assertEqual(first.input_sha256, second.input_sha256)
        self.assertNotEqual(first.batch_id, second.batch_id)

    def test_total_input_and_line_limits_include_blank_lines(self):
        path = self.directory / "blank.jsonl"
        path.write_bytes(b"\n\n\n")
        with patch("sentinel.adapters.MAX_RECORDS", 2):
            with self.assertRaisesRegex(ValueError, "limits"):
                load_batch(path, self.config)
        path.write_text(json.dumps(windows_record()) + "\n", encoding="utf-8")
        with patch("sentinel.adapters.MAX_INPUT_BYTES", 20):
            with self.assertRaisesRegex(ValueError, "limits"):
                load_batch(path, self.config)


if __name__ == "__main__":
    unittest.main()
