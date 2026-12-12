# Provenance and collection-health design review

Date: **12 December 2026**. Starting checkpoint: `48069e29dd115925ca8a23984f824f014f6f2138` (version 0.0.3). This is a focused internal design review, primary-source check and independent adversarial implementation review, not a production security audit.

## Compatibility decision

The existing evidence verifier checks each stored batch against the current adapter version and recomputes findings under the current legacy rule version. Changing those constants would invalidate previously valid databases even if their SQL tables did not change. The integration therefore preserves the v2 event reader, existing adapter behavior, legacy evidence schema and legacy example rules. An opt-in collection path uses a separately identified ledger and a new filename. It must refuse legacy databases and unrelated SQLite files rather than silently reinterpret them.

This is a compatibility boundary, not a database migration. Older evidence remains accessible through the original commands; no combined cross-store view or transfer of unknown historical provenance is implied. A future migration needs an explicit policy for missing source-generation and receipt metadata and must preserve the old source database.

## Identity and timestamp findings

Microsoft defines `EventRecordID` as the record number assigned when the event is logged, with an `unsignedLong` schema type. The documented field is not a global event identity. Microsoft defines `TimeCreated/SystemTime` as the system time when the event was logged. These fields belong to the source observation; a collector wrapper's timestamp and ID describe a different layer. [EventRecordID schema](https://learn.microsoft.com/en-us/windows/win32/wes/eventschema-eventrecordid-systempropertiestype-element), [TimeCreated schema](https://learn.microsoft.com/en-us/windows/win32/wes/eventschema-timecreated-systempropertiestype-element).

The classic EventLog remoting clear operation explicitly requires the next written record to receive number 1. That source supports treating record-number reuse as a real possibility, but it is not a claim that Sentinel detects resets in modern Windows logs. Generation assignment remains an explicit local configuration assertion. A reused native record number with changed semantic content and an unchanged generation should fail as conflicting evidence. [MS-EVEN ElfrClearELFW](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-even/9b7a5f23-0269-4ed7-85ad-a7087af66b44).

The original adapter included Wazuh agent ID in its source-scoped event identity. Different collectors can assign different agent IDs to the same original endpoint. Shared provenance must instead use an explicitly configured original endpoint/log namespace and generation. Scope must remain part of that key. Independent endpoints, channels or generations must remain distinct even when record numbers and timestamps coincide. This is a design inference from the source-field semantics, not an upstream uniqueness guarantee.

Wazuh's documented JSON example contains both a wrapper `timestamp` and Windows `systemTime`, with different instants and timestamp spellings; the latter retains seven fractional digits. Microsoft’s 4624 XML example shows nine fractional digits. The current Wazuh JSON profile must therefore state its supported precision explicitly, preserve its seventh tick for identity/consistency, and avoid claiming universal Windows XML compatibility. [Wazuh Defender example](https://documentation.wazuh.com/current/user-manual/capabilities/malware-detection/win-defender-logs-collection.html), [Microsoft 4624 example](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4624).

## Acceptance conditions for the new collection path

