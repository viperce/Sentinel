# Next steps — read before continuing

## In-progress ledger bridge checkpoint

The 0.0.6 starting baseline was reverified at `602312d0fc468e6455af8a6eadc994412777db89`: 401 tests passed in 2.251 seconds. The publisher was saved and remotely verified at `0544964e3a958c77a2401df4816f6f37cfe3a5a3`; its corrected link-then-error experiment is recorded in [the publication review](validation/BUNDLE-PUBLICATION-2026-12-12.md). The working 0.0.7 bridge, strict request/sidecar and read-only bundle verifier now pass **539 tests in 21.454 seconds**. The bridge demonstration passes **19 checks through 28 commands**; the pinned historical comparison passes four reference and 28 current checks. Exact records and generated example files accompany this implementation checkpoint. Installed-package validation and the final handoff are still being completed. If interrupted, use current GitHub files and [the implemented guide](LEDGER-CAPTURE.md); do not mistake the preceding 0.0.6 handoff below for the completed new session. Its final replacement will record the installed-package outcome and exact next prompt.

## Current verified development state

Version **0.0.6**, developed on **12 December 2026**. The current GitHub head is the authority; inspect it before continuing and preserve local/user changes. The owner authorises independent research, local implementation, synthetic tests and incremental saves to this private repository. Production connections, live data collection, public release and costs require approval.

The final captured suite has **401 passing tests**, zero failures/errors/skips, on Python 3.12.16/Linux. Collection-only eight/nine-digit zero-padded Windows source-time compatibility is implemented. Existing supported identities, seventh-tick evidence, raw hashes, the explicit legacy adapter profile and all three historical ledger formats are preserved. The timestamp implementation was saved as `234e2d87f22e5b3dc8cd50644c47f4734778d853`; completed capture implementation and validation were saved and remotely verified as `ebcb017a47451bd88394854206818468bb12de93`. This documentation follow-up retains the verification record. Always inspect the latest head rather than assuming either earlier checkpoint is current.

A bounded normalized capture assessor, declared-file CLI and synthetic C1–C3 fixtures are implemented. C4–C10 are contract-valid unexecuted plans. The demonstration passes **12 checks across 11 commands**. Real coverage remains unknown. A separately executed pinned 0.0.5 reference passes four construction checks and 28 current compatibility checks. The installed 0.0.6 package passes **44 checks across 49 commands**. Exact results, failures and boundaries are in [TEST-RESULTS.md](TEST-RESULTS.md).

This remains a generic offline integration laboratory. No complete SIEM, live collector, VM appliance or real capture/restart/reset/restore result is available. The next offline work requires no action from Greg.

## Resume procedure

