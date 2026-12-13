# Sentinel — an evidence-first monitoring integration lab

**Version 0.0.10 · private development · offline prototype.** A general-purpose, locally controlled security and infrastructure monitoring project. Priory is the first intended pilot. The core has no school-specific network settings and does not require an AI provider.

Version 0.0.10 adds an **optional local execution-provenance inspector** for one synthetic LibreNMS assessment. It binds exact manifest, response and assessment bytes; optionally reproduces the complete assessment with the current parser; and keeps declared producer files separate from unknown historical ingestion and current executed builds. It preserves every earlier assessment, identity and ledger format. See [the strict descriptor and assurance contract](docs/EXECUTION-PROVENANCE.md).

The retained 0.0.8 work strengthens verification of migrated ledgers: each selected-scope inspection reconstructs the retained original schema-1 state and compares it with the archive inside the same transaction. Original sources with no attempts, failures/rejections/retries and valid later changes remain intact; inconsistent historical relationships are refused without rewriting evidence. Its saved 0.0.8 suite passed **570 tests**; current validation is recorded in the test report. See [the migration-prefix contract](docs/MIGRATION-PREFIX.md), [test report](docs/TEST-RESULTS.md) and [progress](docs/PROGRESS.md).

Version 0.0.9 adds a bounded **synthetic local LibreNMS recording validator** and deterministic device/fault observations. It preserves explicit configuration/lifecycle context, complete unsuccessful attempt/retry/replay accounting, exact response hashes/item references, separate timestamp profiles and unknown coverage. It does not poll a server or mutate incidents. See [the recording contract](docs/LIBRENMS-RECORDINGS.md) and [executable fixtures](fixtures/librenms/README.md).

The existing ledger-to-capture bridge preserves original identities, seventh fractional ticks, raw references, historical source configurations and the first successful committing attempt. Its strict sidecar retains failure/retry history; saved bundles have a separate read-only consistency verifier. Legacy timestamp and ledger contracts remain intact. See [the bridge guide](docs/LEDGER-CAPTURE.md) and [timestamp profiles](docs/TIMESTAMP-COMPATIBILITY.md).

The current deliverable is a working **offline integration laboratory**, with bounded file import, explicitly configured original-event provenance, durable collection-failure accounting, deterministic example detections, transactional SQLite evidence, local HTML reports, and backup verification. A complete SIEM, production collector, deployable VM, and operational integrations remain future milestones.

## Start or resume here

- [Progress and completed checkpoints](docs/PROGRESS.md)
- [Next steps and session handoff](docs/NEXT-STEPS.md)
- [Primary-source platform review](docs/research/PLATFORMS-2026-12-11.md)
- [Network and investigation tools review](docs/research/NETWORK-2026-12-11.md)
- [Offline contract and limits](docs/OFFLINE-LAB.md)
- [Versioned collection and provenance contract](docs/COLLECTION-LAB.md)
- [Source lifecycle, compatibility and copy-upgrade guide](docs/SOURCE-LIFECYCLE.md)
- [Retained migration-prefix consistency](docs/MIGRATION-PREFIX.md)
- [Windows source timestamp compatibility](docs/TIMESTAMP-COMPATIBILITY.md)
- [Synthetic capture/restart fixture comparisons](docs/CAPTURE-FIXTURES.md)
- [Verified synthetic ledger-to-capture bridge](docs/LEDGER-CAPTURE.md)
- [Wazuh isolated-lab runbook](docs/lab/WAZUH-LAB.md) and [acceptance gates](docs/lab/ACCEPTANCE.md)
- [Development boundaries](AGENTS.md)

## What works today

