# Read-only bundle verification — 12 December 2026

Added [bundle_verify.py](../../sentinel/bundle_verify.py) and
[23 focused regressions](../../tests/test_bundle_verify.py) to close the next
concrete offline gap after bridge publication: a reader can now check the
completion marker, exact member bytes and their internal semantic consistency.

**The first focused run passed all 23 tests in 0.055 seconds**, with zero
failures, errors or skips. No unsuccessful focused run preceded that result.
Expected negative cases are described below; their refusals are passing tests.

## Read boundary and result

```python
verify_bundle(path: pathlib.Path) -> dict
```

The verifier requires an existing directory whose final path component is not
a symlink. It reads only `completion.json` and the four fixed members:
`manifest.json`, `measurements.jsonl`, `provenance.json` and `assessment.json`.
It never scans the directory, chooses paths from telemetry or creates output.
Extra unlisted files, including a FIFO exercised by the tests, are not opened
or assessed.

The completion marker has an exact schema-1 contract, complete status, the
`sentinel-capture-bridge` format, four byte/hash descriptors, their total and
`byte_inventory_only: true`. Duplicate JSON keys, malformed types, unsupported
versions and inventories containing extra/missing/path-like names are refused
before reading members. JSON formatting of the marker may differ while its
strict decoded contract remains valid; the reported completion hash always
covers the exact observed bytes.

Each declared member is read as a bounded regular file, through the existing
nonblocking/no-leaf-symlink loader, then matched to its declared size and
SHA-256. The verifier calls the strict bridge provenance validator, which
checks manifest/measurement/assessment relationships, historical source and
first-committing-attempt bindings, explicit request context and reassessment.
Recalculating the outer marker's hashes cannot bypass those semantic checks.

After semantic validation, the verifier reads the completion marker again.
Changed bytes, a missing marker or a changed directory identity cause refusal.
The returned result contains:

```json
{
  "status": "bundle_consistent",
  "verification": "internal_consistency",
  "ledger_reverified": false,
  "scope": "selected scope",
  "source": "selected source",
  "measurements": 3,
  "retained_attempts": 1,
  "state_sha256": "retained logical snapshot fingerprint",
  "evaluation_id": "retained evaluation fingerprint",
  "coverage": "unknown",
  "real_capture_executed": false,
  "completion_sha256": "fingerprint of the observed marker bytes"
}
```

The sample numeric counts above are the executed small fixture's counts; the
fingerprint placeholders are explanatory, not a reusable valid output. The
root work stream adds and validates the corresponding `capture verify-bundle`
CLI entry and records final integrated/package results separately.

## Bounds

| Input | Maximum |
|---|---:|
| Completion marker | 16,384 bytes |
| Manifest | 65,536 bytes |
| Measurements | 1 MiB |
| Provenance | 16 MiB |
| Assessment | 1 MiB |
| Combined declared members | 20 MiB |

Member declarations are checked before member reads. The loader also checks the
actual regular-file size and limits the subsequent read, so a changed or
incorrect size assertion cannot trigger an unbounded read. The existing
provenance/capture record-count, depth and schema limits remain in force. The
aggregate-limit test deliberately lowers the limit below a valid fixture size
to exercise that guard; the current individual maxima sum to less than 20 MiB.

## Executed regressions

Command, from the repository root:

```text
python3 -m unittest discover -s tests -p test_bundle_verify.py -v

Ran 23 tests in 0.055s

OK
```

The fixture is an actual generated synthetic Wazuh collection ledger with
three retained deliveries and two original observations. Its bridge request
binds the verified snapshot fingerprints and an explicit synthetic declaration.
The verifier consumes a normally published four-member bundle.

Verified boundaries include:

- Successful verification preserves all five bundle-file byte strings and the
  separately retained source ledger bytes. The result exactly reports internal
  consistency and `ledger_reverified: false`.
- A successful run with socket creation, journal snapshot calls and directory
  scans forbidden. Only marker/member fixed names were observed; the marker
  was read twice, last after semantic verification.
- Incomplete/malformed markers, wrong versions/types/status, duplicate keys,
  non-finite input, exact inventories, descriptor bounds, combined totals,
  missing members and same-size hash changes.
- Actual oversized regular files, leaf symlinks, directories in place of files
  and FIFOs without writers. These refusals did not wait for FIFO input.
- Unknown extra files and an extra FIFO are ignored without being represented
  as checked or approved.
- False coverage, changed request bindings, different phase explanations and a
  later local-attempt time. Tests update applicable member/marker hashes and,
  for semantic cases, the dependent assessment before verifying refusal.
- A marker changed or removed between reads. A separate race simulation
  replaces the directory with a new directory containing exactly the same
  member and marker bytes; the changed directory identity still causes refusal.

Module compilation and `git diff --check` also passed. No existing contract or
publication runtime file was modified by this work stream.

## Limitations

The verifier does not open or reverify the original ledger and cannot establish
that the retained snapshot fingerprint originated there. It does not classify
input as synthetic, authenticate the declaring operator, create native capture
evidence or establish real coverage. A writer controlling all bundle contents
can construct a self-consistent replacement; this is local consistency rather
than a signature or immutable custody mechanism.

Operator-selected parent directories remain trusted. The second marker read
and directory identity check detect the exercised changes, but do not provide
an atomic filesystem snapshot or protection against a hostile owner changing
files and restoring their earlier bytes between observations. Later file
changes can invalidate a previously successful result. Extra directory entries
are deliberately outside the verified inventory.

Tests ran on the available Python 3.12.16/Linux host. Actual Windows behavior,
power-loss durability and adversarial filesystem-owner races remain unverified.
No network service, real telemetry, paid resource or Git write was used by this
work stream. Timings describe this small development fixture, not throughput.

## Frozen implementation fingerprints

```text
sentinel/bundle_verify.py
5,923 bytes
SHA-256 988e3da21679f8f67f418bc1d74a32bd49cf1a06827995868cc69560dbe1824f

tests/test_bundle_verify.py
17,551 bytes
SHA-256 e81f988c1ca845021a16ee84db67811751ed24b8a3e1916cef8f1a5f485fb996
```

The earlier bridge-contract module and tests retain their recorded fingerprints
from [their own validation note](BRIDGE-CONTRACT-2026-12-12.md).
