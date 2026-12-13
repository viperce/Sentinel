# Explicit same-process execution observation — format 1

## Status and scope

Contract checkpoint, 13 December 2026: **implementation and validation in progress**.
The unchanged 0.0.10 baseline passed 692 tests in 35.693 seconds. The selected
request/result below is separate from the existing execution-provenance descriptor.
No passing recorder claim is made by this initial contract checkpoint.

This increment adds a Python API around one call to the unchanged
`sentinel.librenms.assess_recording(raw_manifest, bodies)` operation. It observes
supported shipped source files and already-loaded Sentinel module relationships
before and after that call. The API creates no files and adds no CLI, input-file
admission service, ledger subject, durable attribution or transactional publisher.
Callers supply exact bounded original bytes; all fixtures must be explicitly
declared synthetic. Output publication remains the caller's separate concern.

Five meanings remain distinct: a supplied producer declaration; measured on-disk
source bytes; observed module relationships; this invocation's outcome; and
unknown historical/executed builds. Source hashes do not attest executed code.
Stable endpoints do not establish continuous stability. A monkey-patched function
can return different results with unchanged source hashes and module objects.

## Request

`parse_request(raw_request: bytes) -> dict` validates an exact JSON object with
these keys (no extensions, duplicate keys, non-finite JSON or inferred values):

| Key | Accepted value |
| --- | --- |
| schema | `sentinel.execution-observation.request` |
| schema_version | Actual integer `1`, never Boolean/float aliases |
| execution | `synthetic` |
| provenance | Exactly `fixture_author` (bounded token), `declaration: entirely_synthetic`, `contains_real_data: false` |
| execution_id | Explicit ASCII token, 1–64 characters; no global uniqueness claim |
| operation | `sentinel.librenms.assess_recording` |
| observer_profile | `sentinel-same-process-source-files-v1` |
| source_profile | `sentinel-python-source-observation-0.0.11-v1` |
| producer_build | Exact unknown/declared build shape accepted by the unchanged 0.0.10 build validator |

The request cannot select a callable, module import, command, package root or
loader. Its producer declaration remains a declaration even if it names old
supported source layouts. The existing 23/25-module descriptor profiles remain
unchanged. The new observer explicitly lists 27 source files: the former 25 plus
`execution_observation.py` and `source_observation.py`. It never chooses a layout
from a version string or silently adds missing files to old profiles.

## API and result

`observe_assessment(raw_request, raw_manifest, bodies) -> ObservationResult`
returns separate `observation` (dict), `observation_bytes` (bytes), and
`assessment_bytes` (bytes or null). The assessment is serialized exactly once as
sorted-key, ASCII-escaped compact JSON plus one newline under
`sentinel-json-ascii-sorted-newline-v1`. Its raw byte and canonical references are
separate. Complete assessment content, identities, receipts, unsuccessful/retry/
replay attempts and configuration/lifecycle context remain unchanged.

The observation has exactly these top-level keys:

| Section | Exact purpose |
| --- | --- |
| schema / schema_version | `sentinel.execution-observation` / actual integer 1 |
| request | Complete validated request; does not inherit measured source files |
| input_admission | Admission state/code plus measured manifest and all bounded body slots |
| invocation | Outcome, fixed safe code, actual call count 0/1 and ordered phase labels |
| source_observation | Separate before/after snapshots and reported comparison; null points stay unobserved |
| assessment | Null, or raw/canonical references and fixed serialization profile |
| attribution | Unknown `historical_ingestion_build` and `executed_build` |
| assurance | Source authentication, synthetic-origin verification, execution attestation, historical ingestion attribution and ledger reverification all false |
| coverage | Population/transitions unknown; cross-endpoint snapshot false |
| incident_actions | Empty list |
| limits | Fixed profile bounds; no implicit defaults |

`parse_observation(raw)` validates the exact bounded format and relationships.
`validate_result(raw_observation, raw_assessment=...)` additionally verifies the
complete supplied assessment's exact raw/canonical binding and structure, without
invoking the assessor again. Neither function authenticates a producer, proves an
observation happened, establishes executed code, or reconstructs private module
identity comparisons from public rows. Type-sensitive canonical comparisons keep
Boolean, integer and float values distinct.

## Admission and outcome boundaries

Input manifest bytes have an available raw reference only after complete bounded
admission. A canonical reference binds the full parseable document, including
every context/history entry. Schema-valid scope/source context is separately
labelled; unavailable/malformed context stays null. The observer never copies a
scope, generation or producer from filenames, clocks, backups or present defaults.

