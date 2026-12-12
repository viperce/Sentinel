# Progress and continuity

## 2026-12-11 — repository established

Repository: `gregvaneyk/Priory-Sentinel` (private). The owner authorised autonomous development and progress checkpoints. Initial remote content was a one-paragraph README. That original commit is retained in history.

Recovered the exact `Sentinel-Starter-0.0.2.zip` from the earlier session. SHA-256: `c7307fcf85c1fbd76d72c69c1695ad189a2b99d69c403f86b725d89244f70d4a`. The starter contains 14 source/documentation/fixture files. Re-ran its 18 unit tests on Python 3.12.16: all passed.

This checkpoint imports that baseline plus continuity instructions. Historical research documents retain their original wording; fresh evidence review is in progress and will correct version and licensing assumptions. No upstream engines are installed and no production systems are connected.

Active work: compare upstream security and infrastructure packages using primary sources; harden the offline contract; build source adapters and durable evidence handling; document a reproducible lab path. Docker is not available in this execution environment, so a full Wazuh/container appliance cannot be validated here yet.

Read `docs/NEXT-STEPS.md` once present for the next executable work items. Do not infer that planned milestones are complete.

## 2026-12-11 — offline integration implementation

Baseline GitHub commit: `d01e67e1b5e39e3b59fd8b996f550046028bba69`. Continued with three parallel work streams: primary-source security-platform review, network/investigation review, and core implementation/testing. Root integrated source adapters, evidence storage, CLI and reporting. Independent review found and reproduced defects before corrections were accepted.

Implemented version 0.0.3 with no external runtime dependencies. The synthetic demonstration imported four distinct Windows authentication events plus two health events, producing three review findings. Reimporting the Wazuh file added zero events. A SQLite backup verified to the same evaluation fingerprint as the original. The complete regression suite currently contains 100 tests; final output is saved in `docs/TEST-RESULTS.md` and `docs/validation/`.

Research corrected the initial UTMStack assumption (non-public event engine), distinguished Netdata agent/UI licensing, identified MISP 3.0's one-way database migration and separated full-suite memory requirements from the small Wazuh pilot. Exact source references and proposed source commits are saved; artifact digests and live compatibility remain unresolved. Original research is retained with supersession notices.

A 12-scenario synthetic benchmark exposed false positives and misses in the toy authentication rule. One 10,000-event analysis-only run completed with 2,500 expected findings. This is not a comparison with Wazuh or another product, not full ingest throughput, and not production sizing. Full parameters, code/corpus fingerprints and results are saved.

Validation capability limits: Docker/hypervisor unavailable; no upstream VM/container deployment. Browser library present but its bundled Chromium executable is absent; the system chromium launcher also points to a missing binary. Both attempted visual rendering paths could not start. HTML structure/escaping/links were tested programmatically; visual browser review remains pending. GitHub CI is defined for manual dispatch only and has not run. Python 3.11 and package builds remain untested.

Next priority: richer versioned provenance/identity envelope, collection-health/error accounting, then a real isolated Wazuh baseline and comparison on equivalent evidence. See `docs/NEXT-STEPS.md` for actionable details. No action is currently required from the owner to continue schema/code work.

## 2026-12-12 — provenance and collection-health checkpoint

Resumed from remote/local `48069e29dd115925ca8a23984f824f014f6f2138`, with a clean working tree and 100 passing baseline tests. Three independent work streams developed the provenance contract, pure health model and adversarial review; root integrated adapters, a versioned collection ledger, CLI, report and reproducible demonstration.

Version 0.0.4 adds explicit original-stream namespace/generation/native-ID identity. Forwarded copies retain distinct delivery lineage but count once in the unchanged example detector. Original-content conflicts fail closed; scope and generation remain configured assertions rather than source authentication or automatic reset detection. The legacy v2 reader, adapter/rule versions and evidence database interpretation remain intact. A separately identified collection database requires a new filename; no automatic migration is implied.

The new collection path persists bounded import successes, rejections and read/conflict failures. Rejected batches admit no partial evidence. Registration represents expected sources before input arrives. Injected-clock health distinguishes original-event freshness from import freshness, preserves failures and marks unknown/stale/degraded/current states; live coverage always remains unknown. Retries cannot refresh a source or conceal a failure. Source configuration is immutable in this format; updates and retirement remain future lifecycle work.

Observed validation: 237 regression tests pass, including 19 independent adversarial integration tests. The new six-scenario comparison removes the forwarded-copy false positive while retaining the genuine sequences and the known typing-mistake false positive/stolen-password miss. The scripted collection demo passes nine acceptance checks: six original observations, eleven delivery envelopes, three review findings, five attempts and an exactly matching restored backup. At its explicit fixed clock, two sources are current, one degraded, and one unknown.

