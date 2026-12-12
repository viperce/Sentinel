# Historical compatibility on 0.0.8 — 13 December 2026

## Executed result

The unchanged [historical compatibility harness](../../scripts/check_historical_compatibility.py) passed **all four reference-construction checks and all 28 current compatibility checks** on its first execution against frozen 0.0.8 runtime bytes. Both isolated worker commands exited 0, the record has `completed: true`, and no failure was reported. The [exact JSON record](historical-compatibility-0.0.8-2026-12-13.json) retains commands, source/fixture hashes, table/view fingerprints and results.

| Observation | Result |
|---|---|
| Pinned independently executed reference | 0.0.5 commit `fac2928ed9e4c1b55daa936e586a3c856124a48d` |
| Current package | 0.0.8 |
| Host | Python 3.12.16, SQLite 3.53.1, Linux x86_64 |
| Reference worker | Four checks passed; 0.408609 seconds |
| Current worker | 28 checks passed; 0.294673 seconds |
| Runtime source accounting | 15 current source files copied/fingerprinted; 11 modules actually loaded |
| Source stability | All captured current source bytes unchanged during the run; all 11 loaded-module fingerprints also matched a subsequent recheck |
| Cleanup | Temporary reference/current packages, fixtures, SQLite databases and comparison artifacts removed |

Worker durations are development observations, not throughput or production capacity measurements. This run occurred alongside the independently isolated package-validation experiment on the shared host. The injected fixture clock remains 12 December 2026 at 08:20 UTC; the explicit validation date is 13 December 2026.

## Method and preserved evidence

The harness reconstructs the exact pinned 0.0.5 package from objects already in local Git. It performs no fetch or dependency download. A separate isolated Python process executes that earlier code to create the historical fixtures. Another isolated process imports a copied current package and compares results. Both workers install a Python socket audit guard; no live source or upstream service is contacted.

The three historical database paths are the original top-level v2 evidence store, collection schema 1 and collection schema 2. Current code preserves their complete verified views, exact historical SQL column values, evaluation IDs, and quiescent source bytes through read and backup. Each restored backup reproduces the corresponding view/table fingerprints. Collection-schema-1 write refusal also preserves its source file.

Explicit copy migration preserves every original evidence/document/hash column and archives the exact earlier scope-state document. Original registration times remain unknown. On the migrated copy, the current journal's new prefix check runs during initial state construction and later verification without changing the historical interpretation. No original record is relabelled or rewritten to satisfy the check.

The reference creates a padded source-time file that earlier code rejects. Current collection code later accepts one original observation represented by two padded occurrences, while preserving the exact earlier rejected/failed receipt prefix and all preceding rows apart from the derived current state. The migrated copy passes the same case: a rejected prefix receipt may share the later accepted batch's identity, and that later committed batch must remain outside the original archived prefix. Coverage stays unknown. The standalone legacy adapter still rejects both padded spellings and preserves its pre-existing evidence bytes.

All eleven previously supported timestamp spellings retain the reference event/envelope identities, including the seventh fractional tick and equivalent offsets. Core/receipt and legacy adapter precision profiles remain unchanged. The new migration-prefix check introduces no evidence-schema or identity-constant change.

## Actually loaded scope

The current worker loaded these 11 modules:

- `sentinel/__init__.py`
- `sentinel/adapters.py`
- `sentinel/collection.py`
- `sentinel/envelope.py`
- `sentinel/evidence.py`
- `sentinel/health.py`
- `sentinel/journal.py`
- `sentinel/journal_v1.py`
- `sentinel/lifecycle.py`
- `sentinel/migration.py`
- `sentinel/replay.py`

Relative to the starting 0.0.7 commit `24235ae86616bdb3581f8b138ead3c5b236e06b0`, only `sentinel/journal.py` and version metadata in `sentinel/__init__.py` changed among those loaded modules; the other nine are byte-identical. The harness itself is byte-identical to that starting commit. The frozen legacy adapter, replay and schema-1 reader still match the pinned reference's corresponding preserved contracts.

The harness does not directly exercise the CLI, bridge or capture/bundle modules. The [installed-package checks](PACKAGE-PREFIX-0.0.8-2026-12-13.md), current regression suite and separate prefix experiments provide that evidence. It also does not claim adversarial archive-mismatch detection merely from this compatibility pass; this run's purpose is preservation of valid historical interpretation.

## Exact command and reproduction

```bash
python3 scripts/check_historical_compatibility.py --output docs/validation/historical-compatibility-0.0.8-2026-12-13.json --date 2026-12-13
```

Observed CLI summary, exit 0:

```json
{
  "status": "passed",
  "baseline_commit": "fac2928ed9e4c1b55daa936e586a3c856124a48d",
  "reference_checks": 4,
  "current_checks": 28,
  "failures": []
}
```

The recorded result already exists. Reproduction requires a new result path whose parent exists and the pinned commit already available in local Git. The result records unsuccessful or incomplete worker runs; none occurred in this 0.0.8 execution. The earlier mappingproxy serialization failure remains a dated 0.0.6 harness record and is not relabelled as a new failure.

## Retained fingerprints and limits

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/check_historical_compatibility.py` | 25,212 | `7b97fdb1c08f3448ba1a91f2e80c79961b463cd358a4949484cae3e28c2a1671` |
| `historical-compatibility-0.0.8-2026-12-13.json` | 76,726 | `e1e2b0b45405be9c874e9eb1988d37b104d86a2b9f4fffaa02f715bed811e9ee` |

Only synthetic bounded fixtures and the available Linux/Python/SQLite combination were exercised. Exact source-byte preservation applies to the quiescent local files in this run, not a hostile concurrent writer. Python audit hooks are instrumentation, not OS isolation. Source authenticity, complete telemetry coverage, cross-platform behavior, crash/power-loss durability and production readiness remain unverified. No production connection, live capture, public package, hosted CI or paid resource was used. The parent owns the final GitHub checkpoint and remote verification.
