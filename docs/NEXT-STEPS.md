# Next steps — read before continuing

## In-progress 0.0.10 checkpoint — 13 December 2026

The requested 0.0.9 baseline was verified (635 tests). The optional execution-
provenance descriptor and read-only LibreNMS inspector are now implemented under
[the frozen format](EXECUTION-PROVENANCE.md), with 16 positive and 41 corrected
adversarial tests, a measured 128-MiB admission limit, 90 installed-package gates
and historical preservation checks. The full regression passed 692 tests; final handoff notes are
being assembled. Read the latest PROGRESS/test records before reusing the older
0.0.9 handoff below; it is retained only until this session's final prompt is set.
No production or owner action is needed. Pending work: save and verify private checkpoints, complete the next offline capture/failure
execution design, and replace this in-progress notice with the final 0.0.10
continuation notes.

## Current verified development state

Version **0.0.9**, developed on **13 December 2026**. The current private GitHub head is the authority; inspect it before continuing and preserve user/local changes. Independent research, local implementation, synthetic tests and incremental private checkpoints are authorised. Production access, live collection, public release and costs require approval.

The clean starting 0.0.8 head was `af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da`; its unchanged baseline passed **570 tests in 28.538 seconds**. The frozen 0.0.9 integrated suite passes **635 tests in 28.972 seconds**, zero failures/errors/skips; all 70 captured inputs stayed unchanged. Installed validation passes **77 checks through 82 commands**, preserving all 64 prior gates. The unchanged historical harness passes **four pinned-reference and 28 current checks**. Exact evidence and limits are in [TEST-RESULTS.md](TEST-RESULTS.md).

Implementation checkpoint `39f2c921eff196e90e2e156e8c871b96ce93c978`, tree `2e91b1c18793d29a535f771df8d9fb69e3ee987b`, was saved with a non-forced expected-head update and read back; all 247 remote blobs matched the staged snapshot. Later checkpoints retain completed package/research/documentation and remote-verification records. Use the latest branch head, not an earlier remembered commit. The completed validation checkpoint `3a5f06ff3155abaf15c2d6860d78ef01bd7880ff` was independently read back: all 254 remote files matched actual local bytes/modes, private visibility and a clean tree were confirmed, and the continuation prompt matched exactly. A subsequent documentation-only commit adds the [receipt](validation/remote-checkpoint-0.0.9-2026-12-13.json); it verifies the referenced checkpoint rather than itself.

The [LibreNMS recording contract](LIBRENMS-RECORDINGS.md) is now implemented, with three [executable fixture sets](../fixtures/librenms/README.md) and 65 new tests. Strict manifests preserve exact source-body references, source-scoped native identities, explicit generation/configuration/lifecycle context and complete unsuccessful/retry/replay receipts. Distinct device ISO and naive-explicit-UTC fault timestamps remain separate from Wazuh profiles. Poll freshness does not follow capture/ping freshness; missing/partial/failed/filtered data never implies recovery or retirement. No incident or authentication-ledger mutation occurs. All 19 pre-existing behavioral modules remain byte-identical to 0.0.8; only version metadata and CLI dispatch changed and two modules were added.

The next documented provenance gap has a [reviewed compatibility design](research/PARSER-BUILD-PROVENANCE-2026-12-13.md) and ten **unexecuted** P01–P10 cases. No provenance format/validator/recorder is implemented yet. No owner action or production credentials are needed for this next offline task.

## Resume procedure

