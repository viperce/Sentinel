# Verified ledger-to-capture bridge — 0.0.7

The bridge derives a bounded **Sentinel-stage** measurement sample from one verified collection-ledger snapshot. It preserves a trace from each output line to its stored envelope, raw references, historical configuration and first successful committing attempt. All retained attempts for the selected source accompany the sample, including failures, rejections and retries outside the observation window.

This implementation accepts explicitly declared **synthetic Wazuh fixture ledgers** in collection database schema 2. Native/archive/alert stages remain unmeasured. It does not capture traffic, parse native EVTX/XML, accept arbitrary export JSON as a verified database, infer resets or prove source authenticity. See the [design history](CAPTURE-BRIDGE-DESIGN.md) and [current results](TEST-RESULTS.md).

## Run the complete demonstration

From the repository root with Python 3.11+ and standard-library runtime dependencies, choose a new directory:

```bash
python3 scripts/demo_bridge.py --directory local-data/bridge-demo
python3 -m sentinel capture verify-bundle --bundle local-data/bridge-demo/whole
python3 -m sentinel capture assess --manifest local-data/bridge-demo/phased/manifest.json --artifacts local-data/bridge-demo/phased
```

The saved demonstration passes **19 acceptance checks across 28 CLI commands**. It creates only fictional local input, exercises two interleaved sources, padded timestamps, repeated and repackaged input, rejection/read failures, policy A → B → A, retirement/reactivation and backup recovery. Its selected source produces **eight measurements for three originals**, retaining **nine attempts** with their original scope-wide sequence gaps. The source has three configuration versions and five lifecycle revisions.

`whole/`, `phased/` and `restored/` contain completed bundles. The restored copy derives byte-identical whole-sample members and completion inventory. The phased sample keeps `during` missing: earlier batch retries do not move its original measurements into `after`, while separately committed repackaged input retains its actual later commit. No real restart was performed.

The demonstration requires a new directory and retains a failed/incomplete record if a command or acceptance check fails. Its [saved command/check record](validation/bridge-demo-0.0.7-2026-12-12.json) identifies exact source/template hashes. A [complete synthetic example bundle](examples/ledger-capture-bundle/manifest.json) and the two [whole](../examples/ledger-capture-whole-request.json)/[phased](../examples/ledger-capture-phased-request.json) requests are saved for inspection. Those requests are bound to the demonstration's exact logical state; they are not templates that can silently apply to another database.

## Convert an existing declared synthetic fixture

```bash
python3 -m sentinel capture from-ledger --database local-data/bridge-demo/ledger.sqlite --request local-data/bridge-demo/request-whole.json --output local-data/bridge-another
python3 -m sentinel capture verify-bundle --bundle local-data/bridge-another
```

The output must be a **new directory under an existing parent**. A successful conversion prints `status: published`, logical snapshot fingerprints, selected measurement/attempt counts and publication warnings, if any. Existing files, directories and symlinks are never replaced. Failed validation occurs before creating output. Publication failures can leave an explicitly incomplete directory if safe cleanup could not finish; inspect it before deciding what to remove.

The request file is a bounded regular non-symlink file. Its schema is strict: unknown/missing fields are refused. Request objects are detached before use. It contains:

| Field | Contract |
|---|---|
| `schema_version` | Integer 1 |
| `case_id`, `description` | One existing C1–C10 case label and a bounded explanation |
| `scope`, `source` | One explicit configured scope/source identity |
| `window.start`, `window.end` | Positive half-open source-event interval, no longer than one day; aware timestamps with the existing six-digit core profile |
| `synthetic` | Exact statement `synthetic_fixture_only`, `declared_by` and `reason`; an explicit operator assertion |
| `origins` | Reviewed namespace/generation entries with reviewer/reason; each must exist in the selected source's historical configuration, and all selected measurements must be covered |
| `snapshot_at` | Explicit evaluation clock; used as Sentinel `captured_at` when any Sentinel phase is present, otherwise `captured_at` is null |
| `expected_state_sha256`, `expected_evaluation_id` | Must equal the actual verified **whole selected scope** snapshot; a declaration prepared for a different state is refused |
| `phase_plan` | Null for one `whole` sample, or the explicit phased contract below |

