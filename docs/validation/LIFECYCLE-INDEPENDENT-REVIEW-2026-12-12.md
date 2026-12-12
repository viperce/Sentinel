# Independent lifecycle integrity review — 2026-12-12

## Scope and outcome

Reviewed the schema-2 collection ledger, historical configuration bindings,
attempt and batch version contexts, lifecycle sequence barriers, retained retry
memory, failure preservation, and scope-state fingerprints. This was a focused
code review with disposable synthetic SQLite experiments. It was not an
external security audit or a production validation.

One concrete integrity gap was reproduced and corrected during this session:
stored historical configuration summaries could be normalized before their
exact canonical form was checked. Seven independent regression tests now pass.
The integrated offline suite at this review checkpoint passes 331 tests.

No production systems, live telemetry, paid resources, or remote network calls
were used by the review. The parent development task owns repository saves and
the final checkpoint verification.

## Confirmed issue and correction

The initial schema-2 `source_versions` reader called
`validate_summary(_decode(row))`. `_decode` verified canonical JSON and the
individual document hash, but `validate_summary` normalized duplicate or
unsorted origin bindings. The normalized result could match the lifecycle's
retained summary and reproduce the original scope fingerprint even though the
stored historical version document had changed.

The reproduction used a newly registered synthetic source:

1. Read the version-1 document from `source_versions`.
2. Append a duplicate of its first origin binding.
3. Replace that document and recompute only its individual SHA-256 value.
4. Read the ledger through `journal.snapshot` without changing `scope_state`.

Observed result before correction:

```text
{'mutation_accepted': True, 'unchanged_state_sha256': True}
```

The implementation now retains the decoded document and requires its validated
summary to equal that exact stored form before admitting the version. This is
consistent with the existing check on initial source summaries. The new tests
cover both duplicate bindings in an older configuration version and reordered
bindings in a version with two distinct origins. Both edits are refused after
the correction, even when their individual row hashes have been recomputed.

This defect concerned canonical historical representation and consistency; the
experiment did not establish an identity reassignment or altered finding.

## Additional invariants exercised

`tests/test_lifecycle_review.py` checks the following observable behavior:

| Scenario | Required result |
| --- | --- |
| Rebind an earlier retry to version 3 after configuration A → B → A, with a matching configuration fingerprint and a recomputed context digest | Refuse the read because version 3 did not apply at that attempt sequence |
| Reassign an existing batch to a later version that has the same fingerprint | Refuse the read because the batch remains bound to its first successful receipt |
| Move a retirement barrier before a committed receipt and recompute the lifecycle digest | Refuse the read because the receipt would fall within a retired period |
| Change lifecycle reason text and recompute only the operation's row hash | Refuse the read because the retained scope fingerprint covers the operation metadata |
| Fail configuration persistence after a new version is inserted but before its lifecycle operation is inserted | Roll back the complete transaction, leaving the database bytes and observable history unchanged |
| Fail the scope-state update after a lifecycle operation is inserted | Roll back the complete transaction, leaving the database bytes and observable history unchanged |

The synthetic context-edit tests deliberately recompute the affected component
of the scope fingerprint. Their refusal therefore checks the historical
binding rules in addition to simple digest disagreement. No test asserts that
an unsigned local ledger can resist an owner replacing every historical row
and all accompanying digests.

Review of the normal A → B → A path found that the original batch keeps its
first committing configuration version while subsequent receipts carry their
actual current version and source revision. Per-source retry memory spans all
retained versions. Reusing a policy or an old file cannot become first-seen
evidence merely because its configuration version changed.

## Exact validation results

Focused independent review:

```text
python3 -m unittest discover -s tests -p test_lifecycle_review.py -v
Ran 7 tests in 0.128s
OK
```

Integrated offline suite after the correction and new review tests:

```text
python3 -m unittest discover -s tests
Ran 331 tests in 2.150s
OK
```

All commands exited with status 0. The seven test methods include two distinct
configuration transaction-failure subtests. A later session may have additional
tests; these counts describe the observed review checkpoint.

## Interpretation and remaining limits

Lifecycle ordering uses persisted sequences and attempt barriers, not clock
sorting. Configuration summaries, historical source revisions and receipt
contexts remain available for review. The `historical_health` projection
reevaluates the complete retained receipt history with the current expectation;
it is not a stored report of health as previously evaluated. Exact earlier
policy summaries remain in `configuration_versions`.

Actor and reason metadata are local assertions, not authenticated identities.
Hashes support consistency checking and reproducibility; no external signing
or immutable remote audit anchor was implemented. Coverage remains unknown.
This review does not establish detection accuracy, live collection behavior,
production readiness, filesystem crash durability, or operating-system access
control guarantees.

The confirmed defect is resolved and no additional blocker was found within
the reviewed paths. Final release notes, incremental private GitHub saves and
the verified continuation prompt remain the parent task's responsibility.
