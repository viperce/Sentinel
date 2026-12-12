# Recorded LibreNMS API v0 contract — draft, 13 December 2026

## Subsequent implementation

The source review and draft below preserve their original design status. Version **0.0.9** subsequently implements [schema-1 synthetic local recordings](../LIBRENMS-RECORDINGS.md), with [executable fixtures](../../fixtures/librenms/README.md) and the L01–L12 acceptance mapping in [TEST-RESULTS.md](../TEST-RESULTS.md). The original draft JSON remains unchanged. That later execution does not retroactively turn this research review into a live capture or deployment test.

## Status and intended next increment

This is a **source review and a proposed offline contract**, not an implemented LibreNMS adapter or a captured API experiment. No LibreNMS service, API, credentials, device, poller or production network was contacted. The accompanying [fixture plan](../../fixtures/librenms/PLAN-DRAFT.json) is explicitly non-executable; it contains no captured responses and no passing adapter tests.

The next useful implementation is a bounded, standard-library **local recording validator and observation projection** for devices and individual alert faults. It should validate synthetic response files against an explicit manifest, preserve original response references, and report failures and unknown coverage. It should not poll a server, change incidents or insert device metrics into the authentication-event ledger. Existing Wazuh, historical-ledger, migration-prefix and ledger-to-capture contracts remain separate and unchanged.

## Reviewed upstream version and provenance

