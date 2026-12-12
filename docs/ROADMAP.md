# Roadmap and acceptance gates

## Checkpoint — 13 December 2026

M0 is complete for the recovered prototype and private repository. M0.5 has primary-source reviews, targeted source inspection and bounded synthetic experiments; comparative live benchmarks remain unrun. Parts of M2/M3 now include Wazuh-shaped file mapping, configured original-observation provenance, durable failed-import accounting, versioned source configuration, explicit retirement/reactivation, source freshness, verified evidence reports and backup recovery. The 0.0.5 collection format supports an explicit validated copy upgrade from collection schema 1 while retaining every earlier record. Version 0.0.6 adds collection-only padded Windows timestamp compatibility and bounded synthetic capture comparisons. Version 0.0.7 adds the verified synthetic ledger-to-capture bridge, historical sidecar, completion-marked publication and read-only bundle verifier; all real coverage remains unknown. Version 0.0.8 adds retained migration-prefix verification without changing valid historical state or bridge output; version 0.0.9 now implements separate bounded synthetic LibreNMS local recordings and device/fault observations with retained failure/retry/lifecycle context and unknown coverage. Its 635-test and 77-check installed-package evidence remains offline. A separate parser-build provenance compatibility design is the next bounded offline task; durable infrastructure ingestion and live collection remain future work. Local package verification is documented with its exact version in [TEST-RESULTS.md](TEST-RESULTS.md). M1 (real Wazuh lab), live integrations, VM appliance and production gates are not complete. Current execution order is in [NEXT-STEPS.md](NEXT-STEPS.md).


## M0 — Foundation
- Establish private owner-approved core repository, README, development branch and issues.
- Review project boundaries, component register and offline evidence contract.
- Gate: synthetic replay tests pass; no live connections; no sensitive information in Git.

## M0.5 — Comparative evaluation
- Compare integrated platforms and specialist components using the same synthetic corpus and measured resource envelopes.
- Design OCSF mappings and Sigma support; choose exact versions and audit redistribution terms.
- Gate: documented evidence and rationale, no speculative performance claims, explicit alternatives and constraints.

## M1 — Reproducible Wazuh laboratory
- Offline preparation: the timestamp correction, synthetic C1–C3 comparison fixtures and bounded verified synthetic ledger bridge are implemented. C4–C10 remain unexecuted plans. The bridge binds Sentinel-stage measurements back to stored envelopes and first commits; native/archive/alert conversion and actual captures remain pending. See [the capture contract](CAPTURE-FIXTURES.md) and [bridge guide](LEDGER-CAPTURE.md).
- Verify supported OS, stable upstream versions, checksums and installation documentation.
- Build a version-pinned reproducible lab deployment and uninstall/restore instructions.
- Suggested resource envelope: Ubuntu Server 24.04 LTS, 8 vCPU, 16 GiB RAM, 250 GB SSD-backed disk. Subject to capacity review; not for the complete suite.
- Isolated virtual network, management access only, no production credentials. Explicitly disable active response before pilot use.
- Gate: functional health checks, TLS and authentication validation, reboot test, synthetic events detected, measured disk and RAM baseline, successful restore.

## M2 — Network health and ingestion
- Implemented offline: strict synthetic LibreNMS recording manifests, three fixture sets, deterministic native identities, exact raw references, separate source-time/freshness semantics, explicit unsuccessful attempt accounting and no incident mutation. See [the recording contract](LIBRENMS-RECORDINGS.md).
- Compare LibreNMS, local syslog collection and Wazuh parsing; avoid indexing the same event multiple times unnecessarily.
- Build/test sample adapters for synthetic firewall, Windows, endpoint protection, switch, backup and cloud audit events. Retain event identifiers and source context; never assume correlation proves compromise.
- Gate: parser contract tests, invalid input handling, duplicate handling, dropped-event accounting, UTC timestamps and retention limits.

## M3 — Correlation and unified view
- Define read-only adapter credentials and least privilege. Build health/status, evidence-linked findings and triage views. Use deterministic rules before any AI enrichment.
- Gate: regression corpus, false positive and missed detection measurement, rate limits, access control, no unapproved response actions.

## M4 — Optional modules
- Evaluate one additional candidate at a time: passive IDS, threat intel, case management, vulnerability tracking, automation, configuration backups.
- Gate: component acceptance checklist, licensing review, integration tests and measured incremental resources. Active scanning and production traffic mirroring require separate approval.

## M5 — Controlled pilot and release
- Obtain explicit approval for selected telemetry and retention. Start with a non-critical test endpoint and selected log sources, then review. No personal or production data in development systems.
- Gate: approved pilot scope, measured sizing, alert quality, upgrade/rollback, access audit, backup recovery, operating runbook and written production approval.
- Build a reproducible Proxmox deployment and export a VM image only after lab validation. An OVA/QCOW2 is not yet available.

## M6 — Optional Local Hal analyst
- Read-only evidence retrieval, prompt-injection resistance, no trusted execution from log text, no secrets in model inputs, citations to original event IDs, uncertainty and human review. Core monitoring must work without AI.
