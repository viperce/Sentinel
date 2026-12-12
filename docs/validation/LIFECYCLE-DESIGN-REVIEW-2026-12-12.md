# Source lifecycle and migration design review

Date: **12 December 2026**. Starting repository checkpoint: `24a721d17d0174fe2afcb3d3b12605fe82f22496`, version 0.0.4. This review concerns an explicit collection-ledger schema-1 to schema-2 upgrade and versioned source lifecycle. It is an internal engineering review using the current source and primary documentation, not a production audit. The independent migration checks below were executed after implementation became available.

## Compatibility boundary

The current collection verifier binds each batch and attempt to the single immutable source summary in `sources`. Its scope-state hash also depends on the complete ordered source, batch, envelope and attempt sets. Merely updating the `sources` row would reinterpret earlier evidence and fail verification. Preserving old rows while looking up only the newest configuration would be equally incorrect.

Keep an exact version-1 reader/verifier for earlier collection ledgers. Select the implementation using both SQLite `application_id` and `user_version`; the earlier normalized-v2 evidence store has a different application identifier even though its database version is also 1. A schema-2 migration must explicitly refuse that older evidence format because it lacks the necessary origin and receipt contract.

Schema 2 needs immutable configuration revisions plus explicit retirement/reactivation history. Every attempt must reference the revision under which it was made, including rejected or failed attempts that have no committed batch. A configuration fingerprint alone cannot distinguish the revision history A → B → A. Preserve revision identity separately from content identity.

Existing tests exercise the public `journal` API and deliberately patch its capacity constants. Moving implementations behind a dispatcher should preserve equivalent test semantics; retarget a test seam only when the runtime implementation moved, without weakening its outcome assertions.

## Evidence invariants

1. **Historical interpretation:** resolve each accepted envelope, batch and failure receipt against its original configuration revision. A later mapping or policy cannot overwrite that interpretation.
2. **Complete scope inventory:** take the union of scope identifiers present in all legacy tables and require the same inventory in `scope_state`. A migration that enumerates only state rows could omit an inconsistent orphan scope.
3. **Exact preservation:** retain the canonical document bytes and document SHA-256 values for existing source summaries, batches, envelopes and attempts. Archive original schema-1 scope states and retain their fingerprints. The new overall state fingerprint is expected to differ; original observations, findings and the detection evaluation ID should remain unchanged when the rule/projection is unchanged.
4. **No invented history:** legacy source registration timestamps were not stored. Migration can record when the configuration was adopted into schema 2, but must mark its earlier lifecycle time as unknown. It must not invent an old registration time, source authentication or a newer observation receipt.
5. **Failure continuity:** retirement removes an active collection obligation without deleting or resolving its previous failed imports. Reactivation and reconfiguration do not create fresh evidence. Historical failures remain visible, and a retry of old good input cannot clear an unresolved failure.
6. **Mapping conflicts:** a new configuration may change mappings for future observations. A forwarded copy of an already retained original observation that now maps to different semantic identity must remain a conflict, not replace the earlier record or silently become a different event.
7. **Ordered commands:** a lifecycle operation should require the current expected revision and preserve operation order. A stale administrative request must fail without changing state. Actor/reason fields are bounded local assertions, not authenticated-user evidence.

## Copy-only migration procedure

The proposed migration reads an existing collection ledger and creates a separately named destination. It never upgrades the original file in place. Recommended implementation steps are:

