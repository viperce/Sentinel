# Next steps — read before continuing

## In-progress 0.0.6 compatibility checkpoint

The collection-only zero-padding correction and 23 focused regressions are implemented. The source decision is in [TIMESTAMP-COMPATIBILITY.md](TIMESTAMP-COMPATIBILITY.md). The section below is the preceding 0.0.5 handoff; final 0.0.6 results and a new prompt will replace it before this session ends. If interrupted, finish the pinned historical-ledger comparison and bounded synthetic capture-fixture work, then record exact current tests/package evidence. Do not repeat the completed timestamp implementation or relabel old validation files.

## Current verified checkpoint

Version **0.0.5**, developed on 12 December 2026. The source lifecycle implementation was saved as `6ebca0e330d185e12d72cc26c0ca9c7b724b9c69`; final review, validation and handoff files follow that commit. Always inspect the current remote head and working tree. Preserve existing changes. The owner authorises independent research, local implementation, synthetic tests and incremental saves to this private repository. Production connections, public release and costs require approval.

The current suite has **331 passing tests** on Python 3.12.16. Source configuration versions, explicit retirement/reactivation, historical receipt/batch context and a bounded copy upgrade from collection schema 1 are implemented. The source lifecycle demo passes 19 checks through 23 CLI commands. The previous collection demonstration still passes nine checks. The project remains a generic offline integration laboratory, with no live collector, complete SIEM or deployable VM.

Read [SOURCE-LIFECYCLE.md](SOURCE-LIFECYCLE.md), [COLLECTION-LAB.md](COLLECTION-LAB.md) and [TEST-RESULTS.md](TEST-RESULTS.md) for the implemented contracts and exact executed evidence. The original top-level v2 evidence format is distinct from collection schemas 1/2. Its commands and interpretation remain unchanged; it is not a migration source.

## Resume procedure

