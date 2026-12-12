# Wazuh / Windows collection contract — 2026-12-12

**Status: source review and proposed isolated-lab fixtures; no live validation.**
This note extends [the Wazuh lab runbook](../lab/WAZUH-LAB.md), using the existing
[candidate manifest](../../deployment/candidates.json). It does not change the
baseline's `not_deployable` status. No containers, binaries, installations, CI,
or Windows captures were run. One small synthetic Sentinel parsing experiment
was executed locally and is reproduced below.

The immediate offline finding is a compatibility gap: documented Windows
timestamps with nine fractional digits and zero padding after the seventh are
rejected by the current adapter. Fix and test that boundary before treating
real Wazuh exports as a supported input contract. Bookmark recovery and alert
selection also require explicit measurement; neither supplies evidence of
complete delivery.

## 1. Exact source baseline

The manifest's candidate is Wazuh **4.14.11**, with engine commit
`8305693956b88042917970c8d22b1277d41865cf` and Docker configuration commit
`5eb6bcd01bd1b231f391d20634a3e34b443090e2`. The files below were read at those
exact commits on 12 December 2026. The release/tag association comes from the
existing manifest; this task did not repeat signature or image verification.
The `/current/` documentation links are moving references, reviewed on this
date, and do not replace the pinned implementation evidence.

| Pinned file | Git blob SHA | Reviewed contract |
| --- | --- | --- |
| [Event-channel collector][collector] | `8e373ac5c31fc9eaef56d0c1d8d0e9725819aa83` | XML rendering, subscription flags, bookmarks, local send ordering |
| [Windows event-channel decoder][decoder] | `62647eed1969355fbcb53840bb2fca245ac6cbd3` | Original system fields and event-data normalization |
| [JSON event formatter][formatter] | `06f487a5a6bbb75f06b985d5dc4d95eeb824db20` | Manager name, agent ID, wrapper ID |
| [Extended JSON formatter][json-time] | `3fd0de1bef9dc3cd6759fa653770897ab3724e23` | Outer timestamp formatting |
| [Windows Security rules][rules] | `7e092c15661adb346943a3e1d7a71d8939152d9c` | Success/failure rules and explicit suppression |
| [Docker manager configuration][manager-config] | `c5f16dd98afffa9a02ebd7ffef61a03ce13c3b25` | Alert threshold and archive defaults |

## 2. Field and identity contract

The following capture contract is a Sentinel proposal based on the cited
sources. Preserve the native XML and corresponding JSONL in a protected local
fixture bundle; the current adapter reads JSONL, not EVTX/XML. Only synthetic
or deliberately sanitized fixtures belong in this generic repository.

| Field or relationship | Verified meaning / proposed handling |
| --- | --- |
| `data.win.system.eventRecordID` | Microsoft defines EventRecordID as an unsigned-long record number assigned when logged. Preserve its exact decimal value without floating-point conversion. Sentinel bounds it to unsigned 64-bit. It is not, by itself, a globally unique event identity. [Record schema][record-id] |
| `data.win.system.systemTime` | Original event-log time. The pinned decoder copies the XML `TimeCreated/@SystemTime` string. Preserve its precision and offset independently of export time. [Time schema][time-created], [decoder][decoder] |
| `data.win.system.computer`, `.channel`, `.providerName`, `.eventID` | Retain all four in capture evidence. Use a reviewed source mapping for the original computer/channel; do not derive an origin from an agent's display name alone. The existing adapter supports Security events 4624 and 4625 only. [Decoder][decoder], [local implementation](../../sentinel/adapters.py) |
| `manager.name`, `agent.id`, optional `agent.name`, `cluster` | Capture these separately from the original Windows stream. The pinned formatter obtains manager name from the manager's hostname and writes its internal agent ID into JSON. These fields are useful binding assertions, not immutable hardware identity or a signed statement in an exported file. [Formatter][formatter] |
| Outer `id` and `timestamp` | Keep wrapper provenance separate. The formatter derives the wrapper ID from its internal time value plus a manager counter; the timestamp helper emits milliseconds and a numeric offset. Neither replaces native record identity or original event time. [Formatter][formatter], [timestamp helper][json-time] |
| `targetDomainName`, `targetUserName`, `targetUserSid`, `logonType` | Capture field presence as well as values. A failed logon example has a null SID. Keep trusted domain/user mappings and do not merge accounts through `S-1-0-0`. A missing or unmapped required identity remains a rejection. [Microsoft 4625][event-4625], [local adapter](../../sentinel/adapters.py) |
| `rule.id`, `rule.level`, `decoder.name`, export source | Retain these in the local capture bundle to explain selection. Rule identifiers describe upstream processing, not new original observations. Label each file as alerts, archives, or another explicitly documented export. |
| Sentinel `scope`, `source`, origin `namespace` / `generation` | These remain operator-supplied configuration. Proposed original identity is the existing tuple of scope, namespace, generation and native record ID. A manager restart or policy revision does not itself create a new generation. [Envelope contract](../../sentinel/envelope.py) |

