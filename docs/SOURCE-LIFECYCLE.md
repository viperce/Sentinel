# Source configuration lifecycle — 0.0.5

This is the operator and developer contract for Sentinel's **offline collection ledger, database schema 2**. It adds configuration history, explicit retirement/reactivation, historical attempt context and an explicit copy upgrade from the 0.0.4 collection ledger. It does not install a collector, run a service or connect an endpoint.

This document supersedes the source-immutability and no-collection-migration limitations of 0.0.4. The current [collection contract](COLLECTION-LAB.md) describes the unchanged adapter, original-observation identity and input-accounting contracts alongside these lifecycle changes. The earlier top-level evidence commands remain separate; see [OFFLINE-LAB.md](OFFLINE-LAB.md).

Implementation references: [journal](../sentinel/journal.py), [pure lifecycle model](../sentinel/lifecycle.py), [copy migration](../sentinel/migration.py), [CLI](../sentinel/collection_cli.py), [collection configuration](../sentinel/collection.py), and the [frozen schema-1 verifier](../sentinel/journal_v1.py).

## Format and compatibility boundaries

Version numbers describe different contracts and must not be used interchangeably:

| Surface | 0.0.5 value and behavior |
|---|---|
| Source configuration JSON | `schema_version: 2`; full local configuration is required for registration, import and configuration changes |
| Original-observation envelope | Schema 3; interpretation and original observation identity are unchanged |
| Collection SQLite application ID | `0x534E544C` (`SNTL`) |
| New collection SQLite database | `PRAGMA user_version = 2`; supports lifecycle writes |
| Earlier 0.0.4 collection database | Same `SNTL` application ID, database version 1; readable and backuppable, but ordinary writes are refused |
| Lifecycle event and import receipt documents | Their own schema version 1; database version 2 does not rewrite old receipt documents |
| Earlier top-level normalized-v2 evidence store | Different application identity, including `application_id = 0`; **not a supported input to `collection upgrade`** |

`collection sources`, `status`, `verify`, `report`, `export` and `backup` can read a valid collection database version 1. `sources` then reports `lifecycle_supported: false` and empty lifecycle/current-version arrays. The retained initial source summaries remain available. Registration, import, configuration changes and status transitions require database version 2. There is no implicit upgrade.

The original top-level `python3 -m sentinel import`, `verify`, `report`, `export` and `backup` commands keep their original database contract. A version number of 1 does not make that earlier evidence database a collection ledger. To use its original input files with the collection path, supply reviewed collection/origin configuration and import them into a separately named collection database. That produces new collection evidence; it does not migrate old receipts or prove missing original provenance.

## What a source revision means

`scope` and `source` identify the existing source to change. Configuration changes retain that pair. A different pair identifies a different registration; it cannot rename or merge an existing source's history. These are configured namespaces, not authenticated tenants or users.

Each source has two counters:

- **`revision`** increases for every recorded lifecycle operation: registration, configuration change, retirement and reactivation.
- **`configuration_version`** starts at 1 and increases only when a different configuration is explicitly installed. Retirement and reactivation keep the current configuration version.

Inspect `current_sources` in `collection sources` before a change. Pass that source's `revision` as `--expected-revision`. The write checks it while holding the SQLite write transaction. An obsolete revision is refused; re-read the current source before deciding whether the change still applies. This check prevents a stale local request from silently replacing a more recent decision. It is not a permission or authentication check.

| Operation | Required state | Result |
|---|---|---|
| `register` | New source, or matching current configuration for an existing source | New source becomes active at revision/version 1. Repeated matching registration is idempotent, including for a retired source. |
| `configure` | Existing active source; matching expected revision; different full-configuration fingerprint | Appends one source revision and one configuration version; starts a new evidence period. |
| `retire` | Existing active source; matching expected revision | Appends one revision, keeps configuration version, removes the source from active collection obligations. |
| `reactivate` | Existing retired source; matching expected revision | Appends one revision, keeps configuration version, restores the collection obligation and starts a new evidence period. |
| `import` | Current configuration matches and source is active; a new source may be registered automatically | Persists a new attempt and, when accepted, evidence in the same transaction. Import itself does not change an existing source revision. |