Body slots use safe unique flat manifest paths and preserve declared references
separately from measured references. A bounded fingerprint mismatch is admitted
to the unchanged assessor and yields a failed invocation; the disagreeing values
remain visible. Missing, non-byte, oversize or invalid supplied inventories refuse
before invocation. Supplied extras remain visible as unreferenced slots. A valid
manifest has at most four declarations; the union with at most four supplied
slots has at most eight rows, with no truncation. Malformed manifests cannot
authorize arbitrary paths or establish a complete declaration inventory.

A bounded syntactically malformed manifest can reach the assessor under the
outer explicit synthetic assertion and produces a failed call. Any parseable
explicit real-data or conflicting synthetic declaration refuses publication of
a synthetic artifact. Missing inner declaration is never silently invented.

| Situation | Result |
| --- | --- |
| Valid recording, including entirely failed requests | completed, call_count 1, complete exact assessment |
| Approved RecordingError | failed, call_count 1, fixed safe code, null assessment |
| Unexpected ordinary exception | failed, call_count 1, generic safe code; no exception text/traceback/path |
| Input or source preflight refusal | not_started, call_count 0, null assessment; only measured evidence retained |
| Detected change/unavailable after evidence | Keep actual completed/failed outcome, both obtained snapshots and explicit comparison |
| Serialization/result-size failure | Safe error, no complete result claim and no truncated artifact |
| Kill/resource exhaustion/unrecoverable interruption | No guarantee of a returned failure artifact |

Sequences are exactly `admission`; `admission, before`; or
`admission, before, assess_recording, after`. No automatic retry/reassessment is
used to manufacture stability. A later attempt needs its own explicit request.
The API does not maintain a cross-invocation execution-ID registry; consumers
managing a set must refuse conflicting ID reuse.

## Source observation and limits

The observer supports plain standard module objects, ordinary ModuleSpec values
and exact SourceFileLoader objects only. It reads safe dictionaries after exact
type checks, never loader/getter hooks, `find_spec`, `reload` or descriptor-selected
imports. It separately checks `__file__` and spec origin against the actual running
package root and approved regular `.py` leaves. Unsupported/lazy/proxy/custom/
zip/bytecode-only/namespace/frozen/external origins and symlinks refuse preflight.
An explicit supported `__main__` alias is inspected, not guessed from a filename.

Every approved shipped source file is observed even when unloaded. Registry rows
identify only the supported loaded subset. Missing/unsupported required modules,
unexpected Sentinel names or conflicting aliases cannot be silently omitted.
Private in-process identities detect replacement objects; no memory addresses or
absolute paths are published. Unrelated registry entries are not attributed to
Sentinel execution. A global/relevant registry overflow is an explicit unavailable
snapshot, not a partial first-N inventory.

Source reads check regular-file status, bounded length and metadata before/after
one read. Incomplete, oversize or changed-during-read evidence has no fabricated
whole-file reference; measured filesystem size/read count stay separate metadata.
Available entries before a failure are retained. Detected changes are not repaired
by rereading. Stable or reverted between-endpoint changes remain outside detection.

| Limit | Bytes/count |
| --- | ---: |
| Raw/canonical request | 65,536 bytes each |
| Raw/canonical observation record | 131,072 bytes each, pending measured fixture confirmation |
| Raw/canonical assessment | 134,217,728 bytes each |
| Manifest / body / aggregate bodies | 65,536 / 1,048,576 / 4,194,304 bytes |
| Declared / supplied body slots | 4 / 4, union at most 8 |
| Module count / per-module / aggregate sources at each point | 64 / 1,048,576 / 4,194,304 bytes |
| Current registry / relevant Sentinel entries | 8,192 / 64 |

The record limit will be measured against maximal supported before/after and
failure context before validation is claimed. Limits are admission bounds, not
process-memory/performance guarantees. Canonical Unicode expansion counts before
acceptance. No assessment, inventory, receipt list or result is truncated to fit.

## Preservation and remaining work

O01–O12 are implemented/tested only when the linked validation report says so.
The initial request fixture alone does not execute them. Exact first failures,
repairs, source hashes, record-size measurements and installed-package checks
will be retained. Existing descriptor/LibreNMS/timestamp/ledger/migration-prefix/
backup/bridge behavior and fixed inventories remain under preservation gates.

The existing optional file writers retain their no-overwrite behavior and the
documented possibility of an incomplete new file after I/O failure. This API
does not change them or claim joint assessment/observation publication. Trusted
stable outer parents, no hostile-process protection and no continuously observed
code remain explicit limits. Durable ingestion, ledger/bridge integration,
transactional publication, crash recovery, signatures and runtime attestation
remain outside this increment.
