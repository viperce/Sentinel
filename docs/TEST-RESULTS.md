# Test results — 0.0.10 optional execution provenance

## Current session validation

Session date: **13 December 2026**, Africa/Johannesburg. Current implementation
is local and synthetic. No production system, live collector, hosted CI,
public release or paid resource was used. Full results and handoff are being
assembled; the execution records below retain their exact scope.

| Check | Observed result |
| --- | --- |
| Unchanged 0.0.9 baseline | 635 tests passed in 28.494 seconds; project check passed |
| Independent positive scenarios | 16 tests passed in 0.180 seconds |
| Corrected independent adversarial suite | 41 tests passed in 6.154 seconds |
| Installed 0.0.10 wheel | 90 gates passed through 104 commands |
| Pinned historical compatibility | 4 pinned-reference and 28 current checks passed |
| Large actual validator/reassessment | 64,763,485 raw bytes; 61,116,553 canonical bytes; all 4,000 observations retained |
| Full frozen regression | 692 tests passed in 34.762 seconds; all 89 captured inputs unchanged |

## Exact records and retained failures

- [Baseline commands and unchanged inputs](validation/execution-provenance-baseline-0.0.9-2026-12-13.json).
- [Frozen integrated regression](validation/test-summary-execution-provenance-0.0.10-2026-12-13.json), [full unittest output](validation/unittest-execution-provenance-0.0.10-2026-12-13.txt) and [project checks](validation/project-execution-provenance-0.0.10-2026-12-13.txt).
- [Scenario evidence](validation/EXECUTION-PROVENANCE-SCENARIOS-2026-12-13.json).
- [First adversarial run](validation/execution-provenance-adversarial-first-2026-12-13.json): 39 methods; one test-harness field error in the preservation test. The established journal exposes `attempt.receipt.outcome`, not `attempt.status`. The test was corrected without altering old ledger behavior.
- [Reproduced malformed-input defect](validation/execution-provenance-malformed-first-2026-12-13.json): two targeted methods found two subcase errors when a receipt status was a list or object. The new pure validator raised TypeError at dictionary membership. An explicit string guard now produces its fixed provenance error; the CLI already used its generic safe failure path.
- [Corrected independent run](validation/execution-provenance-adversarial-corrected-2026-12-13.json): 41 methods passed, including preservation and malformed-container cases.
- [Assessment bounds and actual large reassessment](validation/ASSESSMENT-BOUNDS-2026-12-13.md) with [exact measurements](validation/ASSESSMENT-BOUNDS-2026-12-13.json).
- [Installed-package record](validation/package-execution-provenance-0.0.10-2026-12-13.json).
- [Historical execution record](validation/historical-compatibility-0.0.10-2026-12-13.json).

The earlier [0.0.9 report](archive/TEST-RESULTS-0.0.9.md) retains its results,
with relative links adjusted for its archive location. Old draft plans and
research results remain historical, not retroactively relabelled as executions.

## Boundary

The [separate descriptor](EXECUTION-PROVENANCE.md) binds exact supplied local
artifacts. Default validation does not verify observation meaning. Explicit
current reassessment checks the entire canonical result, including all failed,
rejected, retry and replay receipts. Producer build remains declared or unknown;
current executed build and historical ingestion remain unknown. Source
verification, runtime attestation and ledger reverification remain false.
No existing identity, ledger schema, historical document, legacy timestamp
profile or fixed bridge inventory was modified.
