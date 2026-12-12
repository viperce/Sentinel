# Test results — 0.0.8 retained migration-prefix consistency

## Latest executed validation

Date: **13 December 2026**. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. Runtime tests used generated local synthetic evidence. No production system, real collector, hosted CI, public release or paid resource was used.

| Check | Observed result |
|---|---|
| Unchanged 0.0.7 baseline | **539 tests passed in 22.379 seconds**; project checks passed; starting tree clean |
| Captured integrated 0.0.8 suite | **570 tests passed in 29.214 seconds**, zero failures/errors/skips |
| Independent migration-prefix regressions | **31 tests passed in 6.511 seconds** on the first focused execution |
| Initial existing migration/lifecycle/timestamp suites | 30 passed in 0.552 seconds; 25 in 0.711 seconds; 23 in 0.143 seconds |
| Pinned 0.0.7 prefix comparison | **19 reference and 41 current checks passed**, first complete comparison |
| Pinned 0.0.5 historical compatibility | **4 reference and 28 current checks passed**, first current run |
| Installed 0.0.8 wheel | **64 checks passed across 72 commands**, retaining all 56 prior gates |
| Valid migrated evidence | Five fixture views and SQL table-value fingerprints match pinned 0.0.7; complete bridge bundle unchanged |
| Synthetic restored backup | Verified view and five-file bridge bundle reproduce the original |

The 31 new regression methods are included in 570. The integrated unittest subprocess took **29.362617 seconds** wall time; unittest reported 29.214 seconds. Baseline wall time was 22.567858 seconds. All captured source/test hashes stayed unchanged during the final run. These durations are development observations, not production ingestion or detection benchmarks.