Importing a changed configuration or registering it again cannot perform an implicit configuration change. Importing into a retired source is refused without an import receipt. Registering an already retired source does not reactivate it. Configuration changes while retired are refused: explicitly reactivate, inspect the new revision, then configure if required.

Repeated `retire`/`reactivate` requests in the wrong state and configuration changes to the current fingerprint are refused. Returning deliberately from configuration A to B and then A is allowed: the final A is a **new configuration version**, with a new source revision, even though its content fingerprint equals the original A. Historical attempts remain attached to their original version.

### Ordering and retained context

Lifecycle operations have a consecutive sequence number per scope and an `after_attempt` barrier equal to the number of already committed attempts in that scope. An operation takes effect for later attempts; it cannot retroactively relabel an earlier one. Several lifecycle operations may occur between two attempts. Their persisted operation sequence decides order. Wall clocks do not.

Each attempt, including a rejection or failure with no committed batch, has a configuration version and source lifecycle revision. A successful batch retains the configuration version under which it was first stored. A later retry may refer to an already retained batch while its new attempt context identifies the current revision. Envelopes are interpreted using their retained batch's configuration, not today's source configuration.

`sources` retains the initial source summaries. `source_versions` and `lifecycle_events` preserve subsequent history, while `current_sources` is derived by validated replay. Exported `attempt_contexts`, `batch_contexts` and `envelope_contexts` make those bindings visible without changing the original receipt/envelope document shapes.

The stored configuration material is a **reduced summary**: scope/source, adapter, full-configuration fingerprint, origins and collection expectations. It omits the original account lookup map, manager configuration and complete source file. Keep reviewed full configuration files separately if they are needed for future imports or a deliberate return to an older configuration. Sentinel cannot reconstruct omitted values from a hash or summary.

## Reproducible command walkthrough

Run from the repository root using Python 3.11+ and standard-library SQLite. The following POSIX-shell sequence uses only committed synthetic fixtures and a fresh output directory. On Windows, use `py -3` for Python commands and save the Python preparation block as a script if the shell does not support here-documents. Windows and filesystem portability remain separate validation work.

The fixed `--at` values are explicit UTC laboratory clocks. They determine local attempt/lifecycle/evaluation times; they do not alter original event times or authenticate the clock. Without `--at`, Sentinel uses the execution environment's current UTC time. Fixtures evaluated much later should become stale.

### Prepare a changed policy and one new synthetic observation

The preparation command refuses an existing directory. Choose another directory name throughout the sequence for a repeat run.

```bash
python3 - <<'PY'
import json
from pathlib import Path

directory = Path("local-data/source-lifecycle-walkthrough")
directory.mkdir(parents=True, exist_ok=False, mode=0o700)
configuration = json.loads(Path("examples/collection-wazuh.json").read_text(encoding="utf-8"))
configuration["collection"]["stale_after_seconds"] = 900
(directory / "source-version-2.json").write_text(json.dumps(configuration, indent=2) + "\n", encoding="utf-8")

row = json.loads(Path("fixtures/collection/wazuh.jsonl").read_text(encoding="utf-8").splitlines()[0])
row["id"] = "synthetic-lifecycle-manual-new-record"
row["timestamp"] = "2026-12-12T08:10:00Z"
row["rule"]["id"] = "60106"
row["data"]["win"]["system"].update({
    "eventID": "4624", "eventRecordID": "1999", "systemTime": "2026-12-12T08:10:00Z"
})
(directory / "new-event.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
PY
```

### Register, import and inspect the current revision

```bash
python3 -m sentinel collection register --database local-data/source-lifecycle-walkthrough/collection.sqlite --config examples/collection-wazuh.json --at 2026-12-12T08:04:00Z
python3 -m sentinel collection import --database local-data/source-lifecycle-walkthrough/collection.sqlite --config examples/collection-wazuh.json --input fixtures/collection/wazuh.jsonl --at 2026-12-12T08:05:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:05:00Z
```

In this fresh ledger, `current_sources` contains `wazuh-primary`, `revision: 1`, `configuration_version: 1` and `active: true`. The fixture supplies four original observations and one example-rule finding. Source revision is not the total attempt count.

