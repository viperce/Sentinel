# Installed package migration-prefix validation — 13 December 2026

## Executed result

**Passed all 64 acceptance checks across 72 recorded commands**, with `completed: true`, zero unexpected failures and all **56 preceding package gates retained**. This was the first and only execution of the extended package harness after the coordinating work stream froze the 0.0.8 runtime, README and package metadata.

The [reproducible harness](../../scripts/validate_package.py) and [complete saved record](package-prefix-0.0.8-2026-12-13.json) retain every exact command, expected/actual exit, output, source/fixture fingerprint, installed inspection and new migration-prefix outcome. The eight new acceptance gates are not additional unittest methods to add to the integrated-suite count.

| Observation | Executed result |
|---|---|
| Package | `sentinel-lab-prototype` 0.0.8, no declared runtime dependencies |
| Host/runtime | Python 3.12.16; Linux 6.18.64 x86_64/glibc 2.41 |
| Already installed tooling | setuptools 84.2.1, wheel 0.48.0, pip 26.2.2 |
| Wheel | `sentinel_lab_prototype-0.0.8-py3-none-any.whl`, 100,225 bytes |
| Wheel inventory | 21 Python modules and four metadata files |
| Source comparison | All 23 build inputs, 11 copied capture fixtures and the harness matched at completion and final fingerprint recheck |
| Installed package | All 21 module bytes matched frozen source; isolated execution used a fresh virtual environment outside the checkout |
| Command results | 58 commands exited 0; 14 deliberate negative commands exited 2 as expected |
| Temporary artifacts | Source staging, wheel, virtual environment and synthetic evidence removed |

Wheel SHA-256:

```text
faadd89278382289aad83248be2ce1a0d03928de72ceeae512dfd5ee3598a2d7
```

Recorded subprocess durations sum to **5.4187 seconds**, excluding harness bookkeeping. This is not total end-to-end time, ingestion throughput or capacity evidence. The historical comparison ran independently alongside this package validation; all timings are observations on the shared development host.

## Preserved execution boundaries

The harness builds with already installed tools, installs a local wheel without dependency download into a fresh disposable environment, and runs isolated Python outside the checkout. An intentionally supplied checkout `PYTHONPATH` is ignored by `-I`. Python audit hooks reject socket operations without replacing the actual socket class. These hooks are test instrumentation, not OS isolation.

The output JSON path is exclusively reserved before building. Each command retains actual/expected exit codes, stdout/stderr and elapsed time; timeouts preserve available output. An explicit completion guard prevents partial/interrupted work from passing. Frozen module, README/metadata, fixture and harness fingerprints remain in the record. Temporary build/install/evidence files are removed at the end. No download, package publication, production connection, live source, hosted CI or paid resource was used.

## New installed fixture

The fixture was generated through the installed frozen schema-1 writer. It contains three original sources across two scopes: a Wazuh source with success/rejection/read failure/retry, a separately expected but unobserved Wazuh source, and a normalized source in a scope with no attempts. Explicit copy migration preserves their old documents before any later operation.

| Original table | Retained rows |
|---|---:|
| Sources | 3 |
| Successful batches | 1 |
| Envelopes | 1 |
| Attempt receipts | 4 |
| Archived scope states | 2 |

Exact original document/hash values survived migration and later appends. The source summaries were compared with their historical version-1 rows; batches, envelopes, attempt receipts and archived scope-state rows retained their exact old values. Every retained table fingerprint matched its original fingerprint. The original schema-1 database bytes remained unchanged.

After migration, a new normalized source was registered in the zero-attempt scope. Both original and later registrations have `after_attempt: 0`, while the original has migration provenance and an unknown registration time and the later registration has local provenance. Both remain valid, with no event/attempt history invented.

In the Wazuh scope, the harness registered another unobserved source, changed the selected source policy A → B, imported padded copies, retired/reactivated the source, returned to policy A, retried the original batch and imported a genuinely new original observation. The supplied fixture clocks are explicitly fixed on 12 December 2026; the validation was executed on 13 December. No timestamp sorting or automatic generation inference is used.

| Selected-source attempt | Configuration / lifecycle revision | Outcome |
|---|---|---|
| 1 | Version 1 / revision 1 | Original seven-digit batch committed |
| 2 | Version 1 / revision 1 | Malformed JSON rejected |
| 3 | Version 1 / revision 1 | Deliberately absent input failed |
| 4 | Version 1 / revision 1 | Original batch retried before migration |
| 5 | Version 2 / revision 2 | Two padded deliveries first committed as an original-observation retry |
| 6 | Version 3 / revision 5 | Original policy-A batch retried after retirement/reactivation |
| 7 | Version 3 / revision 5 | New original observation committed |

The archived selected-scope cutoff stays at four attempts. Current selected-source totals are **seven attempts, three batches, four delivery envelopes, two originals, three configuration versions and five lifecycle revisions**. One rejected attempt, one failed read and three semantic retries remain visible. Both selected-scope and zero-attempt-scope installed verification commands succeeded after the valid appends.

## Bridge and restored backup

