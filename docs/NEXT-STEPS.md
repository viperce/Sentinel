# Next steps — read before continuing

## Current verified development state

Version **0.0.7**, developed on **12 December 2026**. The current GitHub head is the authority; inspect it before continuing and preserve local/user changes. The owner authorises independent research, local implementation, synthetic tests and incremental saves to this private repository. Production connections, live data collection, public release and costs require approval.

The captured regression suite passes **539 tests in 21.454 seconds**, zero failures/errors/skips, on Python 3.12.16/SQLite 3.53.1/Linux. The baseline was 0.0.6 at `602312d0fc468e6455af8a6eadc994412777db89` with 401 passing tests. Publication was saved as `0544964e3a958c77a2401df4816f6f37cfe3a5a3`; completed bridge/verifier implementation and integrated evidence were saved and remotely verified as `4b1902b1513023ac1c2a600865b82a39a3fd3258`. This follow-up saves final package validation and continuation notes. Always use the latest branch head, including later verification/documentation checkpoints.

The bounded bridge now converts one verified, explicitly synthetic Wazuh schema-2 ledger snapshot into Sentinel-stage measurements and a strict versioned provenance/accounting sidecar. It preserves original identities, seventh ticks, raw references, historical configuration/lifecycle context and first-committing attempts. All retained selected-source failures/rejections/retries survive, including those outside the event window. An explicit phase plan is required for before/during/after; missing stages and real coverage stay unknown. Arbitrary JSON exports, unsupported history and exceeded bounds are refused without truncation. A read-only completed-bundle verifier checks internal consistency and explicitly reports `ledger_reverified: false`.

The new demonstration passes **19 checks through 28 CLI commands**, including byte-identical bundles from a verified restored synthetic ledger. The pinned 0.0.5 historical reference passes four construction and 28 current checks; unchanged timestamp/legacy contracts are preserved. The installed 0.0.7 wheel passes **56 checks through 59 commands**, retaining all 44 prior gates. Exact records, source hashes, corrected failed experiments and limitations are in [TEST-RESULTS.md](TEST-RESULTS.md).

This remains a generic offline integration laboratory. No complete SIEM, live collector, deployable VM or real capture/restart/reset/restore result is available. No owner action is needed for the next offline verification task.

## Resume procedure