1. **Bound provenance to configuration.** Untrusted input cannot choose the correlation scope, canonical asset, original namespace, generation or identity assurance. Matching configuration is not authentication of the source.
2. **Preserve each delivery separately.** Copied observations may share one correlation identity while collector ID, receipt time, upstream rule IDs and raw-line hashes remain inspectable. Different underlying native IDs must not merge merely because text, principal and time match.
3. **Keep failure accounting atomic and honest.** Successful receipts, accepted envelopes and their projection belong in one transaction. A rejected batch may store a bounded failure receipt but must add no evidence from its accepted subset. A failed database write cannot be described as a durably recorded failure.
4. **Distinguish complete and aborted reads.** Only an input read through EOF has a full-file fingerprint. Size-limit or I/O aborts must not present a prefix digest as the digest of the complete file. Failure summaries must not retain raw source payloads, filenames, parser exceptions or identity fragments.
5. **Separate attempt, delivery and source freshness.** Recently importing an old file does not make its source data current. An identical retry, empty import, skipped-only input or rejected batch cannot manufacture new source evidence. Source completeness and security findings remain separate from freshness.
6. **Make recovery explicit.** A retry of an old good batch must not conceal a later failed collection attempt. Configuration changes retain their fingerprints and cannot silently rewrite prior lineage or reset the meaning of a source's freshness history.
7. **Bound durable history.** Limit sources, attempts, envelopes, rejection summaries and read sizes before unbounded parsing or allocation. Verify stored accounting and referenced evidence. Fail closed at a bound rather than silently dropping history.
8. **Test clock and storage failures.** Inject current time to exercise exact thresholds, future source times, clock rollback and stale recovery. Inject database write failures and corrupt accounting to prove rollback and detection. Use only synthetic records.

## Review scope limits

The sources were checked on 12 December 2026. No live Windows event log, Wazuh service, collector or VM was used to validate field behavior. Explicit namespace and generation configuration can be wrong; the offline prototype cannot independently authenticate those assertions. A local database owner can rewrite evidence and its hashes. No production delivery guarantee, OCSF conformance or end-to-end monitoring coverage follows from this design.

## Independent implementation checks

The reviewer added `tests/test_collection_review.py` without editing the implementation modules. After the coordinating developer's corrections, **19 independent tests passed with no failures or errors**:

```sh
python3 -m unittest discover -s tests -p test_collection_review.py -v
```

Two concrete defects were reproduced and corrected during this review:

| Defect | Reproduction and implication | Observed correction |
| --- | --- | --- |
| A direct API caller could change canonical account mappings while retaining an old configuration fingerprint. | Replacing `CollectionConfig.legacy.principals` through `dataclasses.replace` left its redacted configuration summary unchanged. A subsequent native event was accepted under a different principal using the same registered source. This bypassed the intended fixed-configuration check. | The configuration now retains immutable canonical material and reparses it before use, comparing all runtime fields with the independently reconstructed configuration. The same attempted replacement now fails before an input or database change. |
| An invalid JSON adapter type escaped the CLI's safe error path. | Setting the configuration's `adapter` to a list reached set membership and raised an unhandled `TypeError`. | Explicit string checks precede adapter-enumeration checks. Invalid list, object, integer, boolean and null values now return exit code 2, create no ledger, and do not disclose local pathnames. |

Additional checks demonstrated that envelopes cannot claim an unconfigured original stream or use a rejected line as accepted evidence. Synthetic SQLite triggers aborted insertion after work had begun; the original evidence, attempts and source inventory remained unchanged. A deleted unused envelope, deleted receipt, false retry flag with its individual hash recomputed, and altered envelope content were all rejected by verification. Retrying against corrupted evidence did not repair or overwrite it. A lowered receipt quota refused the next attempt without deleting history.

Every new collection CLI command ran with socket creation prohibited: register, import, status, verify, report, export and backup, followed by verification of the backup. A rejected import returned exit code 2 and a persisted failure receipt without reflecting the synthetic account name. A database write failure returned a fixed error without claiming durable receipt creation or revealing the injected SQL error text. Reports, exports and backups refused existing output paths, and an unknown-scope report left the database unchanged and created no file.

HTML parsing of a report containing synthetic script/image-like asset, principal and rule values found no injected active elements or event-handler attributes. All four finding evidence links pointed to generated observation anchors. Extra raw payload fields and rejected-record account values were absent from the stored database and JSON export. These are programmatic checks; browser rendering and a browser-engine audit remain outside the executed validation.

The collection-health reviewer also corrected the distinction between historical clock anomalies and active anomalies. A historical event/receipt ordering anomaly is retained as a counter while valid later evidence can recover current relative health; a retained future event still prevents an unwarranted current-state conclusion. Pure health tests cover those cases separately.
