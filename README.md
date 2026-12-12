# Sentinel — an evidence-first monitoring integration lab

**Version 0.0.6 · private development · offline prototype.** A general-purpose, locally controlled security and infrastructure monitoring project. Priory is the first intended pilot. The core has no school-specific network settings and does not require an AI provider.

Version 0.0.6 accepts equivalent eight/nine-digit zero-padded Windows source times in the collection path, preserving existing identities and the separate legacy adapter profile. It also adds bounded synthetic capture comparisons for the planned Wazuh laboratory. The current suite passes **401 tests**; a separately executed 0.0.5 reference confirms historical ledger compatibility. See the [test report](docs/TEST-RESULTS.md), [timestamp decision](docs/TIMESTAMP-COMPATIBILITY.md), [capture guide](docs/CAPTURE-FIXTURES.md) and [progress](docs/PROGRESS.md).

The current deliverable is a working **offline integration laboratory**, with bounded file import, explicitly configured original-event provenance, durable collection-failure accounting, deterministic example detections, transactional SQLite evidence, local HTML reports, and backup verification. A complete SIEM, production collector, deployable VM, and operational integrations remain future milestones.

## Start or resume here

- [Progress and completed checkpoints](docs/PROGRESS.md)
- [Next steps and session handoff](docs/NEXT-STEPS.md)
- [Primary-source platform review](docs/research/PLATFORMS-2026-12-11.md)
- [Network and investigation tools review](docs/research/NETWORK-2026-12-11.md)
- [Offline contract and limits](docs/OFFLINE-LAB.md)
- [Versioned collection and provenance contract](docs/COLLECTION-LAB.md)
- [Source lifecycle, compatibility and copy-upgrade guide](docs/SOURCE-LIFECYCLE.md)
- [Windows source timestamp compatibility](docs/TIMESTAMP-COMPATIBILITY.md)
- [Synthetic capture/restart fixture comparisons](docs/CAPTURE-FIXTURES.md)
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
| Compatibility | Collection schema 1 remains readable; explicit copy upgrade creates schema 2 without replacing the original |
| Capture fixtures | Explicit native/archive/alert/Sentinel sample comparison; missing phases and real coverage stay unknown |
| Validation | Standard-library tests, independent adversarial review and synthetic benchmark tooling |

Wazuh, LibreNMS, Suricata and other engines have **not** been installed or tested against live telemetry in this environment. Input fixtures are synthetic. This prototype is not yet OCSF-compatible and does not execute Sigma rules. Its example rules do not establish compromise or production detection accuracy.

## Run the capture-fixture demonstration

Requires Python 3.11+ and standard-library runtime dependencies. Choose a new output directory:

```bash
python3 scripts/demo_capture.py --directory local-data/capture-demo
python3 -m sentinel capture assess --manifest fixtures/capture/C3.json --artifacts fixtures/capture/artifacts
```

The demonstration passes **12 acceptance checks through 11 CLI commands**. C1 compares four originals across four stages; C2 preserves a 100 ns original despite duplicate measurements; C3 matches delayed observations across restart phases while leaving its missing archive phase unknown. C4–C10 are explicitly unexecuted plans. All results retain `coverage: unknown` and `real_capture_executed: false`.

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

Capture assessment has separate limits: a 64-KiB manifest, four declared stage artifacts of at most 1 MiB/1,000 records each, a combined 4 MiB/4,000 records, and a maximum one-day sample window. It reads only declared regular files and refuses existing output destinations. Operator-selected parent directories remain trusted. No raw-export conversion or capture provenance authentication is implemented.

Namespace separation is not authentication or multi-tenant access control. Database hashes and consistency checks detect certain accidental or incomplete alterations; an attacker who controls the database can rewrite both content and hashes. Keep original source files separately if original payload preservation is required. Source-line fingerprints alone cannot reconstruct them.

## Publication and ownership

The working name and the original-code licence remain open decisions before public release. No upstream package is bundled. Upstream source code, images, rule sets, feeds and data retain their own terms. Research includes projects that are commercial or partly source-available; inclusion in a comparison is not approval to redistribute them.

Keep deployment-specific configuration in a separate private repository and keep secrets outside Git altogether. See [security boundaries](docs/SECURITY.md). GitHub is the durable source of project code, decisions, test evidence and continuation notes.