Hashes do not establish that data is synthetic. The operator must declare provenance truthfully; the bridge never classifies a local ledger as synthetic from its path, hostname, content or lack of network access. The supplied expected hashes are compared with an actual database verification, not accepted as proof by themselves.

The state fingerprint covers the entire selected scope, including other sources and retained failure history; the detection evaluation ID can remain unchanged after a failed attempt. Both are recorded and checked. The database main-file hash is not substituted for a logical snapshot fingerprint: committed WAL evidence can be absent from the main-file bytes. Verification uses one existing journal read transaction, without mixing separate reads.

## Explicit phases and first-commit semantics

For a phased sample, `phase_plan` contains exactly:

```json
{
  "segments": {"before": "present", "during": "missing", "after": "present"},
  "assignments": [
    {"attempt_sequence": 1, "segment": "before"},
    {"attempt_sequence": 3, "segment": "during"},
    {"attempt_sequence": 4, "segment": "after"}
  ],
  "reason": "Explicit synthetic phase plan; sequence 2 belongs to another source"
}
```

This illustrative plan is valid only when its assignments cover **every retained attempt of the selected source**. Sequence numbers are scope-wide; preserve gaps from other sources. Each status is `present`, `missing` or `not_collected`. Phase availability is declared independently of timestamps and counts. Tied or regressed clocks cannot assign phases.

Every measurement uses the earliest **imported** receipt that committed its batch. An earlier rejected attempt with the same batch ID is retained but is not that commit. A newly committed repackaged batch can already have `is_retry: true` because its originals were previously known; its delivery still belongs to that first successful commit. A later identical-batch retry adds an attempt, not another stored delivery, and cannot move an earlier measurement into a new phase.

If a selected measurement's first commit is assigned to a non-present phase, conversion refuses the request. It does not drop that measurement to make the requested plan fit. Explicitly missing phases retain unknown counts. An empty verified `whole` selection is a present empty **ledger sample**, with outside-window counts and full source history retained; it does not prove there were no upstream events. If all explicitly declared phases are missing and the selected sample is empty, the manifest declares no measured artifact and Sentinel counts stay null.

## Bundle contents and provenance

| Member | Retained information |
|---|---|
| `manifest.json` | Existing capture schema 1; explicit origins/window/phases and only a Sentinel artifact |
| `measurements.jsonl` | Canonical measurement lines preserving original identity, source time, seventh tick, event type, principal/asset, optional logon type, upstream receipt and first-commit time |
| `provenance.json` | Strict versioned request/snapshot binding, complete selected-source history, accounting and line-to-envelope/context mapping |
| `assessment.json` | Recomputed existing capture assessment; real coverage and cross-stage comparisons stay unknown |
| `completion.json` | Exact size/SHA-256 inventory of the four members, published last |

Each provenance mapping retains the complete stored envelope and its digest, original input/line fingerprints, collector-local event identity, batch/line context, historical configuration version and first committing attempt sequence/lifecycle revision. The seventh fractional tick remains separate from microsecond time. The converter does not reconstruct missing raw payloads from their hashes.

The sidecar retains all selected-source configuration versions, lifecycle operations, current source context, committed batch summaries/contexts, and every imported/rejected/failed/retry attempt with its historical context. Returning to policy A after B retains version 3 rather than reusing version 1. Retirement does not erase earlier evidence or failures. Global sequence numbers are not renumbered when selecting one source.

Only measurement envelopes are selected by the original-event window. Failure history has its own explicit scope: **all retained selected-source attempts**. A failed read may have no event timestamp, so it cannot be filtered by that window. The sidecar reports retained-source, selected and outside-window envelope counts. Bounds fail rather than truncate either selected evidence or retained history.

