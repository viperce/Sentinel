# Retained migration-prefix consistency — 0.0.8

## What is checked

When an explicitly upgraded schema-2 ledger is inspected, Sentinel now reconstructs the selected scope's original schema-1 state from its retained source, attempt, batch and envelope records and compares the exact canonical result with the archived state. The comparison runs within the **same existing read or write transaction** as the current-state verification. It changes no stored document, identity, schema or evaluation fingerprint.

The original schema-1 reader, collection timestamp profiles, versioned lifecycle behavior and ledger-to-capture bridge remain separate preserved contracts. Fresh schema-2 scopes without an archived predecessor keep their existing verification path. The [original design review](validation/NEXT-OFFLINE-REVIEW-2026-12-12.md) records the proposal before implementation; [current results](TEST-RESULTS.md) identify executed tests and limits.

## Why the extra relationship matters

The preceding verifier checked archived documents against their hashes and migration manifest, then checked the current schema-2 records against the current state. Initial copy migration also compared exact historical rows. Those checks did not reconstruct the archived portion on subsequent reads after later additions.

A pinned 0.0.7 experiment reproduced three inconsistencies that remained accepted after dependent hashes were repaired: a different archived source-set fingerprint, a changed retained original raw-line fingerprint, and archived `schema_version: true` comparing equal to integer 1. The [initial probe](validation/migration-prefix-initial-probe-2026-12-13.json) retains its exact source, baseline module hashes, fixture hashes and observed results. This is a demonstrated consistency gap, not evidence that a fully coherent malicious rewrite can be authenticated.

The new comparison binds the archive to the retained original history. It refuses a disagreement rather than repairing or replacing either side.

## Reconstruction rules

| Input | How the original prefix is selected |
|---|---|
| Scope | The caller's explicit selected scope; its existing migration-manifest entry |
| Original sources | Validated migration-provenance registration events and their original/version-1 summaries, in original lexical source order |
| Original attempts | The exact scope-wide ordered prefix ending at the manifest's recorded `attempt_count` |
| Original batches | Batch IDs with an **imported** receipt inside that prefix, in existing batch order |
| Original envelopes | The original envelope records and parsed objects aligned with those historical batches, preserving batch/line order |
| Original events/findings | Existing deterministic projection and rules applied only to those original envelopes |
| Archived state | Exact canonical schema-1 bytes, state digest and evaluation ID, using the unchanged frozen state contract |

Original registered sources with no attempts remain part of the old source inventory. A later local registration is excluded even if the old prefix was empty and both registrations have `after_attempt: 0`. The migration provenance, not a timestamp, distinguishes them.

Every old attempt must still bind to an original source, configuration version 1 and lifecycle revision 1. Its complete document is retained, including failed/rejected/retry outcomes and raw batch accounting. The cutoff cannot exceed the number of retained scope attempts. Failed reads need no event timestamp and cannot disappear through a time filter.

A rejected old receipt may name a batch that was first accepted after migration, such as the formerly unsupported zero-padded Windows timestamp spelling. That receipt remains historical; the later committed batch and its envelopes are excluded from the old state. Conversely, a first imported receipt may already be a semantic retry because its original events were known: it still commits a historical batch when inside the cutoff. Successful empty/unsupported-only batches are retained.

The comparison uses canonical bytes and digests, avoiding Python Boolean/integer equality aliases. Related manifest version/application identifiers and archived schema versions now require actual integers. These stricter structural checks apply to the existing global migration inventory; full prefix reconstruction applies only to the selected scope.

## Valid later history stays valid

Adding a source or scope, appending new observations, retrying an original batch, committing repackaged copies, changing policy A → B → A, retiring/reactivating a source, or explicitly selecting a later generation does not replace the archived prefix. Original unknown registration time remains unknown. Tied or regressed clocks do not move records across the migration cutoff.

The verifier continues to support both Wazuh and normalized collection sources within their existing ledger bounds. It does not apply the bridge's Wazuh-only restriction, 1,000-measurement sample bound or 32-origin manifest bound to general historical verification. Independent tests exercise an actual 1,001-observation normalized prefix and a 33-origin configuration.

The new helper reuses the already validated bounded arrays. It opens no additional database connection, infers no generation and introduces no new persistent cache or history format. A selected-scope verification does not claim to have semantically reconstructed every other archived scope.

## Commands and failure behavior

Existing commands gain the check through their normal snapshot/inspection path:

```bash
python3 -m sentinel collection verify --database local-data/upgraded.sqlite --scope example-lab
python3 -m sentinel collection export --database local-data/upgraded.sqlite --scope example-lab --output local-data/verified-export.json
```

Use your own explicitly selected local synthetic ledger and a new output path. The source lifecycle guide describes the explicit [copy upgrade and recovery workflow](SOURCE-LIFECYCLE.md). No new automatic migration or repair command is added.

Reads, reports, exports and bridge conversion refuse a selected scope whose original prefix disagrees with its archive. Imports, registration and lifecycle writes also inspect existing state before mutation and check again when writing the resulting state. A mismatch discovered inside a write transaction rolls back that attempted operation. An independent trigger test introduces corruption after the initial valid check and confirms the write-time gate catches it.

Ordinary `collection backup` keeps its existing contract: it copies the database and performs SQLite integrity checking, but the restored file still needs explicit semantic verification. A backup of a semantically inconsistent ledger can be copied; subsequent `collection verify` must refuse it. No new provenance assurance is implied by backup creation alone.

Preserve any refused original for investigation and compare with independently retained evidence or an already verified backup. Automatically rehashing an archive to match altered history would defeat the purpose of this check and is not implemented.

## Evidence and operational limits

The captured integrated suite passes **570 tests**, including **31 new independent prefix regressions**. They cover exact historical rows, initial/empty/multi-scope migrations, valid later changes, successful empty batches, same-ID rejection/import boundaries, coordinated rehash mutations, strict canonical types, write rollback, bridge/backup behavior and one-connection SQLite WAL snapshots. See [the independent review](validation/MIGRATION-PREFIX-REVIEW-2026-12-13.md) and [complete test report](TEST-RESULTS.md) for exact commands, fingerprints, first-run results and other experiments.

Read-only verification does not intentionally modify evidence. Quiescent source-byte preservation and controlled concurrent WAL snapshots are separate tested properties; SQLite may use its normal WAL/shared-memory mechanisms. The current selected-scope verification boundary, trusted local directories and existing bounded storage limits remain unchanged.

The reconstruction adds bounded projection/analysis work proportional to retained original evidence. Representative fixture sizes and observed read timings are recorded by the repeatable pinned/current experiment; they do not establish production capacity or justify skipping the check on a supported larger prefix.

All development evidence is synthetic. No live Wazuh/LibreNMS service, production source, real endpoint capture, hosted CI or paid resource is involved. Source authentication, signed custody, protection against a fully coordinated rewrite, Windows/Python 3.11 execution, network filesystems and power-loss durability remain separate unverified gates. Missing capture stages and real coverage remain unknown.
