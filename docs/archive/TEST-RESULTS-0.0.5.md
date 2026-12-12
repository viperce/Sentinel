# Test results — 0.0.5 source lifecycle

Archived from commit `fac2928ed9e4c1b55daa936e586a3c856124a48d`; relative links were adjusted for this directory. These are historical 0.0.5 results, not new 0.0.6 executions.

## Latest executed validation

Date: **12 December 2026**. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. All executable inputs were synthetic/local. No production source, upstream appliance, hosted CI or paid resource was used.

| Check | Observed result |
|---|---|
| Current-head baseline | 237 tests passed before edits; project checks passed |
| Complete final regression suite | **331 passed**, zero failures/errors/skips; **2.209 seconds** reported by unittest |
| New pure lifecycle tests | 32 passed |
| New CLI/report/lifecycle acceptance tests | 25 passed |
| Independent copy-migration tests | 30 passed |
| Independent lifecycle-integrity regressions | 7 passed |
| Development metadata and fixture checks | Passed; version 0.0.5, no external runtime dependencies |
| Lifecycle/migration demonstration | **19 acceptance checks passed**, 23 CLI commands, eight captured stages |
| Previous collection demonstration on 0.0.5 | **Nine checks passed**; prior evaluation ID unchanged |
| Installed 0.0.5 wheel in a fresh virtual environment | **32 checks passed across 40 recorded commands** |
| Operator guide walkthrough | 31 CLI commands across eight preparation/workflow blocks; all exit codes matched expectations |
| Backup recovery | Restored lifecycle snapshot exactly matched the original at the same supplied clock |
| First private implementation checkpoint | `6ebca0e330d185e12d72cc26c0ca9c7b724b9c69`; all 95 remote file blobs matched the local index |

The 94 new tests are included in the total 331. The four new groups total 94; they are not extra tests to add to 331. The final run's measured subprocess wall time was 2.353354 seconds. These durations are regression-test timings, not throughput, resource sizing or security efficacy measurements.

