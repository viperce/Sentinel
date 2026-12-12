# Collection and provenance contract — 0.0.6

## Purpose and compatibility

The collection lab adds two capabilities to the earlier offline prototype: explicit identity for an **original observation**, even when several collectors forward it, and a durable record of import outcomes that can be evaluated for collection health. It still reads local synthetic JSONL files. It has no listener, polling service, scheduler, endpoint rollout or response action.

Use the `collection` command group and a **new database filename** for this format. The earlier top-level `import`, `verify`, `report`, `export` and `backup` commands retain their 0.0.3 contract, source configuration schema 1 and evidence store. The new path uses source configuration schema 2 and envelope schema 3. Its SQLite format has a distinct application identifier; sharing a schema-version number with the old database does not make the formats interchangeable.

There is no automatic migration or combined view. New collection databases use schema 2. Earlier **collection schema 1** databases remain readable and can be explicitly upgraded into a new file using `collection upgrade`; the original is preserved. The separate top-level **v2 evidence database** is not a collection schema-1 database and cannot use that upgrade. Keep that evidence and use its original commands to verify it. If the original input files are available, they can be imported into a separate collection ledger after supplying the new origin configuration. This creates a new evaluation; it does not convert the historical store in place. See [source lifecycle and migration](SOURCE-LIFECYCLE.md) for the exact compatibility table and commands.

Implementation: [collection adapter](../sentinel/collection.py), [envelope contract](../sentinel/envelope.py), [journal](../sentinel/journal.py), [health evaluator](../sentinel/health.py), [CLI](../sentinel/collection_cli.py). The unchanged path is documented in [OFFLINE-LAB.md](OFFLINE-LAB.md).

## Three identities, kept separate

| Identity | Meaning in this implementation |
|---|---|
| `scope` | A configured organisation/site namespace. It separates evidence, not authenticated users. |
| `source` | One stable collector identity with an append-only configuration history. Two forwarding collectors have different source identities even when they observe the same original stream. |
| Original observation | The exact tuple `(scope, origin.namespace, origin.generation, native_id)`. Copies with this tuple count once after their original content agrees. |

An origin namespace must identify one original endpoint/log stream. Giving unrelated streams the same namespace asserts that their native IDs refer to the same underlying records. Sentinel cannot authenticate that assertion. It does not infer identity from matching messages, account display names, timestamps or asset labels.

For the Wazuh Windows profile, `native_id` is the canonical decimal `eventRecordID`, bounded to an unsigned 64-bit value. Collector-local agent IDs and alert wrapper IDs are not part of this original observation identity. A configured generation distinguishes periods in which record numbers may be reused. A log reset needs a new generation; the prototype does not detect resets automatically.

Copies must agree on canonical original time, the seventh fractional time digit, event kind, principal, asset, upstream event type and logon type. Disagreement fails the import instead of counting the copies as separate failures or overwriting one with another. Different receipt times, collector-local event IDs, wrapper rule IDs and raw-file references are retained as delivery lineage and may legitimately differ.

A changed native record with an unchanged origin/generation/ID is a conflict. Identical reused content cannot reveal a reset by itself, so correct generation configuration remains necessary. Missing metadata and a conflicting supplied value are not silently reconciled.

## Source configuration schema 2

The source file is trusted local configuration. Unknown or missing configuration fields fail validation. It includes `schema_version: 2`, an existing adapter name (`wazuh-windows` or `normalized-v2`), `scope`, `source`, and a `collection` object with `stale_after_seconds` and `allowed_clock_skew_seconds`.

The Wazuh adapter retains its explicit manager, agent/computer/asset bindings and domain-and-user principal mapping. Each configured agent additionally has an `origin` containing `namespace` and `generation`. This permits two collectors with different agent IDs to name the same original stream deliberately. Raw Wazuh fields named `scope`, `source`, `origin`, `principal` or `asset` cannot choose those bindings.

The normalized-v2 adapter has one top-level `origin` for the source. Its input still has the exact original seven-field v2 event shape; extra fields are rejected. Scope and source must match configuration. Principal and asset remain input assertions, so its envelope reports `identity_assurance: unverified`. Wazuh's explicit mappings report `configured`. Neither status means that the input file or upstream server was authenticated.

