# Execution-provenance independent adversarial review

Date: **13 December 2026**. This is a synthetic local review of the 0.0.10
candidate, not a production audit or proof of producer/source authenticity.
The independent tests build descriptors literally from the frozen
[format](../EXECUTION-PROVENANCE.md), rather than asking its validator to
manufacture expected objects. No existing runtime, ledger, bridge, manifest or
body fixture was edited by this review.

## Exact executions and corrections

| Execution | Result | Unittest time | Subprocess wall time |
| --- | --- | ---: | ---: |
| [First 39-method run](execution-provenance-adversarial-first-2026-12-13.json) | 38 passed; one test-harness error | 6.116 s | 6.266177660 s |
| [Targeted malformed-container reproduction](execution-provenance-malformed-first-2026-12-13.json) | Two methods; two failing subcases in one method | 0.142 s | 0.263505482 s |
| [Corrected 41-method run](execution-provenance-adversarial-corrected-2026-12-13.json) | 41 passed; zero failures, errors or skips | 6.154 s | 6.259786316 s |

The complete commands, stdout/stderr and source fingerprints are preserved in
those JSON records. Each whole-suite run captured **45** runtime, helper,
contract and original LibreNMS fixture files; all were unchanged during that
execution. The targeted reproduction captured the implementation and test
module; both remained unchanged during its execution. These focused timings are
development observations, not monitoring throughput or capacity claims.

The first error was in the new test harness: it looked for the already
established ledger outcome at `attempt.status`. The preserved historical format
stores it at `attempt.receipt.outcome`. Correcting that assertion did not modify
the old runtime or documents.

Independent source review and the implementation owner both identified a
separate genuine defect in the candidate pure API. A receipt status supplied as
a JSON array or object reached membership testing against a dictionary and
raised `TypeError`, rather than the promised fixed `ProvenanceError`. The
targeted reproduction preserves both failing subcases. The implementation now
requires an actual string before dictionary membership. All 36 assessment
container/scalar substitutions and 48 descriptor substitutions in those two
methods then refuse through the supported error class. Subcases are not counted
as additional test methods. The CLI's generic error handler already refused the
malformed input; the correction makes the pure interface consistent as well.

The original records are retained, rather than replaced with later passing
output. The passing corrected run exercises both repairs and the complete
independent suite.

Reproduce from the checkout root:

```bash
python3 -m unittest discover -s tests -p test_execution_provenance_adversarial.py -v
```

## What the independent checks establish

| Design case | Executed independent checks |
| --- | --- |
| P04 | Exact raw assessment/manifest/body references and source context; digest-repaired unsupported `verified` fields; full attempt/replay/lifecycle accounting; malformed-container safe failures; missing, extra, changed and non-byte input bodies |
| P05 | Raw formatting changes keep distinct hashes; canonical equality keeps Boolean/integer/float distinctions; aliases cannot bypass descriptor versions, assurance, counts, context or reassessment; duplicate JSON keys, non-finite values, invalid UTF-8, excessive depth and oversized integers are refused |
| P06 | A descriptive inspection time never fills unknown historical build evidence; actual-execution and historical-ingestion observation labels are refused; a synthetic older rejected padded-timestamp receipt remains unchanged while current code accepts the equivalent seventh-tick value |
| P07 | Exact 23-module and 25-module profiles; missing/extra/reordered/duplicate paths, unknown origins and repaired conflicting inventories are refused; changed module bytes fail; metadata labels never select a profile; matching supplied files remain a declaration |
| P08 | Descriptor, assessment, module and distribution bounds; independent canonical overflow; safe roots/leaves and strict module names; no code execution, no default file creation, no existing-output overwrite, no secret/path echo; detached returned objects and unchanged inputs |
| P09 | Exact old schema-1 bytes, rejected history, original zero-attempt registration, later registration, retained prefix documents and SQL rows, restored snapshots, Seventh-tick identities and complete byte-identical bridge bundles |
| P10 | Ledger/bridge/generic/multiple subjects, claimed source or synthetic-origin authentication, runtime attestation, historical attribution, real-data relabelling, complete coverage and incident actions are refused |

P01–P03 and positive fixture comparisons are additionally exercised by the
separate scenario suite. This review does not count that agent's work as its own
execution evidence.

### Binding and meaning remain separate

One deliberately modified assessment changes a projected hostname while
repairing its declared raw artifact digest. Binding-only inspection accepts its
bounded supported structure and explicitly reports `not_reassessed`. Invoking
reassessment refuses the changed meaning because the unchanged public LibreNMS
API produces a different complete canonical result. This is an intentional
assurance boundary, not an assertion that arbitrary source claims are true.

Both modes retain false source authentication, false runtime attestation and
unknown historical ingestion build. Even when every supplied module matches a
declaration and the assessment reproduces, the declared producer build never
becomes observed execution evidence. The current verifier build remains unknown.

### Actual bounds and narrower probes

The suite accepts a descriptor padded to exactly **65,536 bytes** and refuses
one more byte. It accepts an assessment padded with JSON whitespace to exactly
**134,217,728 raw bytes** and refuses one more byte, without truncation. The
independent canonical overflow test deliberately lowers the public canonical
limit around a Unicode-expanding object; it verifies exact acceptance and
refusal without pretending that small object is a 128-MiB assessment. The
separate measured maximal-context assessment experiment supplies the realistic
large-output evidence.

Module tests match files at the actual **1,048,576-byte per-file** and
**4,194,304-byte aggregate** limits, then refuse per-file and aggregate overflow.
Declared distribution references accept exactly **67,108,864 bytes** and refuse
overflow, zero, negative, Boolean and floating-point lengths. No distribution is
downloaded, installed or executed. The old replay JSON decoder still refuses an
explicit bound above one MiB.

The no-execution fixture gives every declared synthetic module a Python payload
that would create a marker file if imported or executed. CLI inspection matches
its bytes, creates no marker and leaves every input file unchanged. This is a
specific behavior check, not a general operating-system sandbox guarantee.
The module root is explicitly chosen by the operator; symlinked roots and leaves
are refused. Hostile outer-parent replacement, network filesystems and power-loss
behavior are not established.

### Historical preservation method

The preservation fixture uses the existing frozen schema-1 writer to record an
explicitly synthetic earlier rejection of a zero-padded Windows timestamp. It
also registers an original source with no attempts. Copy migration preserves the
original database bytes and archived prefix. A later current-format attempt
first commits the same batch; a new source is registered after migration.

The new provenance validator is then exercised only on a separate LibreNMS
assessment. The test verifies original bytes, old receipt, archived rows,
complete current/restored SQL rows, snapshots and bridge bundle bytes before and
after. A backup reproduces the same bundle. No ledger is passed as a supported
provenance subject, and `ledger_reverified` remains false in the new result.
The existing legacy adapter still refuses padded spellings; the collection path
retains their exact seventh fractional tick and identities.

This fixture is not a replacement for the pinned historical-runtime harness. It
does not claim that the new inspector itself reverified a ledger or authenticated
an old ingestion. Full regression and installed-package results are reported
separately in [TEST-RESULTS.md](../TEST-RESULTS.md).