1. Read `AGENTS.md`, current `README.md`, `docs/PROGRESS.md`, this file and `docs/TEST-RESULTS.md` directly from the current GitHub head. Check the branch and working tree without discarding changes.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`. Expect 401 passing tests unless a later documented head changes the count. Match recorded source fingerprints when assessing historical evidence.
3. Read [timestamp compatibility](TIMESTAMP-COMPATIBILITY.md), [capture fixtures](CAPTURE-FIXTURES.md), [the next bridge design](CAPTURE-BRIDGE-DESIGN.md), [source lifecycle](SOURCE-LIFECYCLE.md) and [the Wazuh capture plan](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md). Preserve the completed contracts; do not repeat the already fixed padding gap or the historical-harness mappingproxy serialization mistake.
4. Reproduce only experiments relevant to a changed component. The capture demo requires a new output directory. Historical compatibility requires the pinned 0.0.5 Git commit already present locally; its 11 loaded runtime fingerprints define its scope. The installed package harness records 17 modules plus build inputs and runs outside the checkout. Choose new result paths; do not overwrite dated evidence.
5. Save focused private checkpoints as work becomes reviewable. Retain failed experiments and source fingerprints. Update this handoff, verify the remote checkpoint and include the exact next Pro prompt before ending.

## 1. Next bounded offline task: verified ledger-to-capture bridge

Implement [the reviewed bridge proposal](CAPTURE-BRIDGE-DESIGN.md), beginning with an explicitly synthetic **Wazuh schema-2 collection ledger**, one configured scope/source and bounded original-event window. Read through the existing verified snapshot API. Generate only the Sentinel-stage measurements and a strict versioned provenance/accounting sidecar; leave native/archive/alerts missing unless independently supplied.

Use envelopes and their historical context rather than projected detector events. Preserve source time and the seventh tick, original namespace/generation/native ID, delivery/raw-reference fingerprints, configuration version and lifecycle revision. Bind local attempt time to the **first successful attempt that committed the batch**, not the latest retry. Identical batch retries must not add deliveries or move evidence into a new phase.

Capture schema 1 has no configuration/failure-history fields. Keep its contract strict and preserve all known selected-source attempts, including failed/rejected/retry receipts, in the sidecar with explicit bounds. Failure history cannot be filtered solely by source-event time because failed reads may have none. Retirement/reactivation and A → B → A policy changes must not erase history or imply new evidence.

Default to segment `whole`. Before/during/after requires an explicit plan over attempt sequences; do not infer phases from tied/regressed clocks. Require explicit synthetic provenance; a local file is not automatically synthetic. Initially refuse mixed/unsupported adapter history and capture-bound overflow without partial/truncated output. Capture native IDs are uint64 strings, whereas normalized-v2 sources may use arbitrary IDs.

Validate generated artifacts with the existing assessor before publishing a new bounded bundle. Retain unknown coverage and causal classification. Do not trust arbitrary exported JSON as verified; no independent export validator exists yet. Logical snapshot fingerprints are local consistency evidence, not signed custody. Test mapping, tampering, failure preservation, duplicate/retry behavior, window/tick boundaries and no-overwrite publication. The proposal lists concrete acceptance cases and limits.

## 2. Real upstream baseline when an isolated lab is actionable

The [source-contract note](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) retains ten actual capture/restart/reset/restore scenarios. Synthetic assessments do not execute those experiments. A bookmark is not an end-to-end receipt; alerts reflect upstream selection. Successful import or matching samples cannot establish complete delivery or automatic log-generation boundaries.

Follow [WAZUH-LAB.md](lab/WAZUH-LAB.md) and [ACCEPTANCE.md](lab/ACCEPTANCE.md). Resolve immutable image/tool inputs, refresh releases/advisories at deployment time, and verify TLS/authentication in an isolated laboratory. Candidates remain `not_deployable`. Docker, Podman and QEMU/hypervisor capability was unavailable in prior checks; no appliance has been started. Ask only for specific isolated capacity/access details once this step is concrete. Production credentials and telemetry are not needed for the next bridge task.

Start actual capture with C1–C3, preserve native exports and Wazuh archive/alert bytes, and compare fields before attempting reset/restore cases. No automatic generation inference, silent sanitization of original evidence or source-authentication claim is supported.

## 3. Compare detections on equivalent evidence

Use the same bounded Windows corpus with Wazuh `wazuh-logtest` and Sentinel, measuring which records survive upstream filters before comparing findings. Preserve benign typing mistakes, immediate success with stolen credentials, spraying, missing records and forwarded copies. Existing synthetic provenance tests fix the configured duplicate-copy case; the unchanged toy rule still has a typing-mistake false positive and a stolen-password first-success miss.

No field accuracy or superiority claim is supported. Evaluate OpenSearch Security Analytics only with its own pinned compatible engine/plugin set. OCSF and Sigma conformance remain unimplemented.

## 4. Infrastructure adapter and focused hardening backlog

- Add recorded **LibreNMS API v0** fixtures for one chosen stable release. Define complete/partial response manifests, pagination, stable identities, transition/recovery, poller freshness, failures and retirement before implementing recovery logic. Absence in a partial response must not close an incident. Keep metrics separate from authentication events.
- Consider rechecking archived schema-1 state against the retained historical prefix on later schema-2 reads. Earlier feasibility work reconstructed the prefix successfully; this extra per-read check remains unimplemented. It adds consistency evidence, not authentication.
- Current attempt receipts lack an independent parser-build fingerprint. A future profile/provenance change needs explicit compatibility design, because identity constants participate in old batch verification. Do not casually bump them or rewrite earlier failure receipts.
- Verify Python 3.11 and Windows behavior on actual runtimes. Filesystem publication/permissions, power-loss durability and hostile owner races remain unverified. Preserve the distinct ordinary-backup versus staged copy-upgrade contracts.
- Define durable queues, watermarks, retries/backpressure, delivery/loss accounting and retention before a service. Do not prune bounded history merely to pass capacity tests. Add authentication, user permissions, secret storage, deployment encryption and disaster recovery before exposure.

## Other validation limits and owner decisions

Local wheel installation is verified only with already installed tooling on this Linux/Python 3.12 host. Dependency resolution, source distributions, clean OS installation, signing and reproducible builds remain untested. No package is published.

Report structure/escaping/links were tested in earlier work; visual browser review remains pending because the attempted bundled/system Chromium binaries were unavailable. Do not repeat those launches unless capability changes. GitHub CI remains manual-only and undispatched; no hosted runtime/cost is authorised.

Original-code licence, public name, pilot scope, retention, capacity and change window remain future owner decisions. Keep site-specific configuration outside this generic core and secrets outside Git. Preserve dated platform/network research and refresh changing facts when those decisions become active. Continuation notes do not imply unattended work after a session ends.

## Next Pro-mode prompt — current handoff

Copy this exact prompt into the next development session:

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head, verify the 0.0.6 baseline and preserve existing changes. Prioritise the bounded offline ledger-to-capture bridge in docs/CAPTURE-BRIDGE-DESIGN.md: derive Sentinel-stage measurements from a verified synthetic Wazuh collection-ledger snapshot, preserving original identities, seventh fractional ticks, raw references, historical configuration/lifecycle context and first-committing-attempt semantics. Retain failed, rejected and retry history in a strict versioned provenance/accounting sidecar; keep missing stages and coverage unknown. Do not trust arbitrary export JSON as verified, silently truncate evidence, infer generations or relabel real data as synthetic. Keep legacy timestamp and historical-ledger compatibility intact. Then advance the next documented offline task if practical. Investigate, implement, experiment and test independently. Save incremental checkpoints, exact results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository or incur costs without approval. At the end, verify the remote checkpoint, report any unsaved work and give me the exact next Pro-mode prompt.
