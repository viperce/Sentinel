# Offline capture measurement fixtures

This contract turns the [Wazuh capture/restart/reset/restore plan](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md) into bounded, executable **synthetic measurement comparisons**. It answers which explicitly identified observations appear in the supplied samples, which differ, and which comparisons remain unknown.

It does not capture traffic or Windows logs, parse EVTX/XML, run Wazuh, convert arbitrary manager exports, estimate transport loss, or establish complete coverage. The measurement JSONL is a separate normalized fixture format. Its identity mappings, semantic fields, phase labels and origin reviews are supplied assertions. Exact input-byte verification does not prove that a measurement was correctly derived from a real source.

The pure implementation is [capture.py](../sentinel/capture.py). The [local CLI loader](../sentinel/capture_cli.py) supplies the declared bytes. The original collection adapter, ledger, lifecycle and detector remain separate.

## Run a declared case

From the repository root:

```bash
python3 -m sentinel capture assess --manifest fixtures/capture/C1.json --artifacts fixtures/capture/artifacts
python3 -m sentinel capture assess --manifest fixtures/capture/C2.json --artifacts fixtures/capture/artifacts
python3 -m sentinel capture assess --manifest fixtures/capture/C3.json --artifacts fixtures/capture/artifacts
```

The complete local demonstration uses a new directory, exercises all ten manifests and output-overwrite refusal, and records source/fixture fingerprints plus every command result:

```bash
python3 scripts/demo_capture.py --directory local-data/capture-demo-NEW
```

Its saved run passed 12 acceptance checks through 11 CLI commands; see [the exact demonstration record](validation/capture-demo-0.0.6-2026-12-12.json). These are fixture-contract checks, not executed upstream laboratory experiments.

To retain an assessment, supply a new output filename:

```bash
python3 -m sentinel capture assess --manifest fixtures/capture/C3.json --artifacts fixtures/capture/artifacts --output local-data/capture-C3-NEW.json
```

Existing or symbolic-link output destinations are refused. The output is JSON and has no evaluation clock: it describes the declared, fixed samples rather than their freshness relative to the current time. On Windows, `py -3` can replace `python3`; actual Windows execution remains a separate validation gate.

The same command can validate an unexecuted plan:

```bash
python3 -m sentinel capture assess --manifest fixtures/capture/C4.json --artifacts fixtures/capture/artifacts
```

A valid plan returns exit 0 because its contract was assessed, while its result remains `status: not_executed`, `coverage: unknown` and `real_capture_executed: false`. An exit code of 0 is not a successful laboratory experiment. Plans declare no artifacts, so their assessment reads no artifact directory entries.

## Fixture inventory and expected results

All timestamps, names, IDs and data are fictional. No actual capture, restart, reset, clone or restore was performed to create these files.

| Case | Supplied material | Expected assessment |
|---|---|---|
| [C1](../fixtures/capture/C1.json) — normal sample | Four native originals; four original identities in each later stage; archive contains one repeated measurement | All four stage-pair comparisons match four originals. Archive has five records and one duplicate measurement. Coverage remains unknown. |
| [C2](../fixtures/capture/C2.json) — normalized timestamp expectation | One original at microseconds `.073081` plus tick `5`; the alerts sample repeats it three times | One original matches across stages; two alert duplicates do not create new originals. The raw eight/nine-digit spelling parser is exercised by the separate collection timestamp tests, not by these already normalized measurements. |
| [C3](../fixtures/capture/C3.json) — declared restart phases | Three native originals across before/during/after; a later sample places one original in the after phase; Sentinel sample repeats another; archive during phase is missing | Whole-case native-to-Sentinel comparison matches all three originals despite delivery phase differences. Comparisons involving the missing archive phase, including aggregate comparisons requiring it, remain unknown. Per-phase set differences are visible but never labelled loss. |
| [C4](../fixtures/capture/C4.json) | Missing/unusable bookmark plan | Not executed; all comparisons unknown. |
| [C5](../fixtures/capture/C5.json) | Manager interruption plan | Not executed; all comparisons unknown. |
| [C6](../fixtures/capture/C6.json) | Bounded log-reset plan with explicit generation review | Not executed; no new generation inferred. |
| [C7](../fixtures/capture/C7.json) | Endpoint rollback/clone plan | Not executed; continuity remains unestablished. |
| [C8](../fixtures/capture/C8.json) | Same-version manager restore plan | Not executed; no restore success asserted. |
| [C9](../fixtures/capture/C9.json) | Identity/configuration revision plan | Not executed; no source identity merged or renamed. |
| [C10](../fixtures/capture/C10.json) | Audit/query/alert selection controls plan | Not executed; no delivery denominator established. |

C1–C3 use twelve files under [fixtures/capture/artifacts](../fixtures/capture/artifacts), one per stage per case. C4–C10 carry only metadata and explicit missing measurements. These plans preserve the next experimental questions; their presence in Git does not satisfy the actual isolated-lab acceptance gates.

