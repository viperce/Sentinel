"""Original observations stay distinct from their collector forwarding copies."""
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone
from itertools import permutations
import unittest
from unittest.mock import patch

from sentinel.envelope import (
    OriginBinding, RawReference, analyse_envelopes, binding_to_record,
    envelope_to_record, observation_key, observation_ref, parse_binding,
    parse_envelope, project_events,
)
from sentinel.replay import analyse, event_to_record


def envelope_row(native_id="101", source="collector-a", kind="auth.failure", **changes):
    raw = {
        "schema_version": 3,
        "event": {"scope": "synthetic-scope", "source": source, "event_id": "wrapper-" + native_id,
                  "timestamp": "2026-01-01T08:00:00Z", "kind": kind,
                  "principal": "identity:demo", "asset": "asset:demo"},
        "origin": {"namespace": "demo-endpoint.security", "generation": "lab-install-1", "native_id": native_id},
        "received_at": "2026-01-01T08:00:10Z",
        "upstream": {"event_type": "4624" if kind == "auth.success" else "4625", "rule_ids": ["upstream-rule-a"]},
        "logon_type": "3", "submicrosecond_tick": 0,
        "raw_reference": {"input_sha256": "a" * 64, "line": 1, "raw_sha256": "b" * 64},
        "parse_status": "accepted", "completeness": "partial", "identity_assurance": "configured",
    }
    raw.update(changes)
    return raw


def bind_row(raw):
    return OriginBinding(raw["event"]["scope"], raw["event"]["source"],
                         raw["origin"]["namespace"], raw["origin"]["generation"])


def parsed(raw=None):
    raw = envelope_row() if raw is None else raw
    return parse_envelope(raw, bind_row(raw))