Example configurations are [collection-wazuh.json](../examples/collection-wazuh.json), [collection-forwarder.json](../examples/collection-forwarder.json), [collection-health.json](../examples/collection-health.json) and [collection-expected.json](../examples/collection-expected.json). They contain fictional identities and no live credentials.

Each registered configuration version is immutable. A policy, mapping or generation change uses the explicit `collection configure` operation and an expected current source revision. It creates a new configuration version under the same source identity; every earlier version remains. Explicit `retire` and `reactivate` operations also require the expected revision and a reason. Retirement ends the future collection expectation while retaining historical findings, failures and evidence. Reactivation and reconfiguration require genuinely new original evidence before establishing current-period freshness; importing an already known file or returning from policy A to B to A cannot reset retry memory. There is no automatic history removal.

The complete canonical configuration is revalidated in memory before use. The ledger stores a fingerprint and a reduced summary of origins and collection expectations. It does not store the original account-name lookup table, manager configuration or full raw source configuration.

## Time and metadata

| Stored time | Source and purpose |
|---|---|
| `event.timestamp` | Original event time used by the unchanged example detector; normalized to UTC at microsecond precision. |
| `submicrosecond_tick` | The seventh ASCII fractional digit from supported Windows times, retained separately as a value from 0 to 9. It participates in conflict checks. |
| Envelope `received_at` | Upstream Wazuh wrapper `timestamp`, when supplied. A numeric offset such as `+0200` is normalized before validation. Missing receipt time remains null. |
| Attempt `recorded_at` | The local journal clock when import was attempted. It is separate from the upstream wrapper time and is the receipt time used by collection health. |
| Lifecycle `recorded_at` | The supplied local operation time; unknown earlier registration times remain null after migration. Persisted sequence/attempt barriers establish revision order even when clocks tie or regress. |
| Health `evaluated_at` | The clock used to calculate freshness for a status/report/export/verify operation. Reading a view does not write a new import attempt. |

The collection Wazuh profile accepts zero through seven ASCII fractional digits, and equivalent eight/nine-digit spellings only when every digit after the seventh is zero. It removes those padding zeros from a detached parser view, preserves the seventh digit, and retains raw-file/line hashes over the original bytes. Nonzero finer precision, more than nine fractional digits, invalid dates and malformed/non-ASCII spellings are refused. The legacy top-level Wazuh adapter remains limited to seven digits; the core event, normalized-v2 and upstream receipt profiles remain limited to six. See [the explicit compatibility decision](TIMESTAMP-COMPATIBILITY.md) and [executed historical comparison](validation/HISTORICAL-COMPATIBILITY-2026-12-12.md).

This remains a narrow Wazuh-shaped JSON profile, not general Windows XML timestamp compatibility. Correlation still operates at microsecond precision: the retained seventh digit participates in original-content conflict checks but does not establish detector ordering inside a tied microsecond. Re-reading an old ledger does not reparse its raw input or rewrite a previously rejected attempt. Newly importing the same formerly unsupported file records a new attempt under the current acceptance behavior.

Upstream event type, rule IDs and optional logon type remain visible in each envelope. Missing optional values stay unknown. The parser does not substitute subject-account fields for the target account or turn a null SID into an identity. Wazuh envelopes state `completeness: partial`; normalized fixtures state `unknown`. These metadata values do not establish full collection coverage or add a production logon-type tuning rule.

## Commands and reproducible clocks

Run from the repository root with Python 3.11 or newer and its standard `sqlite3` module. On Windows, `py -3` can replace `python3`. No external Python package or running upstream service is required.

The `--at` option injects an aware RFC3339 clock for an offline experiment. On import it records the attempt at that supplied time; on status and other views it chooses the evaluation time. It does not change original event timestamps, authenticate time or enable live monitoring. Omit it to use the execution environment's current UTC clock. Old fixtures should naturally appear stale when evaluated against a much later clock.

The complete demonstration is scripted and checks its expected counts, failure accounting and restored backup. Choose a directory that does not already exist:

```bash
python3 scripts/demo_collection.py --directory local-data/collection-demo
```