The following command intentionally exits **2** and persists a rejected attempt. It demonstrates that later lifecycle operations preserve failures. Execute it separately from shell scripts that stop automatically on every nonzero status.

```bash
python3 -m sentinel collection import --database local-data/source-lifecycle-walkthrough/collection.sqlite --config examples/collection-wazuh.json --input fixtures/collection/rejected.jsonl --at 2026-12-12T08:05:30Z
```

### Configure, retire and reactivate explicitly

The literal expected revisions below are correct only for this fresh, sequential walkthrough. For an existing ledger, use the value returned by its own `sources` command.

```bash
python3 -m sentinel collection configure --database local-data/source-lifecycle-walkthrough/collection.sqlite --config local-data/source-lifecycle-walkthrough/source-version-2.json --expected-revision 1 --actor synthetic-operator --reason "Use a 15-minute laboratory freshness policy" --at 2026-12-12T08:06:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:06:00Z

python3 -m sentinel collection retire --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --source wazuh-primary --expected-revision 2 --actor synthetic-operator --reason "Pause this synthetic collection expectation" --at 2026-12-12T08:07:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:07:00Z

python3 -m sentinel collection reactivate --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --source wazuh-primary --expected-revision 3 --actor synthetic-operator --reason "Resume the synthetic collection expectation" --at 2026-12-12T08:08:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:08:00Z
```

The configure operation produces revision 2/version 2. Retirement produces revision 3/version 2, and reactivation produces revision 4/version 2. None adds an event or resolves the retained rejected import. The reactivated source awaits new supported evidence.

### Observe an old retry, then genuine new evidence

```bash
python3 -m sentinel collection import --database local-data/source-lifecycle-walkthrough/collection.sqlite --config local-data/source-lifecycle-walkthrough/source-version-2.json --input fixtures/collection/wazuh.jsonl --at 2026-12-12T08:09:00Z
python3 -m sentinel collection status --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:09:00Z

python3 -m sentinel collection import --database local-data/source-lifecycle-walkthrough/collection.sqlite --config local-data/source-lifecycle-walkthrough/source-version-2.json --input local-data/source-lifecycle-walkthrough/new-event.jsonl --at 2026-12-12T08:10:00Z
python3 -m sentinel collection status --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
```

The old file is a retry for this source even under a different policy version. It does not refresh the new evidence period or clear the failure. The synthetic record with original native ID `1999` is new for this source. At the specified clock it can establish current evidence and resolve the outstanding failure condition, while the rejected receipt and lifetime failure count remain stored.

### Back up, then deliberately return to configuration A

```bash
python3 -m sentinel collection backup --database local-data/source-lifecycle-walkthrough/collection.sqlite --output local-data/source-lifecycle-walkthrough/before-configuration-return.sqlite
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/before-configuration-return.sqlite --scope example-lab --at 2026-12-12T08:10:00Z

python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:11:00Z
python3 -m sentinel collection configure --database local-data/source-lifecycle-walkthrough/collection.sqlite --config examples/collection-wazuh.json --expected-revision 4 --actor synthetic-operator --reason "Return to the original laboratory configuration as a new version" --at 2026-12-12T08:11:00Z
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:11:00Z
python3 -m sentinel collection report --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:11:00Z --output local-data/source-lifecycle-walkthrough/report.html
python3 -m sentinel collection export --database local-data/source-lifecycle-walkthrough/collection.sqlite --scope example-lab --at 2026-12-12T08:11:00Z --output local-data/source-lifecycle-walkthrough/evidence.json
```

Returning to A creates **revision 5/configuration version 3**. It does not erase version 2 or rewrite the version-1 evidence. The current evidence period starts again, so the final status can be unknown while historical evidence and findings remain available. An earlier configuration fingerprint alone does not make an old successful receipt current.

## Explicit schema-1 collection upgrade

Use `collection upgrade` only for a valid 0.0.4 **collection** ledger. The output must be a separately named, nonexistent file. Do not point it at an earlier top-level normalized-v2 evidence database.

For an executable demonstration, this preparation block creates an isolated synthetic schema-1 fixture in the walkthrough directory. The frozen module is used here as a test-fixture generator; ordinary 0.0.5 CLI writes create schema 2 and must not bypass the upgrade boundary.