## Manifest schema 1

Every key below is required; unknown keys are refused. The complete C1 manifest is a runnable example.

| Field | Contract |
|---|---|
| `schema_version` | Integer 1; booleans and string versions are refused. |
| `case_id` | `C1` through `C10`. |
| `execution` | `synthetic` or `not_executed`. Real-capture execution is not accepted by this version. |
| `description` | Nonempty, bounded description without control/format separators. |
| `scope` | Explicit configured scope; never selected by an artifact record. |
| `window` | Aware `start` and `end`, positive duration at most 24 hours; source-event selection is the half-open interval `[start, end)`. |
| `origins` | One to 32 explicit namespace/generation pairs, each with an asserted reviewer and reason. Duplicate pairs are refused. |
| `segments` | Either `["whole"]` or `["before", "during", "after"]`. Labels describe supplied measurement phases, not inferred event continuity. |
| `stages` | Exactly `native`, `archive`, `alerts`, `sentinel`. Every stage is explicit, even when missing. |

Each stage contains:

- `source`: configured identity of this measurement producer or collection stage. It stays distinct from the original stream identity.
- `selection`: `bounded_sample`, `filtered` or `unknown`. These are declarations, not verified upstream rules or claims of completeness.
- `captured_at`: an aware capture/export timestamp when an artifact exists; otherwise null.
- `segments`: every declared segment marked `present`, `missing` or `not_collected`. A missing segment requires a stage reason.
- `artifact`: null when no segment is present; otherwise its opaque `id`, exact `sha256`, byte length and measurement-record count.
- `reason`: null or a bounded explanation. It must be supplied when any segment is missing or not collected.