The script uses only the committed synthetic files under `fixtures/collection/`, with a fixed clock on 12 December 2026. It imports two forwarding collectors and one normalized health source, keeps a fourth expected source unknown, rejects one malformed import, retries earlier evidence and writes report/export/backup artifacts plus a run manifest. The expected outcome is **6 original observations, 11 delivery envelopes, 3 review findings and 5 attempts**, including one rejection and one retry. At `08:10:00Z`, the primary collector is degraded, two sources are current, and the expected source with no input remains unknown.

The same workflow can be followed manually using a separate fresh database filename:

```bash
python3 -m sentinel collection register --database local-data/manual-collection.sqlite --config examples/collection-expected.json --at 2026-12-12T08:04:00Z

python3 -m sentinel collection import --database local-data/manual-collection.sqlite --config examples/collection-wazuh.json --input fixtures/collection/wazuh.jsonl --at 2026-12-12T08:05:00Z
python3 -m sentinel collection import --database local-data/manual-collection.sqlite --config examples/collection-forwarder.json --input fixtures/collection/forwarder.jsonl --at 2026-12-12T08:06:00Z
python3 -m sentinel collection import --database local-data/manual-collection.sqlite --config examples/collection-health.json --input fixtures/collection/health.jsonl --at 2026-12-12T08:07:00Z
```

This next command intentionally returns exit code 2. Its structured output should report a rejected import with a persisted receipt; existing evidence stays intact:

```bash
python3 -m sentinel collection import --database local-data/manual-collection.sqlite --config examples/collection-wazuh.json --input fixtures/collection/rejected.jsonl --at 2026-12-12T08:08:00Z
```

Then retry the earlier valid file. That retry must not hide the preceding rejection or renew the primary collector's successful-import clock:

```bash
python3 -m sentinel collection import --database local-data/manual-collection.sqlite --config examples/collection-wazuh.json --input fixtures/collection/wazuh.jsonl --at 2026-12-12T08:09:00Z

python3 -m sentinel collection status --database local-data/manual-collection.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
python3 -m sentinel collection verify --database local-data/manual-collection.sqlite --scope example-lab --at 2026-12-12T08:10:00Z

python3 -m sentinel collection report --database local-data/manual-collection.sqlite --scope example-lab --at 2026-12-12T08:10:00Z --output local-data/manual-collection-report.html
python3 -m sentinel collection export --database local-data/manual-collection.sqlite --scope example-lab --at 2026-12-12T08:10:00Z --output local-data/manual-collection-evidence.json

python3 -m sentinel collection backup --database local-data/manual-collection.sqlite --output local-data/manual-collection-backup.sqlite
python3 -m sentinel collection verify --database local-data/manual-collection-backup.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
```

Registration lets an expected source appear before any evidence arrives. Its health remains unknown. Import also registers its own valid configuration when needed. Registering one expected source and importing another does not make the first source current.

Report, export and backup destinations must be new filenames. Existing or symbolic-link destinations are refused. Open a generated HTML report locally; it is self-contained, escapes displayed values, contains no scripts or external assets, and has links from findings to original observations and their delivery lineage.

## Import accounting and failure behavior

The parser counts lines, blank lines, records, accepted occurrences, distinct original observations within the batch, duplicates, explicit unsupported records, rejected records and timestamp precision reductions. It hashes the exact completed input bytes, including blank, unsupported and invalid lines. Each accepted envelope has the complete input fingerprint, its original line number and a digest of that exact line's bytes.

A file with any rejected record commits **no evidence from that file**. It can still persist its bounded attempt summary: total counts, complete-file fingerprint, fixed rejection reasons and up to 20 rejection line numbers. The omitted-detail count records the remainder. Accepted in that failed attempt means successfully parsed, not committed.

Unsupported event types are counted as skipped. A file containing only skipped or blank records can complete as an import, but it cannot supply supported evidence or turn unknown coverage into success. Files exceeding a limit, unreadable files and within-file observation conflicts produce fixed failure codes. They do not claim a complete-file fingerprint when a complete validated read/batch is unavailable.

