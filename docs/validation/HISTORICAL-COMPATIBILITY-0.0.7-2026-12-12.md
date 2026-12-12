# Historical compatibility rerun — 0.0.7, 12 December 2026

## Executed result

The unchanged [historical comparison harness](../../scripts/check_historical_compatibility.py) was executed again after the package version became **0.0.7**. It reconstructed the pinned **0.0.5** reference from local Git commit [`fac2928ed9e4c1b55daa936e586a3c856124a48d`](https://github.com/gregvaneyk/Priory-Sentinel/commit/fac2928ed9e4c1b55daa936e586a3c856124a48d) and compared that reference with the current direct-API implementation in separate isolated worker processes.

**Four reference-construction checks and 28 current compatibility checks passed.** Both worker processes exited 0. The run completed on its first attempt with `status: passed`, `completed: true` and an empty failures list.

Exact command:

```bash
python3 scripts/check_historical_compatibility.py --output docs/validation/historical-compatibility-0.0.7-2026-12-12.json --date 2026-12-12
```

Observed command summary:

```json
{
  "status": "passed",
  "baseline_commit": "fac2928ed9e4c1b55daa936e586a3c856124a48d",
  "reference_checks": 4,
  "current_checks": 28,
  "failures": []
}
```

Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. The fixed evaluation clock was `2026-12-12T08:20:00+00:00`. The reference worker took **0.368144 seconds**; the current worker took **0.238897 seconds**. These are small-fixture execution times, not throughput or capacity measurements.

The [complete new result](historical-compatibility-0.0.7-2026-12-12.json) retains every check, exact commands, package versions, input/source fingerprints, reference views, table comparisons and subsequent import outcomes. Previous [0.0.6 method/results](HISTORICAL-COMPATIBILITY-2026-12-12.md) and [0.0.6 JSON](historical-compatibility-0.0.6-2026-12-12.json) remain unchanged and are not relabelled as this execution.

## Preservation observed

| Boundary | Current 0.0.7 result |
|---|---|
| Supported timestamp identity | All 11 earlier supported time cases retain their exact legacy identities and collection envelopes |
| Original top-level v2 ledger | Complete view, original table values, backup result and quiescent source bytes match the pinned reference |
| Collection schema 1 | Complete view, original table values, backup result and quiescent source bytes match; an ordinary write is refused |
| Collection schema 2 | Complete view, original table values, backup result and quiescent source bytes match, including retained configuration/lifecycle history |
| Explicit copy upgrade | Every original column and archived state is preserved; historical interpretation and evaluation ID stay equal; unknown registration times remain null; source bytes stay unchanged |
| Legacy adapter | Both padded source-time spellings remain rejected, and rejected legacy import leaves original bytes unchanged |
| New collection import | A previously rejected padded file produces one original observation from two accepted occurrences, while all earlier receipts and stored rows remain exact except the intentionally recomputed current state |
| Coverage | Both the existing schema-2 ledger and upgraded ledger continue to report unknown coverage |

The reference includes success, retry, rejection and missing-input failure records, three historical configuration versions and retained retired-source history. Its rejected padded file and the current successful import share the relevant input/configuration identity, so the comparison specifically verifies that accepting a new spelling does not rewrite the earlier rejection.

## Executed-module scope

Each worker loaded **11 modules**: package metadata plus `adapters`, `collection`, `envelope`, `evidence`, `health`, `journal`, `journal_v1`, `lifecycle`, `migration` and `replay`. All current loaded-module fingerprints in the new result were checked against the working files after execution and matched. The ten functional modules are also byte-identical to the 0.0.6 starting head `602312d0fc468e6455af8a6eadc994412777db89`; only package-version metadata differs.

The frozen legacy adapter, replay module and schema-1 journal are also byte-identical to the pinned 0.0.5 source, as required by the original compatibility promise. Old-format fixture writes occur under the complete pinned earlier package, rather than calling its old writer against new collection helpers.

**This experiment does not execute the new bridge, provenance validator, bundle publisher, capture assessor, CLI or reports.** Their presence in the 0.0.7 development tree does not broaden this oracle's scope. Final unit/integration tests and installed-package checks provide separate evidence for those modules. A later change to any actually loaded compatibility module requires matching its fingerprint or rerunning the relevant comparison.

The harness confirms that its copied current sources remained unchanged during the run and that temporary source copies, oracle data and databases were removed afterward. It performs no automatic fetch or dependency installation. Its Python socket audit guards remain validation instrumentation, not an operating-system isolation guarantee.

## Recorded fingerprints

Unchanged harness, 25,212 bytes:

```text
7b97fdb1c08f3448ba1a91f2e80c79961b463cd358a4949484cae3e28c2a1671
```

New result JSON, 76,726 bytes:

```text
532371b7568fb2f2062391de7486c12e75d2691117b245a57bfe7eff4735f193
```

## Failures and remaining limits

No unsuccessful run occurred in this 0.0.7 historical rerun. The earlier 0.0.6 `mappingproxy` serialization failure remains in its [original unsuccessful record](historical-compatibility-first-attempt-2026-12-12.json); the already corrected harness was reused unchanged. The independent bridge review's WAL-fixture setup error is a separate experiment, documented in [that review](BRIDGE-INDEPENDENT-REVIEW-2026-12-12.md).

All data was synthetic and bounded. The test did not establish real Wazuh interoperability, live coverage, source authentication, tamper-proof custody, concurrent/hostile writer safety, power-loss behavior, Python 3.11/Windows execution or deployment readiness. Quiescent file-byte preservation applies only to the stated read/backup/upgrade operations on these temporary fixtures. No production connection, paid service, public release or Git mutation was performed by this validation work stream.