Artifact IDs match `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. They contain no periods, slashes, backslashes or URLs. Each declared artifact ID is unique across stages. The CLI reads exactly `ID.jsonl` inside the explicitly selected artifact directory; it does not scan that directory, follow an input URL, or accept a filename embedded in telemetry. The pure API rejects missing or unused artifacts in its supplied mapping.

`not_executed` plans cannot contain present segments, artifacts or capture times. A synthetic stage may have a **present, empty** artifact: its verified zero records differ from a missing measurement. Neither establishes network coverage.

The CLI adds `manifest_file_sha256`, hashing the original manifest bytes. The pure assessment's `manifest_sha256` hashes the validated, canonical manifest representation. These fingerprints have different purposes; whitespace can change the former without changing the latter.

## Measurement JSONL schema

Every nonblank line is one complete normalized measurement with exactly these fields:

```json
{
  "scope": "synthetic-capture-lab",
  "source": "synthetic-alerts",
  "segment": "whole",
  "origin": {
    "namespace": "synthetic-endpoint.security",
    "generation": "fixture-generation-1",
    "native_id": "200"
  },
  "source_time": "2026-12-12T08:01:00.073081Z",
  "submicrosecond_tick": 5,
  "event_type": "4625",
  "principal": "principal:synthetic-example",
  "asset": "asset:synthetic-endpoint",
  "logon_type": "3",
  "upstream_received_at": "2026-12-12T08:07:00Z",
  "local_attempt_at": null
}
```

The scope and source must match the manifest's configured stage. Namespace/generation must match an explicitly reviewed origin. `native_id` is canonical decimal text representing an unsigned 64-bit value; leading-zero and floating-point spellings are refused. A record cannot belong to an undeclared or missing segment.

The normalized `source_time` field uses the existing core timestamp profile, with at most six fractional digits, plus a separate integer `submicrosecond_tick` from 0 to 9. Together they retain the original 100 ns coordinate. This is intentionally distinct from the raw Windows `systemTime` spelling accepted by the collection adapter. The record's original coordinate must fall inside the declared event window. An original exactly at `end`, including tick 0, is outside that half-open window; the preceding microsecond with tick 9 is inside.

`upstream_received_at` and `local_attempt_at` are optional aware timestamps. Missing values remain null. They may fall outside the original-event window because delivery/export/import can occur later. Stage `captured_at`, original source time, upstream receipt and local attempt time remain separate. The assessment exposes their separate ranges without treating them as evidence of authenticated clocks or calculating an unsupported delivery guarantee.

Principal, asset and logon-type values are already normalized assertions. This module does not map a Windows account or asset, validate an upstream rule, or authenticate an endpoint. Raw native XML, Wazuh JSON and real Sentinel exports require a separately reviewed conversion/capture process before they can supply these measurements. That conversion is not implemented here.

## Comparison rules

Original identity is the exact tuple:

```text
(scope, namespace, generation, native_id)
```

For shared identities, original semantic content consists of canonical source time, the seventh-digit tick, event type, principal, asset and logon type. Stage/source labels, receipt time, attempt time and measurement segment are delivery context and do not change that original content.

Repeated identical original content inside an artifact contributes one original identity and a visible duplicate count. Conflicting content under the same identity within one artifact is refused instead of overwritten. Conflicting original content across two stages is reported in `content_conflicts`; it is not counted as a match.

The assessor compares native-to-archive, archive-to-alerts, alerts-to-Sentinel and native-to-Sentinel. Each result exposes bounded samples plus full counts for:

- `matched`: shared identities whose original semantic content agrees.
- `reference_only`: identities present in the reference sample and absent from the downstream sample.
- `downstream_only`: identities present only in the downstream sample.
- `content_conflicts`: shared identities with differing original semantic content.

Every comparison has `causal_classification: unknown`. Reference-only observations might reflect selection, incomplete measurement, unsupported conversion, clock/window decisions or delivery problems; the assessor does not choose a cause. Selection declarations remain visible beside the comparison.

For restart-shaped cases, per-segment comparisons preserve the stated before/during/after labels. Additional `segment: all` comparisons join identities across those labels so a delayed copy may match its earlier original. An aggregate comparison is unknown unless **all** segments are present in both stages. This prevents an absent phase from being silently treated as a successfully measured empty phase. No segment or source is relabelled to obtain a match.

All outputs retain `coverage: unknown`, `real_capture_executed: false` and `lineage_assurance: operator_asserted`. There is no coverage percentage, transport-loss estimate, success score, generation inference or automatic incident recovery.

## Bounds and failures

| Surface | Bound |
|---|---:|
| Manifest bytes | 64 KiB |
| Artifact bytes | 1 MiB each |
| All declared artifact bytes | 4 MiB |
| Measurement line | 16 KiB |
| Measurement records | 1,000 per artifact; 4,000 total |
| Measurement stages | Exactly four |
| Segments | One whole phase or three restart phases |
| Reviewed origins | 32 |
| Detailed identities per comparison category | 20; total and omitted count retained |
| Declared event window | Positive duration no longer than 24 hours |

Blank lines, duplicate JSON keys, nonfinite values, unknown fields, invalid types, undeclared origins, conflicting in-artifact identity content, mismatched hashes/bytes/counts and exceeded bounds are refused. A rejection does not partially assess a bundle or write to a collection ledger. The loader accepts bounded regular leaf files and refuses leaf symlinks; parent directories remain trusted local operator choices. It is not protection against a privileged filesystem owner changing the environment concurrently.

The pure API is:

```python
manifest = parse_manifest(raw_json_or_dict)
result = assess_capture(manifest, {"C1_native": native_bytes, ...})
```

`parse_manifest` returns detached validated metadata. `assess_capture` takes an exact mapping of opaque IDs to immutable `bytes` and performs no file/network access. Neither operation authenticates the claims or repairs a malformed input.

## Executed fixture validation

The initial focused run on 12 December 2026:

```text
python3 -m unittest discover -s tests -p test_capture.py -v
Ran 19 tests in 0.022s
OK
```

These tests exercise byte/count mismatches, unused artifacts, missing phases, empty versus missing data, bounded selected-set differences, late copies across segments, explicit generations, semantic conflicts, receipt/attempt separation, exact 100 ns window boundaries, resource limits, input immutability and all ten committed case manifests. C1–C3 were assessed as synthetic fixtures; C4–C10 stayed unexecuted plans. This initial suite passed on its first run. Later integrated and independent review results are recorded by the main session in [TEST-RESULTS.md](TEST-RESULTS.md).

The four CLI examples for C1, C2, C3 and C4 were also executed from this checkout. Each returned exit 0. Their whole-case native-to-Sentinel matches were respectively four, one and three for the synthetic cases; C4 returned `not_executed` with an unknown comparison and null match count. Coverage remained unknown and `real_capture_executed` remained false in every result. Relative documentation links and the changed-file whitespace check passed.

## Next real evidence boundary

Preserve the source plan's actual capture requirements: reviewed source and engine versions, effective query/rule/configuration fingerprints, original native records, available manager archives and alerts, agent/manager metadata, bookmark state and explicit operator generation decisions. A future raw-to-measurement conversion must retain its provenance and explain skipped, rejected and unavailable records. Current fixtures supply no evidence that a real restart or restore is lossless. Complete the existing isolated-lab gates before measuring C1–C3 on an actual endpoint; keep the later cases unexecuted until their own evidence exists.

## Implemented synthetic ledger bridge

Version 0.0.7 adds [a separate bounded bridge](LEDGER-CAPTURE.md) from one verified synthetic Wazuh schema-2 collection snapshot. It creates only the Sentinel-stage measurements and retains original envelopes, first-commit context and every selected-source failed/rejected/retry attempt in a strict sidecar. The existing capture schema and assessor stay unchanged. Missing stages/phases and all real coverage remain unknown; origin generations and phase plans stay explicit operator assertions.

`capture verify-bundle` subsequently checks the completion inventory and internal provenance/measurement/assessment consistency without reopening a ledger. Native/archive/alert raw conversion, arbitrary exported-ledger JSON verification and real upstream experiments remain pending. The bridge's restored synthetic SQLite demonstration does not count as execution of C4–C10.
