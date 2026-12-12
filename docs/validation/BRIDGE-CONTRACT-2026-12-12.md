# Bridge request and provenance contract validation — 12 December 2026

This work added [bridge_contract.py](../../sentinel/bridge_contract.py) and
[35 focused regressions](../../tests/test_bridge_contract.py) for the 0.0.7
offline ledger-to-capture bridge. The parent implements the database reader,
conversion and CLI; publication is a separate work stream.

**Final focused result: 35 tests passed in 3.135 seconds**, with zero failures,
errors or skips. The first run had two incorrect fixture assertions, preserved
below. Parent review also identified and corrected a phase-reason consistency
gap before the final run.

## Implemented contract

`parse_request(raw)` accepts a strict schema-1 request and returns a detached
canonical dictionary. Every field is required, including the explicit
`synthetic_fixture_only` declaration, declarer/reason, original-stream reviews,
selected source/scope/window, snapshot evaluation time and expected logical
state/evaluation fingerprints. A local filename never substitutes for a
synthetic declaration. The declaration remains an operator assertion rather
than proof that the source contains synthetic data.

Request input is limited to 65,536 bytes. Identifiers, bounded text, supported
timestamps and lowercase SHA-256 values are validated. The original-event
window is positive, half-open and at most one day. A null phase plan selects
`whole`; an explicit plan preserves all three before/during/after availability
statuses and maps every retained selected-source attempt sequence. Global
sequence gaps caused by other sources remain intact. No wall-clock sorting,
phase inference or generation inference occurs.

`validate_provenance(raw, *, manifest_bytes, measurements, assessment_bytes)`
validates the strict versioned sidecar, exact member inventories and internal
semantic relationships. It is **not an independent database/export verifier**.
Only the parent bridge's actual read-only journal snapshot can supply the
verified source boundary. The sidecar alone cannot authenticate the entire
scope fingerprint or prove completeness against a subsequently unavailable
ledger.

Checks include:

- Request-to-snapshot bindings and exact contract versions/unknown-coverage
  assertions.
- Canonical Wazuh-only historical configurations, configuration-version order,
  retained lifecycle operations, current retired/active state and attempt
  context at the applicable ordered lifecycle barrier.
- All retained selected-source imported, rejected, failed and retry attempts,
  their batch summaries, committed batch contexts and truthful lifetime
  accounting. Scope-global counters remain preserved assertions and are not
  recomputed from an incomplete selected-source projection.
- First successful committing attempt for each batch, including a newly
  committed repackaged batch already marked as a semantic retry. Later retries
  cannot replace that attempt time, configuration or lifecycle context.
- Full retained envelope digests, historical origin bindings and raw input/line
  references; exact measurement-line hashes include the final newline.
- Measurement identity, seventh fractional tick, source/receipt times and
  first-commit local attempt time. Duplicate references to one stored envelope
  are refused; separately retained deliveries of the same original remain
  distinct measurements.
- Canonical JSON/JSONL member bytes, actual hashes/lengths/counts, manifest
  selection/window/origin/phase bindings and exact reassessment using the
  existing pure capture assessor. Missing stages remain unmeasured.

The initial validator compared phase availability but did not explicitly bind
the Sentinel stage's explanation to `phase_plan.reason`. Parent review caught
this gap. The validator now requires the exact declared reason, or null in
whole mode. The regression changes that reason and updates dependent file
hashes and the assessment; validation still refuses the inconsistency.

## Separate JSON size profile

The existing replay `strict_json_loads` deliberately refuses a selected limit
above 1 MiB. That legacy limit and implementation remain unchanged. The bridge
uses a separate **16-MiB provenance decoder**, preserving duplicate-key,
non-finite-number, UTF-8 and depth refusal. All sidecar inventories also have
their own count limits. Requests still use the existing 64-KiB parser path.

A meaningful size regression creates an actual synthetic ledger containing
1,000 retained duplicate delivery envelopes for one original. Its generated
measurement artifact remains within 1 MiB while its complete provenance
sidecar exceeds 1 MiB. The bridge-only decoder validates the sidecar, retains
all 1,000 measurements and one original, and the legacy parser still refuses
the larger requested limit. A separate input over 16 MiB is rejected before
JSON decoding. This demonstrates the new size boundary without widening the
old contract or truncating history.

## Executed validation and unsuccessful first run

Command, from the repository root:

```text
python3 -m unittest discover -s tests -p test_bridge_contract.py -v
```

The **first run** reported:

```text
Ran 34 tests in 3.098s

FAILED (failures=2)
```

There were no test errors. The two failures were incorrect test-fixture
expectations rather than unexpected runtime exceptions:

1. `test_retains_exact_gapped_history_failed_attempts_and_retired_state`
   supplied `{}\n` expecting a rejected record. The existing adapter correctly
   classified this non-Windows object as an explicit unsupported-record skip.
   It therefore created an empty successful batch: observed imported attempts
   6, rejected attempts 0 and committed batches 4, rather than the fixture's
   expected 5, 1 and 3. The fixture now uses the invalid JSON line
   `not-json\n` to exercise an actual retained rejection. Adapter skip semantics
   were preserved.
2. `test_request_byte_limit_applies_to_valid_bounded_inventory_shapes`
   constructed an allegedly oversized request that was actually **64,993
   bytes**, below the **65,536-byte** bound. Its precondition assertion failed
   before parsing. Increasing otherwise valid reviewer text to its permitted
   128-character width makes the request exceed the intended byte bound; both
   object and encoded-input paths now refuse it.

After correcting those two fixtures and adding the phase-reason regression,
the **final focused run** reported:

```text
Ran 35 tests in 3.135s

OK
```

The suite contains 11 request tests and 24 provenance tests. Its history fixture
contains two sources with interleaved global attempt sequences, three source-A
configuration versions, retirement/reactivation/final retirement, an outside-
window observation, a repackaged original, two failed reads and one rejected
input. Source A retains eight attempts from a ten-attempt scope, four delivery
envelopes and three committed batches. Its selected window contains three
measurements of two originals, with first commits at sequences 2, 7 and 8;
sequence 7 is already a semantic retry. Earlier failures survive the window
selection and final retirement.

The terminal failure output was observed directly; a separate complete raw
first-run log was not written. The exact command, counts, timing and failure
details above retain the unsuccessful experiment without pretending to have a
full saved log. The parent owns the final full-suite output and project-level
validation record.

Additional checks executed: module compilation and `git diff --check`, both
exit 0. A preliminary single-event temporary-ledger bridge smoke returned all
four expected member files successfully. These observations are not a live
capture, Windows execution, performance benchmark or external security audit.

## Reviewed fingerprints and limits

At the final focused run:

```text
sentinel/bridge_contract.py
31,431 bytes
SHA-256 8875d6f7297744963a4b097f10f731f8e61657a838f7634783f353110e25a24c

tests/test_bridge_contract.py
28,853 bytes
SHA-256 f487775073fd59b678e59e6cbb9cd1599333c9c764228e3fc72ad484bd38d1b9
```

Execution used the available Python 3.12.16/Linux environment with standard
library runtime dependencies and synthetic temporary files. No live service,
production data, paid resource or Git write was performed by this work stream.
Database concurrency/read-boundary checks and safe filesystem publication have
separate parent/independent validation. Synthetic assertions, source history
and fingerprints remain local consistency evidence, not authenticated custody.
