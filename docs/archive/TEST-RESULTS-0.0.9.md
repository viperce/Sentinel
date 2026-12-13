# Test results — 0.0.9 bounded LibreNMS recordings

## Latest executed validation

Date: **13 December 2026**, Africa/Johannesburg session date. Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**. All runtime evidence was synthetic and local. No production system, real collector, hosted CI, public release or paid resource was used.

| Check | Observed result |
|---|---|
| Unchanged 0.0.8 baseline | **570 tests passed in 28.538 seconds**; project checks passed; clean starting tree |
| Integrated frozen 0.0.9 suite | **635 tests passed in 28.972 seconds**, zero failures/errors/skips |
| Independent scenario suite | **26 tests passed in 0.052 seconds**, first execution |
| Independent adversarial suite | First **37 passed in 0.585 seconds**; extended **39 passed in 0.601 seconds** |
| Installed 0.0.9 wheel | **77 checks passed across 82 commands**, retaining all 64 previous gates |
| Pinned historical compatibility | **4 reference and 28 current checks passed**, first current execution |
| Existing behavioral modules | All **19** byte-identical to starting 0.0.8, including ledger/prefix/timestamp/bridge implementations |
| Frozen integrated inputs | All **70** captured runtime/test/metadata/README/fixture inputs unchanged during the run |

The 65 new test methods (26 scenario + 39 adversarial) are included in 635. The integrated unittest subprocess took **29.122587 seconds** wall time; unittest reported 28.972 seconds. Project checks took 0.056985 seconds. Baseline wall time was 28.704005 seconds, with project checks 0.078132 seconds. These are local development timings, not production throughput or network-monitoring benchmarks.