class EnvelopeTests(unittest.TestCase):
    def test_roundtrip_is_canonical_and_deeply_immutable(self):
        raw = envelope_row()
        raw["event"]["timestamp"] = "2026-01-01T10:00:00+02:00"
        raw["received_at"] = "2026-01-01T10:00:10+02:00"
        raw["upstream"]["rule_ids"] = ["rule-z", "rule-a"]
        envelope = parsed(raw)
        raw["origin"]["generation"] = "mutated"
        raw["upstream"]["rule_ids"].append("mutated")
        record = envelope_to_record(envelope)
        self.assertEqual(record["event"]["timestamp"], "2026-01-01T08:00:00+00:00")
        self.assertEqual(record["received_at"], "2026-01-01T08:00:10+00:00")
        self.assertEqual(record["upstream"]["rule_ids"], ["rule-a", "rule-z"])
        self.assertEqual(parsed(record), envelope)
        with self.assertRaises(FrozenInstanceError):
            envelope.origin.namespace = "different"
        with self.assertRaises(FrozenInstanceError):
            envelope.raw_reference.line = 3

    def test_file_cannot_nominate_scope_source_namespace_or_generation(self):
        binding = bind_row(envelope_row())
        for obj, field in (("event", "scope"), ("event", "source"),
                           ("origin", "namespace"), ("origin", "generation")):
            with self.subTest(field=field):
                raw = envelope_row()
                raw[obj][field] = "forged"
                with self.assertRaisesRegex(ValueError, "configured origin"):
                    parse_envelope(raw, binding)

    def test_bindings_require_exact_conservative_identifiers(self):
        binding = bind_row(envelope_row())
        self.assertEqual(parse_binding(binding_to_record(binding)), binding)
        for value in ("", "untrusted scope", "\u202eevil", " x", "../stream", "x" * 129, 1, None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    binding_to_record(replace(binding, namespace=value))
        with self.assertRaises(ValueError):
            parse_binding({**binding_to_record(binding), "trusted": True})

    def test_one_failure_forwarded_three_times_cannot_create_sequence(self):
        copies = []
        for source in ("collector-a", "collector-b", "collector-c"):
            raw = envelope_row(source=source)
            raw["event"]["event_id"] = source + "-local-id"
            copies.append(parsed(raw))
        success = envelope_row("102", kind="auth.success")
        success["event"]["timestamp"] = "2026-01-01T08:01:00Z"
        success = parsed(success)
        self.assertEqual(len(analyse([x.event for x in copies] + [success.event])), 1)
        self.assertEqual(len(project_events(copies + [success])), 2)
        self.assertEqual(analyse_envelopes(copies + [success]), [])

    def test_three_distinct_observations_still_create_sequence(self):
        failures = [parsed(envelope_row(str(number))) for number in (101, 102, 103)]
        success = envelope_row("104", kind="auth.success")
        success["event"]["timestamp"] = "2026-01-01T08:01:00Z"
        inputs = failures + [parsed(success)]
        findings = analyse_envelopes(inputs)
        self.assertEqual(len(findings), 1)
        self.assertEqual(len(findings[0]["evidence_refs"]), 4)
        self.assertEqual(findings[0]["rule_version"], "0.0.3")
        refs = [observation_ref(item) for item in inputs]
        self.assertCountEqual(findings[0]["evidence_refs"], refs)

    def test_order_and_number_of_copies_do_not_change_projection(self):
        a = parsed()
        b = parsed(envelope_row(source="collector-b"))
        c = parsed(envelope_row("102"))
        expected = project_events([a, c])
        for order in permutations([a, b, c]):
            self.assertEqual(project_events(order), expected)
        self.assertEqual(project_events([a] * 20 + [c] * 20), expected)

    def test_receipt_wrapper_and_raw_reference_can_differ_for_same_observation(self):
        first = parsed()
        raw = envelope_row(source="collector-b", received_at=None, completeness="unknown",
                           identity_assurance="unverified")
        raw["event"]["event_id"] = "different-wrapper"
        raw["upstream"]["rule_ids"] = ["another-wrapper-rule"]
        raw["raw_reference"] = {"input_sha256": "c" * 64, "line": 99, "raw_sha256": "d" * 64}
        other = parsed(raw)
        self.assertEqual(observation_key(first), observation_key(other))
        self.assertEqual(observation_ref(first), observation_ref(other))
        self.assertEqual(len(project_events([first, other])), 1)
        self.assertNotEqual(envelope_to_record(first), envelope_to_record(other))

    def test_equivalent_timestamp_spellings_are_same_observation(self):
        first = parsed()
        raw = envelope_row(source="collector-b")
        raw["event"]["timestamp"] = "2026-01-01T10:00:00.000000+02:00"
        self.assertEqual(len(project_events([first, parsed(raw)])), 1)

    def test_independent_coincident_streams_remain_distinct(self):
        first = parsed()
        raw = envelope_row(source="collector-b")
        raw["origin"]["namespace"] = "second-endpoint.security"
        second = parsed(raw)
        self.assertNotEqual(observation_ref(first), observation_ref(second))
        self.assertEqual(len(project_events([first, second])), 2)

    def test_identical_values_never_merge_across_scopes(self):
        first = parsed()
        raw = envelope_row()
        raw["event"]["scope"] = "another-customer"
        second = parsed(raw)
        self.assertNotEqual(observation_key(first), observation_key(second))
        self.assertNotEqual(observation_ref(first), observation_ref(second))
        self.assertEqual(len(project_events([first, second])), 2)

    def test_record_reuse_requires_explicit_new_generation(self):
        first = parsed()
        raw = envelope_row()
        raw["event"]["timestamp"] = "2026-01-02T08:00:00Z"
        with self.assertRaisesRegex(ValueError, "conflicting copies"):
            project_events([first, parsed(raw)])
        raw["origin"]["generation"] = "after-clear-2"
        self.assertEqual(len(project_events([first, parsed(raw)])), 2)

    def test_reset_at_identical_time_stays_distinct_when_generation_changes(self):
        first = parsed()
        raw = envelope_row()
        raw["origin"]["generation"] = "after-clear-2"
        self.assertEqual(len(project_events([first, parsed(raw)])), 2)

    def test_conflicting_original_content_fails_in_both_orders(self):
        original = parsed()
        changes = (("event", "timestamp", "2026-01-01T08:00:01Z"),
                   ("event", "kind", "auth.success"), ("event", "principal", "identity:other"),
                   ("event", "asset", "asset:other"), ("upstream", "event_type", "4624"),
                   (None, "logon_type", "10"), (None, "submicrosecond_tick", 1))
        for parent, key, value in changes:
            with self.subTest(field=key):
                raw = envelope_row(source="collector-b")
                (raw if parent is None else raw[parent])[key] = value
                changed = parsed(raw)
                for order in ([original, changed], [changed, original]):
                    with self.assertRaisesRegex(ValueError, "conflicting copies"):
                        project_events(order)

    def test_missing_receipt_stays_unknown_and_earlier_receipt_is_not_rewritten(self):
        self.assertIsNone(envelope_to_record(parsed(envelope_row(received_at=None)))["received_at"])
        old = parsed(envelope_row(received_at="2025-12-31T23:00:00Z"))
        self.assertEqual(old.received_at, datetime(2025, 12, 31, 23, tzinfo=timezone.utc))

    def test_bad_version_unknown_fields_and_missing_fields_reject(self):
        for change in (False, 2, 4, "3", None):
            with self.subTest(version=change):
                with self.assertRaises(ValueError):
                    parsed(envelope_row(schema_version=change))
        raw = envelope_row()
        raw["forged_trust"] = True
        with self.assertRaises(ValueError):
            parsed(raw)
        raw = envelope_row()
        del raw["received_at"]
        with self.assertRaises(ValueError):
            parsed(raw)

    def test_nested_unknown_fields_are_rejected(self):
        for key in ("event", "origin", "upstream", "raw_reference"):
            with self.subTest(key=key):
                raw = envelope_row()
                raw[key]["injected"] = True
                with self.assertRaises(ValueError):
                    parsed(raw)

    def test_native_identifiers_are_not_silently_trimmed_or_unicode_folded(self):
        for value in ("", " x", "x ", "x\n", "x\u202e", "x\u200b", "x\ud800", "x" * 257, 123, None):
            with self.subTest(value=repr(value)):
                raw = envelope_row()
                raw["origin"]["native_id"] = value
                with self.assertRaises(ValueError):
                    parsed(raw)
        first = parsed(envelope_row("Straße"))
        second = parsed(envelope_row("Strasse"))
        self.assertEqual(len(project_events([first, second])), 2)

    def test_tick_rejects_bool_strings_and_out_of_range(self):
        for tick in (True, False, -1, 10, "0", None, 0.0):
            with self.subTest(tick=tick):
                with self.assertRaises(ValueError):
                    parsed(envelope_row(submicrosecond_tick=tick))

    def test_raw_references_require_bounded_lines_and_exact_digests(self):
        for line in (False, 0, 10_001, -1, "1", 1.0):
            raw = envelope_row()
            raw["raw_reference"]["line"] = line
            with self.subTest(line=line), self.assertRaises(ValueError):
                parsed(raw)
        for value in ("a" * 63, "g" * 64, "A" * 64, "sha256:" + "a" * 64, None):
            for field in ("input_sha256", "raw_sha256"):
                raw = envelope_row()
                raw["raw_reference"][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    parsed(raw)

    def test_rules_are_bounded_unique_and_plain_identifiers(self):
        for value in (("tuple",), "rule", ["rule"] * 2, [str(n) for n in range(17)], ["x\u202e"]):
            raw = envelope_row()
            raw["upstream"]["rule_ids"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                parsed(raw)

    def test_status_and_assurance_cannot_claim_authentication(self):
        for field, value in (("parse_status", "failed"), ("completeness", "healthy"),
                             ("identity_assurance", "authenticated")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                parsed(envelope_row(**{field: value}))

    def test_direct_dataclass_callers_cannot_bypass_validation(self):
        original = parsed()
        invalid = [replace(original, native_id=""), replace(original, submicrosecond_tick=True),
                   replace(original, origin=replace(original.origin, source="another-source")),
                   replace(original, received_at=datetime(2026, 1, 1)),
                   replace(original, upstream_rule_ids=["mutable"]),
                   replace(original, raw_reference=RawReference("a" * 64, 0, "b" * 64)),
                   replace(original, event=replace(original.event, timestamp=datetime(2026, 1, 1)))]
        for envelope in invalid:
            with self.subTest(envelope=envelope):
                for action in (envelope_to_record, observation_key, observation_ref):
                    with self.assertRaises(ValueError):
                        action(envelope)
                with self.assertRaises(ValueError):
                    project_events([envelope])

    def test_lineage_limit_counts_duplicates_and_stops_iterator(self):
        source = parsed()
        visited = []

        def feed():
            for number in range(10):
                visited.append(number)
                yield source

        with patch("sentinel.envelope.MAX_ENVELOPES", 3):
            with self.assertRaisesRegex(ValueError, "lineage limit"):
                project_events(feed())
        self.assertEqual(visited, [0, 1, 2, 3])

    def test_distinct_observation_bound_is_separate_from_lineage_bound(self):
        values = [parsed(envelope_row(str(n))) for n in range(4)]
        with patch("sentinel.envelope.MAX_EVENTS", 3):
            with self.assertRaisesRegex(ValueError, "observation limit"):
                project_events(values)

    def test_projection_is_a_valid_unchanged_v2_event(self):
        envelope = parsed()
        projected = project_events([envelope])[0]
        record = event_to_record(projected)
        self.assertEqual(set(record), set(envelope_to_record(envelope)["event"]))
        self.assertEqual(record["principal"], envelope.event.principal)
        self.assertEqual(record["asset"], envelope.event.asset)
        self.assertEqual(record["source"], observation_ref(envelope)["source"])


if __name__ == "__main__":
    unittest.main()
