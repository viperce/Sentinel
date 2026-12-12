# Sentinel — an evidence-first monitoring integration lab

**Version 0.0.5 · private development · offline prototype.** A general-purpose, locally controlled security and infrastructure monitoring project. Priory is the first intended pilot. The core has no school-specific network settings and does not require an AI provider.

The source-lifecycle implementation checkpoint passes 324 regression tests. Final demonstration, packaging evidence and handoff documentation for 0.0.5 are being completed; earlier 0.0.4 validation records remain dated historical evidence.

The current deliverable is a working **offline integration laboratory**, with bounded file import, explicitly configured original-event provenance, durable collection-failure accounting, deterministic example detections, transactional SQLite evidence, local HTML reports, and backup verification. A complete SIEM, production collector, deployable VM, and operational integrations remain future milestones.

## Start or resume here

- [Progress and completed checkpoints](docs/PROGRESS.md)
- [Next steps and session handoff](docs/NEXT-STEPS.md)
- [Primary-source platform review](docs/research/PLATFORMS-2026-12-11.md)
- [Network and investigation tools review](docs/research/NETWORK-2026-12-11.md)
- [Offline contract and limits](docs/OFFLINE-LAB.md)
- [Versioned collection and provenance contract](docs/COLLECTION-LAB.md)
- [Wazuh isolated-lab runbook](docs/lab/WAZUH-LAB.md) and [acceptance gates](docs/lab/ACCEPTANCE.md)
- [Development boundaries](AGENTS.md)

## What works today

| Capability | Implemented scope |
|---|---|
| Input | Local JSONL files; original normalized v2 fixtures, or a narrow Wazuh Windows export adapter |
| Identity | Configured organisation/site namespace, source instance, agent/computer binding and explicit account mapping |
| Wazuh mapping | Windows Security 4624/4625 observations; source event time, stable record identity and duplicate wrapper suppression |
| Original observations | v3 envelopes retain deliveries separately; explicitly shared original stream/generation/native IDs deduplicate across collectors |
| Collection health | Configured source inventory, unknown/stale/degraded/current states, separate original-event and import freshness, injected clock |
| Source lifecycle | Versioned configurations, explicit retirement/reactivation, revision checks and preserved historical evidence/failures |
| Failure accounting | Bounded rejected/failed attempt receipts; rejected batches contribute no partial evidence; retries cannot hide failures |
| Example rules | Repeated failed authentication followed by success; reported backup/device health events |
| Evidence | Canonical records, source-line SHA-256 fingerprints, batch accounting, deterministic finding IDs and rule version |
| Storage | Atomic import, conflict rejection, idempotent retry, bounded recomputation on late input, consistency checks |
| Presentation | Self-contained HTML with escaped values, evidence links and explicit unknown live coverage |
| Recovery | SQLite backup and verification of a restored copy |
| Compatibility | Collection schema 1 remains readable; explicit copy upgrade creates schema 2 without replacing the original |
| Validation | Standard-library tests, independent adversarial review and synthetic benchmark tooling |

Wazuh, LibreNMS, Suricata and other engines have **not** been installed or tested against live telemetry in this environment. Input fixtures are synthetic. This prototype is not yet OCSF-compatible and does not execute Sigma rules. Its example rules do not establish compromise or production detection accuracy.

## Run the new collection demonstration

Requires Python 3.11+ with SQLite; runtime dependencies are all in the standard library. From the repository root:

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/demo_collection.py --directory local-data/collection-demo
```

The output directory must be new. Open `local-data/collection-demo/collection-report.html` locally. The demonstration also writes a verified JSON export, ledger, consistent backup and command/acceptance record. On Windows, `py -3` can replace `python3`.

Expected synthetic result: **6 original observations, 11 delivery records, 3 review findings and 5 import attempts**. One attempt is rejected; a subsequent retry cannot clear that failure. At the fixed demonstration clock, one source is degraded, two have current file evidence and one registered source remains unknown. Live coverage remains unknown for every source.

This new path uses `python3 -m sentinel collection ...` and a separately identified database format. The original commands below still read older evidence. There is no automatic migration, combined cross-store analysis, inferred log generation or live collection. See [collection commands and limits](docs/COLLECTION-LAB.md), the [example report](docs/examples/collection-report.html), and [the provenance experiment](docs/validation/provenance-2026-12-12.json).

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

This is a bounded, single-operator file-analysis tool: at most 10,000 input lines, 64 KiB per adapter record and 16 MiB per file. The new collection ledger allows 10,000 original observations, 50,000 delivery envelopes, 1,000 sources, 1,000 attempts and 1,000 committed batches per scope. Rejection details retain at most 20 safe line/code samples per attempt. Bounds fail closed without deleting history. The earlier v2 store retains its documented limits, and the original replay reader retains its smaller 16-KiB line limit. There is no listener, live poller, background scheduler, agent rollout or response action.

Namespace separation is not authentication or multi-tenant access control. Database hashes and consistency checks detect certain accidental or incomplete alterations; an attacker who controls the database can rewrite both content and hashes. Keep original source files separately if original payload preservation is required. Source-line fingerprints alone cannot reconstruct them.

## Publication and ownership

The working name and the original-code licence remain open decisions before public release. No upstream package is bundled. Upstream source code, images, rule sets, feeds and data retain their own terms. Research includes projects that are commercial or partly source-available; inclusion in a comparison is not approval to redistribute them.

Keep deployment-specific configuration in a separate private repository and keep secrets outside Git altogether. See [security boundaries](docs/SECURITY.md). GitHub is the durable source of project code, decisions, test evidence and continuation notes.