Starting private head: [`af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da`](https://github.com/gregvaneyk/Priory-Sentinel/commit/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da). All seven requested instruction/research/plan files were fetched at that exact head and matched local blob hashes. Implementation, fixtures, tests and integrated evidence were saved as [`39f2c921eff196e90e2e156e8c871b96ce93c978`](https://github.com/gregvaneyk/Priory-Sentinel/commit/39f2c921eff196e90e2e156e8c871b96ce93c978), tree `2e91b1c18793d29a535f771df8d9fb69e3ee987b`. Remote ref/commit/complete tree were read back and all 247 blobs matched the staged snapshot while pending package/design/documentation work was preserved. Later focused checkpoints save the completed records and handoff; use the latest main head as authority.

## Reproduce and inspect

Run from the repository root with Python 3.11+; the available executed runtime was 3.12.16. Result paths must be new, and their parent directories must already exist for validation harnesses.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests -p test_librenms_scenarios.py -v
python3 -m unittest discover -s tests -p test_librenms_adversarial.py -v
python3 -m sentinel librenms assess --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel librenms assess --manifest fixtures/librenms/attempts/manifest.json --artifacts fixtures/librenms/attempts
python3 scripts/validate_package.py --output local-data/package-NEW.json --date 2026-12-13
python3 scripts/check_historical_compatibility.py --output local-data/historical-NEW.json --date 2026-12-13
```

The package harness uses existing local build tools with no download, then executes the installed wheel outside the checkout. The unchanged historical harness needs pinned 0.0.5 commit `fac2928ed9e4c1b55daa936e586a3c856124a48d` already in local Git; it does not fetch history. Reproduce only checks justified by changed code or a concrete risk. The earlier migration-prefix timing comparison was not repeated: its behavioral modules are unchanged, and current unit/package/historical tests cover the relevant compatibility boundaries.

Exact records:

- [Baseline commands/output and source hashes](../validation/librenms-baseline-0.0.8-2026-12-13.json).
- [Integrated summary, complete outputs and 70 input fingerprints](../validation/test-summary-librenms-0.0.9-2026-12-13.json), [unittest output](../validation/unit-tests-librenms-0.0.9-2026-12-13.txt), [project checks](../validation/project-checks-librenms-0.0.9-2026-12-13.txt).
- [Scenario review](../validation/LIBRENMS-SCENARIOS-2026-12-13.md) and [original first execution](../validation/librenms-scenarios-first-2026-12-13.json).
- [Independent adversarial review](../validation/LIBRENMS-ADVERSARIAL-2026-12-13.md), [first 37-test execution](../validation/librenms-adversarial-first-2026-12-13.json), [extended 39-test execution](../validation/librenms-adversarial-final-2026-12-13.json).
- [Installed-package method/results](../validation/PACKAGE-LIBRENMS-0.0.9-2026-12-13.md) and [complete 77-check/82-command record](../validation/package-librenms-0.0.9-2026-12-13.json).
- [Historical method/results and unchanged-module inventory](../validation/HISTORICAL-COMPATIBILITY-0.0.9-2026-12-13.md) and [exact historical record](../validation/historical-compatibility-0.0.9-2026-12-13.json).

The [final source/evidence audit](../validation/final-source-audit-0.0.9-2026-12-13.json) confirms all 70 integrated inputs, 25 build inputs, 11 capture and 13 LibreNMS fixtures, both validation harnesses, 15 staged/11 loaded historical modules, and the focused runtime/test inputs match their executed records. It records the two documented post-run differences (scenario version metadata and guide status/wording) separately, and confirms all 19 unchanged behavioral modules, original draft preservation, 159 local links across 17 documents and the exact continuation prompt.

The preceding [0.0.8 report](TEST-RESULTS-0.0.8.md) is archived with its original results and adjusted relative links. Earlier versioned reports, exact failures and demonstrations keep their original labels. The original [draft LibreNMS plan](../../fixtures/librenms/PLAN-DRAFT.json) remains byte-identical; the new executable fixtures and tests establish current coverage without rewriting that earlier unexecuted plan.

## Implemented boundary and source-informed decisions

The new [schema-1 recording contract](../LIBRENMS-RECORDINGS.md) separates infrastructure snapshots from authentication events and the collection ledger. Only package version metadata and CLI routing changed among old runtime files; `librenms.py` and `librenms_cli.py` were added. No persisted ledger/envelope/adapter/rule identity constant or historical document was modified.

The manifest requires explicit synthetic-author provenance, a pinned upstream request profile, source scope/instance, generation, immutable configuration versions, ordered lifecycle barriers and full attempt records. Sequence/provenance select historical context; clocks, missing rows or low IDs never infer a generation. Requests preserve exact filters and visibility declarations. The supported device/fault endpoints have no fabricated paging support, and an omitted fault-state filter remains a rejected request profile.

Independent pinned-source inspection established that fault `alerted` carries notification states **0..5**, while `open` is **0/1**. All 36 state/alerted pairs are tested without invented cross-field constraints. State 0 is only an upstream clear claim; physical recovery remains unknown. The review retains exact source pins and notes the stale/conflicting examples it did not use as fixture truth.

Fatal manifest/context/provenance/path/hash/capacity/secret errors refuse the whole recording before assessment publication. Within an admitted recording, unsuccessful transport, HTTP, query, JSON, count and critical-field attempts retain safe receipts. One bad item rejects that whole response, while observations from other valid attempts remain. A complete or empty visible response cannot establish population/transition coverage, recovery, deletion or retirement.

CLI exit **0** means a recording was assessed, not that all requests succeeded. Inspect `counts` and `receipts`; an all-failed valid recording still has meaningful accounting. Fatal input/output errors exit **2**. Existing output paths are refused. An I/O failure during optional exclusive-file writing can leave an incomplete new file; this path does not claim atomic publication or completion-marker semantics.

## Executed fixture results

| Fixture | Input entries / unique attempts | Accepted / failed / rejected unique attempts | Observations | Distinct bodies / bytes |
|---|---:|---|---:|---|
| [complete](../../fixtures/librenms/complete/manifest.json) | 2 / 2 | 2 / 0 / 0 | 7 | 2 / 3,400 |
| [history](../../fixtures/librenms/history/manifest.json) | 6 / 6 | 6 / 0 / 0 | 9 | 4 / 3,169 |
| [attempts](../../fixtures/librenms/attempts/manifest.json) | 11 / 10 | 4 / 5 / 1 | 3 | 4 / 1,326 |

Each fixture retains its exact manifest and unchanged raw body bytes. Raw SHA-256/length/JSON Pointer references are separate from the sorted compact ASCII-canonical parsed-item digest. Numeric/string native-ID aliases normalize for entity identity while retaining original scalar representation; duplicate identities inside one response reject it atomically. Literal UTF-8 and JSON-escaped equivalent items have equal canonical item digests but distinct raw hashes and observation identities.

The history fixture preserves rename, multiple faults for one device/rule, recurrence under a new native fault ID, visibility/configuration changes and an explicit generation switch. No missing fault is resolved. Fault-to-device references remain source/generation-scoped and unresolved; no atomic cross-endpoint snapshot is claimed.

The attempts fixture retains timeout, HTTP 403, partial/unknown completion, source error and retired-source rejection. Exact replay refers to the original receipt and creates no observation. Distinct later polls remain separate. Branched retries retain the first successful attempt known for their root; earlier failure receipts and later replays of them remain unchanged. Explicit retirement/reactivation/configuration barriers are validated without clock-order inference.

The complete fixture's recently downloaded device has a **stale** poll age of **3,601,000,000 microseconds** against a 300-second threshold. Fresh ping/capture time and up/ignore/disabled claims do not refresh it. Missing/future poll times remain unknown. Tests cover exact threshold and one-microsecond boundaries. Device ISO and naive fault UTC profiles preserve exact original text and support at most six fractional digits; finer precision, including zero padding, is refused for this separate source profile. Existing Wazuh seventh ticks and equivalent eight/nine-digit padding remain unchanged and covered by regression/historical tests.

## L01–L12 acceptance mapping

The executed scenario/adversarial suites collectively cover the original plan's intent. Subcases are not inflated into additional test-method counts.

| Plan | Executed behavior |
|---|---|
| L01 | Complete visible device/fault requests, native identities, raw references, context and unknowns |
| L02 | Missing/narrowed state filters, extra filters, legacy alias, paging, wrong sort/non-GET refusal |
| L03 | Parseable partial, unknown, truncated/count-invalid input, empty visible success and no inferred recovery |
| L04 | HTTP 401/403/429/500, source error, timeout and retry with retained unsuccessful receipts |
| L05 | Rename stability, separate per-entity faults and new-ID recurrence |
| L06 | All six states, all 36 state/alerted pairs, independent open flag, unsupported-value refusal |
| L07 | Old/null/future poll times, fresh ping, explicit naive basis, precise thresholds and excess precision |
| L08 | Duplicate JSON keys/native IDs, Boolean/float/signed/zero-padded aliases, non-finite values and atomic response rejection |
| L09 | Manifest/body/item/depth/count/aggregate limits, failed-body accounting, repeated-body projection, unsafe paths and symlinks |
| L10 | Forbidden credential-shaped fields, HTML/invalid JSON, false/unspecified provenance and safe no-echo refusal |
| L11 | Exact replay, same-ID conflict, new later poll, reordered items and canonical-versus-raw Unicode distinction |
| L12 | Explicit retirement/reactivation/configuration/generation/visibility barriers, reversed clocks and unresolved cross-endpoint references |

Boundary tests execute exact accepted limits and overflow refusal: 65,536-byte manifest; four 1,048,576-byte bodies/4,194,304 total bytes; 1,000 expected-array items per body; 65,536 canonical bytes per item; 64 nested containers; 64 input entries; 16 configurations; 32 lifecycle operations. Four separate unique attempts reusing one body can produce 4,000 observations; a fifth occurrence set exceeds the aggregate bound even if declared HTTP-failed. Exact replays do not multiply projection. No limit is satisfied by deleting or truncating evidence.

## Installed-package and historical evidence

The first frozen 0.0.9 package run passed **77/77 gates through 82 commands**: **63 exit-0 commands and 19 expected exit-2 refusals**. All 64 existing gates remain, including old formats, migration-prefix consistency, backups/restores, capture publication and bridge verification. The added LibreNMS commands leave those authentication ledgers unchanged.

The **109,524-byte** wheel contained **23 modules and four metadata files**; SHA-256 `94eb181a65f3f49abe346e7847ea111bf4b00942fe43d5f0c6cc2309a337ed7c`. All **25 build inputs**, **11 capture fixtures**, **13 LibreNMS manifest/body files** and the harness matched frozen fingerprints. Existing setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2 built/installed locally without download. Temporary wheel/environment/evidence files were removed; nothing was published. Driver wall time was 6.898158 seconds; recorded command durations sum to 6.0060 seconds, excluding bookkeeping.

Installed execution outside the checkout verifies exact references, timestamps, identities, unknown coverage, stale poll freshness, lifecycle/retry/replay preservation and byte-deterministic repeats. Wrong hashes, real-data declaration, oversize evidence and non-null synthetic credentials exit 2 without output or changed input, and the secret marker is absent from logs. Unsupported seventh fractional precision rejects the affected device response while retaining independently valid fault observations in the assessment.

The unchanged historical harness passed **four reference and 28 current checks**; worker times 0.402385/0.272432 seconds, outer wall 0.788864 seconds. All three historical store formats, exact SQL documents, failures, copy upgrades/backups/restores and eleven timestamp identity cases remain valid. All **15 staged and 11 actually loaded modules** match recorded hashes. Of the loaded modules only version metadata differs from 0.0.8. No old result was relabelled as a new execution, and no costly prefix timing run was repeated for documentation/new-routing changes.

## Failed experiments, decisions and limits

No baseline, scenario, adversarial, integrated, package or historical execution failed in this session. First runs and the deliberate 37-to-39-test extension are retained separately. The scenario first run used the earlier 0.0.8 metadata while exercising the candidate modules; its record says so. The final integrated/package runs capture 0.0.9 explicitly. Branched retry semantics and exact canonicalization were clarified before/between passing runs; no failed test was hidden. Expected refusals are successful negative tests.

The recording-guide status paragraph and a query-value secrecy wording clarification were finalized after execution; focused records preserve their original documentation hashes. Runtime, README, metadata, executable fixtures and tests remained frozen. The separate provenance review recorded an initial static-check failure (exit 1, 0.061322 seconds): it incorrectly required the currently edited guide to equal its historical pinned version during the permitted status update. The corrected check verifies historical documents against immutable Git objects and still requires current runtime equality; it passed (exit 0, 0.103526 seconds), validating 17 pins, ten unexecuted cases and all eighteen frozen scenario files. The original failure and exact correction are retained in the design note. A broad research search exceeded its display budget and was followed by targeted reads; no operational claim relies on the truncated display.

This is a private offline prototype. No real LibreNMS PHP/API/poller/permission behavior, device restart/reset/restore, live Wazuh interoperability, durable infrastructure ingestion, source authentication, signed custody, complete coverage, production detection accuracy or VM deployment is established. Python 3.11, Windows, clean-OS installation, dependency resolution, source distributions, reproducible/signed builds, hostile-parent races, network filesystems and power-loss durability remain unverified. Audit hooks are instrumentation rather than OS isolation. Secret-key checks cannot prove arbitrary free text is secret-free or a synthetic assertion truthful. The unchanged example detector retains its documented false positive and missed case.

The next documented offline provenance gap has been advanced through a [compatibility design](../research/PARSER-BUILD-PROVENANCE-2026-12-13.md). Its ten P01–P10 cases remain **planned and unexecuted**; no new provenance runtime or schema is implemented. Current build/fixture hashes are development validation evidence, not retroactive attribution of historical ingestion. The exact next task and prompt are saved in [NEXT-STEPS.md](../NEXT-STEPS.md).

## Remote checkpoint verification

Completed validation checkpoint: [`3a5f06ff3155abaf15c2d6860d78ef01bd7880ff`](https://github.com/gregvaneyk/Priory-Sentinel/commit/3a5f06ff3155abaf15c2d6860d78ef01bd7880ff), tree `89f4a8b5d5fbfc676bbdf9100d306f36f591aa25`. The remote branch/commit/full tree, private visibility and exact continuation file were read back. All **254 file blobs and modes** match both the index and actual working files; main/origin-main agree and the working tree is clean. All frozen source/fixture/harness fingerprints match their executed records. The [per-file receipt](../validation/remote-checkpoint-0.0.9-2026-12-13.json) is saved in a subsequent documentation-only follow-up, which is separately verified before handoff. No runtime, metadata, README, test or executable fixture changed for this receipt.
