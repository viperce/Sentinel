# Entirely synthetic LibreNMS local recordings

These schema-1 recordings were constructed for offline Sentinel tests from the
[recording contract](../../docs/LIBRENMS-RECORDINGS.md). They contain no real API
capture, credential, host or organisation data. Their fixture-author declarations
are explicit assertions; the parser does not authenticate synthetic origin.

The adjacent `PLAN-DRAFT.json` remains the original unexecuted research plan.
It is historical design evidence, not an accepted recording manifest. The
executable manifests are inside the directories below.

| Recording | Unique attempts | Replay entries | Bodies | Accepted / failed / rejected | Observations |
| --- | ---: | ---: | ---: | --- | ---: |
| `complete/manifest.json` | 2 | 0 | 2 | 2 / 0 / 0 | 7 |
| `history/manifest.json` | 6 | 0 | 4 | 6 / 0 / 0 | 9 |
| `attempts/manifest.json` | 10 | 1 | 4 | 4 / 5 / 1 | 3 |

`complete` has one device and six distinct faults sharing one device/rule,
covering upstream states 0–5. Its device poll is old even though the captured
request and ping are recent. The faults deliberately preserve independent
`state`, `open` and `alerted` fields and mixed supported scalar representations.

`history` preserves a device rename under the same native identity, distinct
per-entity faults and a later recurrence with a new native fault ID. Three
configuration versions record a visibility change and an explicit generation
switch. The latter changes identity while reusing the same source body bytes;
earlier observations retain their original context. Four bodies serve six
separate polls.

`attempts` retains a timeout, HTTP 403, successful retry, exact replay, partial
fault response followed by success, an attempt while retired, explicit
reactivation, unknown transport completion, a source error and an empty visible
device response. The successful fault references an unseen device. Its reference
remains unresolved; no inventory row is invented. Earlier failed receipts retain
their original first-success knowledge when a later retry succeeds.

All three preserve unknown population/transition coverage, an explicitly false
cross-endpoint snapshot claim and no incident actions. Raw body SHA-256/length
and item JSON Pointers remain distinct from canonical parsed-item fingerprints.
The command performs no network requests, recovery/deletion inference, automatic
generation inference or authentication-ledger import.

From the repository root:

```bash
python3 -m sentinel librenms assess --manifest fixtures/librenms/complete/manifest.json --artifacts fixtures/librenms/complete
python3 -m sentinel librenms assess --manifest fixtures/librenms/history/manifest.json --artifacts fixtures/librenms/history
python3 -m sentinel librenms assess --manifest fixtures/librenms/attempts/manifest.json --artifacts fixtures/librenms/attempts
python3 -m unittest discover -s tests -p test_librenms_scenarios.py -v
```

The first focused scenario execution passed 26 tests in 0.052 seconds, with no
failure, error or skip. This is a synthetic candidate check, not validation of a
live LibreNMS installation. The [scenario review](../../docs/validation/LIBRENMS-SCENARIOS-2026-12-13.md)
and [exact first-run record](../../docs/validation/librenms-scenarios-first-2026-12-13.json)
retain its output and source hashes. Current integrated/package results are
recorded separately in the main test report.
