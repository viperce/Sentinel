# LibreNMS synthetic scenario validation — 13 December 2026

## Scope and source grounding

This independent scenario increment implements small entirely synthetic local
recordings and meaningful public-API tests for the [frozen schema-1 contract](../LIBRENMS-RECORDINGS.md).
It does not operate a LibreNMS service, perform a live capture, infer a source
generation, modify an incident or use the authentication ledger.

Fixture field choices were checked against the already reviewed pinned
[AlertFault model](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/app/Models/AlertFault.php)
and [API documentation](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/doc/API/Alerts.md).
The official repository interface returned blobs
`71bba699eebed472aca06658666fb04ae67d7ec3` and
`a38e7eaabebbb6fd35872e1713fedf9480963461` respectively. Source examples were not
copied into fixtures. In particular, their old dates/hostnames and inconsistent
single-alert count were not used as test truth. All values were constructed by
the explicit [test helpers](../../tests/librenms_support.py).

## Executable fixtures

| Fixture | Entries / unique attempts | Accepted / failed / rejected unique attempts | Observations | Distinct raw bodies / bytes |
| --- | --- | --- | ---: | --- |
| [complete](../../fixtures/librenms/complete/manifest.json) | 2 / 2 | 2 / 0 / 0 | 7 | 2 / 3,400 |
| [history](../../fixtures/librenms/history/manifest.json) | 6 / 6 | 6 / 0 / 0 | 9 | 4 / 3,169 |
| [attempts](../../fixtures/librenms/attempts/manifest.json) | 11 / 10 | 4 / 5 / 1 | 3 | 4 / 1,326 |

The original draft plan remains byte-unchanged. The fixtures above are accepted
manifest/body examples, while the research draft remains historical evidence.
They do not turn the draft's original planned status into a claimed past run.

The complete fixture contains one device and six distinct faults covering all
six state values. The poll age is exactly **3,601,000,000 microseconds** against
the device attempt's end time, exceeding the explicit 300-second threshold.
The recent capture/ping cannot refresh it. Supported string/integer fault flags
remain original fields as well as normalized values; no constraints between
state/open/alerted are invented.

The history fixture has three configuration versions: a visibility change under
the same generation, then an explicit generation change. Device renaming leaves
entity identity unchanged; the explicit generation changes it even when body
bytes are unchanged. A missing prior fault is not resolved; a new native fault
ID remains a separate entity despite matching its earlier device/rule/entity
context. Configuration, lifecycle and original evidence documents remain exact.

The attempts fixture retains ordered timeout/HTTP/partial/unknown/source-error
failures, successful retries, exact replay, retirement and reactivation. The
first accepted device attempt remains `devices-3` for its later retry root.
Earlier failed receipts and their replays are not retroactively relabelled as
successful. An unseen device reference stays unresolved. An empty accepted
response emits nothing and cannot remove the earlier three observations.

## First focused execution

Command, from the repository root:

```bash
python3 -m unittest discover -s tests -p test_librenms_scenarios.py -v
```

The captured interpreter argv uses the environment's exact Python executable;
the JSON record retains that path, full Python/platform/SQLite versions and the
working directory. Starting Git head was
`af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da`; this is a working candidate run before
the final 0.0.9 version/build freeze, not a claim that the starting commit already
contained these additions.
The recorded module-version fingerprint matches the starting **0.0.8** metadata;
final 0.0.9 integrated/package checks capture the later version explicitly.

Result:

```text
Ran 26 tests in 0.052s

OK
```

Subprocess exit was **0**, wall time **0.144507 seconds**, and all 38 captured
runtime/test/fixture source hashes matched before and after execution. There
were no failed tests, errors or skips. The [exact first-run JSON](librenms-scenarios-first-2026-12-13.json)
contains complete stdout/stderr, argv and both sets of fingerprints. It remains
the original record even if later integrated checks capture a newer candidate.

## What the tests establish

The 26 methods check full manifest preservation; exact raw lengths/SHA-256 and
JSON Pointers; separately labelled canonical item hashes; stable identity across
renaming and supported scalar representation changes; distinct identities across
scope/source/generation; item reordering without identity collision; all six
fault states and independent flags; old/null/future poll freshness; a one-
microsecond threshold boundary; ISO-offset and explicit-UTC naive profiles;
missing time-basis rejection; exact null/optional-date behavior; omitted/narrowed
queries, legacy aliases and unsupported paging; ordered failure/retry/replay
accounting; root-wide first successful attempt on branched retries; explicit
retirement/reactivation; sequence-defined context despite reversed capture
clocks; empty successful queries; unresolved fault references; atomic malformed
JSON/count rejection; deterministic output; and read-only file loading.

Every scenario retains unknown population and transition coverage, false
cross-endpoint snapshot/authentication/origin-verification claims and an empty
incident-actions list. Unlisted local files are not loaded. Inputs and committed
raw fixtures remain unchanged by assessment.

Malformed manifests, other scalar aliases, depth/byte/count boundaries, forbidden
secret-shaped fields, symlinks, no-overwrite CLI output and adversarial bypasses
are assigned to the separate contract review. This scenario run is not itself a
claim that every L01–L12 negative boundary has been executed; the final test report
must combine the independently recorded gates accurately.

## Decisions, corrections and limitations

No scenario suite failed before this first successful execution. Before running,
the implementation clarified branched retry semantics: A fails, B succeeds as a
retry of A, and C directly retries A; C retains B as the first success known for
that root. Earlier A and a replay of A remain unchanged. The test was added after
that clarification and passed on its first execution. It is not described as a
failed experiment.

No runtime source or Git ref was edited by the scenario author. The public API
was exercised directly and through the local loader; package execution remains
a separate validation step. No PHP/API/poller behavior, real-data provenance,
production coverage, incident quality, Windows execution or durable database
integration is established by these synthetic checks.
