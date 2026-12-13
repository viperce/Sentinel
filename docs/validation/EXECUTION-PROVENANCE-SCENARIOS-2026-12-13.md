# Optional provenance scenarios — 13 December 2026

The first focused run of the new synthetic scenario suite passed **16 tests in
0.180s**, exit **0**. There were no unexpected failures or unsuccessful runtime
experiments in this focused scenario task. Exact stdout, stderr, command and
observed source/fixture fingerprints are retained in
[EXECUTION-PROVENANCE-SCENARIOS-2026-12-13.json](EXECUTION-PROVENANCE-SCENARIOS-2026-12-13.json).

```sh
python3 -m unittest discover -s tests -p 'test_execution_provenance_scenarios.py' -v
```

The output was captured to `provenance-scenarios-first.stdout` and
`provenance-scenarios-first.stderr` in the scratch session directory. `unittest`
prints its successful verbose report to stderr; stdout was empty. The JSON
record preserves that actual stream placement rather than treating nonempty
stderr as a failure. File fingerprints were observed after the run and are not
an attestation of executed code.

## Covered cases and trust boundaries

| Planned case | Executed scenario evidence |
| --- | --- |
| P01 | Omitted optional descriptor and explicit unknown build both preserve exact subject references, current verifier unknown, historical ingestion unknown and false assurance claims |
| P02 | Two explicitly declared fictional inventories differ in provenance digest while assessment, observation/entity/configuration identity and raw references remain unchanged; supplied fictional module bytes can match without becoming runtime attestation |
| P03 | Exact complete/history/attempts fixtures retain every configuration, lifecycle operation, attempt, failure, retired-source rejection, retry root, first-success value and replay; all-failed input remains a meaningful zero-observation subject |
| P05 | Pretty/compact artifacts have different original byte hashes but equal complete canonical content; original manifest whitespace changes its raw reference without altering identities; Boolean/integer/float values have distinct canonical references |

The tests also establish the deliberate distinction between artifact binding and
semantic reassessment. A coherently rebound assessment with changed selected
device fields passes supported structural inspection only with
`assessment_semantics=not_reassessed`; the unchanged public LibreNMS assessor
rejects that semantic difference in reassessment mode. A supplied producer
label, future descriptive timestamp, Git revision, dirty flag, wheel reference
or environment label never attributes historical ingestion or identifies the
currently running verifier build.

Ten small static assessment/descriptor artifacts and an exact reference index
are saved in [`fixtures/execution-provenance`](../../fixtures/execution-provenance/README.md).
They total **151198 artifact bytes** before the separate index and README.
The original LibreNMS recordings, bodies and existing tests were not modified.
The golden assessments were generated using the unchanged 0.0.9 public assessor;
each fixture is compared against its exact serialized output. Synthetic module
bytes are explicit comment strings, never a scan of the checkout or imported
descriptor-named code.

This record covers these 16 new scenario methods. It does not replace the
independent adversarial P04/P05/P07/P08/P10 cases, P06/P09 preservation checks,
full regression suite, installed-package verification, remote checkpoint
verification or a production audit. The separate
[assessment-size record](ASSESSMENT-BOUNDS-2026-12-13.md) measures full-capacity
source observations and exercises the actual provenance reassessment API with
the large accepted artifact.