Independent review found and reproduced a direct API configuration-fingerprint bypass and an unhandled malformed adapter type; both were corrected with regression tests. Documentation review also found that capacity exhaustion could be mislabeled as an event conflict; explicit prechecks now refuse a full ledger without changing history. No raw rejected payload or account lookup table is persisted.

A local 0.0.4 wheel was built using the already installed backend and installed without network/dependency resolution into a fresh virtual environment. Nineteen packaging checks passed outside the checkout under isolated Python 3.12.16, including collection and legacy CLI flows. The exact final wheel/source fingerprints and a superseded earlier build are recorded. The first build harness failed before building because its socket monkeypatch broke SSL import; the corrected audit-hook harness succeeded. Python 3.11, source-distribution/dependency-resolution builds and clean-OS deployment remain untested.

No upstream engine, VM, live endpoint or production source was connected. The prior browser-runtime limitation remains; HTML is checked structurally, not visually. GitHub CI remains manual-only and undispatched.

Implementation was saved as `db34537e1aa7c8e652bd1cbbcb246e82b0ceed01` (tree `159ac1adbcbb1a86a8c7a61cd28ffd8d8282caf9`). All 85 remote file blob hashes matched local bytes, and local Git was aligned to the exact remote commit. The API exposes UTC dates while this commit's original author/committer offsets were +0200; a first +0000 reconstruction did not match and left local refs unchanged. Matching canonical Git bytes were verified before updating refs.

The validation/handoff follow-up saves fresh 237-test output and source hashes, new example configuration checks, current test results, compatibility/security notes and ordered next steps. The final package experiment passed 19 checks against the corrected runtime; its exact module hashes match the current code. The scripted demo passed nine checks and its generated HTML is committed. Next offline engineering priority is explicit source configuration/retirement lifecycle, followed by real upstream baseline validation when isolated runtime capacity exists. No owner action is needed for that next code/design step.

## 2026-12-12 — owner confirms standing handoff workflow

The owner requests that every development session save incremental progress, all relevant notes and next steps to private GitHub, and end with an exact copy-ready prompt for the next Pro-mode session. Updated `AGENTS.md` to make this a standing project instruction and `docs/NEXT-STEPS.md` to include the current continuation prompt. This is a documentation-only checkpoint; no runtime code or test results changed. The last executed baseline remains 0.0.4 with 237 passing regression tests, as recorded in `docs/TEST-RESULTS.md`. No additional owner action is required beyond starting the next session.

## 2026-12-12 — 0.0.5 lifecycle implementation checkpoint

Resumed from remote `24a721d17d0174fe2afcb3d3b12605fe82f22496`, restored its exact tree locally, preserved the owner's handoff instructions and verified all 237 baseline tests. Parallel work developed the pure lifecycle model, migration boundary and CLI/report integration; root integrated the schema-2 store and transaction methods.

Source configuration versions and operation revisions are now distinct, append-only records. Imports bind to the configuration/revision applicable at their committed attempt sequence. Retirement removes the future obligation, retaining findings, receipts, failures and configurations; explicit reactivation or reconfiguration requires genuinely new original evidence before freshness can be established. Clock ties/regressions cannot reassign old attempts. Revision checks prevent a stale operator from overwriting a later choice. Deliberate A-to-B-to-A policy changes retain retry memory.

Collection schema 1 uses a frozen 0.0.4 reader and remains readable/backable; new writes require explicit copy migration. The upgrade verifies every scope, archives exact original state documents, preserves all original document/hash columns and evaluation IDs, adds truthful unknown-time registration metadata, and publishes only a complete verified new file without replacing any destination. The original top-level v2 evidence format is separate and is not guessed into a collection ledger. Migration is bounded to 100 scopes/512 MiB and uses a consistent SQLite backup, including committed WAL content.

First complete integrated regression command: `python3 -m unittest discover -s tests -v` — 324 tests in 2.088 seconds, exit 0, no failures/errors/skips. Focused results: pure lifecycle 32 tests in 0.046 seconds; lifecycle integration 25 in 0.674 seconds; existing adversarial collection review 19 in 0.238 seconds. An earlier cross-suite run during integration had 294 tests, two failures and 25 errors: store methods were incomplete and the report incorrectly expected a scope field inside legacy batch JSON. The store was completed and report uses its explicit context instead. Independent review additionally reproduced normalization of duplicate origin bindings in stored configuration versions; the reader now requires the exact normalized representation. A focused regression is being added.

This is an incremental implementation save, not a final validation claim. Remaining session work: independent integrity review, final synthetic lifecycle/migration demonstration and report, current wheel installation checks, precise test artifacts, compatibility/security documentation and final next-session prompt. Existing 0.0.4 validation files must not be relabelled as 0.0.5 results. No production connection, hosted CI, paid resource or public release was used.
