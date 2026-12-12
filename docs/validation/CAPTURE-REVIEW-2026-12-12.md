# Independent capture contract review — 2026-12-12

## Scope and outcome

An independent reviewer inspected `sentinel/capture.py` and the local loader in
`sentinel/capture_cli.py`, then added `tests/test_capture_review.py`. The reviewer
did not edit either runtime module. The recorded focused run passed all 28 tests;
no confirmed runtime defect was found in the reviewed behavior.

This is an offline synthetic contract review. It does not establish that a real
Windows event reached Wazuh, that an EVTX file was parsed, that a restart or
restore was performed, or that any deployment has complete coverage. No live
systems, paid services, or external data were used.

## Evidence boundaries checked

| Concern | Observed contract and regression coverage |
| --- | --- |
| Unknown coverage | Matching measurements and explicitly present empty samples still report `coverage: unknown` and `real_capture_executed: false`. Missing stages have unknown counts and comparisons, not empty measured sets. |
| Restart phases | A missing phase prevents an aggregate comparison. Delayed delivery can match the same original across different phases in the aggregate; phase differences do not become a transport-loss claim. |
| Selected output | A filtered downstream sample may differ from the reference. Selection labels survive in the result and causal classification remains unknown. |
| Execution claims | An unexecuted plan cannot declare present measurements. An unmeasured stage cannot retain an artifact or capture-time assertion. Stage and phase inventories are exact. |
| Scope and lineage | Records must match the configured source and scope and a reviewed namespace/generation. A reused record ID in an explicitly reviewed different generation remains a separate original. No generation inference occurs. |
| Duplicate semantics | Receipt times, local attempt times, source names and phase labels are delivery metadata. Different delivery metadata does not turn the same original into conflicting content. Contradictory content within one artifact is refused; a conflict across stages is reported separately from matches and set differences. |
| Time precision | The normalized measurement profile retains a separate integer seventh-digit tick. Window bounds compare the timestamp and tick together and use a half-open interval. Invalid tick types, finer source-time precision in this normalized profile, and out-of-window records are refused. Source, receipt and attempt time summaries remain separate. |
| Original identifiers | Native identifiers require canonical unsigned 64-bit decimal strings. Invalid types, padding, signs, non-ASCII digits and overflow are refused. |
| Integrity and resource bounds | Exact artifact inventory, SHA-256, byte length, record count and bounded nonblank lines are enforced. Manifest and aggregate limits are checked before an assessment is returned. Identity detail samples are bounded while counts and omitted totals remain exact. |
| Caller isolation | Parsing detaches the validated manifest; later mutation does not silently change the prior parsed result. Assessment revalidates the supplied manifest. |
| Local file loading | Only declared opaque `ID.jsonl` files are opened. Path-like IDs are rejected before an artifact read. Manifest, artifact and artifact-directory symlinks are refused. A real FIFO is refused without waiting for a writer. |
| Output behavior | Oversized or missing inputs create no output. Existing files and output symlinks are not overwritten. A successful CLI assessment with socket creation disabled produces the same JSON on stdout and in the new file. |

## Recorded validation

Command, run from the repository root:

```text
python3 -m unittest discover -s tests -p test_capture_review.py -v

Ran 28 tests in 0.036s

OK
```

The run had zero failures, errors or skips. It consists of 22 pure-contract tests
and six local loader/CLI tests. Temporary files, FIFO and symlinks were created
under temporary directories and cleaned up by the tests. Test timing is an
observation of this development environment, not a performance benchmark.

Review file fingerprints:

```text
sentinel/capture.py
e3434e9b5635eabe31c92399804e61de82bff96f85827dce23855bc9ecc518a1

sentinel/capture_cli.py
76244b18573b7688392e3bdcdbe2b5d79e5d31573d26d44e0c799e251ff53b08

tests/test_capture_review.py
e95b41c9780f4724c3b8154a70226f550032e02ce53843b68abbeace31fee20b
```

The integration owner records the final full-suite result and remote checkpoint
separately. These fingerprints identify the reviewed files and do not assert
that later edits were included in this focused run.

## Limitations and continuation

The measurements supplied to this assessor are already normalized JSONL. Its
timestamp profile is separate from the raw Windows source-time compatibility
work; the source adapter accepts specific zero-padded forms before normalization,
while this assessor expects up to microsecond precision plus the explicit
100 ns tick. This review does not add an EVTX parser or broaden the legacy
adapter contract.

Filesystem checks were exercised in the current Linux development environment.
The loader treats operator-selected parent directories as trusted. Its leaf
checks and available OS flags do not establish protection from an attacker who
controls and changes the surrounding directory tree concurrently. Windows and
other platform behavior was not executed in this review.

Manifest origin reviews and artifact fingerprints make assertions explicit and
detect accidental inconsistency; they do not independently authenticate the
operator, prove that normalized records correspond to raw originals, or establish
source continuity. Those remain evidence requirements for a later approved real
capture. C1–C3 synthetic cases and the unexecuted C4–C10 restart/reset/restore
plans must retain those limits in documentation and future work.

No failed runtime experiment or unresolved runtime defect was observed in the
recorded focused run. The test suite intentionally supplies invalid inputs and
checks that they fail; those expected refusals are passing negative tests.
