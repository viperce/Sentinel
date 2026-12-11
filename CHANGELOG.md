# Changelog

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
