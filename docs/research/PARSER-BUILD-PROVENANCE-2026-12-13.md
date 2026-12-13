# Parser-build provenance — compatibility design, 13 December 2026

**Historical design status:** The separate descriptor/local validator proposed
here is implemented in 0.0.10; see [the frozen format](../EXECUTION-PROVENANCE.md),
[executed validation](../TEST-RESULTS.md) and [next observation design](SAME-PROCESS-BUILD-OBSERVATION-2026-12-13.md).
The original proposal and its then-unexecuted P01–P10 table below are retained
as written. They are not the current execution record.

## Status and decision

**Design only.** No provenance schema, validator, recorder, migration, runtime
constant or new command is implemented by this document. The fixture cases
below are planned and unexecuted. This review advances the independent
parser-build provenance gap identified in the prior continuation notes and
[timestamp compatibility decision](../TIMESTAMP-COMPATIBILITY.md).

The recommended approach is a **separate, optional, strictly versioned execution
provenance artifact**. It should identify an explicitly described execution stage
and the code-file/build evidence available for that execution. It must not become
an input to existing event, batch, configuration, observation or evaluation
identities. Old receipts remain unchanged, and an unknown historical parser build
remains unknown. A later inspection can record the inspector's build without
claiming that build originally parsed the historical input.

Start with a small offline format/validator and synthetic LibreNMS assessment
binding experiment. Preserve the current local assessment schema and old ledger
formats. Durable ingestion-time attribution, transactional database integration
and runtime attestation require later, separately reviewed work.

## Evidence inspected and exact source pins

This was a local source/contract review. No upstream service, production system,
network collector, installation or paid resource was used. The pinned baseline
is private repository commit
`af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da` (0.0.8). Each tracked source below was
read from that Git commit; its working bytes also matched during review.

