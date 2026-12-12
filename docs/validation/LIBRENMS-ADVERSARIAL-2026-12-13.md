# Independent LibreNMS recording review — 13 December 2026

## Scope and ownership

An independent reviewer read `AGENTS.md`, the saved next steps, the complete [pinned source contract](../research/LIBRENMS-COLLECTION-CONTRACT-2026-12-13.md), the original [draft fixture plan](../../fixtures/librenms/PLAN-DRAFT.json), and the subsequent [schema-1 implementation contract](../LIBRENMS-RECORDINGS.md). The reviewer independently inspected selected official files at LibreNMS commit `49d74d08e636521ceeb4d78b672ddec2a5ea8fdb`.

This review owns [test_librenms_adversarial.py](../../tests/test_librenms_adversarial.py) and the records linked below. Its fixtures are self-built, entirely synthetic values and do not import the separate scenario catalogue/helper. The reviewer made no runtime, fixture-catalogue, Git or upstream writes. No LibreNMS service, real API, credentials or production network was contacted. Runtime implementation, integrated regression and installed-package validation are recorded separately by the coordinating work.

## Source finding and decisions before execution

The source review established that fault **`alerted` carries a notification state, not a Boolean flag**. The pinned [RunAlerts.php](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/LibreNMS/Alert/RunAlerts.php) updates fault `alerted` from the current alert state and explicitly writes acknowledgement state `2`. [AlertRules.php](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/LibreNMS/Alert/AlertRules.php) resets the value when appropriate and preserves it during recovered transitions; recovered faults can remain open pending notification. The implemented profile therefore accepts state/alerted `0..5`, open `0..1`, with no inferred relation between those fields. A clear claim does not establish physical recovery.

Independently returned blob hashes matched the saved research pins:

| Source | Blob SHA |
| --- | --- |
| `app/Http/Resources/Device.php` | `e6d3fa0aa5ddb65b45ac1b300932ab8923aa67fc` |
| `app/Models/AlertFault.php` | `71bba699eebed472aca06658666fb04ae67d7ec3` |
| `LibreNMS/Enum/AlertState.php` | `0b932285a83fb55f6031e0bc4d8c43053f8890ce` |
| `includes/html/api_functions.inc.php` | `97259c0fa01a68663b055921a718cca0bb7bda42` |
| `LibreNMS/Alert/AlertRules.php` | `22c19c5ed01c89cd06b1edc16417a4e6450374db` |
| `LibreNMS/Alert/RunAlerts.php` | `b249fbdfe4a195cf69e03de68873579546932204` |
| `doc/API/Alerts.md` | `a38e7eaabebbb6fd35872e1713fedf9480963461` |

Review recommendations incorporated in the implementation contract were:

- Separate fatal recording provenance/structure/path/fingerprint/capacity errors from retained unsuccessful attempt receipts. A bad item rejects its entire response; a later unsuccessful independent response preserves earlier admitted observations.
- Compare the full attempt/context document for exact replay. Keep retries as distinct attempts with an explicit compatible predecessor, source generation and configuration.
- Retain first success across a branched retry root as known at the current sequence. Earlier receipts and later exact replays of them retain their original historical knowledge.
- Check failed response bodies too. Count repeated body item occurrences across unique attempts, because four distinct bodies alone do not bound repeated projection output.
- Confine local references to flat basenames. Existing leaf-only file checks cannot by themselves protect arbitrary nested parent symlinks.
- Keep raw response hash/length/pointer separate from canonical parsed-item digest. The canonicalization is explicitly sorted, compact JSON with ASCII escapes; source bytes remain exact.
- Keep endpoint requests, fault/device timestamp profiles, poll freshness, unknown coverage and source-scoped identity separate. No cross-endpoint join or incident mutation is introduced.

These were design clarifications before or between successful executions, not repairs hidden after failed tests.

## Exact executions

The test file first syntax-compiled successfully with:

```bash
python -m py_compile tests/test_librenms_adversarial.py
```

The first runtime command was:

```bash
python -m unittest discover -s tests -p test_librenms_adversarial.py -v
```

The result was **37 tests passed in 0.585 seconds**, exit 0, with **0.676852 seconds** subprocess wall time. There were zero failures, errors or skips. Complete stdout/stderr, exact interpreter path, working directory and before/after SHA-256 values are in [the first-execution record](librenms-adversarial-first-2026-12-13.json). All six recorded runtime/test/contract inputs remained unchanged during execution.