Successful evidence, its ordered receipt and updated state commit in one SQLite transaction. A conflict with previously stored observation content records a failed attempt and leaves existing evidence unchanged. Failed imports remain visible even when they contain no supported events. The new collection path therefore differs deliberately from legacy import: a rejected first collection can create a ledger containing failure accounting.

For an identical successful retry, no envelopes or original observations are added, but a new attempt receipt is retained. Repackaging previously seen observations in different file bytes may add delivery lineage; it still adds no new original observations. For a source whose accepted originals are all already known for that source, this is marked a retry for freshness purposes.

The first delivery from a different configured collector can add `new_source_observations` while adding zero globally `new_observations`. This establishes evidence about that collector without counting the underlying event twice in detection. Reports expose both counts.

Rejected or failed collection results return exit code 2. A successfully persisted result includes `receipt_persisted: true`. Invalid configuration cannot provide a trusted source for failure attribution. Storage errors, integrity failures and full ledgers cannot guarantee a durable receipt; the CLI returns a fixed error and exit code 2 rather than claiming one was saved. There is no silent repair, partial commit or automatic history deletion.

## What collection health means

Collection health is evaluated separately from security findings and from coverage. Each registered source has its own original-event age, successful new-data journal age, attempt history and clock anomalies. Overall coverage remains `unknown`, including when every configured source has current evidence.

| State | Meaning |
|---|---|
| `unknown` | No committed supported evidence exists for this expected source. Failure details can still be present. |
| `stale` | Supported event evidence or its successful import is older than the configured threshold. |
| `degraded` | Evidence is current, but an active failure, empty/unsupported effective import or clock issue needs review. |
| `current` | Supported evidence and successful import time meet the configured freshness expectations without an active issue at this evaluation time. This is not a verdict that the network is healthy or safe. |
| `retired` | The source no longer contributes a future obligation to active totals. Its retained state, configuration versions, failure history and findings remain visible. |

Unknown and stale take precedence over degraded; every active issue remains listed. A retry cannot refresh evidence, clear a previous failed import or enlarge the non-retry parser-rate denominator. New input with old original events cannot disguise stale event evidence merely by being imported now.

Schema 2 computes current freshness from attempts under the current configuration and after the latest activation boundary. An unresolved earlier failure remains visible until a supported, non-retry successful import recovers it. Lifetime counters and all earlier receipts remain available. `historical_health` reevaluates the complete retained receipt history using the **current** expectation and evaluation clock; it is not a frozen past health report. Exact earlier policy summaries remain in `configuration_versions`.

Clock checks compare journal sequence order, supplied event times and the evaluation clock. They expose excessive clock rollback, future-dated receipts/events and an original event ahead of its journal receipt. Historical anomaly counts remain visible when later valid new data resolves an active issue. The upstream wrapper receipt time is retained as lineage; this version does not independently score upstream transport delay from that field.

`parser_error_rate` is rejected records divided by parsed records in retained non-retry attempt accounting. It describes this local sample, including unsuccessful attempts; it is not an end-to-end delivery ratio or detection accuracy metric. File-level read/limit failures have their own outcome counters and cannot supply a parsed-record denominator.

The pure health evaluator has explicit heartbeat semantics for future callers, tested with injected clocks. The collection configuration and journal deliberately accept no live heartbeat assertions: imports are not heartbeats, and this path reports heartbeat freshness as `not_configured`.

## Verification, recovery and resource bounds

Every view checks the retained evidence, configured origins, exact canonical document hashes, foreign references, batch accounting, ordered receipts, retry/new-observation counters and current state fingerprints. It recomputes original observations and findings. Unknown scopes fail; they do not produce an empty healthy report. Reads use a consistent SQLite transaction.

The evaluation ID covers scope, projection version, unchanged rule version and canonical observation/finding sets. The collection-state fingerprint additionally covers source inventory, batches, envelopes, attempt history, configuration versions, lifecycle operations, historical receipt/batch contexts and migration metadata. A retry or administrative operation can change the state fingerprint while leaving the evaluation ID unchanged. A different evaluation clock changes the displayed health without changing stored evidence.

Backup uses SQLite's consistent backup API and checks basic SQLite integrity. Run `collection verify` against the copy to check the semantic evidence contract as well; a backup operation alone is not that verification. Keep original source files separately when they are required for later raw-byte checks. Hashes cannot reconstruct omitted payloads.

