# Independent migration-prefix regression review

Date: **13 December 2026**. Scope: synthetic disposable ledgers and the candidate 0.0.8 journal verifier. No upstream service, production telemetry, public release, network collection or paid resource was used. The coordinating work stream owns the final integrated suite and GitHub checkpoint.

## Executed result

The **first focused execution passed all 31 test methods**:

```text
python3 -m unittest discover -s tests -p test_migration_prefix.py -v

Ran 31 tests in 6.511s

OK
```

Exit code was 0, with no failures, errors or skips. Subprocess wall time was **6.633341 seconds**. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux**. All 21 runtime modules and both new test/helper files retained the same source hashes throughout the run. These are local development timings, not throughput or production-capacity measurements.

The [exact first-run record](migration-prefix-review-first-attempt-2026-12-13.json) contains the command, complete output, runtime, elapsed time and source fingerprints. Its filename identifies the first attempt; that attempt succeeded. No earlier unsuccessful focused run was discarded or relabelled.

Package metadata still read 0.0.7 during this focused evaluation of the next 0.0.8 candidate. Afterward, the coordinating work stream changed metadata to 0.0.8 and added explanatory lines to the journal module docstring without changing the helper behavior. The first-run fingerprints remain exact and unmodified; the later integrated-suite record covers those final source bytes. No redundant focused rerun was needed for those metadata/documentation edits.

Owned files:

- [test_migration_prefix.py](../../tests/test_migration_prefix.py): 31 independent test methods.
- [prefix_support.py](../../tests/prefix_support.py): deliberately coordinated archive/current-state mutation helpers.

The runtime implementation remained with the coordinating work stream. This review changed no runtime code, Git refs, remote services or existing tests.

## Test independence and fixture boundaries

Tests create schema-1 fixtures with the already frozen internal `journal_v1` writer, migrate them through the public copy-upgrade API, then exercise the public schema-2 snapshot, write, backup and bridge APIs. The internal writer is a fixture mechanism; it is not an independent execution of historical source. The separately pinned historical compatibility harness remains the cross-version oracle.

Mutation helpers load stored JSON directly, change a chosen component and independently recompute its row, manifest and current migration-component hashes. They never call the candidate verifier or prefix reconstruction helper to manufacture an expected state. Thus an expected refusal cannot be explained solely by forgetting to repair an old row or current-state hash.

The rejected-before/imported-after fixture constructs a valid rejected receipt with the same batch identity as a later accepted batch. It exercises persisted history semantics without claiming to rerun a historical parser. The independent pinned compatibility experiment supplies that separate earlier-parser evidence.

All fixture principals, computers, sources, generations and input files are fictional. The original schema-1 file is byte-compared before/after migration. Archive documents and fingerprints are compared directly where preservation is the assertion. The tests do not reinterpret a local file as genuine capture data.

## Valid histories that remain valid

| Coverage | Observation required by the passing regression |
|---|---|
| Multiple scopes and adapters | Wazuh and normalized sources, an expected-but-unobserved source, rejection/read failure and another scope retain exact archived rows and preserved public views |
| Zero-attempt original inventory | Two migrated registrations remain distinct from a later local registration even though all three have `after_attempt: 0` |
| Global attempt order | Interleaved sources retain the scope-wide prefix, failed/rejected receipts and original sequence numbers after a later attempt with a regressed clock |
| Empty successes | Empty and unsupported-only successfully committed batches remain part of the original batch set even with no envelopes |
| First commits already marked retry | A repackaged batch first committed before migration remains historical despite `is_retry: true` |
| Rejected before, accepted afterward | A same-ID batch rejected in the original prefix and first imported after migration stays out of the archived batch/envelope set; the old rejection remains exact |
| Later lifecycle changes | A → B → A, retirement/reactivation, an explicitly changed generation, a later source and an entirely new scope remain valid without changing archived state |
| General ledger bounds | A real 1,001-observation normalized fixture and a registered source with 33 origins remain valid; the bridge's narrower caps do not leak into general verification |
| Fresh schema 2 | A scope without migration state does not call the frozen schema-1 state reconstruction path |
| Restored evidence | A consistent backup has the same verified view/archive rows and derives exactly equal bridge bundle members |

The bridge assertions preserve unknown coverage, original attempt history and first-commit/provenance behavior. The fixture's request remains explicitly synthetic and bound to the actual verified state. No generation or phase is inferred from timestamps.

## Coordinated changes that are refused

The passing tests require refusal without modifying the source database for:

