# Independent Windows source-time compatibility review — 2026-12-12

## Scope and decision

Reviewed the collection-only change against baseline
`fac2928ed9e4c1b55daa936e586a3c856124a48d` (0.0.5). The parent verified 331
baseline tests before editing. This work owns the independent regression file
`tests/test_timestamp_compatibility.py`; it does not modify the runtime adapter
or journal. The source-shape evidence and original rejection probe are retained
in [the Wazuh collection-contract note](../research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md).

The implemented boundary matches [the compatibility decision](../TIMESTAMP-COMPATIBILITY.md):
accept only eight/nine ASCII fractional digits whose digits after the seventh
are zero, only for Wazuh **original source time in the collection path**.
The helper copies the affected object path and supplies an equivalent
seven-digit spelling to the unchanged legacy parser. It also uses that copied
view for the envelope's seventh-digit extraction. Original input bytes and
their line/file fingerprints remain untouched.

No additional runtime defect was found in this focused review. This is internal
independent work-stream testing, not an external audit or live Wazuh validation.

## Risks checked

The pre-change code derived canonical collector IDs in the legacy normalizer
and separately extracted the envelope tick from the raw seven-digit spelling.
Widening only one of those paths would lose the tick or make equivalent inputs
disagree. The reviewed implementation normalizes one copied view for both paths
while retaining raw evidence references separately.

Changing `COLLECTION_VERSION` without dual-version verification would change
batch identities and reject earlier summaries. The acceptance extension leaves
the stored identity/schema constants unchanged. Four literal event/batch
fingerprint pairs from the 0.0.5 fixtures are retained as regressions, including
zero fractional digits, seven zero digits, a nonzero seventh tick and the
largest possible seventh tick. Every already supported fractional width is also
compared against the unchanged legacy normalization result.

Unsupported event kinds historically skip before validating time. The helper
therefore does not independently reject an unrecognized spelling or malformed
shape. It passes these through to the existing parser, preserving skip-versus-
rejection accounting. Receipt time and normalized-v2 event time retain their
separate stricter profiles.

| Checked behavior | Expected and observed result |
|---|---|
| Seven, eight and nine equivalent fractional digits | Same canonical collector event, seventh tick and projected original observation |
| Equivalent UTC, positive-offset and negative-offset spellings | Same instant and identity |
| Smallest nonzero tick and `.999999900` | Tick 1/9 retained; no rounding into another microsecond or second |
| Multiple wrapper/rule deliveries of one original | Separate line hashes and delivery records, one original observation |
| Padded text with different whitespace/line endings | File/line SHA-256 values describe the exact original bytes |
| Direct normalization of a supplied nested record | Caller data remains equal to its pre-call copy |
| Nonzero precision beyond 100 ns | Rejected, including a nonzero eighth digit followed by zero |
| Ten or more fractional digits, even all zeros | Rejected; no unbounded trailing-zero trimming |
| Non-ASCII digits, invalid dates/offsets, unknown `-00:00`, pre-epoch or trailing data | Rejected through the existing supported-time boundary |
| Padded wrapper receipt or normalized-v2 time | Still rejected by those unchanged profiles |
| Padded timestamp in the top-level legacy adapter | Still rejected by both direct normalization and legacy file import |
| Unsupported event types or non-Windows records | Preserve skipped accounting, including malformed source times |
| Wrong manager/agent/computer/provider/channel/account | Still rejected despite a supported padded time |
| Same original forwarded by different collector agent IDs | Preserved collector identities and one shared original observation |
| Different seventh ticks for the same original key | Conflict within a batch or failed journal attempt; no replacement of old evidence |
| Padded retry after a failed attempt | Adds delivery/attempt history but no new original, freshness or failure recovery |
| Three padded copies of one failed login followed by success | Two originals and no manufactured authentication-sequence finding |
| Configuration A → B → A with different timestamp spellings | Retry memory persists; no current-period freshness from old originals |

Historical schema-1/schema-2/legacy ledger differential verification is a
separate parent-coordinated work stream. These 23 tests do not substitute a
newly generated ledger for that frozen-baseline exercise.

## Executed validation

Initial focused run after the implementation became available:

```text
python3 -m py_compile tests/test_timestamp_compatibility.py
python3 -m unittest discover -s tests -p test_timestamp_compatibility.py
Ran 23 tests in 0.129s
OK
```

The final focused run added unknown-offset, invalid offset-minute and
pre-Unix-epoch cases within the existing malformed-time test:

```text
python3 -m unittest discover -s tests -p test_timestamp_compatibility.py -v
Ran 23 tests in 0.135s
OK
```

All commands exited 0; zero failures, errors or skips. No unsuccessful new
focused test run preceded these results. The original seven-versus-nine-digit
rejection remains documented as the baseline compatibility limitation. New
negative cases are expected rejection/conflict checks, not unrecorded test
failures. Runtime was Python 3.12.16 on the available Linux host; no network
service, production data or paid runtime was used.

The review compared current `adapters.py`, `replay.py` and `journal_v1.py` bytes
directly against their files at the pinned 0.0.5 commit. All three matched.
The parent owns final source fingerprints, full-suite execution, package
validation, GitHub checkpoints and the continuation prompt.

## Interpretation and remaining limits

This change expands accepted spelling, not physical timestamp precision or
clock accuracy. The detector still operates at microsecond resolution; the
seventh tick remains evidence/conflict context and does not establish ordering
inside a tied detector microsecond. Scope, source generation and canonical
identity remain configured assertions. No automatic reset inference, source
authentication or complete-coverage claim was added.

An earlier rejected padded file can be deliberately imported again under the
new compatibility behavior. The earlier receipt must remain unchanged, and
the new attempt records its own result. Current receipts do not contain an
independent parser-build fingerprint; the decision and exact code/test hashes
are recorded externally in the repository's validation history. That limit
should remain explicit before a future live transport or broader parser-profile
versioning design.
