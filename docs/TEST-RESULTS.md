# Test results — 0.0.10 optional execution provenance

## Latest executed validation

Session date: **13 December 2026**, Africa/Johannesburg. Runtime: **Python
3.12.16, SQLite 3.53.1, Linux x86_64**. All runtime evidence was synthetic and
local. No production system, live collector, hosted CI, public release or paid
resource was used.

| Check | Observed result |
| --- | --- |
| Unchanged 0.0.9 baseline | **635 tests passed in 28.494 seconds**; project check passed; clean starting tree |
| Frozen integrated 0.0.10 suite | **692 tests passed in 34.762 seconds**, zero failures/errors/skips |
| Positive scenario suite | **16 tests passed in 0.180 seconds**, first execution |
| Corrected independent adversarial suite | **41 tests passed in 6.154 seconds**, zero failures/errors/skips |
| Installed 0.0.10 wheel | **90 gates passed through 104 commands**, retaining all 77 prior gates/82 command labels |
| Pinned historical compatibility | **4 pinned-reference and 28 current checks passed**, first execution |
| Large actual validator/reassessment | **64,763,485 raw bytes / 61,116,553 canonical bytes**, all 4,000 observations and history retained |
| Existing behavioral modules | All **21** byte-identical to starting 0.0.9 |
| Frozen integrated inputs | All **89** runtime/test/metadata/README/harness/fixture inputs unchanged during execution |

The 57 new methods (16 scenarios plus 41 adversarial) are included in 692.
The integrated unittest subprocess took **34.889905034 seconds** wall time;
unittest reported 34.762 seconds. Project checks took **0.057024617 seconds**.
Baseline subprocess wall time was **28.625856650 seconds**, with project checks
**0.092464317 seconds**. The large actual reassessment took **3.619754 seconds**.
These are local development observations, not monitoring throughput, production
sizing or upstream detection-quality measurements.