```bash
python3 - <<'PY'
from pathlib import Path
from sentinel import journal_v1
from sentinel.collection import load_config
from sentinel.replay import parse_timestamp

database = Path("local-data/source-lifecycle-walkthrough/collection-schema1.sqlite")
if database.exists() or database.is_symlink():
    raise SystemExit("Use a new synthetic schema-1 fixture path")
journal_v1.collect(database, load_config(Path("examples/collection-wazuh.json")),
                   Path("fixtures/collection/wazuh.jsonl"), now=parse_timestamp("2026-12-12T08:05:00Z"))
PY

python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection-schema1.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/collection-schema1.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
python3 -m sentinel collection backup --database local-data/source-lifecycle-walkthrough/collection-schema1.sqlite --output local-data/source-lifecycle-walkthrough/collection-schema1-backup.sqlite
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/collection-schema1-backup.sqlite --scope example-lab --at 2026-12-12T08:10:00Z

python3 -m sentinel collection upgrade --database local-data/source-lifecycle-walkthrough/collection-schema1.sqlite --output local-data/source-lifecycle-walkthrough/collection-upgraded.sqlite --at 2026-12-12T08:10:00Z
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/collection-upgraded.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/collection-upgraded.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
```

The upgrade opens the original file read-only, takes a consistent SQLite snapshot, verifies all legacy scopes, upgrades private staging, verifies the new interpretation before and after commit, then publishes the completed destination without replacement. An existing destination, including a dangling symlink, is refused. A destination created by another process during final publication is preserved.

Migration keeps existing source/batch/envelope/attempt document and hash strings exactly. It adds version-1 context to old records and archives old scope-state rows. Original observations, findings and their evaluation IDs remain unchanged. The overall collection state fingerprint changes because it now includes lifecycle/version/context/migration metadata.

The `migration_manifest` records the consistent backup snapshot's SHA-256, migration time, source/destination format versions, application ID, scope inventory, old state fingerprints, evaluation IDs and attempt counts. The file fingerprint describes that closed snapshot, not necessarily the original file's physical bytes. A read-only connection does not prevent an unrelated writer. Quiescent source-byte preservation and inclusion of committed WAL evidence have been tested separately; no global freeze or multi-writer service protocol is implemented.

### Earlier registration time stays unknown

Schema 1 did not retain registration timestamps or lifecycle operations. Migration therefore introduces initial registration events with `provenance: migration`, `actor: migration`, `recorded_at: null` and `after_attempt: 0`. Their fixed reason explains that the earlier registration time was not retained. Source order for these bootstrap events is deterministic, not evidence of actual historical registration order. They enable existing receipts to retain version-1 context; they do not claim when the source was originally registered.

The manifest's `migrated_at` is the new copy operation's time. It must not be displayed as an original registration, new event, heartbeat or recent successful import. The first post-upgrade local operation gets its own explicit time and revision.

### Refusal and publication results

Migration refuses the wrong application ID/version; a schema-2 database presented for repeat upgrade; an empty schema-1 ledger; unexpected copied tables, triggers, views or indexes; incomplete or orphan scope inventory; corrupt documents/state; invalid references/accounting; capacity violations; and an unavailable safe publication operation. It does not silently repair or discard unrecognized content.

The success result includes `historical_rows_preserved`, `source_open_mode: read_only`, the snapshot/manifest fingerprints, per-scope old/new state IDs, `directory_synced` and `staging_removed`. If either final flag is false, the completed destination still exists and must be retained. A cleanup-only failure can leave a private staging directory containing another copy. Before-publication failures ordinarily clean private staging and leave the destination absent; a cleanup failure can also retain that private directory. Do not assume a generic CLI error proves that every temporary file was removed.

## Health semantics across lifecycle changes

Lifecycle changes affect the current collection obligation. They do not remove old evidence, recompute old mappings using today's configuration, delete findings, create attempts or erase failed receipts.

The **current evidence period** starts at the latest registration, reconfiguration or reactivation. Eligible freshness receipts must reference the current configuration version, have a source revision at or after that activation revision, and occur after its committed-attempt barrier. A supported import must also contain original observations new to that source. Original-observation retry memory spans its complete retained history, including earlier configuration versions and retired periods.

