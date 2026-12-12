> Archived 0.0.7 report. Original results and version labels are retained; relative links are adjusted for this directory. Current validation is in [TEST-RESULTS.md](../TEST-RESULTS.md).

# Test results — 0.0.7 verified ledger-to-capture bridge

## Latest executed validation

Date: **12 December 2026**. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. All inputs were generated synthetic/local fixtures. No production system, upstream appliance, hosted CI, public release or paid resource was used.

| Check | Observed result |
|---|---|
| Current-head 0.0.6 baseline | **401 passed in 2.251 seconds**; project checks passed; starting tree clean |
| Final captured regression suite | **539 passed in 21.454 seconds**, zero failures/errors/skips |
| Project metadata and existing fixtures | Passed; version 0.0.7, no external runtime dependencies |
| Bundle publication | 35 focused tests passed in 0.033 seconds after the recorded failure/fix experiment |
| Strict bridge request/provenance contract | 35 focused tests passed in 3.135 seconds |
| Root bridge integration | 16 focused tests passed in 6.292 seconds |
| Independent bridge integrity review | 29 focused tests passed in 10.063 seconds |
| Read-only completed-bundle verifier | 23 focused tests passed in 0.055 seconds |
| Synthetic bridge demonstration | **19 acceptance checks across 28 CLI commands**; first run passed |
| Pinned 0.0.5 historical reference | Four reference-construction and **28 current compatibility checks passed** |
| Installed 0.0.7 wheel | **56 acceptance checks across 59 commands**; all 44 preceding gates retained; first extended run passed |
| Restored synthetic ledger | Derives byte-identical whole-sample bundle members and completion inventory |

The 138 new test methods are 35 publication + 35 contract + 16 bridge integration + 29 independent review + 23 bundle verifier tests. They are included in 539, not additional to that total. The final regression subprocess wall time was **21.601716 seconds**; the unittest-reported duration was 21.454 seconds. The large-record and byte-bound tests use real bounded fixtures. These durations are development observations, not production throughput or capacity measurements.

