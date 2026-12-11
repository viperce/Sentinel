# Offline prototype v0.0.2 test record

Run date: 2026-12-11. Python 3.13.5. Synthetic inputs only. No live services or upstream packages installed.

## Unit tests

```text
test_conflicting_id_rejected (test_replay.ReplayTests.test_conflicting_id_rejected) ... ok
test_distinct_scopes_allow_same_ids (test_replay.ReplayTests.test_distinct_scopes_allow_same_ids) ... ok
test_duplicate_not_counted (test_replay.ReplayTests.test_duplicate_not_counted) ... ok
test_evidence_has_scope_and_source (test_replay.ReplayTests.test_evidence_has_scope_and_source) ... ok
test_known_fixture (test_replay.ReplayTests.test_known_fixture) ... ok
test_malformed_json_rejected (test_replay.ReplayTests.test_malformed_json_rejected) ... ok
test_no_double_alert_for_same_sequence (test_replay.ReplayTests.test_no_double_alert_for_same_sequence) ... ok
test_order_independent_replay (test_replay.ReplayTests.test_order_independent_replay) ... ok
test_other_asset_not_correlated (test_replay.ReplayTests.test_other_asset_not_correlated) ... ok
test_other_principal_not_correlated (test_replay.ReplayTests.test_other_principal_not_correlated) ... ok
test_other_scope_not_correlated (test_replay.ReplayTests.test_other_scope_not_correlated) ... ok
test_oversized_line_rejected (test_replay.ReplayTests.test_oversized_line_rejected) ... ok
test_same_id_distinct_sources (test_replay.ReplayTests.test_same_id_distinct_sources) ... ok
test_same_timestamp_not_prior (test_replay.ReplayTests.test_same_timestamp_not_prior) ... ok
test_scope_required (test_replay.ReplayTests.test_scope_required) ... ok
test_stale_events (test_replay.ReplayTests.test_stale_events) ... ok
test_timezone_required (test_replay.ReplayTests.test_timezone_required) ... ok
test_unknown_kind_rejected (test_replay.ReplayTests.test_unknown_kind_rejected) ... ok

----------------------------------------------------------------------
Ran 18 tests in 0.008s

OK
```

## Replay output

```json
{
  "mode": "offline-demo",
  "schema_version": 2,
  "events": 5,
  "findings": [
    {
      "rule": "LAB-AUTH-001",
      "severity": "review",
      "scope": "lab-a",
      "principal": "example-user",
      "asset": "lab-workstation",
      "timestamp": "2026-01-01T08:03:00+00:00",
      "evidence_refs": [
        {
          "scope": "lab-a",
          "source": "synthetic-auth",
          "event_id": "lab-001"
        },
        {
          "scope": "lab-a",
          "source": "synthetic-auth",
          "event_id": "lab-002"
        },
        {
          "scope": "lab-a",
          "source": "synthetic-auth",
          "event_id": "lab-003"
        },
        {
          "scope": "lab-a",
          "source": "synthetic-auth",
          "event_id": "lab-004"
        }
      ],
      "sources": [
        "synthetic-auth"
      ],
      "interpretation": "Repeated failed authentication followed by success; verify legitimate activity. Not proof of compromise."
    },
    {
      "rule": "LAB-HEALTH-001",
      "severity": "review",
      "scope": "lab-a",
      "asset": "lab-server",
      "timestamp": "2026-01-01T08:04:00+00:00",
      "evidence_refs": [
        {
          "scope": "lab-a",
          "source": "synthetic-backup",
          "event_id": "lab-005"
        }
      ],
      "sources": [
        "synthetic-backup"
      ],
      "interpretation": "Reported health event; verify at source."
    }
  ]
}
```

Limitations: the six new tests exercise scoped event identities and evidence references, required scope and timestamp ordering; the original twelve regression cases were retained and adjusted for the new schema. The tests do not establish tenant access control, live ingestion, detection quality, performance or production readiness.
