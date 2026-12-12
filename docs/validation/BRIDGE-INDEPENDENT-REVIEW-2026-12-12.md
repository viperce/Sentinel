# Independent ledger-to-capture review — 12 December 2026

## Scope and outcome

An independent work stream reviewed the new bridge against the verified 0.0.6 starting commit [`602312d0fc468e6455af8a6eadc994412777db89`](https://github.com/gregvaneyk/Priory-Sentinel/commit/602312d0fc468e6455af8a6eadc994412777db89), inspected the existing journal/capture/lifecycle contracts, and added [29 adversarial API tests](../../tests/test_bridge_review.py).

The completed focused run passed **29 tests in 10.063 seconds**, with zero failures, errors or skips. No confirmed Sentinel runtime defect was found. The reviewer made no runtime or Git changes. This is internal independent work-stream review, not an external audit or validation of real upstream telemetry.

The [successful result and handoff fingerprints](bridge-independent-review-0.0.7-2026-12-12.json) and [initial unsuccessful fixture run](bridge-review-first-attempt-2026-12-12.json) are retained. The parent session owns the final integrated suite, installed-package execution, documentation and remote checkpoint verification.

## Reviewed boundaries and exercised outcomes

| Concern | Observed behavior |
|---|---|
| Trusted input boundary | The public bridge reads a declared SQLite path through `journal.snapshot`; an arbitrary exported JSON file is refused. Collection schema 1 is refused without upgrade or source-byte modification. |
| Synthetic provenance | The strict declaration must be explicit. Missing declarations, booleans and a real-capture declaration are refused. A stale state fingerprint is refused even when only a failed attempt was appended and the detection evaluation ID is unchanged. The expected evaluation ID is also checked independently. |
| Existing input preservation | Quiescent ledger bytes stay unchanged through conversion or expected rejection. Caller request objects are not mutated. |
| First successful commit | An earlier rejected receipt with the same batch ID does not become the delivery time. The first imported receipt is used. A new repackaged batch can already have `is_retry: true`; that legitimate first commit still produces its retained delivery. |
| Retry history | Reimporting an identical batch does not add a delivery or move it to the latest attempt time/phase. The retry receipt remains in source history. |
| Global sequence gaps | Interleaved other-source attempts leave the selected source's original sequences 1 and 3. They are not renumbered. Full-scope snapshot fingerprints and counts are labelled separately from selected-source accounting. |
| Configuration and lifecycle | A → B → A retains all three configuration versions, even when the first and third fingerprints match. Retirement/reactivation and tied/regressed clocks retain the correct first-commit configuration version and lifecycle revision. Explicit phase assignments determine phase membership. |
| Explicit origin generations | The same native ID under two explicitly configured generations remains two originals. Historical normalized-v2 configuration is refused even when the current configuration is Wazuh. |
| Window and time precision | The half-open selection preserves the seventh fractional tick. Records just before the start and at the end are excluded; tick 0 and tick 1 inside a one-microsecond window are both retained. |
| Failure preservation | The sidecar preserves exact source attempts, contexts, batches, historical versions and lifecycle events, including failures/rejections/retries outside the event-time window. A failed read without an event timestamp cannot be omitted from an explicit all-attempt phase plan. |
| Raw evidence references | Full selected envelopes and their canonical fingerprints are retained. Input and line hashes remain those of the original synthetic bytes. A measurement rehashed together with its manifest/assessment is still rejected if it disagrees with the retained envelope. |
| Unknown coverage | Only the Sentinel stage receives measurements. Native/archive/alert counts remain null and all cross-stage comparisons remain unknown. No real capture or loss classification is created. A selected observation assigned to a missing phase is refused. |
| Record and artifact bounds | Actual selections of 1,001 records are refused without output. A separate 1,000-record fixture with long valid identities exceeds the 1-MiB artifact cap and is also refused. No silent truncation occurs. |
| Sidecar bound | An injected lower sidecar bound refuses publication instead of dropping historical records; the source view remains exactly equal. This is a bound-path test, not a stress run at every maximum. |
| File preflight | A real FIFO, database-leaf symlink, dangling WAL symlink and oversized sparse main file are refused. The FIFO and oversized-file tests confirm that SQLite is not opened. |
| WAL evidence | A pinned read transaction leaves new committed records in WAL while the main-file bytes remain unchanged. The bridge still includes those committed records through the logical snapshot. |
| Concurrent WAL append | A controlled writer appends another event after the bridge's read transaction establishes its snapshot. The bundle remains bound to the earlier declared snapshot and contains only its original event; a subsequent fresh ledger read sees both. It does not combine two reads. |

The earlier-rejection test constructs a valid synthetic rejected `CollectedBatch` through the supported journal API, then records the accepted version with the same input/configuration fingerprint. It tests first-success mapping and preserved accounting. It is not a claim that the current parser naturally rejects then accepts unchanged input without a change in acceptance behavior; the separately pinned historical experiment covers the actual earlier-code timestamp case.

## Exact executed results

The first focused command ran against the initial 23-test review file:

```text
python3 -m unittest discover -s tests -p test_bridge_review.py -v

Ran 23 tests in 3.319s
FAILED (errors=1)
```

Twenty-two tests passed. The WAL-specific fixture tried to stat a WAL file after SQLite had already checkpointed/deleted it. Merely leaving a connection open did not establish the active read transaction the test intended. The failure was `FileNotFoundError` in the fixture assertion, not in bridge conversion.

The test was corrected by issuing `BEGIN` and a `SELECT` before the append and holding that read transaction until cleanup. Six further review cases added exact history/raw-reference checks, rehashed semantic tampering, the independent byte bound, sidecar refusal, sparse-size preflight and FIFO handling. The completed focused run was:

```text
python3 -m unittest discover -s tests -p test_bridge_review.py -v

Ran 29 tests in 10.063s
OK
```

All 29 passed; zero failures/errors/skips. Python syntax and changed-file whitespace checks also passed. Runtime was Python **3.12.16**, SQLite **3.53.1**, Linux. The two deliberately substantial bound fixtures account for much of this small-suite runtime; the measured duration is not ingestion throughput or a production capacity claim.

At the review handoff, `adapters.py`, `replay.py`, `journal_v1.py`, `journal.py`, `envelope.py` and `capture.py` were byte-identical to the 0.0.6 starting commit. The result JSON records the reviewed bridge/contract/test fingerprints at handoff. The parent's final frozen-source suite remains authoritative if a later change modifies any reviewed file.

## Remaining limits

Synthetic provenance, origin review and phase plans remain operator assertions. Binding them to a verified logical snapshot prevents accidental use against a different state; it does not authenticate the operator or establish that a dishonest declaration describes synthetic data.

The provenance validator checks internal relationships and exact retained references. A selected-source sidecar cannot independently reconstruct or authenticate the entire scope's state hash. Rewriting all assertions and hashes is outside its guarantee. Arbitrary export JSON remains outside the public bridge input contract.

Database verification covers the selected scope under the journal's existing consistency contract. It does not authenticate the database or claim that every other scope was semantically inspected. The main/WAL size checks are a quiescent preflight, not isolation from a hostile concurrent writer. Caller-selected parent directories remain trusted.

No real Windows/Wazuh source, capture, restart, reset, restore, production connection or paid resource was used. Python 3.11/Windows execution, hostile filesystem-owner races, power-loss durability and sustained deployment load were not established. Bundle publication and CLI-specific behavior have their separate implementation/review records.
