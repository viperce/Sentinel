# Next steps — read before continuing

## Current verified development state

Version **0.0.10**, developed on **13 December 2026**. Current private GitHub main
is authoritative. Independent offline research, implementation, synthetic tests
and private checkpoints remain authorised. Production access, live collection,
public release and costs require approval. Preserve local/user changes.

The starting 0.0.9 head was `b11caf93e39337e87c26bbb655063c04e9e03592`.
Its unchanged baseline passed **635 tests in 28.494 seconds**. The frozen 0.0.10
suite passes **692 tests in 34.762 seconds**, zero failures/errors/skips, with
all **89 captured inputs unchanged**. Installed validation passes **90 gates
through 104 commands**, retaining all 77 earlier gates/82 command labels.
Pinned historical validation passes **four reference and 28 current checks**.
Exact records, first failures and limits are in [TEST-RESULTS.md](TEST-RESULTS.md).

Implementation checkpoint `7ab331cea765c92c2e6d4782fc4e1af1dede2773`, tree
`1ff183c1f73409a6bb8043c0b2b617cd4e7df752`, was read back after a non-forced
expected-head update: all 289 blobs matched the staged snapshot. The separate
next-task research checkpoint `dfe034e3c2ae7e2aac6ebf4bc38b0543c72bb270`, tree
`cde967e15cdb76ebe4ed14cf4a94f1e34ac9f7c0`, was also read back, with all 291 blobs
matching. Later checkpoints save final handoff/source/remote verification notes.
Use the latest head, not an earlier remembered checkpoint.

The completed validation/handoff checkpoint
`da909b083487df1e1d9a0a114c60ffed7a8adebd` was also read back: all **297 files**
matched actual local bytes/modes, private visibility and a clean tree were
confirmed, all 100 frozen source files matched, and the exact prompt agreed.
A subsequent documentation-only commit adds the [receipt](validation/remote-checkpoint-0.0.10-2026-12-13.json),
which verifies that referenced checkpoint rather than itself. The following
head is independently verified before handoff.

The [optional execution-provenance format](EXECUTION-PROVENANCE.md) is implemented
for one synthetic LibreNMS assessment. An absent or explicit unknown descriptor
retains an unknown build. A declared complete supported module inventory remains
a declaration, even if supplied file bytes match. Default artifact binding does
not verify observation meaning; explicit current reassessment reproduces the
complete canonical result. Both preserve exact input references and all original
history. Current executed code and historical ingestion builds remain unknown;
source authentication, synthetic-origin verification, execution attestation and
ledger reverification remain false. All 21 pre-existing behavioral modules are
byte-identical to 0.0.9. Old identities, timestamps, ledger/prefix and bridge
contracts remain intact.

The new 128-MiB raw/canonical assessment limits are independently measured
admission bounds. The largest actual stress call processed a 64,763,485-byte
pretty artifact / 61,116,553-byte canonical result with 4,000 observations and
full failed/retry/replay context. This is neither a global maximum proof nor a
process-memory guarantee. Oversize evidence refuses without truncation.

## Resume procedure

1. Read AGENTS, README, PROGRESS, this file and TEST-RESULTS at current main.
   Verify the remote branch and working tree before editing; preserve changes.
2. Run `python3 scripts/check_project.py` and
   `python3 -m unittest discover -s tests -v`. Expect 692 passing tests unless a
   newer documented head changes the baseline. Compare recorded source hashes
   before applying an earlier result to changed code.
3. Read the full [next observation design](research/SAME-PROCESS-BUILD-OBSERVATION-2026-12-13.md)
   and [current descriptor contract](EXECUTION-PROVENANCE.md). Retain the separate
   [LibreNMS recording](LIBRENMS-RECORDINGS.md), [timestamp](TIMESTAMP-COMPATIBILITY.md),
   [source lifecycle](SOURCE-LIFECYCLE.md), [migration-prefix](MIGRATION-PREFIX.md)
   and [ledger bridge](LEDGER-CAPTURE.md) boundaries.
4. Capture exact first failures and repairs. Freeze runtime/README/metadata and
   fixtures before installed-package checks. Existing local build tools suffice;
   no download or hosted CI is needed.
5. The historical harness requires pinned 0.0.5 commit
   `fac2928ed9e4c1b55daa936e586a3c856124a48d` already in local Git. The separate
   older prefix timing experiment uses 0.0.7
   `24235ae86616bdb3581f8b138ead3c5b236e06b0`. Do not silently replace an unavailable
   oracle or relabel source review as execution.

## 1. Next priority: explicit source-file observation around one assessment

The [reviewed design](research/SAME-PROCESS-BUILD-OBSERVATION-2026-12-13.md) is
**design only**, with twelve **unexecuted O01-O12 cases**. Its 15 static
source/link/plan checks do not implement or validate a recorder.

Freeze a separate strict versioned observation request/result for one explicitly
requested synthetic LibreNMS assessment call. Keep the 0.0.10 declaration format
and its 23/25-module profiles unchanged. A new recorder layout must be selected
explicitly; package labels and clocks cannot infer one. Preserve the unchanged
public assessor and every existing assessment/identity/receipt format.