1. Read `AGENTS.md`, current `README.md`, `docs/PROGRESS.md`, this file and `docs/TEST-RESULTS.md` at the current GitHub head. Check the branch and working tree without discarding changes.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`. Expect 539 passing tests unless a later documented head changes the count. Match saved source fingerprints before treating earlier validation as current.
3. Read [the next prefix review](validation/NEXT-OFFLINE-REVIEW-2026-12-12.md), [source lifecycle](SOURCE-LIFECYCLE.md), [timestamp profiles](TIMESTAMP-COMPATIBILITY.md), [the implemented bridge contract](LEDGER-CAPTURE.md) and [its design history](CAPTURE-BRIDGE-DESIGN.md). Preserve the explicit synthetic, phase, generation and coverage boundaries.
4. Reproduce only relevant experiments. The bridge demo requires a new directory. The historical harness needs its pinned 0.0.5 commit already in local Git and fingerprints the 11 modules it actually loads. The installed-package harness verifies 21 modules, build metadata and copied fixtures outside the checkout. Choose new result paths and do not overwrite dated evidence.
5. Save focused private checkpoints as work becomes reviewable. Record failed experiments and source fingerprints. Update this handoff, verify remote files/head and include the exact next Pro prompt before ending.

## 1. Next bounded offline task: retained migration-prefix consistency

Implement the [reviewed reconstruction/acceptance plan](validation/NEXT-OFFLINE-REVIEW-2026-12-12.md). The current reader verifies the archived schema-1 documents and manifest, then separately verifies current schema-2 state. Initial migration compares exact original rows. The additional relationship between that archive and the retained original prefix is **not yet checked on later reads**.

Within the existing selected-scope read transaction, reuse validated current arrays to reconstruct the old state from migration-provenance registrations/version-1 summaries, the original scope-wide attempt prefix, batches with an imported receipt within that prefix, and their aligned envelopes. Include original expected sources with zero attempts. Exclude later registrations, even at a tied zero-attempt barrier. A rejected prefix receipt does not make a same-ID batch historical if its first successful commit occurred after migration; a first commit can already be a semantic retry. Keep empty successful batches and all failed/rejected receipts.

Compare exact canonical state bytes/digest/evaluation with the archived record and manifest. Preserve schemas, identity/rule constants, old documents and unknown registration times. Do not infer cutoffs from timestamps or current configurations. Do not repair or rewrite history. Keep fresh schema-2 ledgers and scopes with no old manifest entry unchanged. Apply the check to reads and write-time inspection so inconsistent history cannot be extended silently; failed writes must roll back.

Start with a disposable synthetic reproduction of the current gap, recording exactly what the old verifier accepts before adding the stronger check. Exercise initial/empty/multi-scope migration, later registrations/configuration A → B → A/retirement/reactivation, later generation changes, failure/retry history, rejected-before/accepted-after IDs, canonical boolean/integer traps, coordinated partial alterations, WAL snapshots and restored backups. Valid bridge output must stay unchanged. Keep general normalized-source support and the ledger's own bounds: the bridge's Wazuh-only or sample limits do not apply to the general verifier.

Measure representative bounded reconstruction cost, retaining actual prefix/later-append sizes and fingerprints. The earlier tiny feasibility result is not a current performance measurement. Re-run the pinned historical oracle because `journal.py` will change, plus meaningful migration/bridge/backup and installed-package checks. This is stronger internal consistency, not authentication or protection against a fully coherent malicious rewrite.

## 2. Next offline integration contract: recorded infrastructure fixtures

After the prefix task is stable, define recorded **LibreNMS API v0** fixtures for one researched, pinned stable release. Use current official documentation/source when this work starts. Begin with response manifests, complete/partial status, pagination, stable identities, transition/recovery, poller freshness, failed reads and retirement before implementing recovery logic. Absence in a partial response must not close an incident. Keep metrics separate from authentication events and preserve raw response references. Use synthetic or explicitly redistributable recorded fixtures, no production API.

Current attempt receipts lack an independent parser-build fingerprint. A future profile/provenance change needs explicit compatibility design because identity constants participate in old batch verification. Do not casually bump constants or reinterpret earlier failure receipts. A strict verifier for arbitrary exported ledger JSON also remains unimplemented; a saved hash or `verified` label is insufficient.

## 3. Real upstream baseline when isolated capacity is actionable

The [Wazuh source-contract note](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) retains ten actual capture/restart/reset/restore scenarios. Synthetic C1–C3 comparisons, synthetic ledger conversion and restored local SQLite evidence do not execute those upstream experiments. C4–C10 remain unexecuted plans. A bookmark is not an end-to-end receipt; alerts reflect upstream selection. Matching bounded samples cannot establish complete delivery or automatic log-generation boundaries.

Follow [WAZUH-LAB.md](lab/WAZUH-LAB.md) and [ACCEPTANCE.md](lab/ACCEPTANCE.md). Resolve immutable image/tool inputs, refresh releases/advisories at deployment time, and verify TLS/authentication in an isolated laboratory. Candidates remain `not_deployable`. Prior Docker/Podman/QEMU capability checks could not support an appliance; no engine was started. Ask only for specific isolated capacity/access details once this step is concrete. Production credentials and telemetry are unnecessary for the next offline work.

Begin actual capture with C1–C3 and preserve native exports, Wazuh archive/alert bytes, effective queries/rules/configuration, bookmark state and explicit operator generation decisions. Native/archive/alert raw-to-measurement conversion remains future work. No automatic inference, silent sanitization of original evidence or source-authentication claim is supported.

## 4. Detection comparison and operational gates

Use the same bounded Windows corpus with Wazuh `wazuh-logtest` and Sentinel, measuring upstream selection before comparing findings. Preserve benign typing mistakes, immediate success with stolen credentials, spraying, missing records and forwarded copies. Existing synthetic provenance tests fix the configured duplicate-copy case; the unchanged toy rule retains its typing-mistake false positive and stolen-password first-success miss. No field accuracy or superiority claim is supported. OCSF/Sigma conformance remains unimplemented; OpenSearch Security Analytics needs its own compatible engine/plugin pins.

Before a service, define durable queues, watermarks, retries/backpressure, delivery/loss accounting and retention. Do not prune bounded history merely to pass capacity tests. Add authentication, user permissions, secret storage, deployment encryption and disaster recovery before exposure. Verify Python 3.11 and Windows on actual runtimes. Hostile owner races, network filesystems and crash/power-loss behavior remain unverified; retain the distinct ordinary-backup, copy-upgrade and completion-marker contracts.

## Other validation limits and owner decisions

Local wheel installation is verified only with available tools on this Linux/Python 3.12 host. Dependency resolution, source distributions, clean-OS installation, signing and reproducible builds remain untested. No package is published. Read-only bundle checks do not reopen a ledger or authenticate the origin; unlisted files are not inspected. Logical hashes and operator declarations remain local consistency assertions.

Earlier reports were checked structurally; visual browser review remains pending because attempted Chromium binaries were unavailable. Do not repeat launches unless capability changes. GitHub CI remains manual-only and undispatched; hosted runtime/cost is not authorised.

Original-code licence, public name, pilot scope, retention, capacity and change window remain future owner decisions. Keep site-specific configuration outside the generic core and secrets outside Git. Preserve dated platform/network research and refresh changing facts when those decisions become active. Continuation notes do not imply unattended work after a session ends.

## Next Pro-mode prompt — current handoff

Copy this exact prompt into the next development session:

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head, verify the 0.0.7 baseline and preserve existing changes. Prioritise the bounded offline migration-prefix consistency work in docs/validation/NEXT-OFFLINE-REVIEW-2026-12-12.md: recheck archived schema-1 state against the retained original prefix during subsequent schema-2 verification, using the same consistent read transaction. Preserve exact historical documents, identities, configurations, failed/rejected/retry history and legitimate later changes. Include original sources with zero attempts, exclude later registrations, and distinguish a rejected prefix receipt from a batch first committed after migration. Use explicit sequence/provenance boundaries, not timestamps or automatic generation inference. Keep legacy timestamp profiles, historical-ledger compatibility and the verified ledger-to-capture bridge intact; retain unknown missing stages and coverage. Investigate, implement, experiment and test independently, including relevant historical, migration, backup and installed-package checks. Then advance the next documented offline task if practical. Save incremental checkpoints, exact results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository or incur costs without approval. At the end, verify the remote checkpoint, report any unsaved work and give me the exact next Pro-mode prompt.
