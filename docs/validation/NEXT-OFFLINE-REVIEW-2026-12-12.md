# Next offline priority: retained migration-prefix consistency

> Implemented and validated in 0.0.8 on 13 December 2026. This original dated design review is retained below; use [the implemented contract](../MIGRATION-PREFIX.md) and [current results](../TEST-RESULTS.md) for the present state.

Date: **12 December 2026**. Status: **read-only design review; implementation and new experiments remain pending**. The completed bridge work provides the starting checkpoint. This review changed no runtime or test files and ran no additional tests.

## Current coverage and the remaining gap

The proposed check is **not already implemented**:

- [`journal._migration_record`](../../sentinel/journal.py) validates the migration manifest, archived schema-1 state documents, their canonical hashes and the manifest's state/evaluation references. Its cutoff is a bounded recorded `attempt_count`.
- `journal._inspect` separately validates current schema-2 sources, versions, lifecycle events, batches, envelopes, attempts and the complete current scope-state fingerprint.
- [`migration._verify_migrated`](../../sentinel/migration.py) compares exact original rows and historical views during copy upgrade, before/after staging commit. Those strong initial checks do not reconstruct the old prefix on every later read.

The remaining relationship is whether the archived schema-1 state still describes the **retained pre-upgrade portion** of the current ledger after later appends. Adding that cross-check would detect inconsistent partial rewrites that separately self-consistent archive/current hashes do not establish. It would not authenticate history or defeat an owner who rewrites all content and assertions coherently.

Earlier [progress notes](../PROGRESS.md) record a small successful reconstruction feasibility experiment. This review does not relabel that earlier experiment as new execution. The new task should turn the idea into a bounded reusable check and adversarial regressions.

## Proposed reconstruction

Use the same existing read transaction and already validated current-scope data. Add a focused helper in the schema-2 verifier; keep the frozen [`journal_v1.py`](../../sentinel/journal_v1.py), identity constants and persisted schemas unchanged.

1. If the selected scope has no legacy manifest entry, skip prefix reconstruction. Fresh schema-2 ledgers and scopes created after migration retain their existing behavior. Do not accidentally reconstruct all migrated scopes for every selected-scope read.
2. Read the selected scope's archived state and manifest entry. Require `0 <= attempt_count <= len(validated_scope_attempts)` before taking the exact ordered prefix. The cutoff is the original **scope-wide sequence count**, not a time boundary or per-source count.
3. Identify original sources from their validated **migration-provenance registration** events and version-1 summaries. Include original sources with no observations/attempts. Exclude later local registrations, including local registrations whose `after_attempt` is also zero after an empty-history migration. Preserve the old lexical source order.
4. Take attempts with original sequences `1..attempt_count`, retaining exact documents and failures/rejections/retries. Require their old configuration/lifecycle bindings to remain the migrated version-1/revision-1 context. Never sort by recorded time or filter by the current configuration.
5. Select batch IDs with an **imported** receipt inside that prefix. Include successful empty/unsupported-only batches. Do not select a batch merely because a rejected prefix receipt mentions its ID: the first successful import may have happened after migration. An imported first commit may already be a semantic retry, so `is_retry: false` is not a selection rule.
6. Retain those batches and their aligned envelope records/objects in the original `batch_id` and `batch_id,line` orders. A later identical-batch retry does not add old envelopes; a later repackaged batch is excluded unless it was already committed within the cutoff.
7. Project/analyse only the retained prefix and construct the exact schema-1 state using the frozen state contract. Compare the **full canonical state bytes and digest** with the archived row and manifest, including evaluation ID. Avoid dictionary equality alone, which can equate JSON booleans with integers. Never compare a current main-file hash with the original migration snapshot-file hash: legitimate appends and WAL make those different.

Place the check after the required current data has been validated, and apply it during both ordinary reads and the existing write-time `_inspect(..., require_state=False)` path. A failed prefix check must roll back an attempted write. It must never repair, delete, rehash or replace historical records automatically. Initial copy migration must still pass while its new schema-2 state is being constructed.