| Baseline file | Git blob SHA | Relevant contract |
| --- | --- | --- |
| [adapters.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/adapters.py) | `b731cca094e00bf8c33538c26c5ed828184fb117` | Legacy adapter version participates in batch identity |
| [collection.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/collection.py) | `7ea0fde9e2ba02a11ae3a8fd27753127f14c996d` | Collection identity, exact batch summary shape and per-attempt parse accounting |
| [envelope.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/envelope.py) | `786a3f0536502aa94da3a8bac087f1a565fbd42b` | Original-observation identity and envelope schema |
| [replay.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/replay.py) | `7ce50995c362300c858d33d42d34d700d17bb988` | Detector contract and strict JSON decoding |
| [health.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/health.py) | `6453b574bd507446205e7ad0dff211f8da65cd81` | Exact receipt shape and failure/retry accounting |
| [evidence.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/evidence.py) | `1acd519845c8403641e01e9a0124dddcf18e0a45` | Separate legacy store and batch consistency checks |
| [journal.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/journal.py) | `4934b807d30ea7713bbf13be5a129c61cd88b95e` | State/evaluation hashes, exact attempts and same-transaction prefix verification |
| [journal_v1.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/journal_v1.py) | `34e616bdcb22dd255a3d473643b2d97d7cf24078` | Frozen collection schema-1 interpretation |
| [migration.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/migration.py) | `ca5270423707ee6b8dd3548c20e78f96499b79d6` | Explicit copy migration and exact old-row preservation |
| [lifecycle.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/lifecycle.py) | `20c18bac7e9bbaa6e706d0428b10f1c743542364` | Explicit configuration/lifecycle sequence context |
| [bridge.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/bridge.py) | `4b5ce82de974b1ee5457e2a6dc6dac34e3ad798c` | Verified snapshot input and first actual committing attempt |
| [bridge_contract.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/bridge_contract.py) | `72cdd7fe8947acc3f7270fe042a6913a240c8727` | Strict existing bridge sidecar schema |
| [bundle_verify.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/sentinel/bundle_verify.py) | `fdd69df71c09ebd774de044221332caaa2175236` | Fixed bundle inventory and internal consistency boundary |
| [TIMESTAMP-COMPATIBILITY.md](https://github.com/gregvaneyk/Priory-Sentinel/blob/af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da/docs/TIMESTAMP-COMPATIBILITY.md) | `0f43cbeac864ebf8561eac4853ee97d753b5c786` | Explicit reason parser acceptance changed without rekeying existing data |

The new LibreNMS files were first inspected in the working candidate and then
read again from implementation checkpoint
`39f2c921eff196e90e2e156e8c871b96ce93c978`, tree
`2e91b1c18793d29a535f771df8d9fb69e3ee987b`. Their exact bytes matched the initial
review. They are pinned to that new immutable checkpoint, never attributed to
the earlier 0.0.8 commit. The source pins are content evidence; the main test
report retains runtime validation separately. Later documentation-only status
updates do not change the earlier guide pin or the frozen runtime bytes.

| Implementation file | Git blob SHA | SHA-256 of reviewed bytes |
| --- | --- | --- |
| [sentinel/librenms.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/39f2c921eff196e90e2e156e8c871b96ce93c978/sentinel/librenms.py) | `a7b7fb86940e77b8ab41dcd3acf1b8a1f99accb4` | `60d4bab379eadb94eee90018fa849a9dc3af5c7eb9d4f33ed588e4675f2327d6` |
| [sentinel/librenms_cli.py](https://github.com/gregvaneyk/Priory-Sentinel/blob/39f2c921eff196e90e2e156e8c871b96ce93c978/sentinel/librenms_cli.py) | `f315e86792ccfb5340c15d52016700750002226b` | `468dc0383beeddc71afedd07e16f6b67bee622510b01da7af9c85a70024435af` |
| [LIBRENMS-RECORDINGS.md](https://github.com/gregvaneyk/Priory-Sentinel/blob/39f2c921eff196e90e2e156e8c871b96ce93c978/docs/LIBRENMS-RECORDINGS.md) | `ffc1b515442f0b4b3b2693eaf0f50edf071a6c72` | `9dc368e75df1a899378e7bea39b2beb31bc317b062af2987c0fde55969fc505b` |

These pins support the facts below. They do not validate a deployed parser,
reproducible build, signature, source authenticity or runtime behavior by
themselves. New experimental results belong in their own execution records.

## Why the existing version fields cannot serve as build provenance

The source separates several meanings that a new design must retain:

| Existing value | What it participates in | Why a new build digest must stay separate |
| --- | --- | --- |
| Legacy `ADAPTER_VERSION = 0.1.0` | Legacy batch ID over input SHA-256, configuration fingerprint and adapter version; stored batch verification checks it | Replacing it with a distribution/build version changes old batch identities or rejects their stored contracts |
| `COLLECTION_VERSION = 0.1.0` | Collection batch ID and exact batch-summary validation | A parser build hash here would change retry/deduplication behavior and old summary verification |
| `RULE_VERSION = 0.0.3` and `PROJECTION_VERSION = origin-v1` | Evaluation ID over scope, canonical event/finding sets and those contract identifiers | A packaging change must not look like a new detection interpretation |
| Database/envelope schema versions | Strict persisted object shapes, migration and verifier selection | An optional implementation observation does not justify silently inserting fields into those exact schemas |
| Source configuration version/fingerprint | Historical policy, origin mapping, generation and receipt context | Code revision is independent of an operator's source configuration; attaching it here fabricates a policy change |
| Package `__version__` / wheel fingerprint | Distribution and development build evidence | A label or artifact digest does not by itself prove which code processed a particular old input |

For example, the recorded 0.0.6 decision widened only the collection Wazuh source
timestamp spelling to equivalent eight/nine-digit zero padding. It preserved
already accepted identities and the seventh tick, kept the legacy adapter's
profile, and intentionally retained the existing identity-affecting constants.
An old rejected file can later be accepted under a new attempt while retaining
the same input/configuration-derived batch ID. Its earlier rejection remains
historical evidence. Current code, a present package version, or a receipt's
timestamp cannot identify the parser build that created that older rejection.
The pinned timestamp decision states that the existing receipt has no separate
parser-build fingerprint.

The existing journal also hashes exact attempt/configuration/lifecycle documents
and the retained schema-1 prefix. Inserting even an informational field into an
old receipt would alter that evidence. Copy migration preserves those old string
documents and archived state; it must not backfill a guessed build field.

## Four independent questions

Use separate fields and verdicts for these questions:

1. **Interpretation contract:** Which adapter, time profile, observation schema,
   projection and rule contracts were declared? These decide supported meaning
   and compatibility. A build label is not a substitute for those contracts.
2. **Implementation observation:** Which Sentinel files or package artifact were
   observed, and by which method? A sorted inventory can distinguish two local
   code snapshots without changing the event or batch identity.
3. **Execution attribution:** Was that observation made for this execution stage,
   or merely asserted later? Verification under today's build is a new execution,
   not evidence that today's build created every historical receipt.
4. **Source authenticity and completeness:** Did the upstream source actually
   produce all the supplied data? Neither a code inventory, a wheel digest nor a
   self-consistent provenance document establishes this. Coverage and source
   authentication stay at their existing unknown/false values.

An installed-package test can establish that a specific local wheel was built,
installed and exercised with recorded source/test fingerprints. It does not
retroactively attribute arbitrary ledger history to that wheel. The current
package validation records are development evidence with their original scope;
they must not be automatically imported as historical runtime metadata.

## Proposed separate artifact

The names in this section are **proposals, not an accepted schema**. Freeze an
exact versioned schema with executable fixtures before exposing a command.

Proposed top-level name: `sentinel.execution-provenance`, schema version 1.
Keep it outside existing assessment/receipt/configuration objects and outside
the current fixed bridge bundle inventory. A future new bundle contract can
explicitly inventory it; dropping an extra file beside an old completion marker
does not make that file part of the old verified bundle.

Recommended conceptual sections:

| Section | Proposed content and required distinction |
| --- | --- |
| `observation` | A bounded execution ID, execution stage, observation kind (`execution_observation` or `retrospective_assertion`), and explicit observer identity. Time is descriptive; it never selects attempt/generation boundaries. |
| `contract` | Exact existing interpretation/profile identifiers, copied from the chosen contract. They are not replaced by build hashes or auto-inferred from the package version. |
| `build` | Status `unknown` or `declared`; an explicitly versioned module-file inventory, optional distribution artifact reference and bounded interpreter/platform facts. Unknown contains no fabricated hash. |
| `subject` | A typed binding to the evidence actually examined in this execution stage. It includes exact byte hashes or verified logical context, with the hash kind labelled. |
| `assurance` | Independent explicit fields for internal consistency, source authentication, execution attestation and whether a ledger was actually reopened/reverified. These cannot all collapse to one `verified` flag. |

The first implementation should validate **one LibreNMS assessment subject** at a
time. Ledger and bridge subject types remain unsupported until their appropriate
verification/publication integration is designed. A typed unsupported subject
must be refused rather than treated as generic trusted JSON.

### Build descriptor

Prefer a versioned inventory of the complete shipped Sentinel Python module set
over a hand-selected parser file. The current entry points call shared helpers;
omitting those dependencies could make different implementations appear equal.
The proposed `sentinel-python-module-files-v1` inventory contains sorted,
unique package-relative paths, byte counts and SHA-256 values. A separate
canonical descriptor digest identifies the inventory. Require exact keys and
types, strict duplicate rejection, known canonicalization, and explicit bounds.
Never import or execute a module named by an untrusted descriptor.

Package version, Git revision, Git dirty state, wheel digest and module inventory
answer different questions. Keep them separately labelled and nullable where
unavailable. A declared commit does not prove local files match it. A wheel's
whole-file digest can differ while its selected module bytes match, and matching
module bytes do not establish equivalent interpreter or OS behavior. Do not
claim bit-reproducible packaging or authenticated distribution from these fields.

A future capture implementation may observe loaded modules' backing files
before and after an operation, recording the exact method and whether those
files stayed stable. This is still an **on-disk file observation**. A source-file
hash alone does not attest Python's executed code objects, bytecode cache,
runtime monkey-patching, native libraries or an owner who controls the process.
Do not label that observation `executed_code_verified: true`. Unsupported module
origins, changed files or missing required inventory entries must produce an
explicit unknown/refusal result according to the selected profile; do not hash
a different checkout and silently substitute it.

The initial validator consumes explicitly supplied descriptors. Automatic
in-process collection of a descriptor is a later implementation gate, not a
permission to claim historical execution from a directory scan today.

### LibreNMS subject binding

The new local assessment applies one Sentinel parser execution to an ordered
recording of upstream request attempts. Those attempts' capture times are not
the time this assessment parser ran. Any new provenance record therefore binds
the **assessment execution**, not the asserted historical execution of each
HTTP request or the installed upstream LibreNMS build.

A first subject should retain:

- Exact assessment artifact byte length/SHA-256, explicitly labelled as bytes.
- Original recording-manifest byte length/SHA-256 and the exact declared body
  inventory. Do not replace the manifest's original byte hash with a canonical
  JSON digest.
- Scope/source, the unchanged assessment schema/profile identifiers, and the
  complete input-entry accounting. Existing observations, configuration hashes,
  lifecycle barriers, original attempt documents and retry/replay semantics stay
  inside the unchanged assessment.
- An explicitly false historical-ingestion attribution claim. Current
  reassessment must not turn old upstream attempts into newly captured requests
  or label a supplied file as synthetic.

A supplied assessment JSON is only an artifact. For a stronger optional
consistency mode, accept the original manifest and declared bounded bodies,
run the existing public LibreNMS assessment API, and compare its canonical
result with the supplied assessment after strict JSON parsing. Canonical
comparison must distinguish JSON booleans/integers/floats. Preserve the separate
raw-byte hash even when differently formatted JSON has equal semantic content.
Record this as **reassessment under the current verifier**, with its own build
observation. Equality cannot authenticate the claimed original producer build.

Use explicit assertion states such as `declared_artifact_digest_matches` and
`subject_reassessed` instead of trusting an embedded `verified: true` field.
Reassessment must retain failed/rejected attempts and replay entries, unknown
missing coverage and no incident actions. An all-failed but structurally valid
recording still has meaningful accounting. Fatal original input with no
assessment artifact needs a separate future failure-execution subject; the first
assessment-only schema must not invent a successful output for it.

### Future ledger/bridge binding

This is a compatibility requirement for later work, not part of the first
validator implementation:

- For historical ledger inspection, bind an actual verified logical snapshot,
  scope, exact attempt sequence/document digest, historical configuration and
  lifecycle context. Obtain all related values from the same consistent
  snapshot. A main-file SHA alone misses committed WAL content and cannot replace
  the existing logical state/evaluation fingerprints.
- Keep original-ingestion build status unknown when it was not recorded.
  `inspected_by_build X` is an observation about the inspection. A human-provided
  `original_build X` remains a retrospective assertion even if X passed the
  project's development tests.
- For new ingestion, the parser execution happens before a journal attempt is
  committed. A later design must account explicitly for parse failure, rejected
  records, successful retries, a crash before commit and sidecar publication
  failure. A filesystem sidecar is not transactionally committed merely because
  the SQLite write succeeded. Do not claim atomic cross-store attribution.
- Bind successful evidence to the first attempt that actually committed the
  batch. A rejected receipt with the same batch ID is not that first commit.
  Record each failed/rejected/retry execution independently; never merge their
  build observations into a batch-level last-writer field.
- Preserve original schema-1 sources with zero attempts and their unknown
  ingestion metadata. A later source registration, retirement, reactivation or
  explicit generation change does not rewrite earlier provenance.
- Existing bridge sidecars and completion inventories remain byte-compatible.
  Converter-build observations refer to conversion, not original collection.
  The current verifier's `ledger_reverified: false` remains correct when only a
  saved bundle is inspected. No arbitrary exported JSON may stand in for a
  verified database.

## Compatibility and unknown-state policy

| Input situation | Required interpretation |
| --- | --- |
| Historical ledger/assessment with no build record | Existing data remains valid under its supported contract; original parser build is `unknown`, not the currently installed version |
| Optional record with explicit unknown build | Validate its structural context; retain unknown without zero hashes or a guessed fallback |
| Explicitly requested optional record is malformed, contradictory or oversized | Refuse that provenance validation; do not silently downgrade a claimed known build to an apparently successful unknown result |
| Build descriptor changes but input/configuration/interpretation is unchanged | Execution provenance can differ while original data identities remain unchanged |
| Acceptance behavior widens under a compatible source profile | Retain earlier rejection and new attempt separately; do not reparse or rewrite historical documents to align outcomes |
| Semantics change for already accepted data | Require a separate compatibility/contract decision and preservation fixtures; a new build fingerprint alone does not authorize reinterpretation |
| Same subject ID with different bytes/context | Explicit conflict; no overwriting or “latest” attribution |
| Restored/copied ledger or shared bridge bundle | Preserve logical evidence and attribution status; no build or generation inference from paths, clocks, backup dates or reinstallation |

Optional means that old supported data can exist without this new artifact. It
does not mean contradictory provided metadata can be ignored while reporting it
as validated. A strict consumer can require provenance explicitly in a future
profile; that must be a selected policy, not a retroactive failure of every
historical ledger.

No in-place or automatic migration is proposed. If durable per-attempt metadata
later requires a database table or exact document-shape change, select a new
explicit format and copy-upgrade design, preserve all old canonical documents
and prefix checks, and specify old/new reader behavior before implementation.
Do not relax the frozen schema-1 verifier, change its state hash or append fields
to existing receipt/configuration objects merely to make provenance fit.

## Proposed first-increment bounds

These are design values to freeze with executable boundary tests, not implemented
limits: one 64-KiB provenance descriptor, one typed assessment subject, at most
64 unique module inventory entries, 1-MiB per optionally supplied module file
and 4-MiB aggregate module bytes. Existing LibreNMS manifest/body/item/attempt
bounds continue unchanged. Bound any assessment artifact and canonical result
explicitly before comparison; its maximum is not derivable from a 4-MiB raw-body
limit because observations repeat context and references. Measure a worst-case
supported assessment before choosing that separate bound. Reject overflow
without truncating bodies, receipts, context or inventory.

The descriptor should contain package-relative identifiers, not arbitrary
filesystem paths, command lines, environment dumps or credentials. File loading
needs trusted operator roots, regular-file/symlink checks, exact declared
inventories and safe fixed error codes. An inspector creates no files by default.
Any optional result output requires a new destination and must not overwrite
evidence. Multi-file publication and completion markers remain a separate gate;
the first pure validator does not claim publication atomicity.

## Concrete unexecuted fixture/design plan

All cases below are **planned, unexecuted**. The current LibreNMS tests and saved
package evidence do not count as tests of this proposed provenance format.

| Case | Synthetic input | Required outcome |
| --- | --- | --- |
| P01 | Existing assessment/legacy reference with no descriptor, then explicit unknown build | Preserve unknown; no guessed package version, changed original identities or data rewrite |
| P02 | Two declared module inventories under the same interpretation contract | Different build-descriptor IDs; unchanged baseline assessment observation/entity/configuration IDs |
| P03 | Exact byte binding to complete, history and failed/retry LibreNMS fixtures | All original manifest, receipt, raw-reference, lifecycle and first-success semantics retained; empty actions and unknown coverage |
| P04 | Arbitrary assessment with embedded “verified” claim or a changed digest | Refuse unsupported/contradictory evidence; supplied JSON never authenticates a producer or substitutes for real source verification |
| P05 | Equal semantic assessment with different whitespace, then Boolean/integer alias alteration | Distinct raw hashes remain distinct; optional canonical comparison distinguishes semantic aliases and preserves original raw references |
| P06 | Declared current verification build applied to an older rejected timestamp receipt | Describe verification only; original ingestion build/outcome stay unknown/unchanged, with no backfill into old documents |
| P07 | Missing/extra/reordered/duplicate module paths, changed module file or unsupported origin | Deterministic inventory handling and refusal/explicit unknown under the frozen profile; no hidden module execution |
| P08 | Exact descriptor/module/assessment bounds, unsafe paths, symlinks, credentials in forbidden fields | Safe refusal, no truncation, secret echo, file mutation or output overwrite |
| P09 | Synthetic old schema-1 copy migration, retained prefix and restored backup baseline | Existing verification and bridge bytes unchanged; no new metadata inserted into old SQL documents or fixed bundles |
| P10 | Unsupported ledger/bridge subject kinds and an attempted false source-authentication/ingestion-attestation claim | Refuse unsupported claims; keep first increment assessment-only and all authenticity guarantees explicit |

P01's legacy reference and P06/P09 are preservation checks against unchanged
existing APIs, not support for a new ledger-binding subject. Genuine live
ingestion attribution and crash/transaction tests remain a later plan.

## Recommended next bounded offline task

1. Freeze a minimal strict versioned **execution-provenance descriptor** for
   explicit declared/unknown build evidence and one LibreNMS assessment subject.
   Establish an independently bounded assessment artifact and a labelled
   canonicalization contract. Implement a pure validator/read-only local
   inspector; do not add it to existing output schemas or identities.
2. Create synthetic P01–P10 fixtures and exercise optional reassessment through
   the existing public LibreNMS API. Keep digest-only validation distinct from
   current-build reassessment, historical attribution and source authentication.
3. Run relevant new regressions and installed-package checks, plus exact old
   identity/document/bridge preservation checks. Record fingerprints and failed
   experiments. Only then design actual same-process build observation and
   failure-execution recording.
4. Defer durable ledger changes, cross-file publication, ingestion-time build
   attribution, signatures and runtime attestation to explicit later designs.

This ordering delivers a reviewable, bounded format without claiming that a
descriptor proves execution. It also gives any later capture implementation a
precise distinction between facts it observed and claims it cannot establish.

## Review limitations and static validation

No new runtime/provenance test, benchmark, installation or migration was executed
for this design. The source review used only local Git objects and working files.
The preceding LibreNMS fixture/test deliverables remained frozen and are separate
from this proposal. The first broad text search returned more output than its
display budget; targeted source reads were then used to inspect the relevant
functions. This was a display truncation, not a missing-source or execution
failure. No operational claim is inferred from truncated output.

A final static check validates this document's local links, exact pinned Git
blob identifiers, implementation hashes, P01–P10 planned-case inventory and
absence of trailing whitespace. It also rechecks the eighteen frozen scenario
file fingerprints. The exact command and observed result follow.


```bash
python - <<'CHECK'
from pathlib import Path
import hashlib
import re
import subprocess

root = Path.cwd()
path = root / 'docs/research/PARSER-BUILD-PROVENANCE-2026-12-13.md'
doc = path.read_text()
pattern = r'\| \[[^\]]+\]\(https://github.com/gregvaneyk/Priory-Sentinel/blob/([0-9a-f]{40})/([^)]*)\) \| `([0-9a-f]{40})`'
rows = re.findall(pattern, doc)
assert len(rows) == 17
for commit, source, expected_blob in rows:
    raw = subprocess.check_output(['git', 'show', commit + ':' + source])
    actual_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    assert actual_blob == expected_blob, source
    if source.startswith('sentinel/'):
        assert (root / source).read_bytes() == raw, source
implementation = '39f2c921eff196e90e2e156e8c871b96ce93c978'
for source in ['sentinel/librenms.py', 'sentinel/librenms_cli.py', 'docs/LIBRENMS-RECORDINGS.md']:
    raw = subprocess.check_output(['git', 'show', implementation + ':' + source])
    assert hashlib.sha256(raw).hexdigest() in doc
local = [target for target in re.findall(r'\]\(([^)]+)\)', doc)
         if not target.startswith(('https://', 'http://', '#'))]
assert all((path.parent / target.split('#')[0]).exists() for target in local)
assert re.findall(r'^\| (P[0-9]{2}) \|', doc, re.M) == [f'P{n:02}' for n in range(1, 11)]
assert '**planned, unexecuted**' in doc
fixtures = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', implementation,
                                    '--', 'fixtures/librenms'], text=True).splitlines()
frozen = [p for p in fixtures if p.endswith('.json') and not p.endswith('PLAN-DRAFT.json')]
frozen += ['tests/librenms_support.py', 'tests/test_librenms_scenarios.py',
           'fixtures/librenms/README.md', 'docs/validation/LIBRENMS-SCENARIOS-2026-12-13.md',
           'docs/validation/librenms-scenarios-first-2026-12-13.json']
assert len(frozen) == 18
for source in frozen:
    assert (root / source).read_bytes() == subprocess.check_output(
        ['git', 'show', implementation + ':' + source]), source
assert all(line == line.rstrip() for line in doc.splitlines())
print('PASS: 17 exact source/blob pins, 3 implementation SHA-256 values, local links, 10 unexecuted cases, 18 frozen scenario files and whitespace')
CHECK
```


The first static helper exited **1** after **0.061322 seconds** because it
unconditionally required the current working guide to equal its earlier pinned
implementation-checkpoint bytes:

```text
Traceback (most recent call last):
  File "<string>", line 16, in <module>
AssertionError: docs/LIBRENMS-RECORDINGS.md
```

During that check the root task had updated only the guide's opening status
paragraph with final integrated/package results. The pinned Git object and all
runtime bytes remained correct. The corrected command above verifies historical
document pins against their exact immutable Git objects, requires current-byte
equality for runtime source pins, and separately enforces all eighteen frozen
scenario files. This corrects a documentation-currentness assumption; no hash,
source pin, runtime behavior or test expectation was changed to hide a failure.


The corrected static command exited **0** after **0.103526 seconds** and printed:

```text
PASS: 17 exact source/blob pins, 3 implementation SHA-256 values, local links, 10 unexecuted cases, 18 frozen scenario files and whitespace
```

This is document/source-pin validation only. No P01–P10 implementation case was
executed, and no parser-build attribution was added to any runtime or historical
record. The standalone descriptor remains a proposal for the next offline task.
