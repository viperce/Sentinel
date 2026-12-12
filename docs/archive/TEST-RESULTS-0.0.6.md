> Archived 0.0.6 report. Original results and version labels are retained; relative links are adjusted for this directory. Current validation is in [TEST-RESULTS.md](../TEST-RESULTS.md).

# Test results — 0.0.6 timestamp compatibility and capture fixtures

## Latest executed validation

Date: **12 December 2026**. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. Inputs were synthetic/local. No production source, upstream appliance, hosted CI or paid resource was used.

| Check | Observed result |
|---|---|
| Current-head 0.0.5 baseline | **331 passed in 2.171 seconds**; project checks passed; starting tree clean |
| Final captured regression suite | **401 passed in 2.588 seconds**, zero failures/errors/skips |
| Independent timestamp regressions | 23 passed; focused final run 0.135 seconds |
| Pure capture contract tests | 19 passed in 0.022 seconds |
| Independent capture/loader/CLI review | 28 passed in 0.036 seconds |
| Development metadata and fixture checks | Passed; version 0.0.6, no external runtime dependencies |
| Pinned 0.0.5 historical reference | Four reference-construction checks and **28 current compatibility checks passed** |
| Capture demonstration | **12 acceptance checks passed across 11 CLI commands**, covering all ten manifests |
| Installed 0.0.6 wheel | **44 acceptance checks passed across 49 commands**; all 32 preceding package gates retained |
| Legacy compatibility modules | `adapters.py`, `replay.py`, `journal_v1.py` byte-identical to the pinned 0.0.5 baseline |

The 70 new unit tests are 23 timestamp, 19 pure capture and 28 independent capture tests. They are included in 401, not additional to it. The final unit-test subprocess wall time was **2.729841 seconds**. An earlier integrated 401-test run passed in 2.427 seconds; the captured final run is the authoritative version-specific log. Test durations are development observations, not ingestion throughput or capacity benchmarks.

