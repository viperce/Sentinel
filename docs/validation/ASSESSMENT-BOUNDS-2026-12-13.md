# LibreNMS assessment-size experiment — 13 December 2026

## Decision and evidence boundary

Freeze the optional execution-provenance profile's **assessment artifact and
canonical-result limits separately at 134217728 bytes (128 MiB)**. This is an
explicit admission limit for the new validator, not a change to existing
LibreNMS recording limits. Over-limit artifacts or canonical expansions must
fail without truncating observations, receipts, histories, bodies or fields.

The largest measured valid synthetic case produced **61116553 canonical ASCII
bytes** and **64763485 pretty ASCII bytes including the final newline**. Its
compact UTF-8 representation was **28308313 bytes**. Repeated selected Unicode
strings and repeated request/context history explain why a 4-MiB raw-body
budget cannot serve as an assessment budget. The proposed 128-MiB ceiling leaves
69454243 bytes above the largest measured standard CLI rendering.

These measurements are deliberately large stress samples, **not a proof of the
absolute largest possible valid assessment**. Nor do they bound process RSS,
Python object overhead, every alternate serializer or arbitrary whitespace.
The separate fixed cap rejects excessive whitespace and canonical expansion
even if the parsed content would otherwise be valid. Count canonical output
incrementally before joining or comparing a potentially over-limit byte string.
Changing the parser, projection, accepted field lengths, manifest grammar or
encoding requires a new sizing review. Existing `replay.strict_json_loads` bounds
remain unchanged.

## Reproduction

From a checkout, with Python 3.11+ and the standard library:

```sh
python3 scripts/check_assessment_bounds.py
python3 scripts/check_assessment_bounds.py --validate-provenance
```

The script generates explicitly synthetic inputs in memory, calls the public
`sentinel.librenms.assess_recording` API, then incrementally counts and hashes
three complete JSON encodings. The optional `--validate-provenance` additionally
passes the largest sample through the real optional-provenance inspector with
reassessment and the actual, unpatched 128-MiB limits. It prints the small JSON measurement record,
never the large assessments or raw bodies. It has no collector, network request,
ledger write, incident action, external fixture dependency or output overwrite.

The executed session command was:

```sh
python3 /workspace/scratch/44a6a7fafff6/Priory-Sentinel/scripts/check_assessment_bounds.py --validate-provenance > /workspace/scratch/44a6a7fafff6/provenance-session-0.0.10/assessment-bounds-provenance.json 2> /workspace/scratch/44a6a7fafff6/provenance-session-0.0.10/assessment-bounds-provenance.stderr
```

**Exit 0; stderr 0 bytes.** The exact stdout is retained in
[ASSESSMENT-BOUNDS-2026-12-13.json](ASSESSMENT-BOUNDS-2026-12-13.json), including
source/script fingerprints, original manifest/body fingerprints, all counts,
serialized-result hashes, component sizes and per-case elapsed times.
This final command was run from the scratch session directory, demonstrating
that the script does not depend on the checkout being its current directory.

The actual large-artifact provenance call **passed in 3.619754s**, reporting
`reproduced_by_current_verifier`, the exact 61116553-byte canonical reference,
the original 64763485-byte artifact reference, all 4000 observations and complete
failure/retry/replay accounting. All builds remained unknown; all assurance
claims remained false. The exact result and then-observed runtime source hash
are retained in the JSON record. A source hash in a test record is not an
executed-code attestation.

## Input allocation

Each accepted sample has all **4000 observations**, **64 attempt entries**,
**16 configurations**, **32 lifecycle operations**, four exactly **1048576-byte
bodies** (4194304 bytes aggregate), and a manifest of exactly **65536 bytes**.
ASCII whitespace padding is valid original evidence; hashes retain it. It does
not inflate a parsed field or create observations.

Scope, source instance, generation, visibility profile, fixture author and
attempt IDs use their full 64-character ASCII limits. Body basenames use the
full 64-character stem plus `.json`. Native IDs are 19-character decimal
strings. Accepted capture timestamps retain six fractional digits and an
explicit numeric offset; original source timestamps use the relevant maximum
supported profile width. Source dates and capture dates are synthetic extremes,
not wall-clock observations or evidence of real collection.

