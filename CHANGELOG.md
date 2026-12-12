# Changelog

## 0.0.9 — 2026-12-13

- Add a strict schema-1 synthetic LibreNMS local recording validator and `librenms assess` CLI, separate from authentication events and the collection ledger.
- Preserve exact raw response bytes/hashes/item pointers, original selected scalar/date text, source-scoped native identities, explicit generation/configuration/lifecycle context and ordered failed/rejected/retry/replay receipts.
- Enforce pinned device/fault request semantics, whole-response projection, all-body secret/integrity/capacity checks and bounded repeated-item accounting. No truncated or partially accepted response is emitted.
- Keep capture completion, source poll freshness and unknown coverage separate. Support all six fault notification states without claiming physical recovery or mutating incidents.
- Require explicit synthetic provenance and separate device ISO/naive UTC timestamp profiles. Unsupported finer precision is refused; existing Wazuh and legacy behavior remains unchanged.
- Add three executable synthetic fixture sets and 65 tests for **635 passing tests**. Preserve 77-check/82-command installed-package and four-reference/28-current historical validation records.
- Keep all 19 pre-existing behavioral runtime modules byte-identical to 0.0.8, including ledgers, migration-prefix checks, timestamps and the verified capture bridge. Only old CLI routing/version metadata changed; two modules were added.

This remains a private offline prototype. Local hashes and fixture-author assertions establish internal consistency, not authenticated source origin, synthetic truth, coverage or production readiness.

## 0.0.8 — 2026-12-13

- Reconstruct each selected migrated scope's original schema-1 prefix during subsequent schema-2 read and write-time verification, using the existing consistent transaction and frozen state contract.
- Preserve original zero-attempt sources, ordered failures/rejections/retries, successful empty batches and semantic-retry first commits. Exclude later registrations and batches first committed after migration even when a prior rejection names the same batch ID.
- Compare exact canonical archived state and digests; refuse mismatches without repairing or rewriting evidence. Require actual integer migration identifiers, rejecting Boolean/float equality aliases.
- Keep valid later source/lifecycle/generation changes, timestamp profiles, historical documents, identity constants, schemas and ledger-to-capture bundles unchanged.
- Add 31 regressions for 570 passing tests. Preserve the pinned old-code gap probe, a 19-reference/41-current preservation and bounded-cost comparison, historical compatibility and 64-check/72-command installed-package evidence.
- Advance a draft recorded LibreNMS devices/faults contract from pinned official source, keeping all live collection and incident mutation outside this release.

This remains a private offline prototype. Stronger internal consistency does not authenticate source history or defeat a fully coherent rewrite. Runtime and deployment limits remain explicit in the test report.

## 0.0.7 — 2026-12-12

- Derive bounded Sentinel-stage measurements from one verified schema-2 synthetic Wazuh ledger snapshot, pinned to its whole-scope state/evaluation fingerprints. Preserve original identities, seventh ticks, raw references and historical configuration/lifecycle context.
- Bind measurements to each batch's first successful committing attempt, even when that commit is a semantic retry. Keep every retained selected-source failed, rejected and retry receipt in a strict versioned provenance/accounting sidecar, including history outside the source-event window.
- Require explicit synthetic/origin declarations and complete attempt-sequence phase plans. Keep missing upstream stages/phases and real coverage unknown; refuse unsupported history, arbitrary JSON exports and exceeded bounds without truncation.
- Publish new bounded bundles with exclusive member files and a last-published completion marker. Correct the fault-injected link-then-error cleanup case so completed output survives errors/interrupts.
- Add a read-only completed-bundle verifier for byte inventory and semantic provenance consistency. Explicitly distinguish internal consistency from reopening a ledger or authenticating a source.
- Add 138 regressions for 539 total passing tests, a 19-check/28-command bridge demonstration, independently pinned historical compatibility checks and a 56-check/59-command installed-package run. Preserve exact results, failed experiments and source fingerprints.
- Record the next offline migration-prefix consistency design without claiming it is already implemented. Keep existing legacy timestamp/ledger/capture schemas and identity contracts intact.

This remains a private offline prototype. Synthetic ledger conversion and restored local SQLite evidence do not establish real Wazuh capture, reset/restore behavior, source authentication or production detection quality.

## 0.0.6 — 2026-12-12