The pinned decoder excludes some empty, `-`, and `(NULL)` event-data values.
Therefore missing JSON keys must be checked against native XML before
attributing their absence to transport loss. [Decoder][decoder]

### Precision: original incompatibility and completed offline correction

**0.0.6 implementation update, 12 December 2026:** the collection-only correction is complete, with 23 independent timestamp regressions and a pinned earlier-code historical-ledger comparison. Equivalent eight/nine-digit zero padding now preserves the seventh tick and existing identities. The legacy adapter remains limited to seven digits; unsupported finer precision still fails closed. The original probe below is retained as evidence of the earlier gap, not as the current result. See [the compatibility decision](../TIMESTAMP-COMPATIBILITY.md) and [executed results](../TEST-RESULTS.md).

Microsoft's event API identifies time as FILETIME and the record number as
UInt64; FILETIME uses 100 ns units. This describes representation, not measured
clock accuracy. Official 4624 and 4625 XML examples nevertheless render nine
fractional digits with the last two zero. The pinned Windows rules also contain
such a timestamp example, and the decoder copies the text without shortening
it. [System property types][system-properties], [FILETIME][filetime],
[4624 example][event-4624], [4625 example][event-4625], [rules][rules],
[decoder][decoder]

At Sentinel checkout `6ebca0e330d185e12d72cc26c0ca9c7b724b9c69`, this synthetic
probe used the project's own fixture builder and a temporary file:

```sh
python3 - <<'PY'
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, 'tests')
from collection_support import collection_configuration, jsonl
from support import windows_record
from sentinel.collection import parse_config, load_batch
with TemporaryDirectory() as directory:
    path = Path(directory) / 'synthetic.jsonl'
    for stamp in ('2026-12-12T08:00:00.0730815Z',
                  '2026-12-12T08:00:00.073081500Z',
                  '2026-12-12T08:00:00.073081501Z'):
        path.write_bytes(jsonl([windows_record(timestamp=stamp)]))
        batch = load_batch(path, parse_config(collection_configuration()))
        print(stamp, batch.counts['accepted'], batch.counts['rejected'])
PY
```

Observed results, exit status 0:

```text
2026-12-12T08:00:00.0730815Z 1 0
2026-12-12T08:00:00.073081500Z 0 1
2026-12-12T08:00:00.073081501Z 0 1
```

This was a safe rejection, not silent time corruption. The original proposed change was:
accept bounded eight/nine-digit spellings only when every digit after the
seventh is zero; normalize those zeros without losing the seventh tick. Keep
existing identities for already supported inputs, keep nonzero finer precision
rejected, and test semantic equality, offsets, invalid dates, conflicts and
retry accounting. Do not broaden the core event timestamp schema merely to
accommodate a source spelling. The original research task did not modify the parser; the subsequent 0.0.6 change implements this bounded behavior without changing the legacy adapter or stored identity constants.

## 3. Bookmarks and reset boundaries

**Pinned implementation:** `win_start_event_channel` starts with future-only
subscription flags. With `only-future-events=no`, it enables bookmarks and
attempts to read a channel-named file below `bookmarks/`; a readable bookmark
selects `EvtSubscribeStartAfterBookmark`. Without one, the flags remain
future-only. Failure of the bookmark subscription triggers a future-only retry.
It does not set `EvtSubscribeStrict`. The send callback updates the bookmark
after its local queue-send attempt even when that send reports failure.
These are source-code observations, not measured delivery outcomes.
[Pinned collector][collector]

Microsoft documents that non-strict bookmark subscription can resume near a
missing bookmarked event; strict mode instead reports absence and supports
missing-record notification. Thus a successful subscription alone does not
prove there was no gap. [Subscription flags][subscribe-flags],
[bookmark contract][bookmarks]

The current Wazuh localfile reference defaults `only-future-events` to `yes`
and allows XPath filtering. Its generic text-file rotation guidance should
not be interpreted as proof that this pinned event-channel implementation
replays an entire retained Windows log on first enrollment. [Localfile][localfile]

