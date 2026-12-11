# Offline core hardening review — 2026-12-11

## Delivered

Owned files changed: `sentinel/replay.py`, `sentinel/__init__.py`, and new `tests/test_replay_security.py`. Original `tests/test_replay.py` is retained unchanged. No network operations, live collectors, remediations, dependency installations, or GitHub writes were performed by this subtask.

The v2 event schema is unchanged. Public APIs are `Event`, `parse_event`, `parse_timestamp`, `event_to_record`, `event_key`, `canonicalize_events`, `strict_json_loads`, `load_events`, `evidence_ref`, and `analyse`.

- `analyse` now validates direct Event objects, normalizes offsets to UTC, sorts input and removes identical source-scoped duplicates. A caller can no longer accidentally inflate detections by passing an unsorted or duplicate iterable. Conflicting duplicate identities fail explicitly.
- Iterable work is bounded by 10,000 input occurrences, including duplicates. File replay also caps physical lines including blank lines and uses bounded reads.
- Normalized replay records are capped at 16 KiB per physical line. The generic strict JSON decoder defaults to 16 KiB; adapters can explicitly choose a bound up to 1 MiB. JSON container nesting is capped at 64 independent of Python's recursion settings. Duplicate keys (at any depth), nonfinite constants, overflow-to-infinity floats, malformed text, non-UTF-8 bytes and oversized inputs are rejected.
- Normalized identity strings reject leading/trailing whitespace, blank values, overlength values, terminal controls, Unicode bidi/zero-width controls, lone surrogates and Unicode line/paragraph separators. Legitimate Unicode letters are preserved, not stripped or silently case-normalized.
- Timestamps use an explicit profile: uppercase RFC3339, known offset, at most six fractional digits, valid calendar values and UTC at/after the Unix epoch. Unknown `-00:00`, leap seconds, silent precision loss, offset coercions, pre-epoch values and UTC-conversion overflow are rejected. The epoch floor is a project profile choice, not a claim about the RFC standard. There is no clock-dependent future cutoff.
- Equal-timestamp success/failure records no longer derive chronology from event IDs. Successes consume preceding failures first; simultaneous failures can contribute only to a later success. Ten-minute window bounds are inclusive and microsecond-tested. An intervening success resets the earlier failure sequence.
- Failure queues use deques with amortized constant-time expiry rather than scanning the entire queue on every incoming failed login.
- Findings include deterministic `finding_id` values (`sha256:` plus 64 hexadecimal digits) and `rule_version: "0.0.3"`. IDs incorporate canonical evidence contents and rule version. They are reproducibility digests, not signatures or immutable chain-of-custody guarantees.
- CLI validation failures never echo payload fragments. Filesystem failures omit the supplied path from the message.

## Verification

Command executed in project root: `python3 -m unittest discover -s tests -v`.

Python runtime: 3.12.16. Final core-only suite result at this checkpoint: **47 tests passed** (18 retained baseline tests, 29 new tests), reported runtime 0.024 seconds. Some tests contain multiple relevant adversarial subcases. This count excludes later tests other contributors may add.

A deep-JSON regression initially failed because this interpreter accepted 2,000 nested containers without hitting its recursion guard. An explicit depth-64 preflight guard fixed the underlying risk; a separate regression confirms delimiters inside quoted JSON strings do not trigger that guard.

## Integration review findings sent to parent

The first adapter draft had five points to resolve or document:

1. Explicitly pass its 64-KiB record limit into `strict_json_loads`.
2. A frozen SourceConfig containing mutable dicts can have its bindings changed without updating its fingerprint. Freeze deeply or revalidate/recompute at the load boundary.
3. Hashing the literal source timestamp creates distinct observation IDs for semantically equivalent serialization (`Z` versus `+00:00`, varying fractional precision). Normalize ID time representation while retaining the seventh Windows 100-nanosecond digit, or explicitly record the limitation and avoid a general deduplication claim.
4. Align config/display-label text validation with normalized identity handling of Unicode control characters.
5. Existing bounded reads, line/record counts, explicit skip reasons and rejection counts are good foundations. No live source authentication is provided by offline config mappings.

## Deliberate remaining limits

This is bounded offline replay, not a streaming detector or an implementation of multi-tenant authentication. Source/scope mappings still need a trusted ingestion boundary. Different adapters can report the same underlying observation under different source IDs; cross-source suppression must wait for trustworthy observation provenance and should not guess from equal usernames/IPs/time. Detection rules remain illustrative. No recall/precision, real-traffic throughput, live Wazuh compatibility, exploit resistance or superiority over other platforms is established by these tests. The schema is not OCSF.