| Health field/state | Interpretation |
|---|---|
| `unknown` | No eligible non-retry supported evidence for the current period; retained older evidence may exist |
| `stale` | Eligible original-event or successful-data-import time exceeds the current configured threshold |
| `degraded` | Evidence is current but active failure, unsupported/empty effective input or clock issues remain |
| `current` | Eligible evidence/import freshness and current checks pass; live coverage is still unknown |
| `retired` | The active obligation ended; historical evidence and issues remain visible |
| `retained_state` | Current-period freshness/issue result before the retired display override |
| `historical_health` | A recomputation over all retained receipts using the **current policy and evaluation clock**, not a frozen report of how each older configuration judged those receipts |
| Lifetime attempt/failure/parser counters | All retained receipt history, including earlier configurations and retired periods; these are not limited to the current period |
| `unresolved_failure_sequence` | Most recent rejected/failed receipt not followed by a successful non-retry import carrying supported evidence |

`historical_health` does not relabel old receipt configuration or alter stored timestamps. Its freshness and skew judgments can change when today's thresholds or evaluation clock change. The original configuration summaries and attempt contexts remain available for inspection, but 0.0.5 does not expose an automatic per-era policy replay report. An exported report at a chosen clock is a separate artifact, not a historical status stored in the ledger.

Reconfiguration, retirement and reactivation cannot clear `unresolved_failure_sequence`. An old good retry or an empty/skipped-only import cannot clear it either. New supported evidence may resolve the outstanding condition; the old failure record and lifetime counters remain. A new receipt carrying old event timestamps can still be stale.

Unknown and stale take precedence over degraded, while issues remain listed. Retirement overrides the display to `retired` and removes that source from aggregate active-state counts. `source_count` includes active and retired sources; `active_source_count`, `retired_source_count` and the per-source rows expose the split. No source is automatically reactivated by registration or by a later file.

Retained receipt/event clock anomalies remain visible across changes. Lifecycle clock checks separately expose future timestamps and excessive source-local clock regression. Ordering always follows the persisted operation and attempt sequences. Imports are not heartbeats, heartbeat freshness remains `not_configured`, and `coverage` remains `unknown` for every source and aggregate view.

Changing an account/asset mapping while keeping an already observed original `(scope, namespace, generation, native_id)` cannot replace its old semantic content. A conflicting reimport records an `event_conflict` failure when storage is available. Correctly identifying a new original generation remains a reviewed configuration responsibility; Sentinel does not infer log resets or authenticate origin assertions.

## Backup, recovery and rollback choices

**Configuration rollback** is an ordinary explicit `configure` using the reviewed older full configuration and the current expected revision. It appends a new version, as demonstrated above. No command removes lifecycle history or downgrades schema 2 to schema 1.

**Data recovery** starts from a verified copy and uses another new filename. For the walkthrough, preserve the newer ledger while creating a working copy from its earlier verified backup:

```bash
python3 -m sentinel collection backup --database local-data/source-lifecycle-walkthrough/before-configuration-return.sqlite --output local-data/source-lifecycle-walkthrough/recovered-working.sqlite
python3 -m sentinel collection verify --database local-data/source-lifecycle-walkthrough/recovered-working.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
python3 -m sentinel collection sources --database local-data/source-lifecycle-walkthrough/recovered-working.sqlite --scope example-lab --at 2026-12-12T08:10:00Z
```

That recovered copy represents the earlier checkpoint. Operations and attempts recorded only in the newer file remain only in that newer file; there is no automatic merge. Select the intended filename explicitly for subsequent work, preserving both files for review.

After a schema upgrade, the original schema-1 file remains available for its compatible reader. A new schema-2 file may accumulate later evidence that the old file does not contain. Returning to the older file is a checkpoint choice, not a reverse migration or a transfer of the newer records. Keep the new file if it has later evidence.

`collection backup` uses SQLite's backup API and a basic `quick_check`. It does **not** perform the migration command's full semantic verification, private staging, publication deadline or atomic final-name publication. Its new destination name is created before the copy; a failed backup can leave an incomplete output file. Run `collection verify` for every intended scope before relying on a backup and compare the expected evaluation/state fingerprints. Keep an unsuccessful output for inspection or remove it deliberately, then retry with a new filename. The backup command itself never overwrites an existing destination.

