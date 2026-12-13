# Same-process source-file observation and failed assessments

## Status and bounded next decision

**Design only; no recorder, new schema or command is implemented by this note.**
Reviewed on **13 December 2026** for the next bounded offline increment after
0.0.10. The existing [execution-provenance format](../EXECUTION-PROVENANCE.md)
continues to consume declarations. Its current-verifier build remains unknown,
including when supplied module bytes match or a supplied assessment reproduces.
Its historical-ingestion and execution-attestation claims remain false.

The proposed next task is an explicitly requested local wrapper around **one
call to the unchanged LibreNMS assessment API**. The wrapper would observe the
running process's supported Sentinel source-file locations before and after
that call and retain a separate execution-attempt artifact. A valid assessment
and a failed invocation need different outcomes. The wrapper must never invent
an assessment for an exception or convert all-failed source attempts into a
failed parser invocation.

This proposal covers synthetic local inputs, bounded source-file observation,
known failure accounting, strict artifact validation and preservation tests. It
does not authorize collection from a live service. Durable ingestion attribution,
ledger/bridge subjects, cross-file transactions, signatures, runtime attestation,
package installation and production deployment remain separate gates.

## Sources and inspected implementation

Primary Python documentation was read on 13 December 2026. The versioned 3.12
pages displayed **Python 3.12.16 documentation**; these documentation URLs are
mutable reference pages, not immutable release or binary attestations.