Starting head: [`24235ae86616bdb3581f8b138ead3c5b236e06b0`](https://github.com/gregvaneyk/Priory-Sentinel/commit/24235ae86616bdb3581f8b138ead3c5b236e06b0). The verifier, independent tests, initial probe and full regression evidence were saved incrementally as [`3e59dc060faf3505c7f056bd97690374106cc01d`](https://github.com/gregvaneyk/Priory-Sentinel/commit/3e59dc060faf3505c7f056bd97690374106cc01d), tree `146908a430a28dbe8344921663198c1158b5a446`; all 205 remote blobs matched the staged local snapshot. Later validation and documentation checkpoints retain the completed comparison, package evidence and handoff. Use the current head as the authority.

## Reproduce and inspect

Run from the repository root. Result paths and demonstration directories must be new; never overwrite dated evidence.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 scripts/check_migration_prefix.py --output local-data/prefix-NEW.json --date 2026-12-13
python3 scripts/check_historical_compatibility.py --output local-data/historical-NEW.json --date 2026-12-13
python3 scripts/validate_package.py --output local-data/package-NEW.json --date 2026-12-13
```

The prefix comparison requires pinned 0.0.7 commit `24235ae86616bdb3581f8b138ead3c5b236e06b0` already in local Git; the older historical oracle requires pinned 0.0.5 commit `fac2928ed9e4c1b55daa936e586a3c856124a48d`. Neither fetches dependencies or repository history. The package harness uses already installed build tools and a fresh environment outside the checkout. Parent directories for result files must exist. Reproduce checks when a changed component or concrete risk warrants them.

Exact evidence:

- [Baseline commands/output](../validation/prefix-baseline-0.0.7-2026-12-13.json), [initial existing-suite runs](../validation/prefix-initial-existing-suites-2026-12-13.json), [final regression summary/source hashes](../validation/test-summary-prefix-0.0.8-2026-12-13.json), [full unittest output](../validation/unit-tests-prefix-0.0.8-2026-12-13.txt), and [project checks](../validation/project-checks-prefix-0.0.8-2026-12-13.txt).
- [Initial pinned gap probe](../validation/migration-prefix-initial-probe-2026-12-13.json), including exact normalized probe source, baseline module fingerprints, fixture hashes and results.
- [Independent regression review](../validation/MIGRATION-PREFIX-REVIEW-2026-12-13.md) and [first focused exact record](../validation/migration-prefix-review-first-attempt-2026-12-13.json).
- [Pinned/current comparison method and limits](../validation/MIGRATION-PREFIX-EXPERIMENT-2026-12-13.md), [first reference-only record](../validation/migration-prefix-reference-first-2026-12-13.json), and [complete final comparison](../validation/migration-prefix-0.0.8-2026-12-13.json).
- [Historical method/results](../validation/HISTORICAL-COMPATIBILITY-0.0.8-2026-12-13.md) and [exact current historical record](../validation/historical-compatibility-0.0.8-2026-12-13.json).
- [Installed-package method/results](../validation/PACKAGE-PREFIX-0.0.8-2026-12-13.md) and [complete 64-check/72-command record](../validation/package-prefix-0.0.8-2026-12-13.json).
- [Final source/evidence audit](../validation/final-source-audit-0.0.8-2026-12-13.json): all 49 regression source/test inputs, 23 package build inputs, 21 staged comparison modules and 11 loaded historical modules match; 19 other runtime modules and all persisted journal schema/identity constants remain unchanged from 0.0.7.

The preceding [0.0.7 report](TEST-RESULTS-0.0.7.md) is archived with its original date/version/results. Earlier bridge/capture/lifecycle demonstrations retain their original labels. The [0.0.6](TEST-RESULTS-0.0.6.md), [0.0.5](TEST-RESULTS-0.0.5.md), [0.0.4](TEST-RESULTS-0.0.4.md), [0.0.3](TEST-RESULTS-0.0.3.md) and [0.0.2](TEST-RESULTS-0.0.2.md) reports remain historical evidence; they have not been relabelled as new executions.

## Reproduced gap and resulting behavior

The old reader checked archived documents/manifest references and current state separately. The pinned 0.0.7 process accepted three deliberately inconsistent migrated ledgers after dependent hashes were repaired:

1. An altered archived source-set fingerprint, with archive/manifest/current migration hashes repaired.
2. An altered genuinely pre-migration envelope raw-line fingerprint, with its row and current envelope-set hashes repaired.
3. Archived integer schema version 1 replaced by Boolean true, with dependent hashes repaired.

The current 0.0.8 process refuses all three on snapshot verification, attempted import and bridge conversion. The failed operations leave fixture bytes unchanged. The bridge negatives use repaired current-state pins, so stale request metadata is not an alternative explanation for refusal.

The new helper reconstructs only the selected scope's archived prefix using the same connection and existing transaction. Migration-provenance registrations identify original sources, including sources with no attempts; later registrations at the same zero-attempt barrier are excluded. The original scope-wide attempt cutoff selects complete documents, preserving failures/rejections/retries. Only imported prefix receipts select original batches and aligned envelopes. A rejected old receipt does not pull a batch first committed after migration into old state; semantic-retry first commits and empty successful batches remain included.

The exact frozen schema-1 state is recomputed and compared as canonical bytes plus state/evaluation digests. Related manifest/archive numeric identifiers now reject Boolean/float aliases. No schema, identity constant, timestamp profile, historical document or valid logical fingerprint is changed. Read inspection and write-time state inspection both execute the check. Fresh scopes skip reconstruction; global migration metadata validation remains, and another scope's retained prefix is not implicitly semantically revalidated.

See [MIGRATION-PREFIX.md](../MIGRATION-PREFIX.md) for the implemented contract and refusal/recovery boundaries.

## Independent regression coverage

All 31 new test methods passed first time. The focused run preceded the version-metadata/module-docstring freeze; its original hashes and metadata label are retained. The final integrated run covers the later exact 0.0.8 bytes. No behavioral runtime change was needed after that focused run.

Valid cases cover initial multi-scope migration, Wazuh and normalized sources, unknown original registration times, zero-attempt originals versus later sources, interleaved scope attempts, empty and unsupported-only successful batches, first-committing semantic retries, same-ID rejection/import boundaries, new sources/scopes, A → B → A, retirement/reactivation and explicit generation changes. An actual 1,001-observation normalized prefix and 33-origin configuration ensure general verification does not inherit the bridge's narrower limits.

Mutation cases repair dependent hashes independently of the candidate verifier, then test changed archive components, extra fields/rules, numeric aliases, changed cutoffs, relabelled registrations, historical raw references and failed-receipt metadata. Public writes refuse corrupted history without mutation. A trigger changes archive/manifest rows after a valid pre-write inspection; the later write-time check detects it and rolls back all changes. This specifically exercises the `require_state=False` gate rather than relying only on an initial read rejection.

Actual WAL tests retain committed evidence outside main-file bytes, append while a read snapshot is held, and alter an archive concurrently. The active snapshot remains consistent; later reads see the append or reject the alteration. Snapshot uses one SQLite connection. Ordinary backup keeps its separate SQLite-integrity contract; its restored copy still requires explicit semantic verification.

## Exact preservation and bounded cost

The reproducible comparison stages the complete pinned 0.0.7 package and the frozen current package into isolated local worker processes. Its first reference-only run passed 19 checks, then its first full comparison passed 19 reference and 41 current checks. It compares five fixtures: empty original history with later registration, mixed-source/lifecycle history, and three larger original/later-record samples.

Every valid snapshot fingerprint and SQL table-value fingerprint matched across versions, and verification preserved quiescent database bytes. The complete five-file synthetic bridge bundle matched byte for byte. A consistent backup and restored verification also matched. The main fixture retains six archived attempts, nine current attempts, four sources, eleven envelopes and seven original observations; its selected Wazuh source produces ten measurements with eight retained attempts. Coverage remains unknown and completed-bundle verification reports `ledger_reverified: false`.

Median of three sequential full-snapshot reads on each local warm-cache fixture:

| Original records | Later records | Pinned 0.0.7 | Current 0.0.8 |
|---:|---:|---:|---:|
| 128 | 32 | 0.118136 s | 0.147660 s |
| 1,024 | 256 | 0.921127 s | 1.178398 s |
| 4,096 | 512 | 3.332102 s | 4.492101 s |

The largest measured sample adds approximately 1.160 seconds for the stronger full verification. Keep the check for supported histories; this evidence does not justify skipping it or inferring production capacity. These are full reads with warm caches, not isolated helper cost, ingestion throughput, memory bounds or a statistically controlled benchmark. The small mixed-source fixture's median was slightly lower under the new code, illustrating local timing noise rather than an optimization claim.

The final reference worker took 56.456350 seconds including fixture construction; the current worker took 17.979332 seconds consuming existing fixtures. Those totals do different work and are not a speed comparison. All 21 frozen current-module hashes and the harness remained unchanged. Temporary package/fixture directories were removed.

## Historical and installed-package compatibility

The unchanged pinned-0.0.5 historical harness passed four reference and 28 current checks. It preserves all three historical store formats, exact SQL documents/hashes, earlier failed/rejected receipts, backups/copy upgrades, unknown original registration times and eleven timestamp identity cases. The migrated formerly rejected padded-time file remains correct: the old rejection survives and its later same-ID successful batch stays outside the archived prefix. Worker times were 0.408609 and 0.294673 seconds. All 11 loaded module fingerprints match; among them only the journal and version metadata changed from 0.0.7.

The installed 0.0.8 package passed **64 checks across 72 commands**: 58 exit-0 commands and 14 expected exit-2 refusals, with no unexpected failure. All 56 prior gates remain. The wheel contains 21 modules and four metadata files, measures **100,225 bytes**, and has SHA-256 `faadd89278382289aad83248be2ce1a0d03928de72ceeae512dfd5ee3598a2d7`. Build used already installed setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2 without dependency download. Temporary wheel/environment/staging/evidence were removed; no package was published.

All 23 build inputs, 11 capture fixtures and the harness match their frozen fingerprints. Installed execution occurs outside the checkout with Python socket audit hooks. Its migrated-ledger fixture preserves exact old documents, an empty original normalized scope, later same-barrier registration, lifecycle changes and retries. The bridge retains four measurements/two originals/seven attempts with first commits `[1, 5, 5, 7]`, seventh ticks `[7, 7, 7, 0]`, historical versions/revisions and unknown coverage. The restored bundle is byte-identical. Rehashed archive corruption is refused by installed verify/import/report/bridge with no changed database bytes or output publication. Recorded subprocess durations sum to 5.4187 seconds, excluding bookkeeping.

## Failed experiments, preparation corrections and limitations

No unsuccessful candidate unit-suite, reference-only comparison, final comparison, historical run, build or installed-package run preceded these successful results. The three old-code corruption acceptances are the demonstrated baseline gap; they are not a failed harness execution. Expected refusal checks are successful negative tests.

The independent review records two fixture preparation corrections made before execution: use the actual raw-line fingerprint field (`raw_sha256`) and a supported normalized event kind. They were not failed runtime tests. The experiment note records an early attempt to inspect an exclusively reserved result before its JSON was written; the completed reference run succeeded. Exact first-execution records are preserved, and no missing raw log is fabricated. Earlier versions' failed experiments remain in their dated records.

This remains a private offline prototype. Source authentication, signed custody, coherent wholesale rewrite protection, production accuracy/coverage, live Wazuh/LibreNMS operation, real endpoint restart/reset/restore, Windows/Python 3.11 execution, clean-OS installation, dependency resolution, source distributions, reproducible/signed builds, network filesystems and power-loss durability remain unverified. Parent directories are trusted operator choices. Python audit hooks are validation instrumentation, not OS isolation. The unchanged toy detector retains its known false positive and missed case.

Current public-source research advances a separate [draft LibreNMS recorded-response contract](../research/LIBRENMS-COLLECTION-CONTRACT-2026-12-13.md) and [non-executable synthetic fixture plan](../../fixtures/librenms/PLAN-DRAFT.json), with 13 pinned source/blob pairs and 12 unexecuted acceptance cases. Static JSON/provenance/link checks passed; no collector, response fixture, parser or adapter test is implemented. Its recorded failed local search/regex-helper attempts are documentation-tooling observations, separate from the passing runtime validation above. The exact next task and Pro-mode prompt are saved in [NEXT-STEPS.md](../NEXT-STEPS.md).

## Remote checkpoint verification

Completed validation checkpoint: [`cd2887f7a1db33d52a5340a9582c416da6ffaa01`](https://github.com/gregvaneyk/Priory-Sentinel/commit/cd2887f7a1db33d52a5340a9582c416da6ffaa01), tree `03dcd1a7aacb116a06793ab7c514967ee94fa727`. The remote branch, commit, full non-truncated tree, private visibility and exact continuation file were read back. All **217 file blobs and modes** match both the Git index and actual working files; local main and origin/main match and the working tree is clean. Frozen source fingerprints still match their executed records. The [per-file verification receipt](../validation/remote-checkpoint-0.0.8-2026-12-13.json) is saved in a later documentation-only follow-up; that follow-up is separately verified before handoff. No runtime or package input changed for this receipt.