1. Read AGENTS, current README, PROGRESS, this file and TEST-RESULTS at the current head. Check branch and working tree before editing; preserve all existing changes.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`. Expect 635 passing tests unless a newer documented head changes the count. Check saved source hashes before applying a dated result to changed code.
3. Read the complete [parser-build provenance design](research/PARSER-BUILD-PROVENANCE-2026-12-13.md), [LibreNMS recording schema](LIBRENMS-RECORDINGS.md), [timestamp profiles](TIMESTAMP-COMPATIBILITY.md), [source lifecycle](SOURCE-LIFECYCLE.md), [migration-prefix contract](MIGRATION-PREFIX.md) and [ledger bridge](LEDGER-CAPTURE.md). Preserve each format's exact meaning and unknown-state boundaries.
4. Use focused independent tests and capture exact first failures/repairs. Installed-package validation must run outside the checkout on frozen runtime/README/metadata/fixture bytes. Existing build tools are available; no download, publication or hosted CI is needed.
5. The historical harness needs pinned 0.0.5 commit `fac2928ed9e4c1b55daa936e586a3c856124a48d` locally. The separate prefix experiment needs pinned 0.0.7 commit `24235ae86616bdb3581f8b138ead3c5b236e06b0`. Neither fetches history. Rerun relevant experiments when changed code or an identified risk justifies them; do not relabel old runs as new.
6. Save incremental focused checkpoints and final notes, verify the remote head/files/privacy, report unsaved work and include the exact current next Pro-mode prompt.

## 1. Next bounded offline increment: execution-provenance descriptor

Implement a **separate optional, strict versioned artifact and read-only validator** for one LibreNMS assessment subject. Start by freezing the schema with synthetic fixtures. Existing adapter/rule/profile/database versions define interpretation and identity; a build fingerprint must not replace them or participate in old hashes. Historical ingestion builds remain unknown where they were not recorded. A later inspector can record a claim about the inspection without backfilling the original parser build.

Distinguish five claims explicitly: a declared module/build inventory, matching artifact bytes, current-build reassessment, original producer/ingestion attribution, and source authentication. Neither an inventory nor a wheel hash proves which code executed or authenticates upstream input. The first validator consumes supplied descriptors; automatic in-process observation and runtime attestation remain later gates. Never import or execute a module path from untrusted metadata.

Use one typed LibreNMS assessment subject. Preserve exact assessment-byte hashes separately from canonical-result comparison and original manifest/body hashes. Optional reassessment must invoke the existing bounded public API on the original manifest and exact declared bodies; arbitrary assessment JSON or an embedded `verified` flag is insufficient. Canonical equality must distinguish Boolean/integer/float aliases. A matching reassessment says current code produced the same result; it does not prove the declared historical producer build.

Retain complete unsuccessful attempts, replays, retry-root first-success knowledge, configuration/lifecycle documents, raw references, unknown coverage and no incident actions. Digest-only validation and reassessment require separate explicit result fields. Old data without provenance remains valid under its existing contract; provided contradictory metadata must be refused rather than silently ignored or downgraded to successful unknown.

Freeze safe bounded module inventory identifiers, exact type/duplicate/path handling, descriptor size and optional supplied-module bounds. Measure a supported worst-case assessment before fixing a separate assessment-artifact bound: output can exceed raw-body size because observations repeat context. Reject all overflow without truncation. Inputs are read-only; optional output must use a new path. No multi-file atomic-publication claim is permitted without its own design and tests.

Implement the design's planned **P01–P10** cases: unknown legacy build, different inventories with unchanged identities, exact subject binding for all three LibreNMS fixtures, arbitrary/digest-inconsistent JSON refusal, formatting and scalar-alias distinctions, current-versus-historical attribution, inventory conflicts, bounds/unsafe paths/secret checks, old migration/prefix/backup preservation, and refusal of unsupported ledger/bridge subjects or false attestation claims. Legacy references in preservation tests do not introduce a new ledger-subject API.

Keep durable ledger metadata, SQLite/filesystem transaction linkage, ingestion-time build capture, failed-execution subjects without assessments, automatic loaded-module inspection, new bridge members, signatures and runtime attestation outside the first increment. They need explicit compatibility/publication decisions after a useful bounded validator is established.

## 2. Retained integrity and integration backlog

The current LibreNMS result is a pure/local assessment, not a durable infrastructure store or incident reconciler. A separately saved assessment JSON is not reverified by parsing it. Optional assessment output uses the existing exclusive-file writer; a mid-write I/O failure can leave an incomplete new file. Full raw bodies remain external input files, unchanged. Any durable infrastructure lifecycle/ingestion design must preserve failed/rejected/retry history and explicit source/generation context without forcing devices/faults into authentication-event classes.

The migration-prefix implementation remains unchanged. Its previous warm local timing observations remain labelled 0.0.8; they do not establish production sizing. Keep exact-state verification for supported histories and optimize only against a concrete measured problem. Global migration metadata checks do not imply every scope's semantic prefix was rechecked.

Signed custody, authenticated upstream provenance, a strict arbitrary ledger-JSON verification format and complete independent coverage remain unimplemented. A coherently rewritten collection of data and hashes can pass local consistency checks. New optional provenance must preserve these limits.

## 3. Real upstream lab remains gated

The [Wazuh source contract](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) and [isolated-lab runbook](lab/WAZUH-LAB.md) retain actual capture/restart/reset/restore work. Synthetic C1–C3 comparisons, restored SQLite evidence and the verified bridge do not execute those real scenarios; C4–C10 remain unexecuted plans. Missing stages, parser selection and unknown coverage must remain visible. No generation is inferred from restored IDs or clocks.

A real LibreNMS installation/permission/poller/date-serialization experiment is also unexecuted. Pinned source-informed fixtures establish the local profile, not live interoperability. Refresh upstream releases/advisories and immutable deployment artifacts when isolated capacity becomes actionable. Existing Docker/Podman/QEMU checks did not provide a usable appliance runtime. Ask only for concrete isolated-lab capacity/access when that gate is active; production credentials are unnecessary now.

## 4. Operational and owner decisions

The unchanged toy detector retains its documented false positive and missed case. Compare equivalent bounded evidence with upstream tooling before any accuracy or superiority claim. OCSF/Sigma conformance, durable service queues/backpressure, deployment authentication, permissions, encryption, retention and operational recovery remain future gates.

Python 3.11, Windows, clean-OS installation, network filesystems, hostile-parent races and power-loss durability remain unverified. Browser visual rendering remains pending; earlier binary limitations were not repeatedly probed. Hosted CI stays manual-only and undispatched. Package checks used existing tools without download; no source distribution, signing or reproducible-build identity is established.

Original-code licence, public name, pilot scope, retention, capacity and change window remain owner decisions before deployment/public release. Keep secrets and site-specific configuration outside Git. No unattended work after this session is implied.

## Next Pro-mode prompt — current handoff

Copy this exact prompt into the next development session:

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head, verify the 0.0.9 baseline and preserve existing changes. Prioritise the bounded offline execution-provenance work in docs/research/PARSER-BUILD-PROVENANCE-2026-12-13.md: freeze and implement a strict versioned optional descriptor and read-only local validator for one LibreNMS assessment subject, with explicit declared or unknown build evidence. Preserve exact manifest/body/assessment references, complete failure/retry/replay and configuration/lifecycle context, existing identities and unknown coverage. Keep artifact digest binding, current-build reassessment, declared producer build, historical ingestion attribution and source authentication distinct. Do not trust arbitrary assessment JSON as verified, infer missing historical builds from current versions or timestamps, import or execute descriptor-named code, or add provenance fields to existing identity hashes, receipts, ledger schemas or fixed bridge inventories. Require safe exact bounded module inventories and a measured explicit assessment-size bound; reject overflow without truncation and distinguish Boolean/integer/float aliases in canonical comparisons. Implement the planned P01-P10 synthetic cases while keeping ledger/bridge subject integration, automatic same-process build capture, durable ingestion attribution and runtime attestation outside the first increment. Preserve LibreNMS recording behavior, legacy timestamp profiles, historical-ledger and migration-prefix compatibility, and verified ledger-to-capture behavior. Investigate, implement, experiment and test independently, including relevant preservation and installed-package checks; then advance the next documented offline task if practical. Save incremental checkpoints, exact results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository or incur costs without approval. At the end, verify the remote checkpoint, report any unsaved work and give me the exact next Pro-mode prompt.
