# Independent adversarial integration review

Date: **2026-12-11**. Scope: the new bounded local-file adapters, replay core, SQLite evidence handling, standalone HTML report and CLI. Review used source inspection plus synthetic adversarial inputs. No live services, production records, external connections or package installations were involved.

## Outcome

**The 12 final independent regressions pass.** Several correctness and integrity defects were found during development, reported to the implementation owner, and corrected. No remaining blocking issue was observed in the reviewed offline flows. This is a focused engineering review of a prototype, not a complete security audit or an endorsement for production.

The final regressions are in `tests/test_independent_review.py`, added by the independent reviewer with the implementation owner's approval. The implementation files were not edited by this reviewer. Earlier exploratory checks are retained outside the repository under `review-tests/` for session continuity; overlapping cases were not copied wholesale into the permanent suite.

Run from the repository root:

```sh
python3 -m unittest discover -s tests -p test_independent_review.py -v
```

Observed result: **12 tests, 0 failures, 0 errors**. The execution reported 0.033 seconds; that is test-run duration, not an ingestion or detection benchmark. The coordinating agent should run the full suite after all concurrent edits are complete.

## Findings discovered and resolved

| Finding | Concrete reproduction | Resolution observed |
| --- | --- | --- |
| **Equivalent timestamp spellings multiplied one Windows observation.** The initial adapter hashed raw `systemTime`. | Give one Windows 4625 record, with identical manager/agent/computer/channel/record ID, three spellings: `2026-01-01T08:00:00Z`, `2026-01-01T08:00:00+00:00`, `2026-01-01T08:00:00.0000000Z`. Add a 4624 success one minute later. Originally this produced four unique events and a failed-login-sequence finding from only one underlying failure. | The event ID now uses canonical UTC time plus an explicit seventh fractional tick. Equivalent timestamp spellings deduplicate while distinct 100 ns timestamps retain distinct identities. |
| **The first timestamp correction left a Unicode-digit bypass.** The Windows precision regex used `\d`. | Use seventh fractional digit ASCII `0`, Arabic-Indic `٠`, and fullwidth `０` in `.000000?Z`. The seventh digit was removed before the core's ASCII validation but remained different in the identity hash. Originally all three were accepted as different failures at the same instant. | The Windows timestamp profile now uses ASCII `[0-9]`. Permanent regression verifies that the two non-ASCII variants are rejected. |
| **Documented adapter byte limit and decoder limit disagreed.** | An otherwise valid 17,350-byte Wazuh record was below the adapter's 65,536-byte cap, yet rejected by the core's then-fixed 16,384-byte JSON cap. A stored-finding call also passed an invalid 1 MiB parser limit, making reports with findings fail. | Bounded decoder policy now supports explicit adapter limits. Persisted findings are compared against independently recomputed canonical findings instead of interpreting arbitrary stored finding JSON. |
| **Unused-event deletion was not detected by the first snapshot implementation.** | Import one authentication failure, which creates no finding; directly delete its `events` row. Snapshot originally returned zero events, one dangling provenance row and an accepted count of one. | Snapshot now checks references, current evaluation state, evidence projections and lineage/accounting. The exploratory regression passed after the storage changes. |
| **Provenance and batch-accounting corruption escaped early verification.** | After import, set `provenance.raw_sha256` to `tampered`, delete provenance, or alter accepted counts. Early snapshots accepted at least the malformed fingerprint and missing event. | Snapshot validates lineage, fingerprint structure, accounting and current evaluation relationships. Exploratory corruption checks passed after correction. |
| **Empty scopes shared an evaluation ID.** | Import empty files into two distinct scopes. Hashing only empty event/finding sets produced the same evaluation primary key, so one scope's row was ignored. | Evaluation identity now explicitly contains scope and rule version, with a per-scope current-state pointer. The two-empty-scope exploratory test passed. |

The implementation owner also corrected concatenated old/new-event counting before this review finalized, preventing a large idempotent retry from exceeding the raw occurrence bound merely because existing rows and repeated rows were temporarily concatenated. A general Unicode casefold was replaced by conservative ASCII case normalization; the independent suite checks that `Straße` and `Strasse` can retain distinct configured identities.

## Final independent checks

1. Non-ASCII seventh fractional digits cannot multiply one Windows observation.
2. Unicode casefold equivalence does not collapse distinct configured principals.
3. HTML-like asset/principal/event-ID values render as text, creating no script/image/iframe/form or event-handler attributes.
4. Finding links resolve to existing hashed local event anchors.
5. Extra raw source payload fields appear in neither HTML nor normalized JSON export, while their line digest is retained.
6. Rendering rejects event or finding data from a different explicit scope.
7. An unknown-scope report returns failure, creates no output and leaves the database bytes unchanged.
8. A rejected import creates no database and does not echo the unrecognized identity.
9. Report/export commands cannot overwrite an existing artifact or the evidence database.
10. The artifact writer refuses both existing and dangling symbolic links.
11. Import, verify, report, export and backup all succeed with socket construction prohibited by the test harness.
12. A synthetic SQLite trigger failure during provenance insertion rolls back the whole new batch, preserving the prior verified snapshot and keeping the database exception detail out of CLI output.

## Presentation and CLI assessment

The report uses HTML escaping for displayed fields and hashes evidence keys for anchors. Its static document contains no executable scripts, external asset references or forms; a Content Security Policy sets `default-src 'none'` and disallows form actions. Parsing adversarial output with Python's HTML parser found no injected active elements. This is a static-structure check, not a browser-engine penetration test.

The CLI catches expected filesystem, validation and SQLite failures without reflecting raw source payloads or local pathnames in its fixed error text. New output files use exclusive creation and restrictive permissions. The report explicitly says coverage is unknown, unsupported records are counted, failed imports are not stored, and absence of example-rule findings does not demonstrate a safe network. These statements match the reviewed scope.

## Limits retained deliberately

- Local file metadata and configured identity bindings are not source authentication. Anyone able to alter the input file can supply fabricated observations. The prototype does not claim otherwise.
- Scope is a namespace, not multi-user authorization. Separate-user/tenant access control remains unimplemented.
- SHA-256 digests support consistency checking; they are not signatures, immutable storage or protection against a database owner who rewrites related records and hashes. Original payloads are not retained here; externally retained raw files would be needed to independently verify those bytes later.
- This is a bounded offline system. No live buffering, delivery guarantees, rotation/restart handling, retention service, continuous monitoring, credential broker, production hardening or reliable network coverage has been validated.
- The Windows mapper supports a narrow event subset with explicitly mapped identities. Its passing tests do not establish general Windows/AD compatibility, absence of false positives, or robust detection of an attacker.
- The report and exports contain the normalized identities intentionally selected for analysis. They are not automatically safe to publish just because extra raw fields are omitted.

These limits should remain prominent in the README and progress notes. The next useful validation is an isolated, version-pinned upstream-engine lab with sanitized representative records and a recorded integration contract.