On the review date, the official [latest-release API](https://api.github.com/repos/librenms/librenms/releases/latest) returned release **26.11.0**, release ID `447044073`, published `2026-11-16T12:58:31Z`, with `draft: false` and `prerelease: false`. The [tag reference](https://api.github.com/repos/librenms/librenms/git/ref/tags/26.11.0) directly resolved to commit **`49d74d08e636521ceeb4d78b672ddec2a5ea8fdb`**. The [commit record](https://api.github.com/repos/librenms/librenms/git/commits/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb) names tree `9c8aafac964d9c8d7bd8b17881b5de036d0a45dc` and commit time `2026-11-16T09:09:03Z`.

The [release page](https://github.com/librenms/librenms/releases/tag/26.11.0) is discovery provenance; all implementation observations below are pinned to that commit. GitHub reported a valid verified commit signature; this session did not independently validate a signature. This is a compatibility research pin, not an installation recommendation, vulnerability assessment or claim that the mutable tag cannot move. Recheck releases and advisories before any later deployment.

Current official [API introduction](https://docs.librenms.org/API/), [devices](https://docs.librenms.org/API/Devices/), [alerts](https://docs.librenms.org/API/Alerts/) and [pollers](https://docs.librenms.org/API/Pollers/) documentation were reviewed alongside the pinned source. Source wins where a worked example conflicts with the selected implementation.

| Pinned source | Git blob SHA | Evidence used |
| --- | --- | --- |
| [API introduction](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/doc/API/index.md) | `3e1eaf2127edb74fcd7b52b5f2c3db10d1445a6f` | API v0 status and authentication header conventions |
| [Device documentation](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/doc/API/Devices.md) | `37cfdf5ef8cfb82c956687c8c8a1bd842275effa` | Supported filters, inventory and rename routes |
| [Alert documentation](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/doc/API/Alerts.md) | `a38e7eaabebbb6fd35872e1713fedf9480963461` | Fault routes, legacy aliases and examples |
| [Poller documentation](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/doc/API/Pollers.md) | `ceefb6eb4b9f96389ea7fa3b1c9c185ce68b2c1d` | Auxiliary freshness endpoints |
| [API routes](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/routes/api.php) | `173a8c48a7b06d0889ea976fe2e9b088779d4b3d` | GET routes, aliases, policy middleware |
| [Legacy API controller](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/app/Api/Controllers/LegacyApiController.php) | `1231877ef3c432b54e8179f486ad407de48a2dfb` | Dispatch to the inspected functions |
| [API functions](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/includes/html/api_functions.inc.php) | `97259c0fa01a68663b055921a718cca0bb7bda42` | `api_success`, `list_devices`, `list_alerts`, `list_pollers`, `list_poller_log` |
| [Device resource](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/app/Http/Resources/Device.php) | `e6d3fa0aa5ddb65b45ac1b300932ab8923aa67fc` | Returned field types, dates, permission-dependent secrets |
| [Device model](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/app/Models/Device.php) | `9d48a782ea93022579b821c1c9ece729ceabbffa` | Native primary key, mutable labels, device status |
| [Fault model](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/app/Models/AlertFault.php) | `71bba699eebed472aca06658666fb04ae67d7ec3` | Per-entity fault identity and fields |
| [Alert state constants](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/LibreNMS/Enum/AlertState.php) | `0b932285a83fb55f6031e0bc4d8c43053f8890ce` | Clear/recovered, active, acknowledgement and change states |
| [Alert evaluation](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/LibreNMS/Alert/AlertRules.php) | `22c19c5ed01c89cd06b1edc16417a4e6450374db` | Per-entity transitions, recurrence and administrative clearing |
| [Alert dispatch](https://github.com/librenms/librenms/blob/49d74d08e636521ceeb4d78b672ddec2a5ea8fdb/LibreNMS/Alert/RunAlerts.php) | `b249fbdfe4a195cf69e03de68873579546932204` | Closing recovered fault rows and separate notification behavior |

These blob identifiers were returned by the official repository file interface at the pinned commit. They identify reviewed source, not an executed PHP environment. No upstream source code or real response is copied into the synthetic fixture plan.

## Upstream facts that shape the contract

### Query scope and pagination

The inspected handlers materialize their query with `get()`. Neither `list_devices` nor `list_alerts` implements `page`, `limit`, `offset`, cursor or continuation-token handling. Pagination documented for another endpoint must not be transferred to these routes. Device visibility is access-controlled. Fault visibility is also access-controlled unless the relevant all-alerts permission applies; inner joins to devices and alert rules further constrain returned faults. `api_success` counts the returned array, not an independently measured global population. See the pinned API functions and route policy definitions above.

**Omitting `state` returns ACTIVE faults only.** Both `/faults` and legacy `/alerts` reach `list_alerts`; the detail routes use that same function and default state filter. An empty detail response cannot prove recovery or deletion. The API documentation's broad description of listing alerts does not override this source behavior.

The proposed profile therefore records two exact GET requests:

| Profile entry | Path | Exact query values | Response array |
| --- | --- | --- | --- |
| `devices` | `/api/v0/devices` | `type=all`, `order=device_id asc` | `devices` |
| `faults` | `/api/v0/faults` | `state=0,1,2,3,4,5`, `order=id asc` | `alerts` |

The query values above are decoded values; a future URL encoder must encode spaces and commas normally. The lowercase sort direction follows the inspected fault handler. The documentation's uppercase `ASC` example is not accepted as evidence that this implementation supports it. Legacy `/alerts` aliases may be supported only under a separately explicit request profile with the same state requirement. No first implementation should issue an extra page request or silently accept pagination parameters.

### Native identities and fault meanings

`device_id` is the device primary key. Hostname, address and display labels are not durable identities. Faults have their own `id`, with `device_id`, `rule_id` and entity information; multiple entity faults can share a device/rule pair. The model and alert evaluation source distinguish these rows from aggregate rule/device alert state. An existing open recovered fault may reactivate; a recurrence after closure can instead create a new row. Neither choice establishes a globally unique identity across restored or cloned databases.

The pinned constants define `0` clear/recovered, `1` active, `2` acknowledged, `3` worse, `4` better and `5` changed. Acknowledgement and improvement are not recovery. Administrative disabling of notifications can mark faults recovered, as shown by `AlertRules::run`. Therefore an explicit `0` is an **upstream clear claim**, not proof that the underlying device or service physically recovered. A fault response is a current row snapshot, not a complete transition log. The proposed projection must preserve `state`, `open`, `alerted`, rule and entity context separately.

### Freshness, timestamps and sensitive fields

The pinned device resource emits integer `status`, `ignore` and `disabled`; nullable `last_polled`, `last_discovered` and `last_ping` use ISO output. `last_poll_attempted` is hardcoded `null` because it is no longer tracked. The device model distinguishes never-polled devices from polled-down devices. The fault endpoint uses the query builder's base results, so model datetime casting must not be assumed; its documentation shows timestamps without an offset. These are distinct source timestamp profiles.

The resource may include non-null `community`, `authpass` or `cryptopass` when the requester can unmask secrets. A read-only GET is not inherently safe to archive publicly. The initial fixtures must be entirely synthetic, with those fields null. Any future real recording requires reviewed access scope and data handling; this draft does not authorise it.

`/pollers` can return cluster or legacy poller model shapes. The constructed `/pollers/log` rows do not include `device_id`, and its unpolled option is a filtered query. Those endpoints remain outside the first contract: hostname-only joining or an empty poller log must not establish inventory completeness or device freshness.

## Proposed Sentinel recording format and admission rules

Everything in this section is a **design proposal**. Field names, bounds and error categories must be frozen with executable fixtures before being called a supported schema. The plan file is not that eventual recording manifest.

### One recording, explicit scope, immutable evidence

Use a strict versioned manifest for a bounded ordered set of attempts. Require an explicit scope, logical source instance, operator-reviewed generation, configuration identity/version, request profile and selected upstream compatibility pin. A generation is a statement supplied by the operator or synthetic fixture author; do not infer it from low IDs, changed clocks, missing rows or a restored backup. Existing lifecycle semantics in [SOURCE-LIFECYCLE.md](../SOURCE-LIFECYCLE.md) remain authoritative if an adapter is later integrated.

Require `execution: synthetic` for the first implemented fixture profile, with an explicit fixture author and no real host/tenant data. This is an admission assertion, not proof that arbitrary data are synthetic. The validator must never add or change that label itself. Later redistributable recordings need a distinct reviewed profile and provenance; they must not pass by relabeling themselves as fixtures.

Each attempt records a caller-supplied attempt ID and sequence, start/end capture times, exact method/path/query, visibility-profile identifier, HTTP outcome or transport failure, and any raw body reference. Use local relative artifact paths within the recording root; reject traversal, symlinks or references outside it. No Authorization, X-Auth-Token, Cookie, credential-bearing URL or arbitrary request/response header dump belongs in the manifest. HTTP metadata should use a small allowlist, not unrestricted header capture.

Keep source payload bytes unchanged, with byte count and SHA-256 checked before parsing. The projection references the response digest and JSON Pointer to each item. A digest of a canonical parsed item must be labelled as such; it cannot masquerade as the hash of an original wire substring. Preserve unsupported/unknown fields in the bounded raw evidence instead of silently deleting them. Do not store a redacted derivative under the original response digest.

For any future real-data workflow, detecting a forbidden secret must refuse admission with a safe error code, without echoing it in logs or committing it to Git. The original outside-Git evidence must not be silently overwritten. Such real-data admission remains outside this session and the proposed first implementation.

### Completion is not coverage

Keep these fields separate:

| Dimension | Proposed meaning |
| --- | --- |
| `transport_status` | Complete response body, known partial body, or unknown completion; assertion provenance retained |
| `validation_status` | Accepted, failed or rejected against the selected local profile |
| `query_scope` | Exact endpoint, explicit filters and declared principal visibility |
| `population_coverage` | `unknown`; no independent global inventory or reconciliation proof |
| `transition_coverage` | `unknown`; snapshots cannot prove all intervening changes |
| `cross_endpoint_snapshot` | `false`; device and fault requests are separate observations |

A digest proves the supplied bytes match the supplied digest; it does not prove the server sent all rows. The recorder's declared transport completion is not authenticated merely by hashing its manifest. A parseable partial array remains partial even if its `count` matches. Conversely, an accepted, fully read response proves only the validity of that recorded visible query. A healthy response cannot upgrade the other endpoint's failed response to complete, and no ordinary two-request recording can claim a transactionally consistent combined snapshot.

For the first profile, require HTTP 200, root object, `status: ok`, the expected array and an exact integer `count` equal to its length. Reject duplicate JSON keys, non-finite numbers, booleans where integers are expected, conflicting identities and malformed critical fields. Treat source `status: error`, non-200 responses, unknown completion, count mismatch and parse failure as explicit unsuccessful attempts. Preserve their ordered receipt and safe failure category; do not admit a valid subset as if it were the complete batch. Optional bounded diagnostic observations of partial data can be a later separate profile, not implicit success.

Proposed initial limits are 64 KiB per manifest, 1 MiB and 1,000 items per body, four bodies and 4,000 items per recording, 64 KiB per canonical item, and 64 nested containers. These are Sentinel laboratory limits, not upstream API limits. Oversized input must be refused before mutation; no truncation, paging workaround or accepted prefix. The implementation should make all limits explicit and test the boundary, including failed bodies and aggregate byte limits.

### Identities, observations and dates

Use `(scope, source_instance, explicit_generation, entity_kind, native_id)` for entity identity. Preserve native IDs and original scalar representations in evidence. The initial proposal accepts positive JSON integers or canonical decimal strings for IDs, with an explicit upper bound of `2^63-1`; booleans, floats, signs and leading-zero aliases are rejected. Fault state/flag fields may have integer or canonical decimal-string representations because the pinned docs use strings. Their supported value sets are explicit. Device status/flags follow the integer resource profile. Unsupported representations fail visibly instead of producing a second identity or being coerced by truthiness.

Observation identity must also bind the response reference and item pointer/configuration context. Do not use only a device/fault ID as a unique event ID: the same row changes over time. Re-reading identical evidence under the same attempt ID should be idempotent; the same attempt ID with changed bytes must conflict. A separately declared later poll remains a separate observation even if the row is unchanged. Preserve retries and first successful admission separately from source measurement times.

Store exact source date text. Device ISO dates and naive fault dates use different versioned parsing profiles. A naive fault date needs an explicit recorded time basis; the first synthetic fixtures may assert UTC, but a validator must not infer UTC from the collector's location or silently borrow the device profile. Missing/unsupported time basis should retain the failure and raw reference, not invent an instant. Ambiguous local time, unsupported fractional precision and invalid offsets must be rejected until a reviewed profile handles them. Existing Wazuh seven-tick and legacy timestamp functions must not be changed to accommodate this new source.

Separate observation capture time, upstream `last_polled`, `last_ping`, fault transition `timestamp` and `last_seen`. A fresh download of old data does not refresh a poll. A missing last-poll value stays unknown/never-polled as applicable; device `status: 1` alone does not prove recent observation. Age thresholds are explicit versioned Sentinel policy, with clock skew/future dates represented as unknown freshness. Source poll timestamps do not independently prove that every polling module succeeded.

### Incidents, failed reads and retirement

The first projection emits observations and accounting only. It performs **no incident resolution**. Any later reconciliation feature must preserve these rules:

- Absence from a partial, failed, filtered or permission-limited response never resolves an incident, deletes an entity or retires a source. An empty fully read visible query also lacks a global deletion/recovery guarantee.
- States 2, 3, 4 and 5 retain their distinct upstream meaning; none is automatically clear. State 0 may record a clear claim for the matching source-scoped fault identity, with source timing and administrative ambiguity retained.
- A failed device request does not invalidate already preserved fault evidence; it makes the attempted join/coverage unknown. An unseen device referenced by a fault remains an unresolved reference, not an invented inventory entry or malicious input by default.
- Retirement is an explicit local lifecycle operation. It preserves configurations, successful and failed attempts, raw references and unresolved historical evidence. Reactivation does not reset identity, silently select a new generation or erase stale observations.
- Poller failure, upstream permissions changes and source retirement are separate observations. Silence must not become recovery, and fetching later data must not rewrite the earlier failure.

## Fixture plan and concrete acceptance gates

The accompanying draft JSON contains these **planned, unexecuted** cases. Create small source-informed synthetic body files and a strict manifest schema first, then implement one offline command/function and meaningful tests. Do not pre-populate a successful capture receipt or use a JSON export as authenticated upstream evidence.

| Case | Planned input | Required outcome |
| --- | --- | --- |
| L01 | Complete devices and explicit-all-states faults bodies | Bounded observations with original native identities, pointers/digests, configuration, times and unknown coverage |
| L02 | Omitted `state`, narrowed severity/rule filter, legacy alias or extra paging parameter | Reject unsupported request profile; never equate active-only with all faults |
| L03 | Parseable partial body, truncation, unknown transport completion, count mismatch, empty visible array | Preserve precise attempt status; no automatic recovery/deletion; empty success remains visibility-bound |
| L04 | HTTP 401/403/429/500, source error body, timeout and retry | Preserve every failure/retry without treating a later success as retroactive success or emitting secrets |
| L05 | Device rename; two faults for one device/rule; recurrence under a new fault ID | Stable native device identity, distinct fault identities, no hostname or aggregate-rule collision |
| L06 | Explicit states 0 through 5, unknown state, `open`/`alerted` combinations | Exact upstream claims and flags preserved; unsupported state refused; no physical-recovery claim |
| L07 | Old/null/future poll times, fresh ping with stale poll, naive fault time without basis, excess precision | Capture time never refreshes source freshness; preserve unknown; reject unsupported date profile |
| L08 | Duplicate keys/IDs, bool/int aliases, signed/zero-padded IDs, non-finite numbers, malformed critical fields | Deterministic refusal of entire response without partial accepted batch |
| L09 | Body/item/depth/count/aggregate limits and unsafe local paths | Refusal without truncation or writes outside the recording root |
| L10 | Non-null credential fields, HTML/login body, mislabeled real or unspecified execution | Explicit refusal, safe error message and no secret-bearing artifact/log |
| L11 | Same attempt ID/same bytes, conflicting bytes, later identical poll, reordered items | Exact replay semantics; raw references retained; native entity IDs independent of array order |
| L12 | Explicit retirement/reactivation, generation switch, changed visibility/configuration and failed cross-endpoint join | Historical contexts and unknown coverage preserved; no inferred generation or absence-driven retirement |

For L10, software can require explicit provenance and fixture-only admission, but cannot prove an author did not falsely label real data. Document that trust boundary in the output. For L11, different array order changes raw response evidence and item pointers; it must not change the native entity identity. L12 initially tests manifest/projection context; actual journal lifecycle integration needs a separately designed compatibility change.

Before integration, run the unchanged baseline and relevant historical, migration-prefix, backup and installed-package checks. New tests must demonstrate failure accounting and exact raw references, not just a happy-path parser. The installed-package check should exercise the eventual offline command from outside the checkout. No live collector is necessary for these gates.

## Research limitations and observed gaps

- No PHP/Laravel/MariaDB runtime, real API response, permission-policy execution, poller outage or restart/restore scenario was executed. Repository source review does not validate a live deployment's behavior, patch set, serialization driver or permission configuration.
- A narrow repository code search for `last_polled` under `LibreNMS/Polling` returned no matches. The resource/model behavior is verified, but the complete poller write path and module-level success meaning were not established by that search. This gap is why the contract avoids complete-poll-success claims.
- Repository code search located alert implementation files on the default branch. They were then fetched at the selected release commit before being used; default-branch results are path discovery, not compatibility evidence.
- API documentation examples are not suitable fixtures without checking the selected source. In particular, active-only default filtering, lowercase fault sort handling, source timestamp profiles and response counts must not be inferred from broad prose or old examples. The documented single-alert example even has a count inconsistent with its displayed one-item array; the proposed validator follows the inspected response builder.
- No independent guarantee of native-ID uniqueness across database restoration, fault retention duration, complete transition delivery or cross-endpoint snapshot consistency was found. Do not fill those gaps with timestamp or generation heuristics.
- No source lookup failed with an HTTP error. One local multi-file text search used a nonexistent wildcard path and exited 2 after returning the other matches; it made no repository changes and was not an upstream failure. No adapter experiment or fixture execution was attempted.

## Static validation performed for this draft

The first syntax/plan/local-link check exited 0 and confirmed twelve planned cases and thirteen pinned source/blob entries. A separate initial provenance-check helper exited 1 because its generated regular expression was over-escaped (`re.error: unbalanced parenthesis at position 94`). This was a local validation-script error, not an upstream or adapter defect. Replacing the expression with direct table-field extraction produced an exact match for all thirteen fetched path/blob pairs, exit 0. No contract or source metadata was altered to make that check pass.

The final combined static command, run from the repository root, was:

```bash
python - <<'PY'
import json, pathlib, re
expected = {
  "doc/API/index.md": "3e1eaf2127edb74fcd7b52b5f2c3db10d1445a6f",
  "doc/API/Devices.md": "37cfdf5ef8cfb82c956687c8c8a1bd842275effa",
  "doc/API/Alerts.md": "a38e7eaabebbb6fd35872e1713fedf9480963461",
  "doc/API/Pollers.md": "ceefb6eb4b9f96389ea7fa3b1c9c185ce68b2c1d",
  "routes/api.php": "173a8c48a7b06d0889ea976fe2e9b088779d4b3d",
  "app/Api/Controllers/LegacyApiController.php": "1231877ef3c432b54e8179f486ad407de48a2dfb",
  "includes/html/api_functions.inc.php": "97259c0fa01a68663b055921a718cca0bb7bda42",
  "app/Http/Resources/Device.php": "e6d3fa0aa5ddb65b45ac1b300932ab8923aa67fc",
  "app/Models/Device.php": "9d48a782ea93022579b821c1c9ece729ceabbffa",
  "app/Models/AlertFault.php": "71bba699eebed472aca06658666fb04ae67d7ec3",
  "LibreNMS/Enum/AlertState.php": "0b932285a83fb55f6031e0bc4d8c43053f8890ce",
  "LibreNMS/Alert/AlertRules.php": "22c19c5ed01c89cd06b1edc16417a4e6450374db",
  "LibreNMS/Alert/RunAlerts.php": "b249fbdfe4a195cf69e03de68873579546932204"
}
doc_path = pathlib.Path('docs/research/LIBRENMS-COLLECTION-CONTRACT-2026-12-13.md')
plan_path = pathlib.Path('fixtures/librenms/PLAN-DRAFT.json')
doc = doc_path.read_text()
plan = json.loads(plan_path.read_text())
assert plan['status'] == 'draft_not_executable' and plan['execution'] == 'not_executed'
assert not plan['adapter_implemented'] and not plan['live_api_access_performed']
assert plan['response_artifacts'] == [] and plan['completed_acceptance_cases'] == []
assert plan['upstream']['release'] == '26.11.0'
assert plan['upstream']['commit'] == '49d74d08e636521ceeb4d78b672ddec2a5ea8fdb'
assert [c['id'] for c in plan['cases']] == [f'L{i:02}' for i in range(1, 13)]
assert all(c['status'] == 'planned' and c['id'] in doc for c in plan['cases'])
assert plan['coverage']['population'] == plan['coverage']['transitions'] == 'unknown'
assert not plan['coverage']['cross_endpoint_snapshot']
assert not plan['first_implementation']['incident_mutation']
assert not plan['first_implementation']['automatic_generation_inference']
assert not plan['first_implementation']['missing_row_recovery']
assert plan['proposed_request_profile']['requests'][1]['query']['state'] == '0,1,2,3,4,5'
prefix = 'https://github.com/librenms/librenms/blob/' + plan['upstream']['commit'] + '/'
rows = [line for line in doc.splitlines() if line.startswith('| [') and prefix in line]
actual = {line.split(prefix, 1)[1].split(')', 1)[0]: line.split('|')[2].strip().strip(chr(96)) for line in rows}
assert actual == expected
links = re.findall(r'\]\(([^)]+)\)', doc)
local = [p for p in links if not p.startswith(('http://', 'https://', '#'))]
assert local and all((doc_path.parent / p.split('#')[0]).exists() for p in local)
assert (plan_path.parent / plan['upstream']['provenance_document']).resolve() == doc_path.resolve()
assert all(line == line.rstrip() for p in [doc_path, plan_path] for line in p.read_text().splitlines())
print('PASS: draft JSON, 12 unexecuted cases, 13 exact pinned source/blob pairs, unknown coverage, request profile, local links and whitespace')
PY
```

It exited **0** and printed exactly:

```text
PASS: draft JSON, 12 unexecuted cases, 13 exact pinned source/blob pairs, unknown coverage, request profile, local links and whitespace
```

This validates the research artifacts' structure and recorded provenance only. All L01–L12 behavioral cases remain **unexecuted**; none is included in the project's passing executable test count.
