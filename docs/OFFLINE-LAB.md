# Offline integration contract — 0.0.3

This document describes the retained legacy commands and database format. Version 0.0.4 adds a separate [collection/provenance contract](COLLECTION-LAB.md) with durable failure accounting and original-observation identities. The legacy behavior below remains unchanged; the two database formats are not interchangeable.

## Purpose and status

Prove a small, reproducible event-to-evidence workflow before connecting upstream services. All committed fixtures use fictional assets/accounts and reserved example domains. The Wazuh adapter is based on primary-source field definitions and synthetic representations, not a capture from a running Wazuh installation. Broader source compatibility remains an acceptance gate.

## Data path

1. Load a bounded, duplicate-key-free source configuration. Its bindings become deeply immutable.
2. Read a bounded UTF-8 JSONL file, accounting for accepted, duplicate, unsupported and rejected records.
3. Normalize supported observations into the v2 event contract and canonical UTC time. Canonical identifiers come from configuration.
4. Reject an entire batch if any record is malformed or has an unresolved mapping. No partial evidence is committed. Unsupported event types are separately counted as skipped.
5. In one SQLite transaction, validate existing evidence, insert new events/provenance, recompute current findings over the bounded scope, and update the evaluation pointer. Conflicting identifiers or storage errors roll back the transaction.
6. Verify current event fingerprints, source references, import accounting and the reproducible finding projection before producing a report/export.

## Source configuration

`schema_version`, `adapter`, `scope` and `source` are required. `scope`/`source` use an ASCII identifier profile up to 128 characters. The Wazuh adapter additionally requires a manager name, an agent-to-computer/asset map and an explicit domain-and-user-to-canonical-principal map. See `examples/wazuh-source.json`.

The file is an owner-controlled input. Configuration matching does not authenticate an external server or prove that its exported records are truthful. A future live collector needs authenticated transport and separately protected configuration.

Wazuh payload fields named `scope`, `source`, `principal` or `asset` do not determine those normalized identities. A configured agent must also match its expected computer. Mapping normalizes ASCII case only; distinct Unicode names are not collapsed through general Unicode case folding. Additional legitimate name variants must be configured explicitly. Domain-free/unknown accounts fail rather than being merged heuristically.

## Wazuh Windows profile

Only `data.win.system.eventID` 4624/4625 from the Security channel and `Microsoft-Windows-Security-Auditing` provider become authentication observations. The attempted/new logon identity uses `data.win.eventdata.targetDomainName` and `targetUserName`. `subject*` fields are not substituted. A null SID such as `S-1-0-0` is not a canonical account identifier.

Time comes from `data.win.system.systemTime`, not manager receipt time. Core timestamps use uppercase RFC3339 with a known offset and at most six fractional decimal digits; the v2 profile deliberately rejects pre-Unix-epoch time, leap seconds and the unknown `-00:00` offset. The Windows adapter accepts seven ASCII fractional digits and records precision reduction to microseconds. The seventh digit remains part of observation identity. Events at the same normalized instant do not establish a before/after relationship.

Observation ID hashes the configured agent ID, computer, channel, Windows eventRecordID and canonical source instant including the seventh fractional digit. Equivalent UTC spellings cannot turn one failure into several failures. Windows record IDs can be reused after log reset, so record number alone is insufficient. Wazuh's alert wrapper ID, level and aggregate rule are not used as an additional authentication event. Repeated wrappers carrying the same original observation deduplicate.

This cannot deduplicate the same original event arriving through independently configured source instances. A trusted shared observation identity is a future contract extension. It also does not retain logon type in the minimal normalized schema or apply production tuning for service accounts. These limits are explicit in the benchmark's false-positive/false-negative examples.

Official field references: [Wazuh Windows event sample](https://documentation.wazuh.com/current/user-manual/capabilities/malware-detection/win-defender-logs-collection.html), [tagged Windows rules](https://github.com/wazuh/wazuh/blob/v4.14.11/ruleset/rules/0580-win-security_rules.xml), [Microsoft 4624](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4624), [Microsoft 4625](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625).

Wazuh alerts are a filtered output, not complete telemetry. Upstream defaults and suppression rules can omit events; enabling all archive logging is a separate retention/volume decision. See [event logging](https://documentation.wazuh.com/current/user-manual/manager/event-logging.html) and [tagged manager defaults](https://github.com/wazuh/wazuh/blob/v4.14.11/etc/ossec-server.conf). No live configuration is changed by this project.

## Storage and evidence

- Event identity: `(scope, source, event_id)`; conflicting content at that identity is an error.
- Batch identity: SHA-256 of exact input fingerprint, source-configuration fingerprint and adapter version.
- Finding identity: SHA-256 of rule identity/version and ordered canonical evidence content.
- Evaluation identity: scope, rule version, canonical event-set fingerprint and finding-set fingerprint.
- Each accepted source line retains batch ID, line number, event reference and SHA-256 of the original line bytes. Full raw input is not stored.
- Current findings are a recomputed projection. A late earlier success can legitimately retract an earlier example finding. The prototype is not an incident case ledger or an immutable forensic evidence system.
- A current evaluation pointer detects accidental deletion even when a removed event did not generate a finding. Foreign references, per-batch counts and provenance are checked as well.

The checks do not provide cryptographic custody or protection from a malicious database owner. A coherent rewrite can defeat local hashes. SQLite is plaintext; future encrypted deployments depend on the operator's storage and secret controls. No keys are embedded in the code.

Database schema 1 has no automatic upgrade path yet. Existing unrelated databases are refused. Rule/adapter version changes require an explicit migration/re-evaluation design; do not silently edit old evidence to make a check pass.

## Error and output behavior

`import` returns structured accounting and exit code 2 for record rejections, with no database changes. Error descriptions omit raw payloads, usernames, local filenames and parser internals. Unsupported sources/event types are counted, not presented as covered. Parser overflow aborts the file.

Reports are explicitly scoped, HTML-escaped, script-free and self-contained. Their CSP rejects external loads. Evidence anchors use derived safe hashes. `report`, `export` and `backup` refuse existing or symlink destinations. Unknown scopes fail rather than producing an empty healthy report. Failed attempts are visible in command output but are not yet persisted as a durable operational incident stream; a saved report is a point-in-time view, not a current collection-health dashboard.

The SQLite backup command uses its consistent backup API. Verification of the restored copy is a separate command and was exercised in the demonstration. No automatic retention/deletion or production remediation exists.

## Resource bounds

| Surface | Current bound |
|---|---:|
| Core replay JSONL line | 16 KiB |
| Adapter line / source configuration | 64 KiB |
| Explicit internal JSON decoder maximum | 1 MiB |
| Input file | 16 MiB and 10,000 lines including blanks |
| JSON container nesting | 64 |
| Normalized text field | 256 characters, no control/format/surrogate characters |
| Scope retained events | 10,000 |
| Scope committed imports | 1,000 |
| Scope provenance rows | 50,000 |

These are deliberate development bounds, not a throughput/scalability claim. They prevent the prototype from being mistaken for a production ingest service.