`validate_provenance` checks exact fields, canonical member bytes, hashes, lifecycle barriers, configuration/receipt bindings, first-commit mappings, raw references, measurement semantics and assessor equality. It checks internal consistency. A selected-source sidecar cannot reconstruct or authenticate the entire scope's state, and counters involving other sources remain labelled scope-level journal accounting. Rewriting all assertions and hashes is outside the guarantee.

## Verify a saved bundle

`capture verify-bundle` reads the bounded completion marker, validates its exact four-member inventory, reads only those fixed members, checks hashes and reruns the strict provenance/measurement/assessment consistency checks. It rereads the marker and checks directory identity before returning. It creates no output and does not open a ledger, contact a source or scan other directory contents.

Success is `status: bundle_consistent`, `verification: internal_consistency`, `ledger_reverified: false`, `coverage: unknown` and `real_capture_executed: false`. This is useful after copying a completed bundle. It is not source authentication, proof of complete history against an independently held database, or verification of an arbitrary exported ledger document. Unlisted directory files are ignored and are not reported as inspected. See the [verifier review](validation/BUNDLE-VERIFY-2026-12-12.md).

## Bounds and publication behavior

| Boundary | Maximum |
|---|---:|
| Request | 64 KiB |
| Regular database main plus existing WAL preflight | 512 MiB |
| Original-event window | One day |
| Reviewed origins | 32 |
| Selected measurements | 1,000 records / 1 MiB |
| Measurement line | 16 KiB |
| Manifest | 64 KiB |
| Provenance sidecar | 16 MiB |
| Assessment | 1 MiB |
| Combined four-member guard | 20 MiB |
| Completion marker read | 16 KiB |

Retained attempt/configuration/lifecycle counts also obey the existing ledger limits. Mixed historical adapter types, normalized-v2 sources and collection schema 1 are refused by bridge 0.1.0 (request/provenance schema 1). An already verified explicit schema-1 copy upgrade can be used separately; the bridge performs no migration. The separate large-sidecar decoder does not change the legacy 1-MiB JSON parser limit or any existing identity/schema constant.

Publication reserves a new directory, writes exclusive member files, syncs them and publishes `completion.json` last through a no-replacement hard link. On tested POSIX systems, new directories/files use modes 0700/0600. Hard-link capability is required. Directory existence alone is never a completion signal. Before publication, cleanup removes only files still identified as this call's own and never recursively deletes competing content. After publication, sync/staging-cleanup problems preserve the completed result and return warning codes. An observed successful link followed by an error is recovered explicitly; an interrupt preserves the completed files and carries publication metadata.

This is atomic **marker** publication, not atomic publication of the entire directory or a power-loss guarantee. Caller-selected parent directories remain trusted. The file-size check is a quiescent preflight, not isolation from a hostile concurrent writer. Read-only SQLite access may use its normal WAL/shared-memory machinery; original source-byte preservation was exercised on quiescent fixtures, and controlled WAL snapshot consistency was tested separately. Windows, network filesystems and crash durability remain unverified. See the [publication review](validation/BUNDLE-PUBLICATION-2026-12-12.md), [independent bridge review](validation/BRIDGE-INDEPENDENT-REVIEW-2026-12-12.md) and [strict contract review](validation/BRIDGE-CONTRACT-2026-12-12.md).

## Migrated inputs under 0.0.8

The bridge contract remains 0.1.0 with request/provenance schema 1. The journal now additionally verifies a selected migrated scope's [retained original prefix](MIGRATION-PREFIX.md) before returning a snapshot. Valid migrated snapshots and complete bundle bytes match the pinned 0.0.7 implementation. A corrupted archived relationship is refused even when the request supplies repaired current-state hashes. This adds consistency checking without relabelling real data, changing original identities/ticks, inferring generations or increasing coverage claims. Earlier saved demonstrations retain their original version labels.
