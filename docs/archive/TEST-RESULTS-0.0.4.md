# Validation record — 0.0.4, 12 December 2026

Archived 0.0.4 result text from commit `24a721d17d0174fe2afcb3d3b12605fe82f22496`; relative links were adjusted for this directory. These are historical results, not 0.0.5 executions.

## Executed results

Environment: **Python 3.12.16, Linux**, standard-library runtime dependencies. Inputs and identities are synthetic. Implementation checkpoint: `db34537e1aa7c8e652bd1cbbcb246e82b0ceed01`. Validation/handoff files follow it in Git history. No production source, endpoint or upstream service was connected.

| Check | Observed outcome |
|---|---|
| Baseline resumed from 0.0.3 | 100 tests passed before modification |
| Final complete regression suite | **237 tests passed; zero failures, errors or skips** |
| Legacy compatibility | Original v2 reader, detectors and evidence commands still pass all earlier tests |
| New provenance/envelope tests | 25 passed |
| New collection adapter tests | 30 passed |
| Pure collection-health tests | 32 passed |
| Collection ledger integration tests | 31 passed |
| Independent adversarial integration tests | 19 passed |
| Project metadata/candidate/fixture checks | Passed, including new collection configurations and intentional rejection fixture |
| Synthetic provenance comparison | Six declared scenario contracts and a separate native-ID conflict probe passed |
| Scripted collection demonstration | Nine acceptance checks passed |
| Consistent backup and recovery | Restored collection snapshot matched the original exactly at the same supplied clock |
| Package build/install experiment | 19 checks passed in a fresh virtual environment outside the checkout |
| GitHub implementation checkpoint | 85 saved file blob hashes matched the local implementation tree |

The 137 new tests are included in the total 237; they are not an additional count. The latest regression run took 0.660402 seconds in this environment. That is test execution time, not monitoring throughput or a deployment capacity measurement.

Exact evidence: [test summary and source hashes](../validation/test-summary-2026-12-12.json), [full unit-test output](../validation/unit-tests-2026-12-12.txt), [project checks](../validation/project-checks-2026-12-12.txt), [independent review](../validation/DESIGN-REVIEW-2026-12-12.md), and [package-build record](../validation/PACKAGE-BUILD-2026-12-12.md). The earlier results remain in [the 0.0.3 archive](TEST-RESULTS-0.0.3.md) and [the 0.0.2 archive](TEST-RESULTS-0.0.2.md).

## What changed and what was exercised

The new envelope separates configured original-observation identity from collector delivery. Tests cover copies forwarded through different collectors/agent IDs, independent streams with coincident IDs/times, explicit log generations, record-number reuse, source-time equivalence and the retained seventh fractional digit. Copies must agree on original semantic content. A configuration field in raw input cannot select a trusted origin. Normalized-v2 input identities remain unverified; Wazuh account/asset mappings are configured, not authenticated.

The collection ledger persists complete attempts while admitting evidence atomically. Tests exercise first-import rejection, mixed good/bad batches, missing and oversized inputs, safe limited rejection summaries, conflicts with existing observations, late-event finding retraction, scope isolation, file permissions, unknown scopes and legacy database refusal. Identical retries add receipts but no evidence. Repackaged bytes do not refresh an already observed source. A new forwarding source can establish its own freshness without adding another global observation.

The health evaluator uses an injected clock. It distinguishes old original events from a newly imported file, retains unknown sources, shows stale data and active errors, and prevents an older successful retry from hiding a later failed attempt. Empty/skipped-only batches cannot establish supported evidence. Boundary times, future event watermarks, receipt clock rollback, recovery history and explicit-only heartbeat semantics are covered. Coverage remains unknown in every state.

SQLite failure injection interrupts envelope and receipt writes and verifies rollback, including newly registered sources. Corruption checks delete or change evidence, receipts, retry counters and hashes; later reads and imports refuse inconsistent state. Capacity tests reduce event/batch/envelope/receipt bounds and prove the tool refuses additional work without pruning history or rewriting the existing database. Hashes are consistency checks, not protection against a database owner who rewrites all related state.

All seven collection CLI commands were exercised with socket creation forbidden. HTML tests parse structure, reject active injected elements and verify evidence links. Existing output/symlink destinations are refused. Extra raw payloads and rejected identity fragments are absent from persisted/exported content. Browser rendering was not available, so these checks do not validate visual layout.

## Defects found during this work

1. **Configuration fingerprint reuse through the direct Python API.** A changed principal map could initially retain an old fingerprint and pass the source registration check. Immutable canonical configuration is now reparsed and compared with the actual configuration before reading input or writing evidence. The independent regression passes.
2. **Malformed adapter type escaping the CLI.** List-valued adapter metadata initially raised an unhandled `TypeError`. Explicit type checks and safe CLI error handling now return exit code 2 for malformed types. No source payload is echoed.
3. **Capacity exhaustion mislabeled as a content conflict.** The initial journal treated every projection error as an event conflict. It now checks event, envelope and batch limits before projection and refuses a full ledger without altering history. The corresponding quota cases pass. Direct batch validation also checks tuple length/accounting before walking its contents.