- Accept equivalent eight/nine-digit zero-padded Windows source times in collection imports. Preserve old event identities, the seventh fractional tick and exact raw file/line hashes; keep unsupported finer precision refused.
- Keep the legacy adapter, core/receipt timestamp profiles, identity constants and evidence schemas unchanged. Compare all three historical ledger formats against an independently executed pinned 0.0.5 reference, preserving earlier rejection/failure history, views, backups and copy upgrades.
- Add strict bounded capture manifests, pure normalized measurement comparisons, a declared-file-only CLI and a reproducible demonstration. Exercise normal capture, duplicate/tick and delayed restart samples synthetically; keep C4–C10 as unexecuted plans.
- Preserve unknown coverage, missing-phase counts and operator-reviewed generation boundaries. Report set differences without inferring loss, and compare delayed deliveries across complete phase sets.
- Add 70 focused and independent regressions for 401 total passing tests. Retain exact historical compatibility, capture review, demonstration and installed-package records, including the unsuccessful first historical harness attempt.

This remains a private offline prototype. Capture fixtures do not parse raw EVTX/XML or establish live Wazuh compatibility, and no reset/restore experiment or production monitoring was performed.

## 0.0.5 — 2026-12-12

- Retain append-only source configuration versions and lifecycle operation revisions. Add explicit configure, retire, reactivate and source-history inspection commands with expected-revision checks and reasons.
- Preserve historical findings, original-stream bindings, failures and attempt receipts. Bind each import to the configuration/revision that applied at its committed sequence, even when clocks tie or regress.
- Remove retired sources from active obligation counts while retaining their history. Reconfiguration/reactivation requires genuinely new original evidence; returning to an older policy or retrying old files cannot manufacture freshness or clear an unresolved failure.
- Keep collection schema 1 readable with its frozen verifier. Add explicit, bounded copy migration to schema 2, exact historical row preservation, archived old state, unknown registration timestamps and staged no-replacement publication. The separate top-level v2 evidence format remains unchanged and is not a migration source.
- Show historical configuration versions, operation audit and per-delivery version context in self-contained reports. Preserve previous evidence links and escape actor/reason text.
- Add 94 focused and independent lifecycle/migration regressions for 331 total passing tests, a 19-check lifecycle/migration demonstration, compatibility evidence and reproducible package validation.
- Record the next upstream compatibility gaps and capture matrix without claiming live Wazuh interoperability or complete telemetry coverage.

This remains a private offline prototype. The unchanged example detector still has its documented false positive and miss; source lifecycle work does not establish production detection quality.

## 0.0.4 — 2026-12-12

- Add an opt-in v3 observation envelope and collection ledger without changing the legacy v2 detector, reader or evidence interpretation.
- Deduplicate explicitly shared original event identities across collectors while preserving receipt times, upstream rule IDs, 100 ns timestamp digits and source-line hashes. Reject conflicting copies and require explicit stream generations for native-ID reuse.
- Add durable, bounded success/rejection/failure receipts and atomic evidence admission; retain no accepted subset from a rejected batch.
- Evaluate configured sources with an injected clock, separate event/import freshness, unknown coverage, visible stale/error states and retries that cannot manufacture freshness or hide a failure.
- Add collection CLI commands, a self-contained report, a reproducible synthetic demonstration and consistent backup verification.
- Add focused and independent regressions, a six-scenario provenance comparison that retains the rule's known misses, and package-build validation notes.

This remains an offline development lab. No upstream engine or live collector was deployed, and no public release is configured.

## 0.0.3 — 2026-12-11

### Implemented

- Hardened bounded JSON parsing, timestamp profile and the public replay API; deterministic findings and versioned rules.
- A local-file Wazuh Windows 4624/4625 adapter with configured scope/source/agent/account mappings and duplicate original-observation handling.
- Transactional SQLite evidence, import accounting, source-line fingerprints, idempotent retries and explicit conflict rejection.
- Current evaluation fingerprints, lineage checks and reproducible findings; atomic rollback on injected write failure.
- CLI commands for import, verification, local HTML report, JSON export and consistent SQLite backup.
- Escaped, self-contained reports with source evidence links and explicit unknown live coverage.
- Expanded synthetic regression suite and independent implementation review; deliberately difficult labeled benchmark cases and one bounded volume measurement.
- Current primary-source platform/network research, corrected licence assumptions, source candidates and an isolated Wazuh lab runbook.
- Continuity instructions, next steps, development metadata and a manual-only CI definition with pinned action commits.

### Limitations

Offline prototype only. No complete VM, live collectors, authenticated service, operational engine deployment, production efficacy benchmark, OCSF implementation, Sigma execution or response actions. Cross-source duplicate observations still require a richer trusted provenance contract. Original-code licence and public release remain open.

## 0.0.2 — recovered baseline, 2026-12-11

General-purpose project direction; scoped synthetic event identities, evidence references and 18 passing replay tests. Imported into GitHub with the original repository commit preserved.

## 0.0.1 — initial prototype

Offline event replay, two demonstration rules, initial charter/roadmap and 12 tests. Historical package remains outside this repository's imported baseline.