1. Read `AGENTS.md`, current `README.md`, `docs/PROGRESS.md`, this file and `docs/TEST-RESULTS.md` directly from the current GitHub head. Reconcile local state without discarding user changes.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`. Expect 331 tests, zero failures/errors/skips, unless a later documented checkpoint changes the count. Match source fingerprints with the latest validation records when assessing older results.
3. Read [independent lifecycle review](validation/LIFECYCLE-INDEPENDENT-REVIEW-2026-12-12.md), [migration design/review](validation/LIFECYCLE-DESIGN-REVIEW-2026-12-12.md) and [the next Wazuh collection contract](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md). Do not repeat the already resolved configuration-normalization or report-context defects.
4. If a full reproduction is relevant to the selected change, run `python3 scripts/demo_lifecycle.py --directory local-data/NEW-NAME`. Existing directories are deliberately refused. For packaging changes, use `scripts/validate_package.py` and a new output path as documented in its `--help` and the package validation record. Do not repeat every experiment without a material reason.
5. Save focused private GitHub checkpoints as work becomes reviewable. Record failed experiments, exact results, source fingerprints and remaining limits. Update this handoff and verify the final remote checkpoint before ending.

## 1. Next bounded offline task: Wazuh timestamp compatibility

The pinned Wazuh/Microsoft examples and decoder source expose a concrete profile gap: Windows `systemTime` can be spelled with nine fractional digits whose final two digits are zero, while Sentinel currently accepts at most seven. The source-contract note records an offline probe: a seven-digit value is accepted; its equivalent nine-digit zero-padded spelling is rejected. Nonzero finer-than-100-ns precision is also rejected. These are current limitations, not a completed interoperability fix.

Design and implement bounded support for equivalent eight/nine-digit **zero-padded** source-time spellings in the collection path. Preserve the seventh fractional digit, canonical event identities, original-observation conflict checks and existing zero-to-seven-digit behavior. Continue refusing unsupported nonzero precision beyond 100 ns rather than silently rounding or truncating it. Keep upstream receipt-time parsing separate.

Use primary source examples as evidence for the shape, but keep executable fixtures synthetic. Test equivalent UTC/offset spellings, invalid characters, overlong fractions, trailing zeros, real nonzero extra digits, duplicate wrapper suppression, conflict behavior and historical ledger verification. Decide explicitly whether the change belongs only in the new collection profile so the frozen legacy adapter/evidence contract stays unchanged. Never bump rule/adapter constants casually: they participate in existing evidence verification. Record the compatibility decision before implementing it.

## 2. Establish an evidence-based real collection baseline

The same [source-contract note](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) includes a concrete capture/restart/reset/restore matrix. Pinned source inspection shows that a bookmark is not an end-to-end delivery receipt and that some missing/failed bookmark paths resume future-only collection. Alert exports also reflect upstream selection thresholds. Do not infer complete coverage, losslessness or log generation from a successful import or a persisted bookmark.

Offline work can prepare bounded fixture/capture manifests that distinguish original-event identity, channel/generation assertions, agent/manager metadata, local attempt time, upstream receipt time and source time. Missing capture phases remain unknown. Explicit source retirement must not erase a gap. Keep automatic generation detection unimplemented until actual reset/bookmark evidence supports a safe contract.

For a real isolated baseline, follow [WAZUH-LAB.md](lab/WAZUH-LAB.md) and [ACCEPTANCE.md](lab/ACCEPTANCE.md). Resolve immutable image digests and certificate-tool inputs, refresh releases/advisories at deployment time, and verify TLS/authentication with a laboratory endpoint. All upstream candidates remain `not_deployable`. Docker, Podman, QEMU/hypervisor capability was unavailable in this environment; no upstream appliance was started. Request only the specific isolated capacity/access information needed when the live lab becomes actionable. No production credentials or data are needed for the next offline task.

## 3. Compare detections on equivalent underlying evidence

Use the same Windows event corpus with Wazuh `wazuh-logtest` and the Sentinel integration path. Measure which records survive upstream filters before comparing results. Alert-only exports cannot establish full telemetry coverage. Retain benign failed logins, stolen credentials succeeding immediately, password spraying, missing-event and forwarding-copy cases.

The existing provenance experiment fixes only the explicitly configured forwarded-copy case. The unchanged toy rule still flags legitimate repeated typing mistakes and misses stolen-password first success. Preserve those outcomes. No field accuracy or superiority claim is supported.

Evaluate OpenSearch Security Analytics only on its own pinned compatible engine/plugin set. Do not add arbitrary plugins to Wazuh's packaged indexer. OCSF and Sigma conformance remain unimplemented.

## 4. Add one infrastructure adapter with lifecycle fixtures

Start with recorded **LibreNMS API v0** response fixtures tied to a chosen stable release. Define complete-versus-partial response manifests, pagination, stable source/device/alert identities, transitions/recovery, poller freshness, timeouts and retirement before implementing recovery logic. An absent item in a partial response must not close an incident. Keep metrics separate from authentication events.

Zabbix remains an alternative baseline. Suricata EVE is the first optional passive sensor candidate after measuring value; a VM needs an explicitly configured traffic feed. Zeek/Arkime, packet retention and case management should follow demonstrated investigative needs.

## 5. Focused lifecycle and deployment hardening backlog

- Consider rechecking the archived schema-1 state against the retained historical prefix on later schema-2 reads. A small experiment reconstructed it from migration registrations, the manifest attempt cutoff, successful-prefix batches and aligned envelopes. This adds consistency evidence; it does not authenticate history. The current upgrade already verifies exact original rows and semantics before and after commit, and every later read verifies current state.
- Verify Python 3.11 and Windows behavior on actual runtimes before claiming those execution results. Windows filesystem publication/permissions, power-loss durability and hostile filesystem-owner races remain unverified. Copy upgrade requires hard-link support and reports directory-sync/cleanup limits. Ordinary backup has a different, documented publication contract.
- The bounded ledger allows 1,000 retained attempts per scope and recomputes evidence. Define durable queues, watermarks, retries/backpressure, delivery/loss accounting and retention before a long-running collector. Do not silently prune history to pass a capacity test.
- Add source authentication, user permissions, secret storage, encrypted deployment storage and disaster recovery before pilot exposure. Actor/reason metadata, namespace bindings and log generations are local assertions.

## Remaining validation and owner decisions

- **Packaging:** local installed-tooling wheel validation is documented in the current test report. Build dependency resolution, source-distribution installation, clean OS, signing and reproducible-build guarantees are not established. No package is published.
- **Report layout:** structural, escaping and evidence-anchor checks pass. Prior bundled and system Chromium launch attempts failed because their actual binaries were absent. Do not repeat those attempts unless availability changes; browser visual review remains pending.
- **GitHub CI:** manual-only workflow remains undispatched. No hosted runtime or cost is authorised for this checkpoint.
- **Publication:** the original-code licence and public name remain owner decisions before release. No public repository or upstream binary redistribution is authorised.
- **Pilot:** source inventory, retention, VM capacity and change window remain deployment decisions. The next offline engineering step needs no action from Greg.

Preserve the dated platform/network reviews and their corrections: UTMStack's public repository does not expose its complete event engine; Netdata agent/dashboard licences differ; MISP 3.0 needs migration-aware rollback; moving tags are not immutable pins. Refresh changing facts when those decisions become active. Progress notes support continuation within later sessions; they do not imply unattended work after a turn ends.

## Next Pro-mode prompt — current handoff

Copy this prompt into the next development session. The current GitHub head remains authoritative.

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head, verify the 0.0.5 baseline and preserve existing changes. Prioritise the next offline Wazuh compatibility work in docs/research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md: support equivalent eight/nine-digit zero-padded Windows source timestamps without changing existing event identities, losing the seventh fractional digit, silently accepting unsupported finer precision or breaking historical ledger verification. Keep the legacy adapter contract explicit. Then advance the documented capture/restart/reset/restore fixture plan if practical, preserving unknown coverage and avoiding automatic generation inference. Investigate, implement, experiment and test independently. Save incremental checkpoints, exact results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository or incur costs without approval. At the end, verify the remote checkpoint, report any unsaved work and give me the exact next Pro-mode prompt.