| Capability | Implemented scope |
|---|---|
| Input | Local JSONL files; original normalized v2 fixtures, or a narrow Wazuh Windows export adapter |
| Identity | Configured organisation/site namespace, source instance, agent/computer binding and explicit account mapping |
| Wazuh mapping | Windows Security 4624/4625 observations; source event time, stable record identity and duplicate wrapper suppression |
| Source time | Collection accepts equivalent 8/9-digit zero padding; retains the seventh tick and refuses unsupported finer precision |
| Original observations | v3 envelopes retain deliveries separately; explicitly shared original stream/generation/native IDs deduplicate across collectors |
| Collection health | Configured source inventory, unknown/stale/degraded/current states, separate original-event and import freshness, injected clock |
| Source lifecycle | Versioned configurations, explicit retirement/reactivation, revision checks and preserved historical evidence/failures |
| Failure accounting | Bounded rejected/failed attempt receipts; rejected batches contribute no partial evidence; retries cannot hide failures |
| Example rules | Repeated failed authentication followed by success; reported backup/device health events |
| Evidence | Canonical records, source-line SHA-256 fingerprints, batch accounting, deterministic finding IDs and rule version |
| Storage | Atomic import, conflict rejection, idempotent retry, bounded recomputation on late input, consistency checks |
| Presentation | Self-contained HTML with escaped values, evidence links, configuration/audit history and explicit unknown live coverage |
| Recovery | SQLite backup and verification of a restored copy |
| Compatibility | Collection schema 1 remains readable; explicit copy upgrade creates schema 2 without replacing the original; later verification cross-checks the archived original prefix |
| Capture fixtures | Explicit native/archive/alert/Sentinel sample comparison; missing phases and real coverage stay unknown |
| Ledger bridge | Verified schema-2 synthetic Wazuh ledger to Sentinel measurements; exact snapshot pins, first-commit context and complete retained source-attempt history |
| Capture bundles | Bounded no-overwrite publication with a completion marker; subsequent read-only byte and provenance consistency checks |
| Execution provenance | Optional strict assessment descriptor, exact bounded module declarations and explicit current reassessment; no execution attestation or inferred old builds |
| Validation | Standard-library tests, independent adversarial review and synthetic benchmark tooling |

Wazuh, LibreNMS, Suricata and other engines have **not** been installed or tested against live telemetry in this environment. Input fixtures are synthetic. This prototype is not yet OCSF-compatible and does not execute Sigma rules. Its example rules do not establish compromise or production detection accuracy.

## Inspect optional assessment provenance

Requires Python 3.11+ and standard-library runtime dependencies. The committed
assessment is entirely synthetic and retains its original recording files:

```bash
python3 -m sentinel provenance inspect --assessment fixtures/execution-provenance/complete.assessment.json --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel provenance inspect --assessment fixtures/execution-provenance/complete.assessment.json --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete --descriptor fixtures/execution-provenance/complete.unknown.json --reassess
```

The first command measures artifact references with an unknown build. The second
checks a supplied descriptor and reproduces the entire assessment, including
failure/retry/replay and configuration/lifecycle context. Both retain unknown
coverage and historical ingestion builds. A declared module inventory remains a
declaration even when optional supplied file bytes match. No module named by a
descriptor is imported or executed, and no ledger or incident is changed.

Inspect the separate `validation.artifact_binding`, `assessment_semantics` and
`module_inventory` fields. A default binding result does not verify observation
meaning; `--reassess` is required to check complete current reproducibility.
Neither authenticates the original producer or source. Optional `--output NEW_FILE`
refuses an existing file; all evidence inputs are read-only. The independent
assessment raw/canonical cap is 128 MiB, measured against large synthetic context
expansion; overflow is refused without truncation. See [format and bounds](docs/EXECUTION-PROVENANCE.md)
and [synthetic cases](fixtures/execution-provenance/README.md).

## Assess the synthetic LibreNMS recordings

Requires Python 3.11+ and standard-library runtime dependencies:

```bash
python3 -m sentinel librenms assess --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel librenms assess --manifest fixtures/librenms/attempts/manifest.json --artifacts fixtures/librenms/attempts
```

The complete fixture has two successful visible-query attempts and seven observations. The attempts fixture retains eleven entries (ten distinct attempts plus an exact replay), including five failed and one rejected attempt; it emits three observations. An accepted recording exits 0 even when it contains unsuccessful attempts; inspect `counts` and `receipts`. Fatal provenance, integrity, path or limit errors exit 2. Optional `--output NEW_FILE` refuses an existing destination.

This is synthetic local response processing, not live LibreNMS installation or collection. Fault state 0 is an upstream clear claim; no incident is resolved. All population/transition coverage remains unknown, and cross-endpoint references are not treated as an atomic snapshot. Original response bodies are read without alteration. Body hashes and fixture-author assertions do not prove source authenticity or synthetic origin. See [the exact schema, bounds and refusal behavior](docs/LIBRENMS-RECORDINGS.md).

## Run the ledger-to-capture demonstration

Requires Python 3.11+ and standard-library runtime dependencies. Choose a new directory:

```bash
python3 scripts/demo_bridge.py --directory local-data/bridge-demo
python3 -m sentinel capture verify-bundle --bundle local-data/bridge-demo/whole
python3 -m sentinel capture assess --manifest local-data/bridge-demo/phased/manifest.json --artifacts local-data/bridge-demo/phased
```

