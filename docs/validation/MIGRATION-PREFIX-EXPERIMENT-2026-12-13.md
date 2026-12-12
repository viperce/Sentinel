# Retained migration-prefix experiment — 13 December 2026

## Executed outcome

**Passed 19 reference checks and 41 current checks** in the first complete pinned/current comparison. The pinned **0.0.7** reader accepted all three deliberately inconsistent, locally rehashed migrated fixtures. The **0.0.8** reader refused all three during snapshot verification, attempted import and bridge conversion, with no change to the fixture bytes.

All five valid fixture snapshots, exact SQL table-value fingerprints and source database bytes matched the reference. A completed five-file bridge bundle remained byte-identical across the old and new readers. A consistent backup's restored snapshot and derived bundle members matched the original. No data repair, schema change, historical rewrite or generation inference was performed.

Evidence:

- [Reusable experiment harness](../../scripts/check_migration_prefix.py).
- [First compact gap probe](migration-prefix-initial-probe-2026-12-13.json): exact pinned module and fixture fingerprints, normalized probe source and three observed accepted alterations.
- [First reference-only harness execution](migration-prefix-reference-first-2026-12-13.json): 19 checks passed before the final candidate comparison; 57.154807-second worker.
- [Complete pinned/current record](migration-prefix-0.0.8-2026-12-13.json): exact commands, source/module hashes, observations, checks, mutation recipes, snapshot/SQL/bridge fingerprints and timing samples.
- [Independent regression review](MIGRATION-PREFIX-REVIEW-2026-12-13.md) and [the original acceptance plan](NEXT-OFFLINE-REVIEW-2026-12-12.md).

These are experiment acceptance checks, not additional unittest methods to add to the integrated suite's count.

## Commands and isolation

Executed from the repository root:

```bash
python3 scripts/check_migration_prefix.py --output docs/validation/migration-prefix-reference-first-2026-12-13.json --date 2026-12-13 --reference-only
python3 scripts/check_migration_prefix.py --output docs/validation/migration-prefix-0.0.8-2026-12-13.json --date 2026-12-13
```

Both commands exited 0. The complete comparison returned:

```json
{
  "status": "passed",
  "reference_only": false,
  "reference_checks": 19,
  "current_checks": 41,
  "failures": []
}
```

The full run used **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. Its reference worker took **56.456350 seconds**, including synthetic fixture construction, migration, later appends, measurements and gap creation. The current worker took **17.979332 seconds**, consuming the already generated fixtures and checking preservation/refusal. These worker durations perform different work and must not be compared as a speedup. The matched snapshot measurements below are the relevant bounded cost observation.