The fault cases use both `entity_type` and `entity_key` at 256 Unicode scalar
characters, with optional `first_seen` present. Each character is U+1F642, a
permitted graphic astral character: 4 bytes in raw UTF-8, 12 ASCII bytes in the
canonical surrogate-pair escape. Both strings are retained in original `fields`
and normalized `values`, creating four repeated escaped strings per observation.
Fault state `2` exercises the longest state label, `acknowledged`.

The device case uses the 255-character hostname limit and the same Unicode
character. It supplies three maximum-width source timestamps plus required null
`last_poll_attempted`. The synthetic epoch-to-year-9999 interval gives a long
integer poll-age representation. This remains source poll-age accounting,
not a health claim.

All configurations are explicitly introduced at sequence boundary 0. Eight
retire/reactivate pairs at that same boundary preserve lifecycle history while
the final active revision applies to every generated attempt. There is no
generation inference from time or native IDs.

| Case | Allocation and preserved history | Canonical ASCII bytes | Compact UTF-8 bytes | Pretty ASCII + newline bytes |
| --- | --- | ---: | ---: | ---: |
| `faults_all_limits` | 32 attempts × 63 items plus 32 × 62; all 64 accepted | 61057357 | 28289357 | 64704363 |
| `devices_all_limits` | Same allocation; all 64 accepted | 34625357 | 18305357 | 37804363 |
| `faults_unicode_rejected_query` | 62 × 64 items plus 32 items; 63 accepted and one rejected request | 61115020 | 28308348 | 64762153 |
| `faults_failure_retry_replay_query` | 59 × 67 items plus 47 items; 60 accepted, one transport failure, one rejected request and two exact replays | 61116553 | 28308313 | 64763485 |

The latter two cases allocate remaining manifest space to Unicode query values
on a deliberately rejected request. The request validator permits at most 12
entries but only ten distinct allowed query keys; strict duplicate rejection
prevents inventing 12 distinct supported keys. Each allowed value remains at
most 256 characters. The script fills available UTF-8 manifest bytes without
exceeding that limit. These unsupported pinned requests are preserved as
`request_profile_unsupported` rejections, never projected as accepted responses.

The final case retains the original failed receipt with unknown first success,
its exact later replay with the same historical value, successful retry
observations, an accepted-attempt replay with no new observations, and the
independent rejected request. All four cases explicitly assert unknown
population/transition coverage, no cross-endpoint snapshot, false upstream
authentication/synthetic-origin verification, and empty incident actions.

## Observed refusals and unsuccessful experiments

The script executes four deliberate invalid-capacity probes. Each returned its
expected fixed safe error code; these are successful refusal checks, not
unexpected test failures. No partial assessment is accepted:

| Probe | Observed code |
| --- | --- |
| 65537-byte manifest | `manifest_bytes_limit` |
| 1048577-byte body | `body_bytes_limit` |
| 65537-byte canonical item | `canonical_item_bytes_limit` |
| One extra item in a body reused by 16 attempts, giving 4016 item occurrences | `total_items_limit` |

The initial exploratory run, before exact-limit manifest whitespace and history
allocation were added, also exited 0. It measured 61057357/64704363 canonical/
pretty fault bytes and 34625357/37804363 device bytes. The final reproducible
record supersedes those preliminary hashes because it deliberately changes the
original manifest bytes while preserving the parsed manifest. No unsuccessful
runtime experiment occurred during this measurement task. Two overly broad
source-read tool displays were truncated; focused reads resolved that inspection
limitation before the experiment. No result is inferred from truncated output.

## Limits of this evidence

This experiment validates actual maximum counts and maximum selected-field
lengths together in synthetic public-API assessments. It does not prove an
optimal allocation of every legal input or a production throughput/memory
budget. Per-case elapsed times are local observations, not a benchmark promise.
The script's local 128-MiB assertion and optional actual validator call ensure
the measured samples fit the chosen profile; separate execution-provenance tests
must verify exact-limit acceptance and overflow refusal. This experiment does not authenticate a build,
prove a descriptor's producer executed any code, capture a current process, or
attribute historical ingestion to a current package.
