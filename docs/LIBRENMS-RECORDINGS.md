# LibreNMS synthetic local recordings — schema 1

Implemented in **0.0.9**, 13 December 2026. The initial API/manifest contract was frozen before independent tests. The complete suite passes **635 tests**, including 26 scenario and 39 independent adversarial methods; the installed package passes 77 checks across 82 commands. Exact results and limits are in [TEST-RESULTS.md](TEST-RESULTS.md). This status/link paragraph was finalized after execution; dated focused records preserve their earlier documentation hashes. Runtime and fixture bytes did not change. The [pinned research](research/LIBRENMS-COLLECTION-CONTRACT-2026-12-13.md) and original [draft plan](../fixtures/librenms/PLAN-DRAFT.json) remain historical design evidence.

## Scope and API

New modules `sentinel.librenms` and `sentinel.librenms_cli` are independent of the authentication ledger. Public pure function `assess_recording(raw_manifest: bytes, bodies: dict[str, bytes]) -> dict`; `parse_manifest(raw_manifest: bytes) -> dict` validates the manifest. `RecordingError(ValueError)` exposes a fixed safe `code`. File API `load_recording(manifest_path: Path, artifact_directory: Path) -> dict`. CLI: `python3 -m sentinel librenms assess --manifest FILE --artifacts DIRECTORY [--output NEW_FILE]`.

A structurally accepted recording produces deterministic JSON and exit 0 even if some/all attempts failed or were rejected: counts/receipts explicitly describe that result. Exit 2 is a fatal recording/input/output failure, with a safe fixed message. Evidence/context rejection occurs before any assessment output is created. Existing outputs are refused. Optional output uses the existing exclusive new-file writer; an I/O failure during writing can leave an incomplete new file and is not an atomic publication guarantee. A saved JSON assessment is not independently authenticated or reverified merely by parsing it. This command never polls, mutates incidents, modifies source inputs or imports into a ledger. Supplied fixture provenance and hashes establish internal assertions/consistency, not source authentication or proof of synthetic origin.

## Exact manifest keys