Observe only supported source-file origins of the current package and existing
module objects, with bounded before/after inventories and an independently
bounded registry view. Do not import missing modules, call loaders/getters or
use another checkout to fill missing evidence. Distinguish complete shipped
source files from the loaded subset; neither proves which code objects executed.
Require explicit changed/unavailable outcomes rather than retries that conceal
instability. Document endpoint-only observation and monkey-patching limits.

Preserve the difference between a completed assessment containing failed
requests, an assessor exception, and refusal before invocation. Where no
assessment exists, keep its reference null; preserve exact admitted inputs and
unavailable fields without inventing receipt outcomes or complete hashes of
partially read evidence. Refuse contradictory real-data declarations. Measure
and freeze new record/registry bounds; no truncation is allowed.

Implement O01-O12 plus independent origin/change/failure tests and installed
package preservation. Keep durable attribution, ledger/bridge subjects,
transactional publication, crash recovery, signatures and runtime attestation
outside that first recorder increment. No owner credentials or production access
are needed to start this offline work.

## 2. Retained integrity and operational backlog

LibreNMS remains a local infrastructure assessment, separate from authentication
ledgers and incident reconciliation. Missing, filtered, partial or failed data
cannot resolve incidents, retire a source or establish recovery. Population,
transition and missing-stage coverage remain unknown. Explicit generations and
sequence/lifecycle context cannot be inferred from native IDs or clocks.

A coherently rewritten collection of artifacts and hashes can pass local
consistency. Current reassessment is not evidence of an asserted old producer.
The optional output writer refuses existing files but can leave an incomplete
new file after an I/O failure. It does not provide a multi-file transaction.
New durable ingestion or publication needs its own reviewed design.

The old prefix verification algorithm is unchanged. Earlier 0.0.8 timing data
keeps its original label; repeat it only for a concrete changed-algorithm or
performance risk. Global migration metadata validation does not imply every
scope's semantic prefix was checked.

## 3. Live upstream lab remains gated

The [Wazuh source contract](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) and
[isolated lab runbook](lab/WAZUH-LAB.md) retain capture/restart/reset/restore work.
Synthetic C1-C3 comparisons and restored SQLite evidence do not execute those
upstream scenarios; C4-C10 remain unexecuted plans. Real LibreNMS installation,
permission, poller and date-serialization behavior is also unvalidated.

Refresh upstream releases/advisories and immutable deployment artifacts when
isolated lab capacity becomes actionable. Earlier Docker/Podman/QEMU probes did
not establish a usable appliance runtime. Request only concrete isolated lab
capacity/access when needed; production credentials are unnecessary now.

The toy detector retains its documented false positive and missed case. No
superiority or production detection-quality claim is supported. Service queues,
authentication/permissions, retention, encryption and operational recovery remain
future work. Python 3.11, Windows, clean-OS installation, network filesystems,
hostile outer-parent races and power-loss durability remain unverified. Browser
visual rendering remains pending. Hosted CI stays manual-only and undispatched.

Licence, public name, pilot scope, retention, capacity and deployment window are
owner decisions before release/deployment. No unattended work after a session
is implied. No action is currently required from the owner beyond choosing when
to start the next session.

## Next Pro-mode prompt — current handoff

Copy this exact prompt into the next development session:

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head, verify the 0.0.10 baseline and preserve existing changes. Prioritise the bounded offline same-process source-file observation work in docs/research/SAME-PROCESS-BUILD-OBSERVATION-2026-12-13.md: freeze a separate strict versioned execution-observation request/result around one call to the unchanged LibreNMS assessment API. Observe the explicitly supported shipped source files and already-loaded module relationships before and after that invocation, without importing descriptor-selected code, invoking untrusted getters or loader methods, or substituting another checkout. Keep declared producer builds, observed on-disk bytes, current invocation outcomes, historical ingestion attribution and runtime attestation distinct. Preserve completed assessments with all failed/rejected/retry/replay and configuration/lifecycle context; distinguish assessor failure from a valid all-failed recording and pre-admission refusal. Retain detected source/registry changes and unavailable evidence without retrying to manufacture stability, inventing whole-file hashes or truncating evidence. Require explicit synthetic provenance, safe exact bounded inventories, measured record bounds and type-sensitive canonical comparisons. Implement the planned O01-O12 synthetic cases while keeping the existing 0.0.10 descriptor and its fixed profiles unchanged. Do not infer historical builds or generations, change existing identities/receipts/ledger schemas/fixed bridge inventories, or claim source authentication or executed-code attestation. Keep durable ingestion attribution, ledger/bridge subject integration and transactional publication outside this increment. Preserve LibreNMS recording behavior, legacy timestamp profiles, historical-ledger and migration-prefix compatibility, and verified ledger-to-capture behavior. Investigate, implement, experiment and test independently, including relevant preservation and installed-package checks; then advance the next documented offline task if practical. Save incremental checkpoints, exact results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository or incur costs without approval. At the end, verify the remote checkpoint, report any unsaved work and give me the exact next Pro-mode prompt.