Starting head: [`602312d0fc468e6455af8a6eadc994412777db89`](https://github.com/gregvaneyk/Priory-Sentinel/commit/602312d0fc468e6455af8a6eadc994412777db89). Publication was saved incrementally as [`0544964e3a958c77a2401df4816f6f37cfe3a5a3`](https://github.com/gregvaneyk/Priory-Sentinel/commit/0544964e3a958c77a2401df4816f6f37cfe3a5a3). The tested bridge, verifier, examples and integrated evidence were saved as [`4b1902b1513023ac1c2a600865b82a39a3fd3258`](https://github.com/gregvaneyk/Priory-Sentinel/commit/4b1902b1513023ac1c2a600865b82a39a3fd3258); its 188 remote blobs matched the staged local snapshot. This validation/handoff follow-up retains the final installed-package record and documentation. Inspect the current branch rather than assuming an earlier checkpoint is the latest.

## Reproduce and inspect

Run from the repository root. Every output path below must be new; use different names for another run.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_bridge.py --directory local-data/bridge-demo-NEW
python3 -m sentinel capture verify-bundle --bundle local-data/bridge-demo-NEW/whole
python3 scripts/check_historical_compatibility.py --output local-data/historical-NEW.json --date 2026-12-12
python3 scripts/validate_package.py --output local-data/package-NEW.json --date 2026-12-12
```

The historical harness requires its pinned 0.0.5 Git commit already present locally; it does not fetch it. The package harness requires the already installed tools identified in its saved record, performs no dependency download, and runs the installed wheel outside the checkout. Result-file parent directories must exist. Reproduce only experiments relevant to changed code or a concrete remaining risk.

Current exact evidence:

- [Verified private GitHub validation checkpoint](../validation/remote-checkpoint-0.0.7-2026-12-12.json): all 193 remote blobs matched the local index and actual working bytes, the handoff was read back, and the tree was clean before the documentation-only follow-up retaining this record.
- [Starting 0.0.6 baseline](../validation/bridge-baseline-0.0.6-2026-12-12.json), [final test summary and source hashes](../validation/test-summary-bridge-0.0.7-2026-12-12.json), [complete unittest output](../validation/unit-tests-bridge-0.0.7-2026-12-12.txt), and [project checks](../validation/project-checks-bridge-0.0.7-2026-12-12.txt).
- [Publication review and failure/fix record](../validation/BUNDLE-PUBLICATION-2026-12-12.md), [request/provenance review](../validation/BRIDGE-CONTRACT-2026-12-12.md), and [read-only verifier review](../validation/BUNDLE-VERIFY-2026-12-12.md).
- [Independent review](../validation/BRIDGE-INDEPENDENT-REVIEW-2026-12-12.md), [final exact record](../validation/bridge-independent-review-0.0.7-2026-12-12.json), and [first unsuccessful WAL-fixture run](../validation/bridge-review-first-attempt-2026-12-12.json).
- [Bridge demonstration with commands, checks, mappings and hashes](../validation/bridge-demo-0.0.7-2026-12-12.json), [saved complete synthetic bundle](../examples/ledger-capture-bundle/manifest.json), and [operator guide](../LEDGER-CAPTURE.md).
- [Historical compatibility method and scope](../validation/HISTORICAL-COMPATIBILITY-0.0.7-2026-12-12.md) and [successful exact record](../validation/historical-compatibility-0.0.7-2026-12-12.json).
- [Installed package method and results](../validation/PACKAGE-BRIDGE-0.0.7-2026-12-12.md) and [complete 56-check/59-command record](../validation/package-bridge-0.0.7-2026-12-12.json).
- [Final source/evidence audit](../validation/final-source-audit-0.0.7-2026-12-12.json): all 48 captured regression source/test files, 23 package build inputs, 22 demonstration source/script files and 11 loaded historical modules still match; all 15 other existing runtime modules are byte-identical to 0.0.6.

The preceding [0.0.6 report](../archive/TEST-RESULTS-0.0.6.md) is archived without relabelling its capture demonstration or historical runs. The [0.0.5](../archive/TEST-RESULTS-0.0.5.md), [0.0.4](../archive/TEST-RESULTS-0.0.4.md), [0.0.3](../archive/TEST-RESULTS-0.0.3.md) and [0.0.2](../archive/TEST-RESULTS-0.0.2.md) reports remain dated evidence. Current regression/package checks exercise the preserved earlier behavior.

## What the bridge now verifies

Conversion starts with an explicit synthetic declaration, reviewed source origins, one selected scope/source and a bounded source-event window. It reads one verified schema-2 journal snapshot, checks the expected whole-scope logical state/evaluation fingerprints, and refuses arbitrary exported JSON, schema 1, the separate legacy v2 store, mixed adapter history, invalid requests and exceeded bounds. Database/WAL preflight and output limits are documented in [LEDGER-CAPTURE.md](../LEDGER-CAPTURE.md).

Measurements come from stored envelopes, preserving original namespace/generation/native ID, source time, the seventh fractional tick, principal/asset/type, collector-local identity and raw file/line references. Each line maps to its envelope/context and earliest imported receipt for that committed batch. An earlier rejection with the same batch ID cannot become its first commit; a first imported receipt can itself be a semantic retry. Later identical-batch retries preserve history without duplicating deliveries or shifting phase assignment.

The sidecar retains every selected-source attempt and historical context, including read failures without source timestamps and failures outside the observation window. Configuration A → B → A produces a third version; retirement/reactivation preserves prior configurations, bindings, receipts and failures. Phase assignments are explicit over all retained selected-source attempt sequences, including scope-wide gaps. Tied/regressed clocks cannot infer phases or generations. Missing stages/phases retain unknown counts and causal classification; only the bounded Sentinel sample is measured.

The demonstration has eight measurements for three originals, nine selected-source attempts, four committed batches, three configuration versions and five lifecycle revisions. Its first committing sequences are `[1, 1, 1, 6, 6, 6, 8, 9]`. There is one rejected attempt, two failed reads and four semantic retry receipts. A second source accounts for the retained global sequence gap. One failed read occurs well outside the original-event window and remains in the sidecar. A verified backup and restored conversion reproduce the exact five whole-bundle files.

Independent review exercised real 1,001-record refusal, 1,000 valid records exceeding the 1-MiB measurement bound, a sparse oversized database, symlinks/FIFOs, WAL-only committed evidence absent from the main-file hash, and a controlled concurrent append while a read snapshot was held. These checks establish the tested local behavior; the 512-MiB preflight is not a hard resource guarantee against a hostile concurrent writer.

## Publication and subsequent verification

Publication uses an exclusively created output directory and exclusive fixed members, then a no-replacement completion-marker hard link. Existing destinations are not overwritten. Before publication, cleanup removes only files still identified as owned by that call. After publication, synchronization/cleanup warnings preserve the completed files. An interrupt after an observed completion link also preserves the bundle.

The practical follow-on task adds `capture verify-bundle`. It reads only the bounded marker and its four fixed members, validates the exact byte inventory and strict provenance/measurement/assessment semantics, rereads the marker and checks directory identity. It writes nothing, scans no unlisted content and never reopens a ledger. Results explicitly identify `verification: internal_consistency`, `ledger_reverified: false`, `coverage: unknown` and `real_capture_executed: false`.

Tests include incomplete markers, actual non-regular/symlink inputs, size/hash mismatch, dependent hashes updated around semantic tampering, first-commit/request-phase tampering, marker replacement and directory replacement. Rewriting every assertion and hash remains outside this consistency guarantee. A valid marker is not source authentication, immutable custody or proof that a separately held database still matches.

## Timestamp and historical compatibility

No existing identity, adapter/rule, capture schema or ledger schema constant was changed. The 0.0.6 adapter/replay/journal/envelope/capture contract modules remain byte-identical; CLI dispatch and version metadata changed separately. The collection-only eight/nine-digit zero-padding rule remains intact, preserving the seventh tick and exact raw hashes. Nonzero precision beyond the seventh digit is refused. Legacy top-level Wazuh parsing remains limited to seven digits; core/receipt parsing remains limited to six.

The independently executed pinned 0.0.5 package builds the historical fixtures; current 0.0.7 code verifies all three ledger formats, previous views and exact historical SQL documents/hash columns. Four reference construction checks and 28 current checks passed, including unchanged old failed/rejected receipts, backup/copy-upgrade behavior and timestamp identity cases. The reference/current worker subprocesses took 0.368144 and 0.238897 seconds. Eleven loaded current-module fingerprints matched; ten functional modules are byte-identical to the starting 0.0.6 head, with only version metadata changed within that harness's scope. This harness does not exercise the new bridge, CLI or capture reader; those have separate evidence.

## Installed package result

A local 0.0.7 wheel was built with already installed setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2, then installed without dependencies into a new disposable environment. All **56 checks passed across 59 commands**: 49 exits were 0 and ten deliberate negative cases returned 2 as expected. All 44 previous gates remain. Every installed module matched its frozen source; all 23 build inputs, 11 capture fixtures and the harness matched at completion.

The wheel contained 21 Python modules and four metadata files, measured **98,936 bytes**, and had SHA-256 `5cc6eb6862738262c29cbe627b4f590ccbcbbc5be88c066b94187addae821738`. It was not published or retained as a release. Temporary wheel, environment, staging and synthetic evidence were removed. Recorded subprocess durations sum to 4.4774 seconds, excluding harness bookkeeping.

The installed fixture independently retained six measurements/two originals/eight attempts and first-committing sequences `[1, 1, 1, 5, 5, 8]`, exact raw/tick/configuration/lifecycle context, missing-phase uncertainty and full failure/retry history. State mismatch, genuine schema-1 input with its own matching hashes, separate v2 input, exported JSON and completed-directory reuse were refused without modifying inputs/outputs. The installed verifier reported internal consistency with `ledger_reverified: false`. Python socket audit hooks rejected network operations; these are validation instrumentation, not OS isolation.

## Failed experiments and corrections

| Experiment | Observed issue and correction |
|---|---|
| Publication fault injection | Initial 32-test run passed in 0.043 seconds. A 34-test run in 0.026 seconds had one failure and one error after a completion link succeeded but raised/was interrupted. Cleanup wrongly treated the bundle as unpublished. The publisher now observes its own completed marker before cleanup; 35 focused tests passed in 0.033 seconds. |
| First strict-contract tests | 34 tests in 3.098 seconds had two fixture assertion failures: `{}` is unsupported/skipped rather than rejected, and the intended oversized request was only 64,993 bytes. The fixtures now use invalid JSON and a genuinely oversized valid request. Final 35 passed in 3.135 seconds. The first raw log was not retained separately; the note records this limitation. |
| First independent WAL test | 23 tests in 3.319 seconds had one error because an idle connection did not hold a read transaction; SQLite checkpointed/deleted the expected WAL. The fixture now explicitly begins and reads before the writer appends. Final 29 passed in 10.063 seconds; both exact records are retained. |
| Root contract review | A manifest phase reason was not required to equal the request's phase reason. The strict equality check and a regression that updates dependent hashes were added before the final suite and package run. This was a review-discovered contract omission; no separate failed runtime execution is claimed. |

Root integration, the read-only verifier, the current historical comparison, the bridge demonstration and the extended installed-package run passed on their first executed runs. Expected negative cases are successful refusal tests, not unsuccessful builds. Previous versions' failed experiments remain in their original records.

## Remaining limits and next task

This is a generic private offline prototype. There is no deployed Wazuh/LibreNMS service, live collector, VM appliance, real capture/restart/reset/restore result, production detection-quality comparison, source authentication or complete coverage claim. C4–C10 remain unexecuted capture plans. The unchanged example detector retains its known false positive and missed case.

Python 3.11 and Windows have not run. Network filesystems, hostile owner races, crash/power-loss durability, clean-OS installation, build-dependency resolution, source distributions, signed/reproducible builds and visual browser rendering remain unverified. Parent directories are trusted operator choices. Publication is atomic at the marker, not the entire directory; read-only SQLite can use normal WAL/shared-memory machinery. Existing browser/hypervisor capability failures were not repeated. Hosted CI remains manual-only and undispatched.

The next bounded offline priority is checking an archived schema-1 snapshot against its retained original prefix during later schema-2 reads. An independent source review confirms this extra cross-check is still unimplemented; the acceptance plan is [saved here](../validation/NEXT-OFFLINE-REVIEW-2026-12-12.md). It must preserve historical bytes and allow legitimate later sources/configurations/attempts without inferring chronology from timestamps. After that, recorded LibreNMS API fixture design remains available before any live deployment. The exact continuation prompt is in [NEXT-STEPS.md](../NEXT-STEPS.md).