This is a focused internal independent work-stream review, not an external audit or production certification. Full review evidence and the primary sources used for field semantics are in [the design/review record](../validation/DESIGN-REVIEW-2026-12-12.md).

## Reproducible collection demonstration

Command:

```bash
python3 scripts/demo_collection.py --directory local-data/NEW-DIRECTORY
```

It uses a fixed **12 December 2026, 08:10 UTC** evaluation clock. Source times, import times and the chosen evaluation time are explicitly separate. It creates a new directory and cannot overwrite an earlier run.

| Output | Observed result |
|---|---|
| Original observations | 6 |
| Retained delivery envelopes | 11 |
| Example findings for review | 3 |
| Import attempts | 5: four imported outcomes including one retry, one rejection |
| Forwarder contribution | Four retained deliveries and four first observations for that collector, zero additional global observations |
| Rejected batch | One valid parsed record and one rejected record; neither enters evidence |
| Primary source after subsequent older-file retry | Degraded; rejection remains visible |
| Source state totals | Two current, one degraded, one unknown; live coverage unknown |
| Restored SQLite copy | Exact verified snapshot equality at the same clock |

Evaluation fingerprint: `463f124aa5995f1d12962c8ab42cc16555b095f4275b26e184c377186b381856`.

Collection-state fingerprint: `4ce7f362d68f756cceecec90dc4c2d76fe17d698929a9333ca72ebaf95359223`.

The [complete command record](../validation/collection-demo-2026-12-12.json) includes exit codes, outputs, nine acceptance checks and artifact hashes. [The saved HTML example](../examples/collection-report.html) contains only synthetic evidence. Database and temporary output files are ignored by Git.

## Detection experiment: a narrow, measured improvement

The same unchanged authentication rule is evaluated on collector copies and on the new original-observation projection. The corpus stipulates underlying events and incident intent before observing outputs.

| Deliberately selected synthetic scenario | Legacy findings | Provenance findings |
|---|---:|---:|
| One failure forwarded by three collectors, then success | 1 | 0 |
| Three distinct failures, then success | 1 | 1 |
| Independent original streams with coincident record IDs | 1 | 1 |
| Explicit generation reset and reused native IDs | 1 | 1 |
| Legitimate repeated typing mistakes | 1 | 1 |
| Stolen password succeeds immediately | 0 | 0 |

All six declared contracts matched. A separate incorrectly unchanged-generation probe rejected conflicting observations. The forwarded-copy false positive is removed only when original provenance is explicitly configured correctly. The legitimate typing-mistake false positive and stolen-password miss remain. These selected cases are not production accuracy estimates, realistic incident frequencies or a comparison with an incumbent product.

Evidence: [declared corpus](../../benchmarks/provenance-scenarios.json), [comparison script](../../scripts/benchmark_provenance.py), [one executed result](../validation/provenance-2026-12-12.json). The earlier 12-scenario baseline and single analysis-only timing observation remain archived; no new throughput or VM-sizing claim is made.

## Packaging evidence and limits

The final 0.0.4 wheel was built using already installed setuptools 84.2.1 and wheel 0.48.0, then installed with pip 26.2.2 using `--no-index --no-deps` into a fresh virtual environment. Installed commands ran with `-I` outside the checkout, with a check that the checkout was absent from the import path. Both new and legacy CLI flows succeeded. The wheel contained the intended Python modules and no declared runtime dependencies.

Final tested wheel SHA-256: `ae63bcf7e3baa5efb281a57a2dfa68a36d763d1f9893b60e3fa0570924f620da`; 48,754 bytes. The temporary wheel and environment were deleted; textual source/artifact hashes, exact commands, installed smoke results and limits remain in [the package evidence](../validation/package-build-2026-12-12.json).

The first build harness broke SSL import by replacing the socket class; it was corrected to use an audit hook. A successful earlier wheel was superseded after the journal quota fix. Both are recorded rather than hidden. This was local backend/build verification, not build dependency resolution, a source distribution, a clean OS, signing, publication or a reproducible-build guarantee.

## Still unexecuted

- Real Wazuh, LibreNMS, Zabbix, Suricata, OpenSearch or full-suite deployment and interoperability. Docker/hypervisor capability was unavailable.
- Live Windows exported-data validation, genuine delivery losses, realistic false-positive/missed-detection rates, transport latency or retention sizing.
- Python 3.11, clean-host deployment and GitHub-hosted CI. The manual workflow was not dispatched.
- Browser visual layout. Earlier attempts could not find usable bundled/system Chromium binaries; no duplicate startup attempts were made here.
- Supported schema migration, source retirement/configuration lifecycle, source authentication, multi-user access control, deployed encryption or immutable custody.

Passing these checks establishes the bounded offline contract described in [COLLECTION-LAB.md](../COLLECTION-LAB.md). It does not make Sentinel a deployable security appliance.