Historical registration time remains unknown. Health evaluation time must not enter the reconstructed schema-1 state; the old state fingerprints cover evidence and deterministic evaluation, not a new freshness assessment.

## Concrete acceptance and experiment plan

| Case | Required outcome |
|---|---|
| Golden initial upgrade | Multiple scopes, Wazuh and normalized sources, expected-but-unobserved sources, duplicates, empty successful batches, success/retry/rejection/read failure and an existing finding all reconstruct the exact saved old state |
| Zero-attempt migration | Original registered sources remain in the old source hash; later sources registered at the same zero-attempt barrier are excluded by provenance |
| Legitimate later changes | New source in the old scope, entirely new scope, fresh imports, old-batch retry, repackaged copies, A → B → A, retirement/reactivation and explicit generation change leave the archived prefix equal |
| Rejected-before / accepted-after | The historical padded-time case retains the rejected prefix receipt but excludes a same-ID batch first accepted after the cutoff; the reconstructed old batch/envelope sets remain correct |
| Cutoff and context corruption | Too-large cutoff, changed cutoff, deleted old attempt, old attempt rebound to a later configuration/revision, or altered original source inventory is refused |
| Archive/current cross-check | Change an archived component fingerprint and repair its row/manifest/current migration hashes so the old verifier remains internally self-consistent; the new prefix comparison must reject the disagreement |
| Retained evidence alteration | Change an old envelope raw-reference digest and repair the current row/state hashes without changing its archived prefix; the new check must refuse it. This is a consistency test, not a claim of malicious-owner protection |
| Canonical types and documents | Boolean/integer substitutions, unexpected archived fields, noncanonical documents and invalid version identifiers are refused rather than accepted through loose equality |
| Read/write behavior | Valid snapshots, reports, exports and bridge conversion stay unchanged. Corrupt-prefix reads fail; rejected writes leave database bytes/records unchanged. Ordinary backup retains its documented separate contract and its restored copy must pass explicit verification |
| Transaction and recovery | WAL-backed evidence and a controlled concurrent append produce one consistent snapshot. Backup plus explicit restored verification retains the same prefix. No extra database connection may mix pre/post-append reads |

For the cross-check reproduction, first use disposable synthetic copies to record exactly which coordinated alterations the unchanged 0.0.7 verifier accepts. Preserve those observations and distinguish them from the stronger candidate behavior. Then add the new helper and demonstrate refusal without data mutation. Do not claim an unexecuted corruption experiment already passed.

Keep this scoped to the existing collection formats. Do not import the bridge's Wazuh-only restriction, 1,000-measurement cap or 32-origin cap into general historical verification; valid schema-1 ledgers have their own existing bounds and source types.

## Risks, compatibility and validation gates

The helper should reuse validated arrays rather than querying/reparsing the database repeatedly. An additional bounded projection/analysis has a measurable cost; record representative old-prefix and later-append sizes, elapsed time and result fingerprints before deciding whether optimization is necessary. There is no new production performance claim. Do not silently skip the check for large-but-supported histories.

The selected-scope check does not imply every other scope's prefix was semantically revalidated. Preserve existing global manifest/archive inventory checks and document the selected-scope semantic boundary. An explicit future whole-ledger verifier can be a separate decision.

Exact old evaluation depends on the existing rule/projection contract. Do not bump those constants or reinterpret old timestamps to make a comparison pass. Future rule migrations need their own compatibility design. This change should reject inconsistent historical relationships while preserving all valid existing views and evidence identifiers; it should require no schema migration or historical rewrite.

The next session should verify the latest documented baseline before edits, run focused new regressions plus the integrated suite, and rerun the pinned historical oracle because `journal.py` is one of its actually loaded modules. Exercise migration, backup verification and the bridge path against valid and corrupted migrated fixtures. Refresh installed-package checks only for the changed runtime surface. Record exact outcomes, failures, source hashes and the stricter verification boundary in the new checkpoint.

No owner action, service deployment, production data, network collector or paid capacity is required for this next offline task. Source authentication, signed custody, Windows/Python 3.11 execution, power-loss behavior and real collection remain separate validation gates.
