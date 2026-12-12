# Ledger-to-capture design and implementation

Status: **implemented in 0.0.7**. The original proposal below was reviewed against 0.0.6 on 12 December 2026 and is retained as the design history. The [operator guide and exact implemented contract](LEDGER-CAPTURE.md) cover the strict declaration/sidecar, first-commit mapping, completed-bundle publication and subsequent read-only bundle verification. This work follows the [timestamp correction](TIMESTAMP-COMPATIBILITY.md) and [synthetic capture assessor](CAPTURE-FIXTURES.md); it requires no live source, production credentials or upstream service.

## Purpose

Current capture fixtures contain declared normalized measurements. Their hashes prove which bytes were assessed, but not that those measurements were correctly derived from stored evidence. The next bounded step should derive the **Sentinel stage** from a verified collection-ledger snapshot and preserve a trace from every generated measurement back to its envelope, configuration and import attempt.

Begin with explicitly declared **synthetic Wazuh fixture ledgers**, one selected source and scope, and collection database schema 2. Keep native/archive/alerts stages missing unless independently supplied evidence exists. An arbitrary offline ledger must not be relabelled synthetic merely because it is local. Real capture remains a separate later gate.

## Proposed input and verification boundary

Use the existing read-only `journal.snapshot(path, scope, now=...)` verification path. Examine a single returned consistent snapshot, rather than making separate reads that could cross an append. Reject invalid ledger state before producing any output. Require explicit source, scope, bounded original-event window and synthetic provenance declaration.

Do not initially accept arbitrary export JSON as verified. `collection export` creates a verified snapshot at export time, but the project has no independent reader that revalidates a subsequently edited export document. A `state_sha256` or `verified` label in caller-controlled JSON is insufficient. A separate strict export verifier can be considered later.

Record the snapshot's logical state and evaluation fingerprints. A hash of the SQLite main file alone does not necessarily identify the snapshot when committed WAL data or concurrent writers exist. These fingerprints remain local consistency evidence, not authentication or immutable custody.

## Mapping and provenance

Use retained `envelopes`, aligned `envelope_contexts`, `batch_contexts`, historical `configuration_versions` and attempts. Projected detector events do not retain every delivery field or the separate seventh fractional tick.

| Capture measurement | Required source |
|---|---|
| Scope and original identity | Envelope scope, origin namespace/generation and native ID |
| Source time and seventh tick | Canonical envelope event timestamp plus `submicrosecond_tick` |
| Event type, principal, asset, logon type | Retained envelope fields, with unknown optional values left null |
| Upstream receipt | Envelope `received_at`, retaining null when absent |
| Local attempt time | First successful receipt that committed that envelope's batch |
| Segment | Explicit `whole`, or a separately reviewed attempt-sequence-to-phase mapping |

An identical batch retry must not create another measurement delivery or move its original import into a later phase. Repackaged input that produced separately retained envelopes can preserve those actual duplicate delivery records. Do not substitute the latest retry timestamp for the original commit time.

Capture schema 1 has no fields for historical configuration revisions or failed attempts. Keep it strict; do not add undeclared fields. Define a separate bounded, versioned conversion/provenance sidecar with:

- Conversion contract version, source scope/identity, explicit synthetic declaration, selection/window/phase plan and logical snapshot fingerprints.
- A line-to-envelope mapping with original envelope digest, batch identity, historical configuration version, first committing attempt sequence/lifecycle revision and retained raw-reference fingerprints.
- The selected source's retained configuration/lifecycle history and imported, rejected, failed and retry receipts. State exactly whether this accounting covers all retained source attempts or a separately declared attempt interval.
- Exact generated artifact hashes/byte/record counts and the assessor's unknown-coverage result.

A failed read has no original-event timestamp. Filtering failure history by the observation window would silently erase relevant failures. The first design should retain all known attempts for the selected source, subject to an explicit sidecar bound, while separately describing the selected observation window. Retirement must not remove earlier evidence or receipts.

## Bounded first contract

Start with Wazuh-only source history. The capture schema requires canonical unsigned-64 decimal native IDs; normalized-v2 sources may use arbitrary identifiers. Refuse mixed or unsupported historical adapter configurations until an explicit extension defines their semantics. Inspect historical versions, not only the current source configuration.

Keep current capture limits: at most 1,000 measurements/1 MiB for a stage and a maximum one-day window. The ledger supports larger histories, so an oversized selected result must fail explicitly rather than be truncated. Define an independent sidecar bound before implementing it. Preserve the seventh tick at both half-open window boundaries.

Default to segment `whole`. Before/during/after requires an explicit plan over attempt sequences; tied/regressed clocks cannot assign phases. Do not infer restarts, missing phases, new generations, native-log continuity, delivery loss or completeness from imported records.

Validate the generated manifest/artifact with the existing pure assessor before publication. Use a new output bundle, preserve existing files, document staging/cleanup behavior and leave no apparently complete bundle on a failed conversion. Original input/database bytes must remain unchanged where quiescent; a concurrent external writer is a separate boundary.

## Meaningful acceptance cases

1. Derive a small synthetic Wazuh ledger's Sentinel stage and verify every line's exact envelope/configuration/first-attempt mapping. Native/archive/alerts remain missing and comparison coverage remains unknown.
2. Preserve the seventh tick and equivalent padded source times. Raw fingerprints remain those stored from original bytes; the converter must not pretend to reconstruct absent raw payloads.
3. Retry a batch, repackage the same original, change configuration A → B → A, retire/reactivate, and import genuinely new evidence. Retain correct original delivery counts and first-commit phase bindings through all operations.
4. Retain prior failed/rejected receipts even when their input time is absent or outside the selected original-event window. Preserve older configurations and original generations explicitly.
5. Exercise tied/regressed clocks, delayed deliveries, missing phases, uint64 boundaries, unsupported/mixed adapters, out-of-window records and output/size limits.
6. Tamper with ledger evidence, configuration context or receipts; verify refusal before output. Test existing/symlink output refusal and injected publication failure without destroying input or another publisher's result.
7. Preserve the 401-test 0.0.6 baseline and existing installed-package/historical compatibility contracts. Broaden validation only where a changed runtime module makes it necessary.

## Inspected implementation

This proposal came from read-only review of [journal snapshots](../sentinel/journal.py), [collection export](../sentinel/collection_cli.py), [envelopes](../sentinel/envelope.py), [capture schema/comparisons](../sentinel/capture.py) and [the declared-file loader](../sentinel/capture_cli.py). That original design review did not implement a converter. The subsequent 0.0.7 implementation adds [the database bridge](../sentinel/bridge.py), [strict request/provenance contract](../sentinel/bridge_contract.py), [bounded publisher](../sentinel/bundle.py) and [read-only completed-bundle verifier](../sentinel/bundle_verify.py). Arbitrary exported-ledger JSON and real laboratory capture remain outside this contract.