Starting private head:
[`b11caf93e39337e87c26bbb655063c04e9e03592`](https://github.com/gregvaneyk/Priory-Sentinel/commit/b11caf93e39337e87c26bbb655063c04e9e03592).
The current instruction/progress/continuation/test/design/recording files were
fetched at that exact head and matched local blobs. Implementation, fixtures,
first failures and integrated/package/historical records were saved as
[`7ab331cea765c92c2e6d4782fc4e1af1dede2773`](https://github.com/gregvaneyk/Priory-Sentinel/commit/7ab331cea765c92c2e6d4782fc4e1af1dede2773),
tree `1ff183c1f73409a6bb8043c0b2b617cd4e7df752`. The complete remote tree's **289
blobs** matched the staged snapshot after a non-forced expected-head update.
The separate next-design checkpoint
[`dfe034e3c2ae7e2aac6ebf4bc38b0543c72bb270`](https://github.com/gregvaneyk/Priory-Sentinel/commit/dfe034e3c2ae7e2aac6ebf4bc38b0543c72bb270),
tree `cde967e15cdb76ebe4ed14cf4a94f1e34ac9f7c0`, was read back with **291 blobs**
matching. Later checkpoints retain final handoff and remote verification notes.
Use the latest main head as authority.

The completed validation/handoff checkpoint
`da909b083487df1e1d9a0a114c60ffed7a8adebd` passed the complete private remote
readback: all **297 files** matched index and actual working bytes/modes, local
refs and a clean tree agreed, all 100 frozen files matched, and NEXT-STEPS plus
its prompt matched exactly. The [receipt](validation/remote-checkpoint-0.0.10-2026-12-13.json)
is added in the following documentation-only checkpoint; that following head
is independently rechecked before final handoff.

## Reproduce and inspect

Run from the repository root with Python 3.11+; only the available 3.12.16 runtime
was exercised here. Validation output paths must be new, with existing parent
directories where required by their harnesses.

```bash
python3 scripts/check_project.py
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests -p test_execution_provenance_scenarios.py -v
python3 -m unittest discover -s tests -p test_execution_provenance_adversarial.py -v
python3 scripts/check_assessment_bounds.py --validate-provenance
python3 -m sentinel provenance inspect --assessment fixtures/execution-provenance/complete.assessment.json --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel provenance inspect --assessment fixtures/execution-provenance/attempts.assessment.json --manifest fixtures/librenms/attempts/manifest.json --artifacts fixtures/librenms/attempts --descriptor fixtures/execution-provenance/attempts.unknown.json --reassess
python3 scripts/validate_package.py --output local-data/package-NEW.json --date 2026-12-13
python3 scripts/check_historical_compatibility.py --output local-data/historical-NEW.json --date 2026-12-13
```

The package harness uses existing local build tools, installs into a new isolated
virtual environment outside the checkout, and performs no dependency download.
The historical harness requires pinned 0.0.5 commit
`fac2928ed9e4c1b55daa936e586a3c856124a48d` already in local Git and does not fetch
it. Existing migration-prefix timing experiments were not repeated: their
algorithm is unchanged and unit/package/historical preservation gates cover the
relevant correctness boundaries. Old timings keep their original labels.

Exact records:

- [Baseline commands, complete output and before/after hashes](validation/execution-provenance-baseline-0.0.9-2026-12-13.json).
- [Integrated command record and 89 input fingerprints](validation/test-summary-execution-provenance-0.0.10-2026-12-13.json), [complete unittest output](validation/unittest-execution-provenance-0.0.10-2026-12-13.txt) and [project checks](validation/project-execution-provenance-0.0.10-2026-12-13.txt).
- [Positive scenario method](validation/EXECUTION-PROVENANCE-SCENARIOS-2026-12-13.md) and [first execution](validation/EXECUTION-PROVENANCE-SCENARIOS-2026-12-13.json). Its focused fingerprints were observed after that first run, not presented as automatic runtime attestation; the integrated run independently freezes all relevant inputs.
- [Independent adversarial review](validation/EXECUTION-PROVENANCE-ADVERSARIAL-2026-12-13.md), [first 39-method execution](validation/execution-provenance-adversarial-first-2026-12-13.json), [malformed-input reproduction](validation/execution-provenance-malformed-first-2026-12-13.json) and [corrected 41-method execution](validation/execution-provenance-adversarial-corrected-2026-12-13.json).
- [Bounds method and limitations](validation/ASSESSMENT-BOUNDS-2026-12-13.md) with [exact sizes, hashes, refusals and actual large reassessment](validation/ASSESSMENT-BOUNDS-2026-12-13.json).
- [Installed-package method/results](validation/PACKAGE-EXECUTION-PROVENANCE-0.0.10-2026-12-13.md) and [complete 90-gate/104-command record](validation/package-execution-provenance-0.0.10-2026-12-13.json).
- [Historical method/results](validation/HISTORICAL-COMPATIBILITY-0.0.10-2026-12-13.md) and [exact historical record](validation/historical-compatibility-0.0.10-2026-12-13.json).

The [final source/evidence audit](validation/final-source-audit-0.0.10-2026-12-13.json)
passes **246 assertions**, ties **100 distinct current files** to 14 evidence
records, and retains one exact guide-opening status edit separately from tested
runtime/schema bytes. Its [corrected execution](validation/final-source-audit-driver-0.0.10-2026-12-13.json)
exited 0 with empty stderr in 0.092657002 seconds. It verifies all integrated,
package, historical, scenario, corrected adversarial, bounds and design inputs;
21 original behavioral modules and the original LibreNMS fixtures/draft remain
exact. First failed records retain their original fingerprints. This audit is
source/evidence consistency, not another runtime test or execution attestation.
Final documentation, prompt and remote-checkpoint verification are recorded
separately.

The earlier [0.0.9 report](archive/TEST-RESULTS-0.0.9.md) retains its original
results, with relative links adjusted for its archive location. Earlier drafts,
failed experiments, package records and source pins retain their original
scope. The original [provenance proposal](research/PARSER-BUILD-PROVENANCE-2026-12-13.md)
has a supersession notice; its then-unexecuted table is preserved rather than
retroactively relabelled as an execution record.

## Implemented behavior and P01-P10 coverage

The [strict optional format](EXECUTION-PROVENANCE.md) is separate from existing
LibreNMS assessments, authentication ledgers, receipts, identities and fixed
bridge inventories. Its standalone inspector supports exactly one explicit
synthetic LibreNMS assessment. The ten [static fixture artifacts](../fixtures/execution-provenance/README.md)
cover P01-P03 and positive P05 examples; the remaining cases are executable
adversarial/preservation tests, not claimed as static fixtures.

| Case | Executed behavior |
| --- | --- |
| P01 | Omitted descriptor and exact unknown-build shape preserve unknown attribution and original identities; old supported data requires no new metadata |
| P02 | Two fictional complete declared module inventories produce different canonical inventory digests while the entire assessment and its IDs remain unchanged |
| P03 | Exact manifest/body/assessment binding for complete, history and attempts fixtures; all-failed valid subjects retain their full recording, receipt, replay, retry and lifecycle/configuration context |
| P04 | Contradictory raw references, unsupported embedded verified claims, dropped entries and malformed structures refuse safely; coherently changed projection values remain unverified in binding-only mode and fail reassessment |
| P05 | Pretty and compact forms retain distinct raw hashes but equal canonical results; Boolean/integer/float aliases cannot bypass type-sensitive canonical comparison |
| P06 | Descriptive observation times and current inspection cannot fill unknown earlier ingestion; an old synthetic rejected padded-timestamp receipt remains exact while a later current attempt may accept its batch |
| P07 | Explicit 23/25-module profiles require exact sorted unique safe paths; missing/extra/reordered/duplicate inventories, unsupported origins and changed supplied files refuse; no named code executes |
| P08 | Exact descriptor/raw-assessment/module/distribution limits and overflow, independent canonical limit, symlinks, unsafe metadata, no secret echo, no input mutation and no overwrite |
| P09 | Original schema-1 bytes and zero-attempt registration, copied migration archive/prefix, later registration/first commit, historical SQL rows, restored snapshots and byte-identical bridge bundles remain intact |
| P10 | Ledger/bridge/multiple subjects, false source/origin/attestation/ingestion claims, contradictory real-data declarations, complete coverage and incident actions refuse |

Default inspection reports `assessment_semantics: not_reassessed`. Its exact
hash matches and bounded structural accounting do not establish that projected
values or accepted/rejected outcomes are correct. `--reassess` invokes the
unchanged current LibreNMS API with the original bytes and compares the complete
canonical result, using both byte length and SHA-256. It does not compare Python
dictionaries, which would alias some Boolean/integer/float values. Raw hashes
remain separately labelled and preserve original formatting.

A supplied inventory is `declared_only`, or `supplied_files_match` if explicitly
provided bytes also match. Both retain producer status `declared`. No automatic
file scan identifies a build, and no descriptor-selected module is imported or
executed. Current verifier build and historical ingestion build remain unknown.
Source authentication, synthetic-origin verification, execution attestation,
historical ingestion attribution and ledger reverification remain false.
Unknown coverage and empty incident actions stay mandatory.

## Assessment bounds experiment

The four large synthetic cases use all 4,000 observations and maximum recording
context: 64 attempt entries, 16 configurations, 32 lifecycle operations, four
exact 1-MiB bodies and a 64-KiB manifest. Astral Unicode strings at accepted
field limits expand under ASCII JSON escaping and repeat in projections.
Failure, rejected-query, retry and replay histories are retained in the largest
case. Four deliberate input-capacity overflow probes also refuse as expected.

| Representation of the largest measured case | Bytes |
| --- | ---: |
| Compact UTF-8 | 28,308,313 |
| Canonical ASCII | 61,116,553 |
| Standard pretty ASCII, including newline | 64,763,485 |

The new inspector's **raw assessment and canonical-result limits are each
134,217,728 bytes (128 MiB)**. The largest measured pretty artifact is 69,454,243
bytes below that cap. The actual validator processed it with unpatched limits
and complete current reassessment. These are large supported stress samples,
not a proof of every valid serializer's maximum or a process-RSS guarantee.
Arbitrary whitespace may exceed the cap; overflow refuses without truncation.

The independent suite admits actual raw assessment whitespace padding to exactly
128 MiB and refuses one extra byte. Its separate canonical-expansion boundary
probe deliberately lowers the canonical limit around a small object; this is
labelled honestly, not counted as a 128-MiB canonical artifact. Hashing counts
canonical output incrementally. The old replay/ledger decoder limits are
unchanged. Module tests exercise exact actual 1-MiB individual and 4-MiB aggregate
caps, while the 64-MiB distribution limit applies to a declaration only: no wheel
named by a descriptor is opened or installed.

## First failures and corrections

The first 39-method independent run completed **38 passes and one harness error
in 6.116 seconds** (subprocess wall 6.266177660 seconds). The new preservation
assertion looked for `attempt.status`; the established journal format uses
`attempt.receipt.outcome`. Correcting that test did not alter any old ledger code
or data, and its original traceback is retained.

Independent source review and the implementation owner both identified a
separate genuine pure-API defect. A list or object supplied as receipt status
reached membership testing against a dictionary and raised `TypeError` instead
of `ProvenanceError`. The two-method targeted run reproduced **two failing
subcases in 0.142 seconds** (wall 0.263505482 seconds). An explicit actual-string
guard now produces the supported fixed error. The CLI already caught the old
TypeError through its generic failure handler. The corrected 41-method suite
passes all malformed-container and preservation cases; the original failed
record remains unchanged.

The first final-source audit also stopped on an audit-harness pathname error:
it compared the bounds record's script digest with the unrelated older
`scripts/benchmark_provenance.py`. The actual executed harness is
`scripts/check_assessment_bounds.py`; its 15,569 bytes match the recorded SHA-256
`91fc012b67dfd96d42b8aa6980c79d43d3a656aff40f730fa2df61921a45d2e8` exactly.
The [first audit failure and resolution](validation/final-source-audit-first-0.0.10-2026-12-13.json)
retain the wrong-path observation and corrected mapping. Its first elapsed time
was not instrumented and remains unknown. No runtime, test expectation or
execution fingerprint was changed to repair that audit mapping.

No unexpected failure occurred in the positive scenarios, bounds run, integrated
suite, package run or pinned historical run. Deliberate negative inputs and the
package's 34 expected exit-2 commands are passing refusal tests, not hidden
failures. Initial broad source-read displays exceeded their display budgets;
focused reads resolved those presentation limits without changing evidence.

## Installed and historical preservation evidence

The first installed run passed **90/90 gates across 104 commands**: 70 exit 0 and
34 expected exit 2. Outer wall time was **8.827250098 seconds**. It retains all
77 earlier gates and 82 earlier command labels. Existing build tools were
setuptools 84.2.1, wheel 0.48.0 and pip 26.2.2. The isolated runtime was outside
the checkout, with socket audit guards and no dependency download. This is
validation instrumentation, not an operating-system security boundary.

The local wheel contained **25 modules and four metadata files**, **119,663
bytes**, SHA-256:

```text
2d97b9dd76525debe063d1137337a9bbaf60805ad40995037253f2378b04426f
```

All **27 package build inputs, 11 capture fixtures and 13 LibreNMS files** remain
identical to their execution fingerprints. New installed checks preserve
complete/retry/lifecycle assessments, exact references and unknown states;
exercise supplied-code hashing without execution, formatting/type distinctions,
refusal/no-overwrite behavior, and unchanged authentication ledgers. Temporary
wheel, virtual environment and synthetic stores were removed; no distribution
was published and no reproducible/signed-build claim is made.

The unchanged pinned historical harness passes **four reference and 28 current
checks**; outer wall time **0.815403142 seconds**. Its 15 staged and 11 actually
loaded current modules match their exact execution hashes. It creates original
v2/schema-1/schema-2 stores using the actual pinned 0.0.5 runtime, then verifies
old documents, failure/retry histories, copy migration, backup/restore and eleven
supported timestamp identity/envelope oracle cases with current code. Legacy
padded spelling refusal and the collection profile's seventh-tick preservation
remain separate.

All **21 pre-existing behavioral modules** match the starting 0.0.9 head byte for
byte, including both LibreNMS modules, old ledger/migration-prefix code, legacy
profiles and bridge publication/verification. Only version metadata and CLI
routing changed among old modules; the two provenance modules are additions.
The P09 test separately verifies exact retained-prefix relationships, original
zero-attempt sources, later registrations, a rejected prefix receipt versus a
first later commit, SQL rows and restored/bundled bytes. None of these makes a
ledger a supported subject for the new inspector.

## Next offline task advanced and remaining limits

The separate [same-process source-file observation design](research/SAME-PROCESS-BUILD-OBSERVATION-2026-12-13.md)
advances the next documented task. It proposes a new explicit wrapper/result
around one current assessment, with before/after file and loaded-module evidence,
completed/failed/not-started outcomes and retained instability. It includes
reviewed official Python documentation, six local source fingerprints and twelve
**unexecuted O01-O12 cases**. Its [15 static checks](validation/same-process-observation-design-check-2026-12-13.json)
pass; those checks are not recorder execution. No automatic same-process build
capture, new execution-observation schema or failure recorder was implemented.

Durable ingestion attribution, ledger/bridge subjects, transactional publication,
crash recovery, runtime attestation, authenticated custody, source completeness,
real collectors, live upstream interoperability and a deployable appliance remain
outside this increment. Coherent replacement of evidence and hashes can pass
local consistency. A source-file hash does not prove executed code. The inspector handles one
descriptor at a time and has no cross-invocation registry: an execution ID is a
declared label, not a global uniqueness or custody proof. The optional writer can leave an incomplete new file after an I/O failure; outer parent
directories must be trusted/stable. Strict metadata keys are not a free-text
secret detector.

Python 3.11, Windows, clean-OS installation, network filesystems, hostile parent
races, power-loss behavior and independent performance/detection comparison
remain unvalidated. Browser visual rendering remains pending. Original licence,
public name, operational capacity/retention and pilot approval remain owner
decisions. No owner action is needed for the next offline development session.