## Limits and refusal behavior

These are offline development limits, not production capacity claims. Reaching a limit never authorizes automatic history deletion.

| Surface | Bound |
|---|---:|
| Input/configuration record | 64 KiB |
| Input file | 16 MiB and 10,000 lines, including blanks |
| JSON nesting | 64 containers |
| Original observations per scope | 10,000 |
| Delivery envelopes per scope | 50,000 |
| Sources per scope, including retired sources | 1,000 |
| Committed batches per scope | 1,000 |
| Attempts per scope, including rejections/failures/retries | 1,000 |
| Lifecycle operations per scope, including registrations/status changes | 4,096 |
| Configuration versions across all sources in one scope | 4,096 |
| Configuration versions per source | 100 |
| Reduced summary | 1 MiB; the full configuration input still has the smaller 64-KiB bound |
| Scope/source identifier | 1–128 ASCII characters: starts alphanumeric, then alphanumeric or `.`, `_`, `:`, `-` |
| Actor/reason | 128/512 characters; nonempty, trimmed, without control/format/surrogate/line/paragraph separators |
| Freshness threshold | 1–31,536,000 seconds |
| Allowed clock skew | 0–31,536,000 seconds |
| Local/evaluation clock | Aware RFC3339 profile with a UTC offset, at or after the Unix epoch; original Windows seventh-digit handling remains the separate envelope contract |
| Rejection details | At most 20 safe line/reason samples; totals and omitted count remain available |
| Whole-ledger migration inventory | 1–100 scopes; a migration-specific limit |
| Whole-ledger migration size | 512 MiB; checked for the source/snapshot and upgraded staging database |
| SQLite backup progress during migration | 10-second deadline, 256 pages per step; ordinary database-open/query timeouts are separate |

The migration's global byte/scope bounds do not impose a new global quota on ordinary schema-2 appends; normal operations retain their per-scope limits. There is no retention rotation, compaction, deleted-source reuse or archive import command.

Lifecycle changes on a missing store/source, stale expected revisions, invalid transitions, changed registration/import configuration, retired imports, invalid metadata, integrity failures and full ledgers fail closed. They do not create an ordinary import receipt. Parser input failures, rejected records and observation conflicts use the existing durable receipt mechanism when a valid active source and writable consistent ledger permit it. A storage failure cannot guarantee a durable failure receipt.

CLI success normally exits 0. Rejected/failed import results exit 2 with structured accounting when a receipt was persisted. Invalid requests, storage/integrity problems and other refused operations exit 2 with a fixed generic error that avoids echoing paths, payloads or SQL. Do not infer a persisted receipt from an exit code alone; check the structured result and verified ledger.

## Filesystem, transaction and security limits

Within an existing valid ledger, a lifecycle operation and its derived scope state commit in one SQLite write transaction. Accepted evidence and its attempt context/receipt commit together. Readers use a consistent transaction. These are local file operations, not a distributed transaction or a live collection scheduler.

New ledgers, collection backups and report/export artifacts request POSIX mode `0600`; migration staging directories request private permissions and the published migration file retains mode `0600` on the tested Linux host. Existing file permissions are not repaired. Parent directories, host accounts, filesystem ACLs and external copies still determine access. Windows mode/ACL equivalence has not been validated.

Migration publishes via a same-filesystem hard link and never substitutes a replacement rename. It requires filesystem support for that operation. It syncs the completed file and attempts a parent-directory sync, reporting the result. Actual power-loss durability and network-filesystem behavior have not been tested. Leaf symlink destinations are refused; this is not a defense against a privileged actor replacing parent paths or modifying the storage environment concurrently.

Reports/exports also refuse overwrites and flush their files, but write directly to their newly created final names. They do not have migration's staging/publication contract. A report error can leave an incomplete new artifact. The HTML is self-contained and escaped; structural tests do not substitute for visual browser validation.

SQLite is plaintext. Canonical identities, origins, timestamps and operator reasons may be sensitive. Actor names and reasons are local assertions, not authenticated identities; keep secrets out of these fields. Namespace isolation and expected-revision checks are not user authorization. Hashes and state recomputation detect inconsistent changes but do not authenticate a database owner who can rewrite data and hashes together. No signed audit trail, forensic custody, encryption-at-rest service, multi-tenant access control or immutable storage claim is made.

