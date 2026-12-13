# Optional execution provenance — format 1

## Scope and status

Implementation candidate for Sentinel 0.0.10, 13 December 2026. Final validation
results belong in [TEST-RESULTS.md](TEST-RESULTS.md). This freezes the first
increment proposed in [the design review](research/PARSER-BUILD-PROVENANCE-2026-12-13.md).
It consumes an optional, explicitly supplied descriptor for **one synthetic
LibreNMS assessment**. It never imports descriptor-named code, opens a ledger,
changes an assessment, or creates historical ingestion metadata.

```bash
python3 -m sentinel provenance inspect --assessment assessment.json --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel provenance inspect --assessment assessment.json --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete --descriptor provenance.json --reassess
```

All modes require the original manifest and its exact declared response bodies.
Without `--descriptor`, the inspector reports the measured subject references
and an unknown producer build. Supplying a malformed descriptor fails; omission
does not provide a way to silently downgrade contradictory supplied metadata.
`--reassess` calls the unchanged public LibreNMS assessment API with those exact
bytes and compares the complete type-sensitive canonical results. The default
only binds artifacts and checks the supported assessment envelope/structure.
It does **not** establish the correctness of its observations or outcomes.

`--modules PACKAGE_DIR` optionally compares explicitly supplied file bytes with
a declared module inventory. PACKAGE_DIR is the Sentinel package directory
containing flat `.py` files, not a distribution root. No source file is imported
or executed, and these supplied bytes are not attributed to this running process.
The option requires a descriptor with a declared build. `--output NEW_FILE`
uses the existing exclusive-file writer; otherwise the command only prints JSON.
An existing destination is refused. An I/O failure after creation may leave an
incomplete new file; this is not atomic multi-file publication.

## Assurance boundaries

| Result | Meaning |
| --- | --- |
| `artifact_binding = measured` | No descriptor; exact references were measured from supplied local inputs |
| `artifact_binding = matched` | Exact descriptor subject references match the supplied local inputs |
| `assessment_semantics = not_reassessed` | Supported structure only; receipt/observation semantics remain unverified |
| `assessment_semantics = reproduced_by_current_verifier` | The current public assessment API reproduced the entire canonical assessment |
| `module_inventory = declared_only` | A strict complete supported module-set declaration was supplied |
| `module_inventory = supplied_files_match` | The explicitly supplied file inventory also matches those declarations |
| `module_inventory = not_declared` | No build inventory is available |

The producer build always remains `unknown` or `declared`, including after
reassessment or file matching. The current verifier build remains explicitly
`unknown`: automatic same-process build capture is outside this increment.
`current_verifier.operation` identifies `artifact_inspection` or
`librenms_reassessment`. Neither operation attributes any earlier ingestion.
Source authentication, synthetic-origin verification, runtime attestation,
historical ingestion attribution and ledger reverification are all **false**.
A coherent rewrite of artifacts and declarations can pass local consistency.
No signature, custody, upstream completeness or actual execution is established.

## Pure interface and errors

`sentinel.execution_provenance.validate_provenance(raw_descriptor,
raw_assessment, raw_manifest, bodies, *, reassess=False, module_files=None)`
accepts exact `bytes`, an optional descriptor (`None` when absent), and exact
string-to-bytes maps. It returns a new validation-result dictionary. Inputs are
not changed. `ProvenanceError.code` is a fixed payload-free code. The public CLI
returns 0 on a completed inspection, 2 on invalid input or output failure, and
uses the existing fixed generic error message without payload/path disclosure.

`parse_descriptor(raw)` validates the descriptor alone. `canonical_reference(value)`
returns `{bytes, sha256}` for bounded canonical JSON. It does not certify a schema
or producer. `file_reference(raw)` returns the exact raw-byte reference. Canonical
hashes and raw hashes are separately labelled throughout.

## Exact descriptor schema

All objects have exactly the documented keys. Extra/duplicate keys, non-finite
numbers, invalid UTF-8, unsupported versions and coercions are rejected. Integer
fields require JSON integers; `true`, `1` and `1.0` are not interchangeable.
No optional object is represented by invented zero hashes or empty inventories.