| Primary source | Fact used in this design |
| --- | --- |
| [Python 3.12 `sys.modules`](https://docs.python.org/3.12/library/sys.html#sys.modules) | The module registry is mutable. Python recommends copying it before iteration because imports or other threads can change its size. |
| [Python 3.12 import-system module cache](https://docs.python.org/3.12/reference/import.html#the-module-cache) | Removing a registry entry need not destroy a referenced module; a later import can produce a different module object. |
| [Python 3.12 `ModuleSpec`](https://docs.python.org/3.12/library/importlib.html#importlib.machinery.ModuleSpec) | `__spec__.origin` and `__file__` are separate attributes and can disagree. |
| [Python 3.12 importlib examples](https://docs.python.org/3.12/library/importlib.html#checking-if-a-module-can-be-imported) | `find_spec` can import a parent package; it is unsuitable for a promise that inspection never loads descriptor-selected code. |
| [Python 3.12 `LazyLoader`](https://docs.python.org/3.12/library/importlib.html#importlib.util.LazyLoader) | Attribute access can trigger deferred execution. A recorder cannot safely inspect arbitrary module-like objects through unrestricted getters. |
| [Python 3.12 `SourcelessFileLoader`](https://docs.python.org/3.12/library/importlib.html#importlib.machinery.SourcelessFileLoader) | Bytecode-only loading is supported by Python; a source-file observation profile must explicitly handle its absence of `.py` files. |

The decisions below are this project's conservative proposal, informed by those
facts. They are not promises made by Python or evidence that any recorder has
already passed them.

The local source review examined these exact bytes. The hashes identify this
review's inputs; they are not automatically attributed to a historical producer.
The two new modules were candidate working-tree files at review time. The other
four remain the existing implementations.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| [execution_provenance.py](../../sentinel/execution_provenance.py) | 29,295 | `e6e778db41d32030bdb53c5c57bff780900dc7bc140b4fc3e2fb291213ba2d32` |
| [execution_provenance_cli.py](../../sentinel/execution_provenance_cli.py) | 4,433 | `16150e91424e791078392c23ccb7f8e258f985e54d108a8444f408dcd0315fd3` |
| [librenms.py](../../sentinel/librenms.py) | 26,582 | `60d4bab379eadb94eee90018fa849a9dc3af5c7eb9d4f33ed588e4675f2327d6` |
| [librenms_cli.py](../../sentinel/librenms_cli.py) | 2,549 | `468dc0383beeddc71afedd07e16f6b67bee622510b01da7af9c85a70024435af` |
| [capture_cli.py](../../sentinel/capture_cli.py) | 4,853 | `4a445dc98b04822b467c6e3bde61e6841e436ba2821dc997321fef52a5348eca` |
| [report.py](../../sentinel/report.py) | 7,607 | `6f336fd869b682f63e18ade452ea097398b6c41800dc2e44db9b13769ee2443a` |

The existing pure assessor returns a complete assessment for a structurally
admitted recording, including unsuccessful request attempts. Fatal recording
errors raise a fixed-code `RecordingError`. The current CLI first admits local
files, then assesses them. Its exclusive output writer refuses existing files
but may leave an incomplete new file after an I/O failure. The future wrapper
must preserve each boundary rather than treating them as one successful write.

## Keep five kinds of evidence separate

| Evidence | Proposed meaning |
| --- | --- |
| Declared producer build | A supplied declaration accepted under the unchanged 0.0.10 format; never filled from today's module registry |
| Observed source-file inventories | The recorder measured supported on-disk `.py` bytes at two explicitly ordered points around this one invocation |
| Observed module-registry relationships | Supported existing module objects referred to the expected paths at those observation points; the same objects/origins remained present or an explicit change was detected |
| Invocation outcome | The wrapper called the fixed current assessment API and obtained a result or a bounded safe failure; pre-admission refusal means the operation did not start |
| Executed-code or historical attribution | Unknown/unattested; neither stable source files nor a registry snapshot proves executed code objects, imported bytecode, monkey-patching, native dependencies, earlier ingestion or upstream authenticity |

Observations at two endpoints do not prove continuous stability between them.
An owner of the process can manipulate its state and the output. A coherent
rewrite of records and hashes can still pass local consistency. Retain explicit
false values for source authentication, synthetic-origin verification, runtime
attestation, historical-ingestion attribution and ledger reverification.

## Format and compatibility recommendation

Use a **separate versioned execution-attempt artifact**, proposed name
`sentinel.execution-observation`, format 1. Freeze its exact keys and executable
fixtures before adding an API or CLI. This is not an accepted schema yet.
Do not overload the current descriptor's `retrospective_assertion` with a new
meaning, change its exact unknown/declared build shapes, or make a format-1
validator accept an unsupported observation kind.

Proposed conceptual sections are:

| Section | Required content |
| --- | --- |
| Explicit request | Bounded execution ID, observer method/profile, explicit synthetic-author declaration and selected inventory profile |
| Input admission | Complete declared manifest/body references, separately measured references where actually available, and explicit unavailable/mismatch/oversize states |
| Invocation | Fixed operation identifier, `not_started`/`completed`/`failed` outcome, bounded safe failure code, and ordered observation phases |
| Source-file observation | Separate before/after inventories and module-registry summaries; `stable_at_observation_points`, `changed` or `unavailable` state |
| Assessment binding | Exact serialized assessment and canonical-result references on completion; null when no assessment was produced |
| Limits and assurance | Fixed profile/canonicalization identifiers, false authenticity/attestation fields, unknown historical build and coverage |

Keep execution IDs outside existing observation/entity/configuration hashes,
attempt receipts, SQL documents and bridge file inventories. Distinct explicit
execution IDs may refer to the same input and unchanged assessment identities.
Repeated inspection does not rewrite earlier execution records. A consumer must
refuse conflicting reuse of an execution ID within the set it manages; the
first local wrapper must not claim a global uniqueness or custody service.

The existing descriptor and validator remain optional and unchanged. An older
assessment, ledger or restored bundle with no observed build stays supported
under its existing contract. Do not derive a missing build or generation from
package labels, file dates, request clocks, backup names or current code.

## Supported observation method

### 1. Admit the explicit operation before observing it

The future pure wrapper should accept exact bounded original manifest/body
bytes and an explicit observation request. The request authorizes only this
synthetic assessment operation. A caller must not supply a module name, callable,
import path, command or loader for the wrapper to execute. Bind the fixed public
`sentinel.librenms.assess_recording` operation in implementation code.

An outer request declaration can allow a fixture with deliberately malformed
manifest JSON to be tested without inventing the missing inner declaration.
It is still an author assertion, not proof that the bytes are fictional. If a
parseable manifest explicitly declares real data or contradicts the outer
synthetic declaration, refuse to publish a synthetic execution artifact for it.
Do not sanitize or relabel the input to make it fit.

CLI file-admission failures need their own `not_started` state. Do not pass an
oversized file to the assessor, read beyond limits merely to finish a digest,
or manufacture a whole-file hash from a prefix. An unreadable or over-limit
file has an unavailable complete byte reference. A measured filesystem size, if
retained, is separately labelled metadata rather than a complete raw-file hash.

### 2. Resolve supported origins from already loaded objects

Start from a copied, bounded current registry; do not use `find_spec`,
`import_module`, `reload`, loader `get_source`/`get_data`/`exec_module`, or
descriptor-selected imports to fill gaps. The selected inventory profile fixes
the allowed Sentinel file set in implementation code.

For a first implementation, support ordinary source-file modules only. Require
an actual standard module object, a supported ordinary module specification and
the expected source-file loader type before reading their dictionaries. Avoid
arbitrary getters, repr functions, proxies and module subclasses that could
execute code during inspection. A missing, null, lazy, custom or malformed
object is unavailable evidence, not permission to import it.

Check `__file__` and specification origin independently. Both must designate the
same expected regular `.py` leaf beneath the one actual running package root.
Reject disagreement, external origins, nested traversal, symlinked package roots
or leaves, zip/import-hook origins, frozen/built-in Sentinel modules, bytecode-only
modules and namespace packages under this first profile. Never substitute an
operator's other checkout because it is easier to hash. Original absolute paths
need not be published; emit the approved package-relative identifiers and safe
origin classifications.

Handle `python -m sentinel` explicitly: the entry point may be represented by
`__main__` with a Sentinel specification. That supported alias must be reviewed
and tested, not guessed from a filename. Unexpected Sentinel module names or
duplicate conflicting aliases cause unavailable/refused observation.

### 3. Distinguish shipped files from loaded modules

Observe the entire explicitly supported shipped `.py` inventory, including files
not loaded by this operation. Independently record which supported module objects
are present in the registry. An unloaded shipped file is source-file evidence
only. Do not import all modules to manufacture a complete loaded set and do not
label every inventoried file executed.

The 0.0.10 layouts remain fixed. If new recorder modules are added, freeze a new
explicit layout for that package; do not silently append paths to the old
0.0.9/0.0.10 profiles. Reject unknown inventory layouts rather than selecting one
from the package version. Standard-library/native/third-party dependencies stay
outside this narrow Sentinel source-file inventory and outside any completeness
or executed-code claim.

### 4. Bracket one invocation without retrying it to improve the evidence

Use explicit before/operation/after sequence boundaries. Read each approved file
with the existing bounded regular-file principles; additionally check for changes
during each individual read. Compare complete before/after byte references and
the supported module-object/origin relationships. Object identities may be
compared in process; do not publish memory addresses as provenance identifiers.

Preflight unsupported origins or missing required files should produce a safe
`not_started` refusal under the strict initial policy. If the operation has
already completed when a source/registry change or after-read failure is found,
retain its actual output and the explicit unstable/unavailable observation.
Do not turn the run into a stable build by re-reading until hashes happen to
match, dropping one inventory, automatically changing profiles, or re-running
the assessment. A later run is a new explicit invocation.

The proposed first method should conservatively flag additions, removals,
replacement objects or origin changes in the relevant Sentinel registry between
the two points. Stable source bytes do not detect every possible modification
of function objects inside an unchanged module; attestation remains false.
Concurrent registry changes and changes that revert between observations remain
limits, not claims of complete monitoring.

## Completion and failure semantics

| Situation | Required future outcome |
| --- | --- |
| Valid recording, including all-failed source requests | `completed`; preserve the complete unchanged assessment and its failures/replays/configuration/lifecycle context |
| Assessor raises an approved `RecordingError` | `failed`; retain its safe bounded code and exact admitted input references; assessment references are null |
| Local file/manifest/module admission fails before invocation | `not_started`; retain only evidence actually measured, explicitly mark unavailable context and do not invent receipts |
| Unexpected ordinary runtime exception | `failed` with a fixed generic code, no exception text, traceback, secrets or absolute paths in the artifact |
| Source/registry change detected after a completed or failed invocation | Preserve that outcome; separately mark the observation changed/unavailable with both bounded evidence sets where obtained |
| Serialization, output-size or publication failure | No complete artifact/success claim; never truncate an assessment, inventory, failure list or execution record to fit |
| Process kill, resource exhaustion or unrecoverable interruption | No guaranteed failure artifact; durable crash recording remains outside this increment |

A failed invocation is different from a rejected request receipt inside a valid
assessment. When no assessment exists, receipt outcomes and complete coverage
are unknown. Where a manifest is valid, bind its entire canonical document and
raw bytes, including all configurations, lifecycle operations, attempts and
replays. Where parsing fails, scope/source/generation/configuration context stays
unknown instead of being copied from a filename or current defaults.

Retain declared and measured body references separately when they disagree.
Include every declared body slot with its explicit admission outcome; do not
hide the missing or rejected entries. Original manifest/body artifacts stay
external and unchanged. The record must not include raw error payloads or a
partial assessment masquerading as a complete one.

Prefer a separate wrapper result containing the exact serialized assessment
bytes when one was produced, plus the observation artifact. Serialize once
under an explicit fixed profile before creating its raw reference. The existing
pure assessor's return value and old CLI behavior stay unchanged. Freeze this
new API and serialization profile with tests; the table above does not define
a callable API by itself.

## Proposed limits and publication boundary

Retain the current 64-entry module ceiling, one-MiB per module and four-MiB
aggregate source bytes per observation point, plus the unchanged LibreNMS input
and 128-MiB raw/canonical assessment limits. Measure the new record's worst
supported before/after inventories and failure context before freezing its cap;
**128 KiB is a candidate record bound, not an implemented guarantee**. Reject
overflow, including canonical Unicode expansion, without truncation.

Bound registry inspection separately. A candidate limit is 8,192 existing
registry entries before copying and 64 relevant Sentinel entries, with names
and classifications bounded before serialization. This is a proposed admission
limit, not a claim about every Python application's module count. An excessive
or changing registry is explicit unavailable/refused observation, not a reason
to silently select the first entries.

The default operation should create no files. Optional outputs, if added, must
use new destinations and report the existing incomplete-file-on-I/O-failure
limitation. Returning or writing an assessment and observation independently
does not give them a joint transaction. No new completion marker, durable queue,
SQLite table, crash-recovery protocol, signed custody or power-loss guarantee
belongs in this first implementation. A later publisher can explicitly design
those relationships without changing old fixed bridge inventories.

## Planned synthetic acceptance cases — all unexecuted

These are new recorder cases. Passing 0.0.10 descriptor or preservation tests
does not count as executing them.

| Case | Fixture and required observation |
| --- | --- |
| O01 | Ordinary installed package, one complete assessment: exact before/after source bytes, actual loaded subset, explicit false attestation and unchanged assessment identities |
| O02 | Same inputs with old/no declared producer: today's source-file observation never fills historical ingestion or claimed producer evidence; unloaded shipped modules stay unexecuted/unknown |
| O03 | Missing module/file, `__file__`/origin mismatch, unexpected Sentinel member or conflicting `__main__` alias: bounded preflight refusal, no assessor call |
| O04 | Lazy/proxy/custom-loader, bytecode-only, zip, namespace, frozen or external origin: refuse without invoking any getter/import/loader hook or payload marker |
| O05 | Change a file during read or between observations, then test a reverted change: preserve obtained references, flag detectable changes, explicitly retain the endpoint-observation limitation |
| O06 | Replace/add/remove a relevant registry object or origin during the operation: retain the invocation outcome and mark registry change; no retry to obtain a more favorable record |
| O07 | Entirely failed valid recording, replay of a failed receipt and later success: operation completed, complete original receipt/history/context and unknown coverage preserved |
| O08 | Invalid synthetic manifest or fatal body rejection with no assessment: distinct failed/not-started stage, null assessment, exact measured references and unknown unavailable context |
| O09 | Parseable real-data declaration or synthetic-origin contradiction: refuse synthetic observation publication; never strip or replace its declaration |
| O10 | Unexpected exception and read/output failures containing a secret marker: fixed safe codes, no secret/path/traceback echo, no fabricated complete hash or assessment |
| O11 | Exact/overflow module, registry, record and assessment/canonical bounds, plus symlinks and existing output paths: bounded refusal, no truncation or overwrite |
| O12 | Installed-package invocation outside checkout and old descriptor/LibreNMS/timestamp/ledger/migration-prefix/backup/bridge regressions: all old documents, IDs and fixed inventories unchanged |

The implementation review must also demonstrate that monkey-patched execution
can differ while source hashes remain stable; the artifact must continue to
claim no executed-code attestation. That is a limitation test, not a requirement
to discover every runtime modification.

## Suggested order for the next session

1. Verify the saved 0.0.10 head and existing tests. Preserve old formats and
   actual unknown build states.
2. Freeze the smallest new observation request/result format with O01/O07/O08
   fixtures and measured record bounds. Document exact stage/outcome semantics
   before exposing a command.
3. Implement a pure bounded observer and explicit wrapper around the existing
   assessment function. Treat origins and registry entries as untrusted metadata;
   do not execute their methods to inspect them.
4. Implement O01–O12 and independent adversarial origin/change/failure tests.
   Capture first failures and repairs. Run the installed-package and relevant
   preservation gates on frozen files.
5. Save private incremental checkpoints and update progress, exact evidence,
   limitations and the continuation prompt. Leave durable ingestion/publication
   and runtime attestation unimplemented.

No owner credentials, production connectivity or paid resource is needed for
that bounded offline work. This note introduces no live observer, proof of
historical execution, unattended job or deployment change.
