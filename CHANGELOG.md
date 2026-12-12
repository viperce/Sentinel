# Changelog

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