## Developer verification and extension boundary

Public Python operations are `journal.register`, `configure`, `retire`, `reactivate`, `collect`, `snapshot` and `backup`, plus `migration.migrate`. `configure` accepts the full parsed collection configuration; `retire` and `reactivate` accept scope/source and an expected revision. Source lifecycle, import and migration APIs accept an injected aware clock; backup has no clock argument. Internal `_upgrade_v1` operates only on an already verified private copy inside its caller's transaction; it must not be used to mutate an original file in place.

Verification checks canonical documents and their digests, source/version/lifecycle consistency, scope sequences and attempt barriers, original-stream bindings, batch/receipt accounting, retry context, retained observations/findings and the derived scope-state fingerprint. Configuration/lifecycle changes preserve the detection evaluation ID when observations/rules are unchanged. The state fingerprint additionally covers lifecycle operations, historical configuration summaries, attempt/batch context and migration metadata.

Version 0.0.8 also reconstructs the selected scope's archived schema-1 state from its retained original source/attempt/batch/envelope prefix during ordinary reads and write-time inspection. It uses migration provenance and the recorded scope-wide attempt cutoff, preserving original empty sources while excluding later registrations and batches first accepted after the cutoff. Exact canonical state and digests must agree; mismatches are refused without repair. The explicit migration's original row-preservation checks remain. This is stronger internal consistency, not independently authenticated custody; complete original configuration and omitted raw payloads remain unavailable. See [the prefix contract and tested boundaries](MIGRATION-PREFIX.md).

Run the regression suite and the focused migration suite with:

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests -p test_migration.py -v
```

Current session evidence, independent review, failed experiments and outstanding runtime gates belong in [TEST-RESULTS.md](TEST-RESULTS.md), [the lifecycle/migration design review](validation/LIFECYCLE-DESIGN-REVIEW-2026-12-12.md) and [NEXT-STEPS.md](NEXT-STEPS.md). These commands do not install engines or connect production. Python 3.11, real upstream integrations and deployment operating systems require their own observed validation.

### Walkthrough validation on 12 December 2026

The eight walkthrough/preparation/recovery shell blocks above were executed directly from this document on Python 3.12.16, SQLite 3.53.1 and Linux x86_64. They contain **31 collection CLI invocations** and two Python fixture/configuration preparation snippets. All block exit codes matched their expected values: seven blocks exited 0 and the deliberate rejected-import block exited 2. No unsuccessful walkthrough run preceded this result.

Post-run assertions confirmed revision 5/configuration version 3 in the final working ledger, with unknown current-period health, **5 retained original observations, 4 attempts and 1 finding**. The rejected second attempt remains present. Recovery from the earlier backup produced revision 4/configuration version 2 with current health at the fixed clock. The explicit migration produced database schema 2 with an unknown original registration timestamp. Report/export files were created; this execution does not add a visual browser or production validation claim.

## Primary implementation references checked

These sources explain the API behavior used by this design; they do not certify Sentinel's implementation:

- [SQLite Online Backup API](https://sqlite.org/backup.html): consistent copying and destination replacement semantics; Sentinel uses private staging for the replacement performed by an upgrade copy.
- [Python 3.11 SQLite connection backup](https://docs.python.org/3.11/library/sqlite3.html#sqlite3.Connection.backup): standard-library backup and progress callback available at the declared Python floor.
- [SQLite URI filenames](https://sqlite.org/uri.html): read-only opening and the stronger assumptions associated with `immutable`; migration does not make that immutability assertion.
- [SQLite ALTER TABLE](https://sqlite.org/lang_altertable.html#making_other_kinds_of_table_schema_changes): schema changes and transactional validation considerations; Sentinel uses explicit additive changes rather than writable-schema edits.
- [Python 3.11 filesystem operations](https://docs.python.org/3.11/library/os.html#os.link) and [replacement rename](https://docs.python.org/3.11/library/os.html#os.replace): platform-dependent hard-link support and why a replacement operation is unsuitable for the new-output contract.