- A changed archived source-set fingerprint after repairing the archive row, manifest and current migration-component hashes.
- Boolean archived schema version, an unexpected archived field, or a changed archived rule version with repaired dependent hashes.
- Manifest numeric aliases: Boolean/float `from_database_version`, floating `to_database_version`, and floating application ID that compare numerically equal to the expected integers.
- A smaller valid-looking cutoff that omits an original successful attempt, or a cutoff greater than the number of retained attempts.
- An original migration registration relabelled as a structurally valid local registration with its current lifecycle hash repaired.
- An original envelope's raw-line fingerprint changed with both its row digest and current envelope-set fingerprint repaired.
- Failed-attempt metadata changed with both its row digest and current attempt-set fingerprint repaired.
- A bridge request updated to pin the newly repaired current-state hash of an inconsistent archive. Conversion still performs real ledger verification, refuses the input and creates no output directory.

Global archive/manifest structural checks remain distinct from selected-scope semantic reconstruction. A Boolean schema version in another archived scope is refused globally. A structurally valid but semantically inconsistent archive for `lab-a` does not force a newly added scope to reconstruct `lab-a`'s prefix; directly reading `lab-a` does refuse it. The tests document this selected-scope boundary rather than claiming whole-ledger semantic verification on every read.

These mutations demonstrate stronger internal consistency. A database owner who coherently rewrites all evidence, history and assertions remains outside the guarantee. Neither repaired hashes nor a passing prefix comparison provide signed custody or source authentication.

## Write-time rollback and backup boundaries

Already-corrupt prefix history blocks public collection, source registration, reconfiguration, retirement and failed-read receipt writes. Each rejected operation leaves the database bytes unchanged.

A separate trigger-based regression exercises the more important write-time boundary. The initial public inspection sees valid history. A synthetic `AFTER INSERT ON attempts` trigger then changes an archived source-set fingerprint and repairs its manifest references inside the same write transaction. The subsequent `_write_state(..., require_state=False)` inspection must reconstruct the original prefix, detect disagreement and roll back the entire transaction. The final database bytes and public view match the original. This ensures the new check is not accidentally guarded only by `require_state=True`.

Ordinary backup retains its existing documented contract. It can copy a structurally valid SQLite file without establishing semantic prefix validity. The regression verifies that a copied inconsistent ledger fails the separate public snapshot verification, while the original bytes remain unchanged. A valid restored copy is separately verified before bridge derivation is compared.

## SQLite transaction checks

The new public snapshot path opens exactly one SQLite connection in the dedicated connection-count regression. Other tests exercise actual WAL-backed databases:

1. A retained reader prevents checkpointing while a second writer commits a later attempt. Main-file bytes stay unchanged, committed WAL bytes exist, and verification includes both attempts with the original archive still valid.
2. A controlled append commits after the tested snapshot has read its scope-state row. That snapshot returns the complete earlier view; a later independent read returns the appended view.
3. A controlled coordinated archive/current-state alteration commits after the tested snapshot has begun. The active snapshot still returns its earlier valid view; a later independent read refuses the inconsistent prefix. This would expose a helper that reopened the archive through a second connection and mixed two states.

The controlled writers are deterministic test instrumentation. These checks are not power-loss, hostile-filesystem-owner, Windows or network-filesystem validation.

## Review findings and unsuccessful experiments

No runtime correctness defect was discovered by this independent focused run, and no unsuccessful focused test execution preceded it. Before execution, preparation review corrected two fixture names: the normalized event kind uses supported `auth.success`, and the raw-line fingerprint field is `raw_sha256`. These were preparatory test edits, not failed runtime experiments.

Source inspection of the candidate confirms that it reuses the already bounded and validated current arrays, selects migration-provenance original sources and the scope-wide attempt cutoff, admits only batches imported within that prefix, reconstructs the frozen schema-1 state, and compares canonical archive bytes and digests inside the same connection. Global manifest integer checks were also tightened. The review found no automatic repair, schema migration, new source restriction or historical timestamp reinterpretation.

The parent work stream separately owns the pinned 0.0.7 gap reproduction and measured reconstruction-cost experiment. Those results are not inferred from this test run. Final integrated, historical and installed-package records may use later metadata/documents; compare the exact source hashes when determining which execution covers a file revision.

## Remaining limits

The fixtures are bounded synthetic examples. The suite does not prove authenticity, detection accuracy, complete collection coverage, real restart/reset/restore behavior or resistance to fully coherent rewrites. No Python 3.11/Windows runtime, clean OS, network storage, crash/power-loss recovery or live upstream system was exercised. One thousand and one observations and 33 origins are contract-boundary regressions, not capacity claims. Existing production and publication approval boundaries remain unchanged.