The top-level keys are:

```json
{
  "schema": "sentinel.execution-provenance",
  "schema_version": 1,
  "execution": "synthetic",
  "provenance": {
    "fixture_author": "sentinel-development",
    "declaration": "entirely_synthetic",
    "contains_real_data": false
  },
  "observation": {
    "execution_id": "example-assessment",
    "stage": "librenms_assessment",
    "kind": "retrospective_assertion",
    "observer": "fixture-author",
    "recorded_at": null
  },
  "contract": {},
  "build": {"status": "unknown"},
  "subject": {},
  "assurance": {
    "source_authenticated": false,
    "synthetic_origin_verified": false,
    "execution_attested": false,
    "historical_ingestion_attributed": false,
    "ledger_reverified": false
  }
}
```

The empty contract/subject placeholders above must be replaced with their exact
objects below. The example is explanatory, not a valid descriptor fixture.
Tokens (`fixture_author`, `execution_id`, `observer`, scope and source) match
`[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. `recorded_at` is null or a valid post-epoch
UTC `YYYY-MM-DDTHH:MM:SS.ffffffZ` value. It is descriptive and never selects a
generation, source configuration, lifecycle operation or original build.
Only `retrospective_assertion` is supported. A future actual execution recorder
must introduce its own reviewed observation method, not claim it through this
validator. Explicit synthetic declarations are checked, never inferred from
filenames or added to real data.

The exact `contract` is:

```json
{
  "assessment_schema": "sentinel.librenms.assessment",
  "assessment_schema_version": 1,
  "recording_schema": "sentinel.librenms.recording",
  "recording_schema_version": 1,
  "request_profile": "librenms-26.11.0-devices-faults-v1",
  "device_timestamp_profile": "librenms-device-iso-v1",
  "fault_timestamp_profile": "librenms-fault-naive-utc-v1",
  "canonicalization": "sentinel-json-ascii-sorted-v1"
}
```

The `subject` keys are `kind` (exactly `librenms_assessment`), `assessment`,
`manifest`, `bodies`, `scope`, `source_instance`, `recording_canonical_sha256`
and `accounting`. `assessment` and `manifest` are exact `{bytes, sha256}` raw-file
references. `bodies` is the exact sorted unique list of `{path, bytes, sha256}`
references from the recording manifest. Paths retain the unchanged flat JSON
body profile. The canonical recording hash binds the complete parsed manifest,
including every attempt/replay and all configuration/lifecycle operations; the
separate raw manifest hash still binds its original formatting.

`accounting` has the existing assessment's exact nine integer keys:
`attempt_entries`, `unique_attempts`, `replays`, `accepted`, `failed`, `rejected`,
`observations`, `bodies`, `body_bytes`. Counts must agree with the supplied
assessment and its manifest/array lengths. In binding-only mode this is bounded
structural accounting, not verification that a claimed accepted/rejected outcome
was correct. Complete semantic preservation is checked by `--reassess`.

## Declared build and inventories

Unknown build has exactly `{"status":"unknown"}`. Declared build has exactly:

```text
status: "declared"
evidence_kind: "declared-module-files"
inventory: {schema, schema_version, profile, origin, modules}
inventory_sha256: canonical SHA-256 of the entire inventory object
package_version: null or bounded version label
git_commit: null or 40 lower-case hexadecimal characters
git_dirty: null or Boolean
distribution: null or {kind: "wheel", bytes: positive integer, sha256: digest}
environment: {implementation, python_version, platform}
```

Every environment value is null or a bounded label. Labels match
`[A-Za-z0-9][A-Za-z0-9._+-]{0,63}`; they are declarations, never interpreted as
commands, paths, URLs or module origins. Git revision, dirty state, distribution
digest, package label and module digest remain independent facts. A wheel is
referenced only, never opened or installed by this inspector; its declared length
is bounded to 64 MiB. The shape does not prove any of those declarations.

Inventory schema is `sentinel.python-module-inventory`, version 1, origin exactly
`source-files`. `modules` contains sorted unique `{path, bytes, sha256}` records.
The explicit profile determines an exact supported path set; package labels or
timestamps never select or fill it:

- `sentinel-python-modules-0.0.9-v1`: the 23 shipped Python module paths at the
  0.0.9 baseline. Their bytes/hashes are explicitly declared, not inferred from
  that baseline or the current checkout.
- `sentinel-python-modules-0.0.10-v1`: that same set plus
  `sentinel/execution_provenance.py` and `sentinel/execution_provenance_cli.py`.

The executable constant `MODULE_PROFILES` freezes the complete sorted sets.
Missing, extra, reordered or duplicate paths, unknown origins/profiles and
contradictory digests fail. A changed supplied file fails matching; it never
becomes an automatic new inventory. The exact pure-API supplied map must equal
the declared path set. The CLI reads only those explicitly declared flat leaves
under PACKAGE_DIR; unrelated directory files are not silently inventoried or
treated as executed dependencies. Profile completeness concerns the named
Sentinel `.py` set only, not third-party/native libraries, bytecode or runtime
state. No automatic file inventory or execution attribution is performed.

## Bounds and canonical comparison

| Resource | Limit |
| --- | ---: |
| Descriptor raw bytes | 65,536 |
| Assessment raw bytes | 134,217,728 (128 MiB) |
| Canonical assessment bytes | 134,217,728 (128 MiB) |
| JSON container depth | 64 |
| Subject count | Exactly one |
| Inventory entries | At most 64, additionally exact for its explicit profile |
| Each declared/supplied module file | 1,048,576 bytes |
| All declared/supplied module files | 4,194,304 bytes |
| Declared distribution artifact | 67,108,864 bytes; reference only |

The existing manifest, response-body, item, attempt, configuration and lifecycle
bounds remain unchanged. The 128-MiB assessment cap is an independently measured
admission limit, not a proof that arbitrary serialization of every valid
assessment fits. Whitespace can exceed it. A maximal-context synthetic sample
with 4,000 fault observations measured 61,116,553 canonical bytes and 64,763,485
standard pretty-JSON bytes; details and reproducibility are retained in the
[bounds experiment](validation/ASSESSMENT-BOUNDS-2026-12-13.md). An over-limit valid artifact must be refused without
partial validation or truncation. The original LibreNMS assessor's contract is
unchanged.

Canonicalization uses sorted string keys, ASCII escaping, compact comma/colon
separators, finite JSON numbers and no newline. It preserves JSON scalar types:
Boolean, integer and float aliases have different canonical bytes. Canonical
hashing uses a bounded incremental encoder; raw artifact bytes keep their own
hashes. Reassessment compares both canonical byte count and SHA-256 over the
complete results. It never uses Python dictionary equality as a semantic check.
SHA-256 collision resistance is an assumption, not authenticated custody.

The dedicated bounded decoder does not widen the existing replay/ledger JSON
limits. It rejects duplicate keys, non-finite numbers and excessive nesting
before schema use. Supported assessment objects have exact structural keys;
unsupported embedded `verified`/provenance claims fail. The inspector bounds
scalar sizes before canonicalizing. Structural validation deliberately does
not duplicate the parser's observation interpretation: reassessment is the
explicit way to check that meaning.

## Local file safety and preservation

Manifest, assessment, descriptor and explicitly selected roots/leaves must be
regular files/directories and cannot be symlinks. Reads are bounded before and
during I/O. Module paths are exact profile members, not filesystem instructions.
Operator-selected outer parents must be trusted and stable; hostile parent
replacement and network filesystem behavior are not validated. Fixed errors
do not echo payloads. Strict keys prevent credential fields in descriptors;
this is not a detector for secrets hidden in otherwise permitted labels.

Existing assessments/identities, receipts, ledger schemas, migrated original
prefix documents, legacy timestamp profiles and fixed bridge inventories are
unchanged. Unknown population/transition coverage and empty incident actions
remain mandatory. Missing stages stay unknown. Historical ingestion build
status remains unknown even when present code reproduces an older assessment.
Ledger/bridge subjects, failed executions with no assessment, automatic loaded
code capture, durable attribution, signatures and runtime attestation are
unsupported in format 1.