**Engineering inference:** record IDs, bookmarks and manager/agent keys answer
different questions. A bookmark is a collector position, not an acknowledged
end-to-end receipt. Record IDs observed after a clear, clone, rollback or
rebuild need explicit lineage review. Microsoft documents event 1102 for
clearing the Security audit log, but neither observing it nor seeing a lower
record number is sufficient for Sentinel to assign a generation automatically.
The current adapter skips 1102 as unsupported. Preserve it as separate lab
evidence and record the operator's generation decision. [Event 1102][event-1102],
[local adapter](../../sentinel/adapters.py)

## 4. Selection bias and a useful denominator

The pinned Docker manager enables JSON alerts, sets the alert threshold to 3,
and disables JSON archiving. The documentation distinguishes alert output from
`logall_json`, which retains received events even when they do not trigger an
alert. Archiving therefore concerns events received by Wazuh; it does not prove
every intended Windows event reached the manager. [Pinned configuration][manager-config],
[alert management][alerts], [global configuration][global]

At the pinned ruleset, 60105 is a level-5 logon-failure rule, 60106 a level-3
logon-success rule, and 60232 suppresses specified service-account type-5
successes at level 0. Rule 60194 supplies another success-suppression path.
The comment above 60194 mentions type 5, but its actual predicates must be
reviewed rather than assuming that comment adds a logon-type restriction.
Actual matching still depends on the complete effective ruleset and input.
[Pinned rules][rules]

**Proposed measurement:** retain four separate counts for a bounded test window:
native Windows observations matching the declared audit/query scope; Wazuh
archived observations when bounded archiving is intentionally enabled; Wazuh
alerts; and Sentinel accepted/skipped/rejected records plus unique observations.
Join records by reviewed original identity, not outer alert ID. Account for
duplicates separately. A numeric gap in EventRecordID can include unrelated or
filtered events and is not itself a measured loss rate. Missing endpoint ground
truth means the delivery denominator remains unknown. Never use alert counts
alone to compare detection quality or label network coverage complete.

## 5. Proposed capture / restart / reset / restore fixtures

**0.0.6 offline preparation update:** [strict manifests and a normalized measurement assessor](../CAPTURE-FIXTURES.md) now exercise C1–C3 using synthetic artifacts. C4–C10 validate as unexecuted plans. The [capture demonstration](../validation/capture-demo-0.0.6-2026-12-12.json) passes 12 checks across 11 CLI commands; it preserves unknown coverage and missing-phase comparisons. It does not parse native exports, run the upstream cases below or prove that normalized measurements derive from real captured events.

**None of these lab experiments has been run.** Use one disposable Windows
endpoint and the isolated manager described in the lab runbook, after its
existing deployment gates are satisfied. Use a fixed short window, a bounded
set of deliberate test actions, and a stop condition for time/disk growth.
Preserve original native export, manager JSONL, hashes, effective configurations,
agent build, Windows build, audit policy, timezone/time-sync state, bookmark
presence/hash and diagnostic logs. Record absence as an observed result.

| Fixture | Controlled case and capture evidence | Expected comparison and unresolved questions |
| --- | --- | --- |
| C1 — normal capture | A benign success, several deliberate failures, then success; native XML plus available alerts/archives | Check exact record ID, original time, computer/channel, target identity and type. Compare counts by original identity; actual export compatibility remains unverified. |
| C2 — time spellings | Retain naturally emitted fractional widths; add separately labelled synthetic 6/7/8/9-digit variants | The 0.0.6 collection correction preserves equivalent zero-padded identities in synthetic tests; naturally emitted capture text still needs actual lab validation. Genuine finer precision remains unsupported. Do not replace original capture text. |
| C3 — ordinary agent restart | Keep the Windows log intact; generate labelled before/during/after actions. Run separately with future-only and bookmark recovery configurations | Compare received original sets, duplicates and gaps; retain effective setting and bookmark state. These are two different contracts, not interchangeable restart results. |
| C4 — absent or unusable bookmark | On a disposable clone, preserve the original bookmark, then test missing and invalid copies separately | Capture collector diagnostics and the first received native ID. Determine which retained records are absent; never report a new subscription as a full backfill. |
| C5 — manager interruption | Keep the agent running while the isolated manager is unavailable, then restore connectivity | Measure delivery lag, retries and any missing originals against endpoint evidence. Separate transport/queue behavior from the collector's bookmark position; no capacity guarantee is established here. |
| C6 — bounded log reset | Preserve the pre-reset native export, perform a deliberate test-log clear only in the disposable VM, preserve 1102 and post-reset records | Record actual counter behavior and subscription recovery. Establish a new operator-reviewed generation before importing ambiguous reused native IDs. Keep both histories. |
| C7 — endpoint rollback or clone | Restore an isolated endpoint image from before later observations; prevent the original and clone from concurrently sending with copied identity | Record restored log/bookmark/enrollment state and distinguish identical old observations from divergent new ones. Pause lineage assignment when continuity cannot be proven. |
| C8 — same-version manager restore | Restore into a disconnected replacement with the captured configuration, identity state, logs and index data | Compare prior original observations, exports, counts and time ranges before allowing one lab agent back. Manager wrapper IDs or hostnames are not the sole equality test. |
| C9 — identity/configuration revision | Re-enroll the same lab endpoint or change its explicit manager/agent mapping without clearing the native log | Document whether the original stream is continuous. Use an explicit configuration revision; old evidence must retain its prior binding. Reimported originals cannot establish new-period freshness. |
| C10 — selection controls | Repeat a small known event set under a declared XPath filter, an altered alert threshold and the relevant success-suppression conditions | Preserve effective rules/config hashes for each run. Separate intentional selection from missing delivery. Bounded archives, if enabled, form an additional comparison stage rather than universal ground truth. |