Baseline commit: [`fac2928ed9e4c1b55daa936e586a3c856124a48d`](https://github.com/gregvaneyk/Priory-Sentinel/commit/fac2928ed9e4c1b55daa936e586a3c856124a48d). The collection timestamp implementation was saved incrementally as [`234e2d87f22e5b3dc8cd50644c47f4734778d853`](https://github.com/gregvaneyk/Priory-Sentinel/commit/234e2d87f22e5b3dc8cd50644c47f4734778d853); capture, historical evidence and final handoff follow it. Exact current source hashes are in the validation files rather than an assumed unchanged branch name.

## Reproduce and inspect

Run from the repository root. Every result/output path below must be new; use different names for another run.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_capture.py --directory local-data/capture-demo-NEW
python3 scripts/check_historical_compatibility.py --output local-data/historical-NEW.json --date 2026-12-12
python3 scripts/validate_package.py --output local-data/package-NEW.json --date 2026-12-12
```

The historical harness requires the pinned commit to be present in local Git; it does not fetch it. The package harness requires the already installed build tools listed in its record and performs no dependency download. Parent directories for result files must exist. Do not rerun every experiment without a material change or verification need.

Current evidence:

- [Verified private GitHub implementation checkpoint](../validation/remote-checkpoint-0.0.6-2026-12-12.json): 155 remote blobs matched the local index and working bytes before the documentation-only follow-up retaining this record.

- [Final test summary and source fingerprints](../validation/test-summary-capture-0.0.6-2026-12-12.json), [complete unit output](../validation/unit-tests-capture-0.0.6-2026-12-12.txt), and [project checks](../validation/project-checks-capture-0.0.6-2026-12-12.txt).
- [Timestamp review](../validation/TIMESTAMP-REVIEW-2026-12-12.md) and [capture review](../validation/CAPTURE-REVIEW-2026-12-12.md).
- [Historical compatibility method](../validation/HISTORICAL-COMPATIBILITY-2026-12-12.md), [successful exact record](../validation/historical-compatibility-0.0.6-2026-12-12.json), and [first unsuccessful harness record](../validation/historical-compatibility-first-attempt-2026-12-12.json).
- [Capture demonstration with commands, assessments and hashes](../validation/capture-demo-0.0.6-2026-12-12.json).
- [Installed package method/results](../validation/PACKAGE-CAPTURE-0.0.6-2026-12-12.md) and [complete 44-check/49-command record](../validation/package-capture-0.0.6-2026-12-12.json).

The preceding [0.0.5 report](../archive/TEST-RESULTS-0.0.5.md) is archived without relabelling it as a new execution. Its 19-check lifecycle demonstration, nine-check collection demonstration and earlier package/operator walkthrough remain historical records. Current unit and installed-package checks exercise their preserved behavior. The [0.0.4](../archive/TEST-RESULTS-0.0.4.md), [0.0.3](../archive/TEST-RESULTS-0.0.3.md) and [0.0.2](../archive/TEST-RESULTS-0.0.2.md) reports also remain dated evidence.

## Timestamp contract and historical preservation

Only the collection Wazuh source-time path accepts equivalent eight/nine-digit zero padding. For example, `.0730815Z`, `.07308150Z` and `.073081500Z` represent the same supported time and seventh tick. The collection helper makes a detached parser view; raw input/line fingerprints still describe the exact original bytes. Existing zero-to-seven-digit event identities, wrapper suppression, original-content conflict checks and skip-before-time-validation behavior are preserved.

Nonzero precision beyond the seventh digit, more than nine digits, malformed dates/offsets, unknown `-00:00`, non-ASCII digits and trailing data remain refused. Receipt-time and normalized-v2/core parsing remain limited to six digits. The legacy top-level Wazuh adapter remains limited to seven. The identity/rule/schema constants were not bumped. See [the decision and version rationale](../TIMESTAMP-COMPATIBILITY.md).

Independent tests cover equivalent UTC/offset spellings, nonzero seventh ticks and boundary values, literal earlier event/batch fingerprints, duplicate deliveries, caller immutability, unchanged raw hashes, forwarding, conflicts, retry freshness and A → B → A configuration history. Unsupported finer precision is refused rather than rounded.

The historical harness reconstructs the complete 0.0.5 package from its pinned Git commit and uses separate isolated worker processes. It creates the original v2 evidence format and collection schemas 1 and 2 with supported events, retries, rejected padded input, read failures and lifecycle changes. Current reads match complete reference views and original SQL column values. Read/backup operations preserve quiescent source bytes. Backup and copy migration preserve earlier events, findings, evaluation IDs and exact historical records; missing old registration times stay null.

New imports of a previously rejected padded file add their own successful attempt while preserving the complete earlier attempt prefix. Eleven old timestamp identity cases match the executed reference exactly. The historical experiment uses 11 loaded runtime modules; their hashes still match the final code. Its unused copied CLI file predates the capture command, so the historical record does not claim to exercise capture CLI behavior. The installed-package experiment separately covers the final 17-module package.

Historical evidence does not need reparsing or in-place migration for this spelling extension. Current receipts do not retain a separate parser-build fingerprint; exact build/source provenance is external in these validation records. A future wider parser-profile change must address that limitation without rewriting old receipts. The detector still correlates at microsecond precision; retained 100 ns evidence does not make it order events within a tied detector microsecond.

## Capture fixtures and assessment behavior

The strict manifest describes four separate stages: native, archive, alerts and Sentinel. Each artifact has declared exact bytes, SHA-256 and record count. Records bind to the configured scope/source and reviewed original namespace/generation. Exact stage/phase inventories, semantic conflicts, uint64 native IDs, optional times and the seventh tick are validated. Missing observations are never converted into empty successful samples.

| Case | Observed synthetic assessment |
|---|---|
| C1 | Four originals match across four stages; archive has five measurements with one duplicate |
| C2 | One original retains its seventh tick across stages; alerts contain three measurements/two duplicates |
| C3 | Three originals match globally between native and Sentinel; one delayed delivery crosses phases and one duplicate remains visible. The missing archive phase keeps affected aggregate comparisons unknown |
| C4–C10 | Contract-valid unexecuted plans; no measurement artifacts, stage counts null and comparisons unknown |

All cases retain `coverage: unknown` and `real_capture_executed: false`. Observed set differences retain unknown causal classification; even equal samples cannot establish a delivery denominator or complete coverage. Phase aggregation requires every segment to be present in both compared stages. Selection labels and operator-reviewed generations remain explicit.

The local loader opens only declared opaque artifact IDs, verifies bounds and refuses symlink/non-regular leaf inputs. Independent tests exercise actual symlinks and a FIFO, missing/oversized inputs, path-like IDs, output overwrite refusal, semantic/time boundaries and a successful CLI run while socket creation was blocked. Artifact parents remain trusted operator-selected directories. Linux filesystem observations do not establish Windows or hostile filesystem-owner behavior.

Limits: 64-KiB manifest; at most four artifacts, 1 MiB/1,000 records each; 4 MiB/4,000 records total; 16-KiB record lines; 32 reviewed origins; one-day half-open source-time window; at most 20 detailed identities per result category with omitted totals retained. These bounds do not claim that all combinations at their maxima were stress-tested.

The measurement format is normalized synthetic JSONL. There is no native EVTX/XML parser, arbitrary Wazuh-export converter, verified-ledger conversion bridge or real restart/reset/restore execution. [The proposed bridge](../CAPTURE-BRIDGE-DESIGN.md) is the next bounded offline task, not a completed feature.

## Installed-package evidence

The final harness used already available setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2. It built a private local wheel, installed it without dependency resolution into a fresh virtual environment, and ran isolated Python outside the checkout. All **17 packaged and installed module bytes** match the frozen source. All **19 build inputs**, 11 copied fixture inputs and the harness stayed unchanged through the recorded run and final fingerprint check.

Wheel: `sentinel_lab_prototype-0.0.6-py3-none-any.whl`, **79,662 bytes**. SHA-256:

```text
7d45bbf212989e0dc769a4f7a8c6d987d6be83490126e21816e041362b35b23f
```

The 44 checks retain all 32 previous package gates and add installed collection-versus-legacy timestamp behavior, identity/tick/raw-byte preservation, C1/C3/C4 capture assessments, copied-fixture integrity and output refusal. Five commands deliberately exit 2: rejected import, blocked retired import, legacy padded-time rejection, capture overwrite and fingerprint mismatch. These are successful negative checks, not unexpected failures.

The run completed on its first execution with no unexpected failure. Temporary build, wheel, environment and evidence files were removed. The retained record contains commands, output and fingerprints, not a published package. Audit hooks rejected Python socket operations without replacing the socket class; this is validation instrumentation, not operating-system isolation.

## Failed experiments and limitations

The first historical compatibility harness passed four reference-construction checks but could not serialize an immutable `mappingproxy` accounting value. It correctly recorded `failed`, `completed: false`, and never ran the current-code comparison. Copying that accounting mapping to an ordinary dictionary fixed the harness. No runtime Sentinel change was required. The corrected run passed four reference and 28 current checks; its workers took 0.376368 and 0.269935 seconds respectively. The unsuccessful record is retained above.

No new runtime defect was confirmed by the independent timestamp/capture reviews. Expected rejection/conflict tests are separately identified. Earlier lifecycle integration failures and browser/tooling limitations remain in their dated records; they were not erased or relabelled.

Unvalidated boundaries remain: Python 3.11 and Windows execution, clean-OS/dependency-resolution or source-distribution installation, signed/reproducible builds, actual browser rendering, power-loss/concurrent-hostile-filesystem behavior, live Wazuh output shapes, real captures/restarts/resets/restores, source authentication and operational monitoring. Docker/Podman/QEMU and usable browser binaries were unavailable in earlier checks; no renewed capability was assumed and those failed launches were not repeated. Hosted CI remains manual-only and undispatched.

This work does not improve or validate the toy detector's production precision/recall. Its known typing-mistake false positive and stolen-password first-success miss remain. No public release, deployable VM or product-superiority claim follows from these results.