The installed public bridge converted the migrated Wazuh ledger using an explicit synthetic request pinned to its current logical state/evaluation. The bounded source-event window is 08:00–08:03 UTC; evaluation time is explicitly 08:05 UTC. Its original stream and generation are reviewed fixture assertions.

Observed first-committing sequences were `[1, 5, 5, 7]`, configuration versions `[1, 2, 2, 3]`, lifecycle revisions `[1, 2, 2, 5]`, and seventh fractional ticks `[7, 7, 7, 0]`. The sidecar retains all seven selected-source attempts and the original migration registration's unknown timestamp. Real coverage remains unknown and `real_capture_executed` remains false.

| Bundle member | Bytes |
|---|---:|
| `manifest.json` | 1,459 |
| `measurements.jsonl` | 1,809 |
| `provenance.json` | 22,786 |
| `assessment.json` | 4,864 |
| **Combined member bytes** | **30,918** |

Publication returned `published`, both directory-sync flags true, staging removed and no warnings on this host. The completed-bundle verifier returned `bundle_consistent`, `verification: internal_consistency`, four measurements, seven retained attempts and `ledger_reverified: false`.

A separate backup was made, explicitly verified and used for another bridge conversion. **All five completed bundle files, including the completion marker, were byte-identical** to the original conversion. The source ledger remained byte-identical. This is a synthetic SQLite recovery check, not an upstream Wazuh or VM restore result. Earlier installed checks retain missing-phase uncertainty and the other bridge publication/contract gates.

## Meaningful inconsistent-history refusal

A disposable copy of the valid migrated ledger was altered as follows:

1. Change the selected archived schema-1 state's `source_set_sha256` to 64 zero characters.
2. Recompute that archived document's canonical digest and its manifest reference.
3. Recompute the manifest document/digest and each current scope state's `migration_sha256` plus row digest.
4. Bind a separate bridge request to the altered current selected-scope digest and unchanged evaluation ID.

The alteration driver uses direct canonical JSON/hash updates. It never invokes the candidate journal verifier to repair the altered history. The negative fixture therefore cannot be rejected merely because the request still names the old state. The exact old/new archive, repaired manifest and current-scope bindings are retained in the JSON record.

Installed `collection verify`, `collection import`, `collection report` and `capture from-ledger` each returned expected exit **2**. Verification/import preserved the inconsistent database's exact bytes; report/bridge produced no output and also preserved those bytes. The original schema-1 and valid migrated ledgers remained unchanged. These checks demonstrate refusal of an inconsistent archive-to-retained-history relationship. They do not claim protection against an owner who rewrites all history and assertions coherently.

The eight added gates cover archived-document preservation, zero-attempt provenance distinction, valid later history, migrated bridge mapping, restored bundle equality, correctly rehashed negative setup, read/write refusal and absence of report/bundle output. All 56 prior gates remain present and passed.

## Exact command and reproduction

Executed after the runtime/README/metadata freeze:

```bash
python3 scripts/validate_package.py --output docs/validation/package-prefix-0.0.8-2026-12-13.json --date 2026-12-13
```

Observed CLI summary, exit 0:

```json
{
  "status": "passed",
  "checks_passed": 64,
  "checks_recorded": 64,
  "commands": 72,
  "failures": []
}
```

The saved result already exists. Reproduction requires a new JSON result path with an existing parent, plus the locally installed build tools identified above. No dependency resolution is performed.

## Failures and limitations

The extended harness passed on its first execution. No failed build, installation or package-validation run preceded this result. Preparation used static parsing and compilation of eight embedded Python driver strings, and a whitespace check; it did not run the package prematurely. The 14 expected exit-2 commands are successful refusal checks rather than failed experiments. Earlier sessions' unsuccessful publication/harness work remains in its original dated records.

This internal schema-1 fixture verifies installed behavior and format boundaries; it is not an independently executed older-code oracle. The [pinned historical comparison](HISTORICAL-COMPATIBILITY-0.0.8-2026-12-13.md) separately checks older interpretation, including a same-ID padded batch rejected before migration and first accepted afterward.

Only the available Linux/Python 3.12 host ran. Python 3.11/Windows, clean-OS deployment, isolated build-dependency resolution, source distributions, signed/reproducible builds, live upstream interoperability, real restart/reset/restore, browser rendering, network storage and crash/power-loss durability remain unverified. The virtual environment shares the host executable/standard library. Logical snapshots, declared provenance and completion inventories provide internal consistency, not authenticated source custody or complete coverage.

## Retained fingerprints

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `scripts/validate_package.py` | 77,234 | `b68e70c2a4cf500a9e1a3eaf2c813f675f9eed6d3468613d1cd59659b9e8c248` |
| `package-prefix-0.0.8-2026-12-13.json` | 913,062 | `21de2591e11c16d755623765659501ec6c104ff7a3a26742a54bb2b89877bcc5` |

All 23 build inputs, 11 copied capture fixtures and the harness were rechecked against current bytes after completion; all matched. The parent work stream owns the private GitHub save and final remote verification.