Exact commands:

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_lifecycle.py --directory local-data/lifecycle-demo-integration-01
python3 scripts/demo_collection.py --directory local-data/collection-demo-0.0.5-compatibility
```

Each demonstration requires a new directory for another run. Existing outputs are intentionally refused.

Evidence: [final test summary/source hashes](../validation/test-summary-lifecycle-0.0.5-2026-12-12.json), [complete test output](../validation/unit-tests-lifecycle-0.0.5-2026-12-12.txt), [project checks](../validation/project-checks-lifecycle-0.0.5-2026-12-12.txt), [lifecycle demonstration](../validation/lifecycle-demo-0.0.5-2026-12-12.json), [compatibility demonstration](../validation/collection-demo-0.0.5-compatibility-2026-12-12.json), [independent integrity review](../validation/LIFECYCLE-INDEPENDENT-REVIEW-2026-12-12.md), and [migration design/review](../validation/LIFECYCLE-DESIGN-REVIEW-2026-12-12.md).

Earlier results remain dated evidence in [the 0.0.4 archive](../archive/TEST-RESULTS-0.0.4.md), [0.0.3 archive](../archive/TEST-RESULTS-0.0.3.md) and [0.0.2 archive](../archive/TEST-RESULTS-0.0.2.md). They are not relabelled as current executions.

## Lifecycle behavior exercised

Each configuration is immutable within its version. Configuration versions and lifecycle operation revisions advance separately. Tests cover registration, explicit policy/mapping/generation revision, retirement, reactivation, expected-revision conflicts, invalid metadata and bounds. Current configuration cannot silently replace earlier source bindings; an identical current configuration cannot manufacture another version. Registering an already retired source does not reactivate it. A retired import or configuration change is refused without changing the database bytes or recording a misleading parser failure.

Attempt barriers bind each receipt to the revision that applied when it was committed. Tied or regressed timestamps cannot reassign an earlier receipt. Returning from policy A to B to A creates version 3 while retaining the source's original-observation retry memory. Existing batches remain bound to their first successful version even when later retries use the same fingerprint. A new source in another scope remains independent.

Retirement removes a future collection obligation from active totals and leaves the source explicitly retired. It retains every prior attempt, failed/rejected receipt, original binding, event and finding. Reactivation/reconfiguration does not constitute a successful import: current freshness awaits genuinely new original evidence in the current period. An older-file retry or empty/unsupported import cannot clear an unresolved failure. Supported new evidence can recover the source while leaving the failed receipt and lifetime counters in history.

`historical_health` is recalculated from all retained receipts using the current expectation and evaluation clock. It is not a frozen past report. Exact earlier policies and contexts remain available for inspection. Coverage stays unknown in all active/retired states.

## Migration and compatibility evidence

The frozen `sentinel/journal_v1.py` is byte-identical to `sentinel/journal.py` at starting commit `24a721d17d0174fe2afcb3d3b12605fe82f22496`:

```text
SHA-256 109f665fe2d541dac32931275c9237d71960094cb75450d24b380f3dd63408db
```

Collection schema 1 stays readable and can be backed up, but ordinary current CLI writes require explicit copy upgrade. The separate original top-level v2 evidence format is refused as a migration source. Its existing commands still work and its detector/adapter version constants are unchanged.

The 30 independent migration tests check multiple scopes, successful/rejected/failed/retry receipts, unobserved registered sources, original event/finding/evaluation equality, and exact original column/document/hash strings. A quiescent source file stayed byte-for-byte unchanged. A WAL-specific test kept committed evidence outside the main file and verified that SQLite backup included it. Original registration times, which schema 1 never recorded, remain null with explicit migration provenance.

Refusal cases include incorrect database identity/version, corrupt hashes in another scope, missing receipts, orphan scopes, unexpected triggers/tables/indexes, empty old ledgers, existing/symlink destinations and the migration bounds. A destination created by a competing publisher was preserved. Injected failure after upgrade, altered old documents and a second verification failure after staging commit left no published partial destination. Unsupported hard-link publication failed safely. Private output mode 0600 was observed on this POSIX host.

Migration is bounded to 100 scopes and 512 MiB, with a ten-second progress deadline for the backup stage. This is not a ten-second deadline for all semantic verification. The implementation reports directory-sync and staging-cleanup failures without deleting a completed published result. Actual power-loss durability, Windows permissions/publication, hostile filesystem-owner races and stress at every upper bound remain untested.

## Independent review, failed experiments and corrections

### Incomplete integration run

An early cross-suite run during parallel implementation had **294 tests, two failures and 25 errors** in 1.130 seconds. Most errors reflected lifecycle/migration store methods that had not yet been added. One concrete regression came from report code assuming that historical batch JSON contained a `scope` field. The old batch JSON shape was preserved; report scope now comes from explicit batch context. All 19 pre-existing adversarial/report/CLI tests passed after that correction.

### Historical configuration normalization

The first schema-2 reader normalized historical configuration origin lists before comparing their stored canonical representation. An independent probe duplicated an origin binding, recalculated only the row hash and observed that the snapshot was accepted with the same state fingerprint. This was a consistency defect in historical representation, not a demonstrated change in detection output.

The reader now requires the decoded stored summary to equal its validated canonical form. Regression tests reject duplicate and reordered origins, including older configuration versions. Additional review tests tamper with attempt/batch bindings across A-to-B-to-A, move retirement barriers, change operation metadata and inject failures after partial lifecycle writes. Both lifecycle insertion and state-update failures roll back the complete transaction, preserving bytes and history. The seven independent review tests passed in 0.128 seconds; the integrated review run then passed 331 tests in 2.150 seconds. The later final captured run is the 2.209-second result above.

### Current upstream compatibility limitation

The next offline investigation checked pinned Wazuh source and official Microsoft examples, then ran synthetic source-time probes. Seven fractional digits were accepted; an equivalent nine-digit zero-padded spelling was rejected; nonzero finer-than-100-ns precision was also rejected. The parser was not changed during this lifecycle milestone. The source evidence, exact experiment and proposed bounded correction are in [the Wazuh collection-contract note](../research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md). Its ten capture/restart/reset/restore cases remain proposed and unexecuted. Source review is not live interoperability testing.

## Reproducible lifecycle demonstration

The demonstration uses **12 December 2026, 08:20 UTC** as its final evaluation clock, independently of file modification time and the current wall clock. It saves eight snapshots showing failure, reconfiguration, retry, recovery, retirement, reactivation, another recovery and final source state.

| Final main-ledger output | Observed result |
|---|---|
| Original observations | 7 |
| Delivery records | 13 |
| Findings for review | 1 |
| Attempts | 7, including a rejected attempt and retries |
| Current obligations | One current collector |
| Retired inventory | One retained source, excluded from active state totals |
| Configuration/lifecycle history | Three versions for the main source, with separate retirement/reactivation revisions |
| Failure preservation | Earlier rejected attempt remains visible after genuine new-data recovery |
| Native-ID reuse | Earlier and explicitly configured new generation both retained |
| Backup | Exactly equal verified lifecycle snapshot |
| Schema-1 copy upgrade | Original source unchanged; historical evidence/failures preserved; registration time stays unknown |

Evaluation ID:

```text
42465639a685cd55bdeda128e721dd949a47b80f96753a6c1672a4c9c3751df7
```

Lifecycle-state SHA-256:

```text
8a72125b61ea3af3954b4ca7e96a2ab834fe5d91ff81674d7ef59ace0436d997
```

The generated [main report](../examples/lifecycle-report.html) and [upgraded report](../examples/upgraded-collection-report.html) retain valid local finding/evidence anchors and contain no scripts or active event handlers. Both had four valid local finding links in structural checks. The main HTML file is 19,912 bytes. Their source fingerprints were checked against current runtime files before the artifacts were saved. Browser layout was not rendered in this environment.

The previous collection demonstration still produces six originals, eleven deliveries, three findings and five attempts. Its evaluation ID is unchanged from 0.0.4 (`463f124aa5995f1d12962c8ab42cc16555b095f4275b26e184c377186b381856`); the new state fingerprint changes because schema 2 adds lifecycle/context history (`6a9b678793a334ab462a89522c8ebb474ffc9003056fc31d95d47c9ab193724c`). This is the intended distinction between detection interpretation and complete store state.

## Package build and installed-command validation

The 0.0.5 installed-package experiment passed **32 checks across 40 recorded commands**, with no unexpected failures. Its [human-readable record](../validation/PACKAGE-LIFECYCLE-2026-12-12.md), [exact machine-readable manifest](../validation/package-lifecycle-2026-12-12.json) and [reproducible harness](../../scripts/validate_package.py) are retained. It used already installed setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2, a fresh virtual environment and `--no-index --no-deps` installation. Runtime commands used `python -I` outside the checkout. Audit hooks blocked socket operations, and an explicit probe confirmed the guard was active.

The final wheel was `sentinel_lab_prototype-0.0.5-py3-none-any.whl`, **71,580 bytes**, SHA-256 `2d559f43d634b4f606487c1c73b66e00d97eadb185a9a0be9fb6a138c2d5f4b9`. All 15 wheel and installed module files matched frozen source bytes; the environment contained only the Sentinel distribution and no external runtime requirements. Every collection lifecycle/inspection command, original top-level legacy workflow, report/export/backup and explicit schema-1 upgrade was exercised. Temporary wheel, environment and synthetic data were removed after verification; no package was published.

A preliminary harness run passed 31 checks, then the harness added explicit build-tool availability and more complete timeout/failure recording. A subsequent review found that an interruption could otherwise leave a partially executed run labelled passed; an explicit completion gate now requires the whole experiment and cleanup to finish. A deliberate interruption probe recorded failed/incomplete status with zero commands, and the corrected full 32-check run has `completed: true` and an empty unexpected-failure list. Exact earlier successful hashes and the interruption reproduction are retained in the package note. Its two exit-code-2 import checks were intentional: malformed input and a retired source. No 0.0.5 build/install experiment failed. The earlier 0.0.4 socket-class monkeypatch failure was not repeated; the new harness retains the actual socket class and uses audit hooks. ZIP metadata can change wheel hashes between builds, so this is not a reproducible-build claim.

## Remaining limits

No upstream engine, live Windows endpoint, actual collector restart/reset, real transport loss, deployment authentication or throughput/retention benchmark was executed. The unchanged example detector retains its documented benign typing-mistake false positive and stolen-password first-success miss. No broader accuracy or product-superiority claim is made.

Python 3.11 is the declared minimum but only Python 3.12.16 ran here. Windows execution, clean-OS installation, source-distribution/build-dependency resolution, browser visual layout, hosted CI, package signing and public publication remain untested or unauthorised. Existing browser-runtime failures were documented previously and were not repeated without a capability change.

All database hashes and actor labels are local consistency/assertion mechanisms, not authentication, external signatures or immutable custody. The [source lifecycle contract](../SOURCE-LIFECYCLE.md) and [next steps](../NEXT-STEPS.md) describe the remaining engineering/deployment work. Passing synthetic tests does not make Sentinel a production-ready monitoring appliance.