| Surface | Collection-lab bound |
|---|---:|
| Adapter input line / source configuration | 64 KiB |
| Input file | 16 MiB and 10,000 lines, including blanks |
| JSON nesting | 64 containers |
| Original observations retained per scope | 10,000 |
| Accepted delivery envelopes retained per scope | 50,000 |
| Registered sources per scope | 1,000 |
| Successful batches per scope | 1,000 |
| Attempt receipts per scope, including retries/failures | 1,000 |
| Configuration versions per source | 100 |
| Configuration versions across one scope | 4,096 |
| Lifecycle operations across one scope | 4,096 |
| Detailed rejection samples per attempt | 20; total and omitted count remain available |
| Explicit schema-1 copy migration | 100 scopes, 512 MiB; 10-second backup progress deadline |

These limits are development bounds, not production sizing. Existing legacy limits remain unchanged. Collection schema 2 supports explicit source retirement and a narrowly defined schema-1 copy upgrade. Neither store has automatic retention or compaction; the separate top-level v2 evidence format has no supported migration into this ledger.

Canonical principals, assets, origins and timestamps can still be sensitive even though complete raw payloads and account lookup tables are omitted. SQLite is plaintext. Namespace checks are not user authorisation, and local fingerprints detect inconsistent alteration rather than a malicious database owner who rewrites content and hashes together. There is no signed provenance or immutable forensic custody claim.

## Evidence from the current experiment

The [six-scenario comparison](validation/provenance-2026-12-12.json), generated by [benchmark_provenance.py](../scripts/benchmark_provenance.py) from a [declared synthetic corpus](../benchmarks/provenance-scenarios.json), compares the same unchanged toy detector with and without provenance projection. One failure forwarded by three collectors stops producing a sequence finding; genuine distinct failures, separate origin namespaces and an explicitly configured log reset retain their expected findings. A separate incorrectly unchanged-generation probe rejects conflicting evidence.

Three legitimate password mistakes still trigger a review finding, and a stolen password that succeeds immediately still escapes this rule. Those limitations remain in the experiment rather than being removed from the corpus. The results are a bounded integration check, not a production precision/recall estimate or a comparison with Wazuh, SIEMonster or another product.

Focused regressions are in [test_envelope.py](../tests/test_envelope.py), [test_collection.py](../tests/test_collection.py), [test_journal.py](../tests/test_journal.py) and [test_health.py](../tests/test_health.py). Current integration results and outstanding live-lab gates belong in [TEST-RESULTS.md](TEST-RESULTS.md) and [NEXT-STEPS.md](NEXT-STEPS.md).

## Bounded synthetic capture derivation

Version 0.0.7 can derive a bounded Sentinel measurement sample from one verified synthetic Wazuh schema-2 snapshot. [The ledger bridge](LEDGER-CAPTURE.md) preserves original identities, seventh ticks, raw references, historical configuration/lifecycle bindings and the first successful batch commit. Its sidecar retains all selected-source attempts, including rejected/failed/retry history outside the event window. It changes no existing ledger or identity schema and performs no automatic migration.

The request explicitly declares synthetic provenance and reviewed generations, and pins the whole-scope state/evaluation fingerprints. Only the selected source's sample is emitted; unknown upstream stages remain unknown. Arbitrary exported JSON cannot substitute for database verification. Completed bundles have a separate read-only internal-consistency verifier; it does not authenticate a source or revalidate the original ledger. Bounds, refusal/publication behavior and exact validation records are in the bridge guide.

## Later verification of migrated history

Version 0.0.8 rechecks the selected scope's archived schema-1 state against its retained original prefix inside the existing transaction. It preserves original source summaries and ordered failure/retry evidence, excludes later registrations/first commits and compares exact canonical state/digests. The check also runs before write-time state publication; inconsistency causes refusal and rollback, without changing valid data or schemas. General normalized and Wazuh source bounds remain intact. See [MIGRATION-PREFIX.md](MIGRATION-PREFIX.md) and the current validation records. Ordinary backup still requires a separate semantic verification of the restored file.