Two focused tests were subsequently added: branched retry/root-success with an old failure replay, and literal-versus-escaped Unicode response bytes with equal canonical item digest. The implementation guide also documented exact canonicalization and retry accounting. The four captured runtime files did not change between the runs.

The same command then passed **39 tests in 0.601 seconds**, exit 0, with **0.698228 seconds** wall time. Again there were zero failures, errors or skips, and all six recorded inputs remained unchanged during execution. See [the final focused record](librenms-adversarial-final-2026-12-13.json). The test file is frozen at this point for the integrated suite.

**No runtime test execution failed in this review.** The first record remains intact; the additional coverage is a separate recorded execution. No failing test, expected refusal, decoder error or unavailable capability is represented as a successful run. Expected refusal cases are successful negative tests.

## What the 39 tests establish

The tests include additional subcases within the 39 methods; those are not added to the method count.

| Area | Executed checks |
| --- | --- |
| Exact evidence | Raw hash/length/path/pointer, original scalar representation, canonical item digest, unknown raw fields retained in source bytes, deterministic repeated assessment, unchanged input mapping |
| Fault semantics | All 36 state/alerted pairs, open recovered claims, unsupported states, Boolean/float/string aliases, unresolved device reference, physical recovery unknown |
| Whole-response admission | Valid initial item followed by invalid item emits no partial subset; native `1`/`"1"` duplicate rejection; missing critical fields; invalid count/root/source status |
| Request profile | Missing/narrowed state, uppercase unsupported sort variant, severity filter, legacy alias, paging and non-GET rejections remain accounted for |
| Attempts | HTTP 401/403/429/500, transport timeout, partial/unknown completion, missing and empty bodies, chained/branched retries, immutable earlier failures and exact replay |
| Replay identity | Same attempt ID with changed time/status/sequence/context/request is fatal; identical replay keeps its receipt and adds no observations; a later distinct poll remains a new observation |
| Entity identity | Rename and item reordering preserve native entity identity; multiple fault IDs for one device/rule remain distinct; scope/source/generation change identity; visibility changes observation context |
| Lifecycle | Explicit retire/reactivate/configure barriers, retired rejection, generation change, backwards capture clock without automatic generation inference, invalid barriers/context/unused configuration/double retirement |
| Source times | Distinct ISO and naive UTC profiles, six fractional digits retained, excess precision refused even when zero-padded, unknown `-00:00`, invalid offsets/calendar/leap second/pre-epoch dates, missing fault basis |
| Freshness | Exact threshold boundary and one-microsecond difference, stale poll with fresh ping, missing/future poll unknown, ignored/disabled flags kept separate, fault-date order not used for inference |
| JSON | Duplicate keys, non-finite numbers, malformed/truncated/HTML/invalid UTF-8, safe failure around unsafe Unicode |
| Capacity | Exact 65,536-byte manifest and excess; exact 1,048,576-byte body and excess; four bodies/4,194,304 bytes and fifth-body refusal; exact 65,536 canonical item bytes and excess; 64-container boundary and excess |
| Reuse limits | 1,000 items per body; four unique attempts reusing one body produce 4,000 observations; fifth item occurrence set is fatal even if HTTP failed; exact replays do not multiply projection |
| Context limits | 64 input entries, 16 configurations, 32 lifecycle declarations at their valid boundaries and excess refusal |
| Secrets/provenance | Real/unspecified/assertion-alias refusal, manifest header/token/URL rejection, nested forbidden fields including failed bodies, safe error text without synthetic marker disclosure |
| Local I/O/CLI | Manifest/root/body symlinks, traversal/absolute/nested/backslash/URL/encoded/NUL paths, preserved source bytes, refusal of existing output, no output on fatal admission, safe stderr |
| Unicode evidence | Literal UTF-8 versus JSON-escaped response bytes retain distinct raw hashes and observation IDs while native entity identity and ASCII-canonical item digest agree |

## Limits

The tests run on Python 3.12.16 in the provided Linux environment. They do not execute Windows/Python 3.11, LibreNMS PHP/database serialization, permissions, polling, source restoration, real responses or incident reconciliation. Synthetic assertions and matching hashes are not authenticated upstream evidence. Recursive forbidden-key checks cannot prove an author's provenance assertion or discover every secret embedded in arbitrary free text.

This suite does not claim an OS sandbox, hostile-parent-race resistance, power-loss durability or an atomic output-publication transaction. Input parents are trusted operator selections. The optional assessment writer's I/O-failure behavior is documented in the implementation guide. Existing historical timestamp, journal and bridge compatibility is checked by the coordinating integrated/installed-package runs, not established merely by these new parser tests.