Wazuh's restore guide is explicitly for backups of the same version. Its backup
guide includes identity/configuration files and indexed-data snapshots. The
capture record must also state whether endpoint native logs and bookmarks were
restored; restoring only the manager cannot establish endpoint stream continuity.
[Restore guide][restore], [backup guide][backup]

## 6. Ordered next work

1. Completed in 0.0.6: bounded zero-padding support, independent old-ID/tick/rejection tests and historical-ledger comparison. Preserve [the explicit compatibility decision](../TIMESTAMP-COMPATIBILITY.md); future changes must not silently broaden legacy verification.
2. Completed as synthetic preparation: strict bounded manifests, reviewed lineage, input hashes, selection/phase labels, duplicate/conflict accounting and unknown outcomes. Next, bind normalized Sentinel-stage measurements to verified ledger evidence; current fixtures are assertions rather than an implemented raw-to-measurement provenance chain. Keep raw conversion and absent metadata explicit, without a live connector or automatic generation inference.
3. Complete the existing provenance/runtime gates before any isolated VM run.
   Start with C1–C3; use their actual records to validate archive/alert export
   shapes and adjust the remaining matrix. The later reset/restore cases need
   their own controlled local evidence, not inferred pass marks.

Research limitation: two guessed backup URLs were unavailable; the documented
runbook URLs under `/migration-guide/` were then opened successfully. Source
reading cannot establish bookmark durability, sustained buffering, exactly-once
delivery, build-specific field shapes, or detection effectiveness.

[collector]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/src/logcollector/read_win_event_channel.c
[decoder]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/src/analysisd/decoders/winevtchannel.c
[formatter]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/src/analysisd/format/to_json.c
[json-time]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/src/analysisd/format/json_extended.c
[rules]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/ruleset/rules/0580-win-security_rules.xml
[manager-config]: https://github.com/wazuh/wazuh-docker/blob/5eb6bcd01bd1b231f391d20634a3e34b443090e2/single-node/config/wazuh_cluster/wazuh_manager.conf
[record-id]: https://learn.microsoft.com/en-us/windows/win32/wes/eventschema-eventrecordid-systempropertiestype-element
[time-created]: https://learn.microsoft.com/en-us/windows/win32/wes/eventschema-timecreated-systempropertiestype-element
[system-properties]: https://learn.microsoft.com/en-us/windows/win32/api/winevt/ne-winevt-evt_system_property_id
[filetime]: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-dtyp/2c57429b-fdd4-488f-b5fc-9e4cf020fcdf
[event-4624]: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4624
[event-4625]: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4625
[event-1102]: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-1102
[subscribe-flags]: https://learn.microsoft.com/en-us/windows/win32/api/winevt/ne-winevt-evt_subscribe_flags
[bookmarks]: https://learn.microsoft.com/en-us/windows/win32/wes/bookmarking-events
[localfile]: https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/localfile.html
[alerts]: https://documentation.wazuh.com/current/user-manual/manager/alert-management.html
[global]: https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/global.html
[backup]: https://documentation.wazuh.com/current/migration-guide/index.html
[restore]: https://documentation.wazuh.com/current/migration-guide/restoring/index.html