The saved **0.0.7** demonstration passes **19 acceptance checks through 28 CLI commands**. It derives eight measurements for three originals while preserving nine selected-source attempts, including rejected/failed reads, retries and a failure outside the event window. Three configuration versions and five lifecycle revisions survive retirement, reactivation and a return to an earlier policy. An explicit phase plan keeps an unavailable phase unknown. A verified backup produces byte-identical bundles after restore. Current regression and installed-package checks exercise the preserved bridge, including migrated-ledger inputs; dated demonstration records keep their original version labels.

`capture from-ledger` requires an explicit synthetic declaration and reviewed stream generations; it never infers them from a local file. Its request pins the verified whole-scope logical snapshot. Only the Sentinel stage is measured, with native/archive/alert stages uncollected. `capture verify-bundle` checks the saved files' internal consistency and explicitly reports `ledger_reverified: false`; neither command authenticates the original source. All real coverage remains unknown. See [the complete contract and limits](docs/LEDGER-CAPTURE.md), [saved example bundle](docs/examples/ledger-capture-bundle/manifest.json) and [exact demonstration record](docs/validation/bridge-demo-0.0.7-2026-12-12.json).

## Run the capture-fixture demonstration

Requires Python 3.11+ and standard-library runtime dependencies. Choose a new output directory:

```bash
python3 scripts/demo_capture.py --directory local-data/capture-demo
python3 -m sentinel capture assess --manifest fixtures/capture/C3.json --artifacts fixtures/capture/artifacts
```

Its saved **0.0.6** demonstration passes **12 acceptance checks through 11 CLI commands**. C1 compares four originals across four stages; C2 preserves a 100 ns original despite duplicate measurements; C3 matches delayed observations across restart phases while leaving its missing archive phase unknown. C4–C10 are explicitly unexecuted plans. All results retain `coverage: unknown` and `real_capture_executed: false`. Current regression and installed-package checks exercise the unchanged assessor; dated demonstration records retain their original version labels.

These files contain normalized synthetic measurements, not raw Windows/Wazuh captures. They establish comparison behavior, not a measured loss rate or a successful restart/reset/restore. Original stream generations remain explicit operator assertions. See [the schema and limits](docs/CAPTURE-FIXTURES.md) and [the saved demonstration](docs/validation/capture-demo-0.0.6-2026-12-12.json).

## Run the source lifecycle demonstration

Requires Python 3.11+ with SQLite and standard-library runtime dependencies. Python 3.12.16 is the executed validation environment.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_lifecycle.py --directory local-data/lifecycle-demo
```

Choose a new output directory, then open `local-data/lifecycle-demo/lifecycle-report.html` locally. The demonstration exercises versioned configuration, failure and retry history, retirement, blocked retired imports, reactivation, explicit log-generation changes, verified backup and an earlier collection-format upgrade. Its saved **0.0.5** run passed **19 acceptance checks through 23 CLI commands**. Final synthetic totals: **7 original observations, 13 deliveries, 1 review finding and 7 import attempts**, with one current collector and one separately retained retired source. A rejected attempt remains in history after successful recovery. All freshness claims use an explicit fixed laboratory clock. Current regression and installed-package checks exercise the preserved lifecycle behavior; older demonstration files retain their original version labels.

See the [saved lifecycle report](docs/examples/lifecycle-report.html), [upgraded earlier-format report](docs/examples/upgraded-collection-report.html), [complete experiment record](docs/validation/lifecycle-demo-0.0.5-2026-12-12.json), and [operator commands and rollback boundaries](docs/SOURCE-LIFECYCLE.md). HTML is self-contained; GitHub's file view shows its source, so download the raw file to open the report in a browser.

## Run the collection demonstration

Requires Python 3.11+ with SQLite; runtime dependencies are all in the standard library. From the repository root:

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_collection.py --directory local-data/collection-demo
```

The output directory must be new. Open `local-data/collection-demo/collection-report.html` locally. The demonstration also writes a verified JSON export, ledger, consistent backup and command/acceptance record. On Windows, `py -3` can replace `python3`.

Expected synthetic result: **6 original observations, 11 delivery records, 3 review findings and 5 import attempts**. One attempt is rejected; a subsequent retry cannot clear that failure. At the fixed demonstration clock, one source is degraded, two have current file evidence and one registered source remains unknown. Live coverage remains unknown for every source.

This path uses `python3 -m sentinel collection ...` and a separately identified database format. The original commands below still read older evidence. There is no automatic migration, combined cross-store analysis, inferred log generation or live collection. Explicit `collection upgrade` copies a **collection schema-1** ledger into a new schema-2 file; it does not convert the separate original **v2 evidence database**. See [collection commands and limits](docs/COLLECTION-LAB.md), the [earlier 0.0.4 example report](docs/examples/collection-report.html), and [the provenance experiment](docs/validation/provenance-2026-12-12.json).