The reference package is reconstructed from local Git commit [`24235ae86616bdb3581f8b138ead3c5b236e06b0`](https://github.com/gregvaneyk/Priory-Sentinel/commit/24235ae86616bdb3581f8b138ead3c5b236e06b0). The harness never fetches it. All 21 package modules are copied into separate temporary reference/current directories. Isolated Python (`-I`) workers explicitly select their source copy; each records the 17 Sentinel modules actually loaded. Python audit hooks prohibit socket operations. This is test instrumentation, not OS isolation.

The result path is reserved exclusively. Existing results are not overwritten. Workers have a 90-second deadline; timeout records preserve available output. Explicit completion flags keep interrupted/incomplete work from passing. The full run recorded unchanged current source fingerprints and removed temporary packages, ledgers, input files, backups and bundles. The saved JSON retains their relevant byte and logical fingerprints. For reproduction, choose a new result path whose parent exists.

## The reproduced gap

The old reader separately verified canonical archive documents and their manifest references, then current schema-2 state. These experiments changed a relationship between those independently consistent documents. They do **not** claim that hashes authenticate history or defeat a coherent wholesale rewrite.

| Alteration | Local hashes repaired in the disposable copy | Pinned 0.0.7 | Current 0.0.8 |
|---|---|---|---|
| Archived `source_set_sha256` changed to a different valid digest | Archive row digest; manifest state reference and digest; every current scope's migration reference and state digest | Accepted | Snapshot, import and bridge refused |
| One genuinely pre-migration envelope's `raw_reference.raw_sha256` changed | Envelope row digest; current envelope-set reference and state digest; archived state deliberately left unchanged | Accepted | Snapshot, import and bridge refused |
| Archived `schema_version: 1` changed to `true` | Archive row digest; manifest state reference and digest; current migration references and state digests | Accepted through Python Boolean/integer equality | Snapshot, import and bridge refused |

The raw-reference target is selected through an imported receipt inside the manifest's original attempt cutoff. It is not selected merely because a current batch uses configuration version 1: a later batch can legitimately use that version too. The fixture retains the original archive, allowing the added prefix comparison to detect that changed old envelope even though the current state was rehashed coherently.

The component and raw-reference cases now report `migration archived state differs from retained original prefix`. The Boolean version case reports `migration archived-state fingerprint differs` through the stricter archived metadata type check. The exact error type/message for each read, write and bridge attempt is saved.

For every altered copy, the current reader's failed read preserved its database fingerprint. A subsequent attempted import also refused with the same bytes, and bridge derivation refused before producing any bundle. This is separate from the independent regression's trigger-injected write-time rollback test, which exercises a change occurring inside an import transaction.

The initial compact probe used the repository's existing fictional Wazuh configuration/input. The reusable harness generates its own fictional corpus. Both independently reproduced these three gap classes against the same pinned package; their fixture-specific state hashes are not expected to match each other.

## Valid history and evidence preservation

The main fixture has three original sources: a Wazuh collector, a normalized health source and an expected-but-unobserved Wazuh source. Its schema-1 prefix includes successful import, exact retry, rejected JSON, missing-input failure and an imported empty/unsupported-only batch. It also contains an independently registered original scope.

After migration, the fixture registers a later empty source, appends new observations, changes Wazuh policy A → B, imports original observations again as a semantic retry under B, retires/reactivates the source and returns to policy A before retrying the original batch. Some administrative/import clocks tie or regress. An entirely new scope is registered after migration. The archive's original document strings and digests remain unchanged throughout those legitimate additions.

At the selected scope's evaluation clock, the main fixture has:

| Quantity | Observed |
|---|---:|
| Archived attempt cutoff | 6 |
| Current attempts across selected scope | 9 |
| Current sources | 4 |
| Committed batches | 5 |
| Delivery envelopes | 11 |
| Original observations | 7 |
| Configuration versions across sources | 6 |
| Lifecycle operations across selected scope | 8 |

Its current logical snapshot is identical under both readers, including events, findings, health, historical configurations, lifecycle contexts, attempts, state and evaluation fingerprints. All table columns/values also hash identically before and after verification. These table hashes cover every table in each disposable database, while semantic snapshot verification remains explicitly scoped to the selected scope.

The zero-history fixture starts with two registered original sources and no attempts. A third source is registered after migration at the same zero-attempt barrier. Both readers retain the same valid result: the original source inventory belongs to the archived state, and the later registration belongs only to current history. The three volume fixtures use the same original-empty/later-empty distinction around a successful original batch and later appended batch.

The main fixture's migrated Wazuh source produces **ten capture measurements** and retains **eight selected-source attempts**; the remaining attempt belongs to the normalized health source. The complete `manifest.json`, `measurements.jsonl`, `provenance.json`, `assessment.json` and `completion.json` bytes match between 0.0.7 and 0.0.8. A consistent backup and restored conversion preserve the same assessment and four semantic bundle members. Unknown upstream stages and real coverage remain unchanged; `capture verify-bundle` still reports `ledger_reverified: false` and `verification: internal_consistency`.

The bundle's four members total **43,296 bytes**. On this host publication returned both directory sync flags true, staging removed and no warnings. Completion SHA-256 is `ae50331d70c29698e87903d202ec1118b473a340780dc761eb02becf85f8fb86`. The experiment does not establish filesystem crash durability or authentic source custody.

## Bounded cost observations

Each worker measures three sequential `journal.snapshot` calls per existing fixture, using the same clock and database bytes. The table gives the median full-snapshot duration in seconds. Prefix/later columns count generated Wazuh input records; the main fixture additionally has one normalized health observation and retry deliveries.

| Fixture | Wazuh prefix records | Later Wazuh records | Total current envelopes | 0.0.7 median seconds | 0.0.8 median seconds |
|---|---:|---:|---:|---:|---:|
| zero | 0 | 0 | 0 | 0.002462 | 0.002566 |
| main | 4 | 2 | 11 | 0.016020 | 0.015176 |
| volume-128 | 128 | 32 | 160 | 0.118136 | 0.147660 |
| volume-1024 | 1,024 | 256 | 1,280 | 0.921127 | 1.178398 |
| volume-4096 | 4,096 | 512 | 4,608 | 3.332102 | 4.492101 |

The volume cases show an observable extra verification cost, reaching about **1.160 seconds** for the 4,096-original-plus-512-later sample on this host. The current verifier performs the additional retained-prefix reconstruction instead of trusting the earlier archive/current relationship. There is no silent skip or reduced verification for larger supported history.

These are three warm, sequential full reads per case, with no randomized ordering, exclusive host reservation or isolated helper timer. They include normal SQLite reads, decoding and current-state verification as well as prefix work. The reference/current workers run at different times. Small differences, including the slightly faster current main-fixture median, are noise rather than a speedup claim. The records are not production sizing, maximum-capacity validation, ingestion throughput or an end-to-end deployment benchmark.

## Failed attempts and limitations

The compact probe, first reference-only harness execution and first complete pinned/current comparison all passed their intended checks. There was no unsuccessful completed experiment before these results. During the first background run, a manual status inspection tried to decode the reserved result before its final JSON had been written and received `JSONDecodeError`; that was an early inspection of an incomplete artifact, not a harness/runtime failure or reason to overwrite/rerun it. The eventual completed result is retained unchanged.

The frozen schema-1 writer used to generate these fixtures belongs to pinned **0.0.7**. It provides an independent old-reader comparison for this change, but does not replace the separately executed pinned 0.0.5 historical oracle. Those older timestamp/rejection histories have their own compatibility record. Other acceptance cases, including a batch rejected before migration but first imported after the cutoff and a controlled WAL append, are covered by independent regressions rather than relabelled as this experiment's cases.

The experiment uses only local generated evidence. Source identities, generations and synthetic provenance remain explicit assertions. All coverage stays unknown. Quiescent byte preservation does not establish hostile filesystem race resistance, WAL concurrency behavior, Windows/Python 3.11 compatibility, power-loss durability or any live Wazuh/LibreNMS behavior. No production source, service, hosted CI, package publication or paid resource was used.

## Exact artifact fingerprints

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/check_migration_prefix.py` | 26,396 | `cd77fd77ef364b30713eed601b371e5edfd9f62022804f05614b7e9c93f8e800` |
| `docs/validation/migration-prefix-initial-probe-2026-12-13.json` | 7,670 | `77c42582c64301dda98cea3ef87e7135307b6e2d83a38995eafa77d0ca09b6f5` |
| `docs/validation/migration-prefix-reference-first-2026-12-13.json` | 38,972 | `71a2b4b866f4d53abcc1d63377ba9464eaa90f24f7d7dea16dcd11ff037cf6e8` |
| `docs/validation/migration-prefix-0.0.8-2026-12-13.json` | 78,559 | `722420d06feb4c730cf8e5d9ffced89e8aac0c532591c4cd34bd0d825b332f41` |
