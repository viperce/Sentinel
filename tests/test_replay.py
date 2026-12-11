import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from sentinel.replay import analyse, load_events, parse_event

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic-events.jsonl"


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]

    def replay(self, rows):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_text("\n".join(json.dumps(row) for row in rows))
            return analyse(load_events(path))

    def test_known_fixture(self):
        findings = analyse(load_events(FIXTURE))
        self.assertEqual(len(findings), 2)
        self.assertEqual([ref["event_id"] for ref in findings[0]["evidence_refs"]], ["lab-001", "lab-002", "lab-003", "lab-004"])
        self.assertEqual(findings[0]["severity"], "review")
        self.assertEqual([ref["event_id"] for ref in findings[1]["evidence_refs"]], ["lab-005"])

    def test_order_independent_replay(self):
        self.assertEqual(self.replay(self.rows), self.replay(list(reversed(self.rows))))

    def test_duplicate_not_counted(self):
        rows = [self.rows[0]] * 3 + [self.rows[3]]
        self.assertEqual(self.replay(rows), [])

    def test_conflicting_id_rejected(self):
        with self.assertRaises(ValueError):
            self.replay([self.rows[0], dict(self.rows[0], asset="other")])

    def test_other_asset_not_correlated(self):
        rows = self.rows[:3] + [dict(self.rows[3], asset="other")]
        self.assertEqual(self.replay(rows), [])

    def test_other_principal_not_correlated(self):
        rows = self.rows[:3] + [dict(self.rows[3], principal="other")]
        self.assertEqual(self.replay(rows), [])

    def test_stale_events(self):
        rows = self.rows[:3] + [dict(self.rows[3], timestamp="2026-01-01T09:00:00Z")]
        self.assertEqual(self.replay(rows), [])

    def test_no_double_alert_for_same_sequence(self):
        rows = self.rows[:4] + [dict(self.rows[3], event_id="lab-extra", timestamp="2026-01-01T08:05:00Z")]
        self.assertEqual(len(self.replay(rows)), 1)

    def test_other_scope_not_correlated(self):
        self.assertEqual(self.replay(self.rows[:3] + [dict(self.rows[3], scope="lab-b")]), [])

    def test_distinct_scopes_allow_same_ids(self):
        rows = self.rows[:4] + [dict(row, scope="lab-b") for row in self.rows[:4]]
        self.assertEqual({finding["scope"] for finding in self.replay(rows)}, {"lab-a", "lab-b"})
        self.assertEqual(len(self.replay(rows)), 2)

    def test_same_id_distinct_sources(self):
        row = self.rows[0]
        rows = [row, dict(self.rows[1], source="sensor-b", event_id=row["event_id"]), self.rows[2], self.rows[3]]
        findings = self.replay(rows)
        self.assertEqual(len(findings), 1)
        self.assertEqual(len({(ref["scope"], ref["source"], ref["event_id"]) for ref in findings[0]["evidence_refs"]}), 4)

    def test_scope_required(self):
        row = dict(self.rows[0]); del row["scope"]
        with self.assertRaises(ValueError):
            parse_event(row)

    def test_same_timestamp_not_prior(self):
        rows = self.rows[:3] + [dict(self.rows[3], timestamp=self.rows[2]["timestamp"])]
        self.assertEqual(self.replay(rows), [])

    def test_evidence_has_scope_and_source(self):
        finding = self.replay(self.rows)[0]
        self.assertTrue(all(ref["scope"] == finding["scope"] for ref in finding["evidence_refs"]))
        self.assertTrue(all(ref["source"] for ref in finding["evidence_refs"]))

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            parse_event(dict(self.rows[0], timestamp="2026-01-01T08:00:00"))

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            parse_event(dict(self.rows[0], kind="unknown"))

    def test_oversized_line_rejected(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_bytes(b"x" * 16385)
            with self.assertRaises(ValueError):
                load_events(path)

    def test_malformed_json_rejected(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_text("{not-json")
            with self.assertRaises(ValueError):
                load_events(path)


if __name__ == "__main__":
    unittest.main()