1. Validate source/destination paths and format identifiers. Refuse identical paths, links or existing destinations. Set explicit whole-ledger size/scope limits in addition to the existing per-scope bounds.
2. Open the source using a read-only SQLite URI and create a consistent private snapshot through SQLite's backup API. Validate the complete snapshot with the version-1 verifier; a prior validation followed by an unrelated later file copy is insufficient.
3. Build or transform only private staging files. Keep the destination name absent until every migration check succeeds. Do not execute unreviewed copied triggers or use writable-schema shortcuts.
4. Install revision/lifecycle metadata and preserve original document bytes. Use transactions for schema/data changes; check SQLite integrity and foreign references as well as the semantic Sentinel contract.
5. Verify every migrated scope, not only a selected report scope. Compare original observations, findings, attempts, batches and envelopes with the verified source snapshot. Record migration origin and preserved legacy fingerprints.
6. Close SQLite connections, flush the completed file, then publish without replacing an existing path. A same-filesystem hard-link publication can provide a no-replacement operation; do not substitute `os.replace`, which intentionally permits replacement. If the filesystem cannot support the selected safe publication method, fail explicitly.
7. Clean up private staging after success or failure. A failure before publication must leave the destination absent and the source usable. After publication, do not delete a newly visible destination because of an unrelated later cleanup error.

An offline, quiescent source makes source-file byte preservation reproducible. If another process writes concurrently, a consistent backup can still represent a valid snapshot but cannot prove that the source's final bytes remained unchanged. The implementation must describe its supported concurrency contract and avoid asserting both outcomes indiscriminately. Busy/locked backup operations also need a bounded abort path; a successful transaction timeout configuration alone does not establish a bounded whole backup loop.

## Primary documentation checked