All object schemas below reject unknown/missing keys. IDs/tokens use `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. Integer fields require actual JSON integers, never booleans or floating-point aliases. JSON duplicate keys, non-finite numbers and excessive depth are refused. The manifest is supplied as UTF-8 bytes so its original hash is retained.

Root keys:

```json
{
  "schema": "sentinel.librenms.recording",
  "schema_version": 1,
  "execution": "synthetic",
  "provenance": {"fixture_author": "sentinel-development", "declaration": "entirely_synthetic", "contains_real_data": false},
  "upstream": {"release": "26.11.0", "commit": "49d74d08e636521ceeb4d78b672ddec2a5ea8fdb", "api_version": "v0"},
  "scope": "example-lab",
  "source_instance": "librenms-lab",
  "configurations": [{"version": 1, "generation": "fixture-generation-1", "visibility_profile": "fixture-visible", "request_profile": "librenms-26.11.0-devices-faults-v1", "fault_time_basis": "UTC", "freshness_policy": {"profile": "poll-age-v1", "max_poll_age_seconds": 300}}],
  "lifecycle": [{"revision": 1, "operation": "register", "after_sequence": 0, "configuration_version": 1}],
  "attempts": []
}
```

Configurations are ordered contiguous versions starting at 1 (maximum 16). Each version is retained exactly and fingerprinted canonically. Generation is an explicit fixture-author assertion. `fault_time_basis` is `"UTC"` or null; null makes a body with non-null naive fault timestamps reject with `fault_time_basis_unknown`. Other zones/bases require a future profile. Freshness policy threshold is an integer from 1 through 604800 seconds.

Lifecycle declarations (maximum 32) have the four keys shown. Revisions are contiguous from 1. The initial operation is `register` at sequence 0/configuration 1; subsequent operations are `configure`, `retire`, `reactivate`. Their `after_sequence` is a nondecreasing barrier between unique attempts, bounded by the number of unique attempts. An operation after N affects attempts N+1 onward. `configure` introduces the next configuration version while active; retirement requires active state; reactivation requires retired state; the latter two preserve configuration. All declared versions must be introduced exactly once. Multiple operations at one barrier are explicit and ordered. These are recording context assertions, not durable journal operations.

Each attempt uses exactly these keys:

```json
{
  "sequence": 1,
  "attempt_id": "devices-1",
  "configuration_version": 1,
  "lifecycle_revision": 1,
  "endpoint": "devices",
  "request": {"method": "GET", "path": "/api/v0/devices", "query": {"type": "all", "order": "device_id asc"}},
  "started_at": "2026-12-13T08:00:00Z",
  "finished_at": "2026-12-13T08:00:01Z",
  "transport_status": "complete",
  "completion_provenance": "fixture-author-assertion",
  "http_status": 200,
  "failure_code": null,
  "retry_of": null,
  "body": {"path": "devices-1.json", "bytes": 0, "sha256": "REPLACE_WITH_EXACT_LOWERCASE_SHA256"}
}
```

The body placeholder is explanatory, not an accepted fixture. Paths are flat ASCII basenames matching `[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json`; no subdirectories or URLs. Body may be null; a non-null declaration has exactly path/bytes/sha256. Zero-length bodies are permitted as evidence of a rejected response. Every declared body is bounded and hash-checked, including failures. A reused path must have the same declaration. Pure API input keys must equal the declared path set; arbitrary extra bytes are refused.

Unique attempts have contiguous sequence 1..N (maximum 64 input entries). Repetition of the *exact entire attempt document* with the same ID and sequence is a replay. It gets a retained receipt referencing the first input entry and no new observations. Changed bytes, context, request or times under an existing ID conflict. Each new ID is a distinct attempt/poll, even with identical response bytes. `retry_of` names a previous unique attempt with the same endpoint, configuration and exact request; the lifecycle revision may differ after explicit reactivation. A retry chain carries its root and the first successful attempt under that root known at the current sequence, including success on an earlier branch. For A-failed, B-retry-of-A-successful, C-retry-of-A, C retains B as first success. Earlier receipts and exact replays retain their original first-success value; a later success never rewrites them.

Attempt configuration/revision must match the latest applicable lifecycle declaration. Retired attempts are retained with `source_retired` rejection and no observations. Start/end capture instants require known-offset ISO profile (0..6 fractional digits); end cannot precede start. Cross-attempt clock order is not used for lifecycle, retry or generation inference.

Transport status is `complete`, `partial`, `unknown` or `failed`. Completion provenance is exactly `fixture-author-assertion`. HTTP status is null or integer 100..599. A failed transport requires a safe code from `timeout`, `connection`, `tls`, `cancelled`, `unknown`; other transport statuses require null failure_code. HTTP metadata contains no arbitrary headers. A missing body, non-200 HTTP, source error or incomplete transport retains unsuccessful accounting.

Request method is a bounded uppercase token; path is a simple `/api/v0/` ASCII endpoint; query has at most 12 short scalar-string entries using the keys type/order/state/severity/rule/rule_id/page/limit/offset/cursor. Arbitrary headers and credential query keys are refused. Request paths and body references cannot be URLs. Allowed query values remain bounded strings; that validation does not detect secrets embedded in their contents. Only these exact requests are accepted for projection:

- `devices`: GET `/api/v0/devices`, query `{"type":"all","order":"device_id asc"}`.
- `faults`: GET `/api/v0/faults`, query `{"state":"0,1,2,3,4,5","order":"id asc"}`; response array is `alerts`.

Other supported-shaped requests are retained as `request_profile_unsupported` rejections, including missing state filters, extra filters/paging and legacy aliases.

## Fatal boundaries and unsuccessful receipts

Manifest structure/provenance, lifecycle or retry contradictions, ID conflicts, input hash/length/path mismatch, capacity overflow and non-null forbidden secret-shaped fields are fatal to the recording. No partial assessment is published. Local parents remain trusted operator-selected paths; artifact root/leaf symlinks and nonregular inputs are refused. Flat paths prevent parent-component traversal inside the recording root.

Every body is parsed/bounded once before processing attempts. Invalid JSON is retained as a per-attempt `body_json_invalid` rejection; excessive depth, item bytes/count and aggregate bounds are fatal. Every parsed expected device/fault array is checked for size and canonical item size even on HTTP/transport failure. Unknown source fields remain in the unchanged bounded raw body; they are not copied wholesale to observations/errors. Known secret-shaped keys are recursively checked, including unknown fields. Safe refusal cannot discover every secret hidden in arbitrary free text or prove an author's provenance assertion.

Within a structurally valid recording, precedence is: retired context; unsupported request; transport failure; partial/unknown completion; missing/non-200 HTTP; missing body; JSON/root/status/count/schema/item validation. One malformed item rejects that entire response. Previously accepted independent attempts remain in the assessment. Empty successful visible arrays emit zero observations and cannot imply recovery, deletion or retirement.

Bounds: 65536-byte manifest; four distinct bodies of 1048576 bytes each; 4194304 aggregate raw bytes; 1000 expected-array items/body; 65536 canonical bytes/item; 64 nested containers; 4000 expected-array item occurrences across unique attempts (including failed attempts, excluding exact replays); 4000 projected observations. Capacity errors never truncate. Output contains no raw body dump.

## Device/fault profiles and identity

Native IDs accept positive JSON integers or canonical decimal strings through 9223372036854775807. Reject bools/floats/signs/leading-zero aliases. Numeric 1 and string "1" are one normalized identity; both in one body reject the whole response. Canonical JSON uses sorted keys, compact separators, ASCII escapes (`ensure_ascii=True`), no NaN/infinity, and ASCII bytes. This algorithm defines configuration/item/identity hashes and canonical-item byte bounds; it does not alter original UTF-8 body bytes. Identity is a canonical structured hash of `(scope, source_instance, explicit generation, kind, normalized native ID)`. Device labels and array position are not entity identity. Observation identity additionally binds the full attempt/context fingerprint, raw body digest/length/path and JSON Pointer. Separate later polls and reordered evidence have distinct observation IDs.

Required device fields: device_id, hostname, status, ignore, disabled, last_polled, last_discovered, last_ping, last_poll_attempted. Status/ignore/disabled are actual integer 0/1. Hostname is a bounded nonempty safe label. last_poll_attempted must be null for the pinned resource. Date fields may be null. Fixture community/authpass/cryptopass are null; absent is allowed, non-null is fatal. Other bounded raw fields remain preserved outside the projection.

Required fault fields: id, device_id, rule_id, entity_type, entity_id, entity_key, state, open, alerted, timestamp, last_seen. Entity type/key are bounded nullable strings, entity_id is a positive native ID or null; optional first_seen is parsed if present. State and alerted accept integer/canonical decimal string 0..5; open accepts 0/1. Preserve original scalar representation in projected `fields`, alongside normalized `values`. Do not infer constraints between these three fields. State 0 is only an upstream clear claim; physical recovery remains unknown. Fault device references retain the matching source/generation identity with resolution unknown; no cross-endpoint join is attempted.

Device date profile `librenms-device-iso-v1` accepts known ISO offsets, uppercase T/Z, 0..6 fractional digits and post-Unix-epoch instants. Offset range is -14:00..+14:00 with unknown -00:00 refused. Naive fault profile `librenms-fault-naive-utc-v1` accepts `YYYY-MM-DD HH:MM:SS[.ffffff]` only with explicit UTC basis. Original text is retained; normalized UTC is a separate field. Unsupported precision, calendar, offset or basis rejects the response without truncation. Existing Wazuh/legacy date functions remain unchanged.

Each device's poll freshness is measured against *that attempt's finished_at*, using the referenced configuration's threshold. Missing or future last_polled => unknown; otherwise age<=threshold => current, older => stale. Capture completion, ping time, ignore/disabled flags and last-poll age remain separate. No complete-poller-success or physical health claim is made. Fault timestamp/last_seen remain separate, with no invented temporal ordering or freshness.

## Assessment output

Schema `sentinel.librenms.assessment`, version 1. Top-level `receipts`, `observations` and `counts` retain the result. Counts accepted/failed/rejected are for unique attempts; attempt_entries includes replay entries, unique_attempts excludes them, and replays is separate. An exact replay keeps the original status/code/context, points replay_of_entry at the original input entry and emits no new observation IDs. Output retains the validated manifest, original manifest SHA-256, all input-entry receipts (including replay references), original attempt/configuration/lifecycle documents, normalized observations and explicit accounting. Each observation has `observation_id`, `entity_id`, `entity` components, kind, attempt_id/sequence, configuration_version/hash, lifecycle_revision, visibility_profile, capture start/end, `raw_reference` (path, bytes, sha256, json_pointer), `canonical_item_sha256`, original selected `fields`, normalized `values`, `times`, and device `poll_freshness` or fault `device_reference`/claim. Receipts include status/code, request_completed, replay_of_entry, retry_root and first_successful_attempt; new observations appear only on the first occurrence of an accepted attempt.

All assessments retain population/transition coverage unknown, cross_endpoint_snapshot false, upstream_authenticated false, synthetic_origin_verified false and an empty incident_actions array. Full evidence bodies remain at their supplied paths unchanged. No signature, durable ingestion, automatic reconciliation or generation inference is implemented.