## Run the compatible v2 demonstration

Requires Python 3.11 or newer with the standard `sqlite3` module. No external Python dependencies, administrative privileges, live credentials or network connections are required. Run from the repository root.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v

python3 -m sentinel import --config examples/wazuh-source.json --input fixtures/wazuh-windows.jsonl --database local-data/demo.sqlite
python3 -m sentinel import --config examples/health-source.json --input fixtures/normalized-health.jsonl --database local-data/demo.sqlite

python3 -m sentinel verify --database local-data/demo.sqlite --scope example-lab
python3 -m sentinel report --database local-data/demo.sqlite --scope example-lab --output local-data/demo-report.html
python3 -m sentinel export --database local-data/demo.sqlite --scope example-lab --output local-data/demo-evidence.json

python3 -m sentinel backup --database local-data/demo.sqlite --output local-data/demo-backup.sqlite
python3 -m sentinel verify --database local-data/demo-backup.sqlite --scope example-lab
```

On Windows, use `py -3` in place of `python3` when appropriate. No server process is started. Open the generated HTML file locally.

Expected result: **6 unique events, 3 findings for review, 2 unsupported records and 1 duplicate Wazuh wrapper**. Repeating an import adds zero new events. Report/export/backup paths must be new filenames; existing files are never overwritten by these commands. A rejected input batch exits with code 2 and leaves evidence unchanged. A failed first import does not create a database.

The original demonstration command remains available:

```bash
python3 -m sentinel.replay fixtures/synthetic-events.jsonl
```

## Design direction

Start with Wazuh as the endpoint-security baseline, one infrastructure monitor (LibreNMS first for network-heavy deployments; Zabbix remains an alternative), and an optional separate Suricata sensor. Evaluate case management, richer network metadata, threat intelligence and automation only when an observed workflow justifies the additional components. Current source pins and unresolved artifact checks are recorded in [deployment/candidates.json](deployment/candidates.json); unvalidated profiles are explicitly marked `not_deployable`.

Our original work should improve evidence handling, identity mapping, collection health, interoperability and operator workflow. Upstream detectors and pollers remain independently replaceable. Broader decisions are in [architecture](docs/ARCHITECTURE.md), [the roadmap](docs/ROADMAP.md) and [the benchmark plan](docs/BENCHMARKS.md).

## Operating limits

This is a bounded, single-operator file-analysis tool: at most 10,000 input lines, 64 KiB per adapter record and 16 MiB per file. The collection ledger allows 10,000 original observations, 50,000 delivery envelopes, 1,000 sources, 1,000 attempts and 1,000 committed batches per scope. It retains up to 100 configuration versions per source, 4,096 versions and 4,096 lifecycle operations per scope. Rejection details retain at most 20 safe line/code samples per attempt. The explicit copy upgrade is bounded to 100 scopes and 512 MiB with a ten-second backup progress deadline. Bounds fail closed without deleting history. The earlier v2 store retains its documented limits, and the original replay reader retains its smaller 16-KiB line limit. There is no listener, live poller, background scheduler, agent rollout or response action.

Capture assessment has separate limits: a 64-KiB manifest, four declared stage artifacts of at most 1 MiB/1,000 records each, a combined 4 MiB/4,000 records, and a maximum one-day sample window. It reads only declared regular files and refuses existing output destinations. The ledger bridge adds a 64-KiB request, a 512-MiB main-file-plus-existing-WAL preflight bound, a 16-MiB sidecar and a 20-MiB aggregate bundle bound. Overflow is refused rather than truncated. Output requires a new directory under a trusted existing parent and hard-link support; only a valid completion marker designates a published bundle. Directory synchronization results and any post-publication warnings are explicit. This is not a whole-directory atomic-rename or power-loss durability guarantee. No raw native-export converter or capture provenance authentication is implemented.

Namespace separation is not authentication or multi-tenant access control. Database hashes and consistency checks detect certain accidental or incomplete alterations; an attacker who controls the database can rewrite both content and hashes. Keep original source files separately if original payload preservation is required. Source-line fingerprints alone cannot reconstruct them.

## Publication and ownership

The working name and the original-code licence remain open decisions before public release. No upstream package is bundled. Upstream source code, images, rule sets, feeds and data retain their own terms. Research includes projects that are commercial or partly source-available; inclusion in a comparison is not approval to redistribute them.

Keep deployment-specific configuration in a separate private repository and keep secrets outside Git altogether. See [security boundaries](docs/SECURITY.md). GitHub is the durable source of project code, decisions, test evidence and continuation notes.