- [SQLite Online Backup API](https://sqlite.org/backup.html): copying through the backup API produces a consistent destination snapshot. The API replaces destination contents, which is why the destination handle should be a private staging file.
- [Python 3.11 sqlite3](https://docs.python.org/3.11/library/sqlite3.html#sqlite3.Connection.backup): the standard-library connection exposes backup operation and progress-callback controls. Pinning this documentation to the declared Python floor avoids assuming a newer Python-only interface.
- [SQLite URI filenames](https://sqlite.org/uri.html): `mode=ro` opens a database read-only. Do not use `immutable=1` as a shortcut for a possibly changing file; that makes a stronger immutability assertion.
- [SQLite ALTER TABLE](https://sqlite.org/lang_altertable.html#making_other_kinds_of_table_schema_changes): schema changes can affect references, and the documented generalized procedure uses a transaction and foreign-key verification. Direct writable-schema edits are unnecessary for this project.
- [Python 3.11 filesystem operations](https://docs.python.org/3.11/library/os.html#os.link): hard-link availability depends on the platform/filesystem. [os.replace](https://docs.python.org/3.11/library/os.html#os.replace) deliberately replaces an existing destination, which conflicts with Sentinel's no-overwrite output contract.

These sources support API semantics. The staging, revision binding and lifecycle health policy above are project design decisions and must be validated by local experiments; the documentation does not certify this implementation.

## Independent acceptance criteria

| Case | Required observation |
|---|---|
| Schema-1 ledger with successful, rejected, retried and empty/unknown sources across scopes | All historical documents and observations retained; no fabricated freshness |
| Bad hash, missing receipt, orphan scope or invalid schema in the source | Migration refuses; source unchanged; destination absent |
| Destination exists, is a dangling link, or appears during final publication | Existing destination untouched; source unchanged |
| Failure during migration metadata insertion, verification or publication | No partially published destination; private staging cleaned safely |
| Reconfigure A → B → A | Distinct revisions and correct per-attempt attribution |
| Retire/reactivate after a failed import, then retry older good data | Failure remains visible and no artificial freshness |
| New original event after reactivation/current configuration | Recovery follows new evidence while preserving old failure counts |
| Historical copy under a changed account mapping | Conflict or explicit documented rejection; old evidence unchanged |
| Corrupted lifecycle event/current-head/revision linkage | Read/import refuses inconsistent state |

## Implemented migration and executed checks

`sentinel/migration.py` implements the copy-only procedure. The public call is `migrate(source, destination, *, now=None)`. The source must be a non-symlink regular schema-1 collection ledger, the destination must be new, and the complete snapshot must contain between **1 and 100 scopes**, within a **512 MiB** whole-ledger limit. Empty schema-1 ledgers and unexpected schema objects are explicitly refused. SQLite backup progress has a **10-second deadline**; its ordinary database connection operations retain their separate SQLite timeout.

The migration preserves the original columns and document/hash strings of `sources`, `batches`, `envelopes` and `attempts`; exact old scope-state rows move into `legacy_scope_state`. Additive columns bind old batches and attempts to configuration version 1 and old attempts to source revision 1. The manifest records the consistent snapshot fingerprint, migration time, format identifiers, complete scope inventory, old state fingerprints, evaluation IDs and attempt counts. It contains no source path or original account lookup map.

Every scope is checked with the frozen v1 verifier before upgrade. The implementation checks exact legacy row fingerprints, the unchanged evidence/findings/evaluation IDs and the complete new v2 interpretation both before committing and after reopening the committed staging file. Only then does it publish through a no-replacement hard link. Results explicitly report whether the parent directory was synced and whether private staging cleanup succeeded. A cleanup-only failure retains the completed destination and reports the limitation.

Executed in **Python 3.12.16, SQLite 3.53.1, Linux x86_64**:

```bash
python3 -m compileall -q sentinel/migration.py tests/test_migration.py
python3 -m unittest discover -s tests -p test_migration.py -v
```

The compile check exited 0. The first complete migration suite run reported:

```text
Ran 30 tests in 0.586s

OK
```

There were **30 passes, zero failures, zero errors and zero skips**. Earlier incremental execution of 14 refusal/path/limit cases passed in 0.194 seconds while the upgrade helper was still being implemented. No failing full migration run preceded the result above.

The successful checks include multiple scopes, a real synthetic detector finding, successful/rejected/missing-file/retry receipts, a source with no observations, exact retained SQL rows and unchanged quiescent source-file bytes. They also exercise continued import into the migrated store and the v1 read-only compatibility boundary. A WAL-mode fixture retains a committed second event in the write-ahead log; migration includes it, demonstrating that the implementation uses a SQLite snapshot rather than copying only the main file.

Negative and injected-failure checks cover wrong application/version identifiers; another scope's corrupt hash; missing receipts; hidden orphan scopes; unexpected triggers, tables and indexes; the size/scope bounds; the backup deadline; pre-existing destinations and symlinks; a competing destination writer; an unsupported hard-link operation; an upgrade exception; changed historical rows; and failed verification after staging commit. All pre-publication failures tested left the original bytes unchanged and the requested destination absent, except the race case where the competing writer's destination was correctly preserved. Private staging was removed in those cases.

Post-publication checks simulate an unavailable directory sync and a failed staging cleanup. Both keep the completed destination readable and report the corresponding false result flag. On this POSIX host the published database mode was `0600`. These are local API/permission checks, not actual power-loss or Windows tests.

The frozen v1 verifier was separately compared byte-for-byte with `sentinel/journal.py` at the starting checkpoint and matched. Implementation/test fingerprints at this independent run:

| File | SHA-256 |
|---|---|
| `sentinel/journal_v1.py` | `109f665fe2d541dac32931275c9237d71960094cb75450d24b380f3dd63408db` |
| `sentinel/migration.py` | `a5017dafdba272f8a86319c538b1e9dee2b610dc7bf48120e0aa675dfcbd17cc` |
| `tests/test_migration.py` | `2ddd07150c55d4907d9b3d877ab7ff8b5a361c0d9b80b6bce08e1dce2d376f3f` |

Lifecycle transition, reconfiguration, mapping-conflict and report acceptance results are owned by the main integration validation; the 30-test count above refers only to the independent migration suite. The final full-project regression record supersedes this intermediate file fingerprint if a later integration correction changes these files.

## Limits

The scope is bounded local files and SQLite. No upstream collector, VM, live event stream, production data, deployment authentication, notification service or active response is involved. Checksums detect inconsistent changes; they do not authenticate a database owner. Windows/filesystem portability and actual power-loss durability require separate environment-specific evidence if they are not exercised locally.
