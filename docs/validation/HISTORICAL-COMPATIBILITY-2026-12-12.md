# Historical ledger compatibility — 12 December 2026

The timestamp change was checked against an **executed 0.0.5 reference package**,
not values guessed from the new implementation. The reference is reconstructed
from local Git commit
[`fac2928ed9e4c1b55daa936e586a3c856124a48d`](https://github.com/gregvaneyk/Priory-Sentinel/commit/fac2928ed9e4c1b55daa936e586a3c856124a48d).
The current package in this experiment was **0.0.6**.

**Result: four reference-construction checks and 28 current compatibility checks
passed.** Both isolated worker processes exited 0. Complete current views,
original SQL column values and quiescent source bytes were preserved where the
operation was read-only. New acceptance of padded timestamps did not rewrite an
older rejected attempt.

The [reproducible harness](../../scripts/check_historical_compatibility.py) and
[exact successful record](historical-compatibility-0.0.6-2026-12-12.json) retain
the commands, package versions, source and fixture fingerprints, all check
outcomes, emitted events/findings, per-table row counts/digests and view/evaluation
fingerprints. The [first unsuccessful harness record](historical-compatibility-first-attempt-2026-12-12.json)
is also retained.

## Method and reproducibility

Run from a checkout that already contains the pinned Git commit. No automatic
fetch, download, installation or dependency resolution is performed. Select a
new result filename; its parent directory must exist:

```bash
python3 scripts/check_historical_compatibility.py --output local-data/historical-check-NEW.json --date 2026-12-12
```

The saved run used:

```bash
python3 scripts/check_historical_compatibility.py --output docs/validation/historical-compatibility-0.0.6-2026-12-12.json --date 2026-12-12
```

The harness reads the 15 Python modules at the pinned commit using `git ls-tree`
and `git show`. It copies them into a private temporary reference directory and
copies the corresponding current modules into another temporary directory. Two
separate `python -I` processes explicitly import their selected copy from outside
the checkout. Package import location is checked. Python socket audit hooks
reject network operations inside the workers; these hooks are test
instrumentation, not an operating-system isolation guarantee.

The first process creates synthetic files and three historical database formats
using only the pinned source. It writes full verified views and bounded raw
table contents into temporary oracle data. The second process compares current
reads against those exact values before exercising backup, explicit copy
migration and a new padded-timestamp import. Each fixture table is bounded to
256 rows; the source inventory is bounded to 32 modules and 128 KiB per pinned
module. Worker subprocesses have 60-second timeouts. These are harness bounds,
not production performance measurements.

The original legacy evidence writer has no clock-injection parameter. Its
module-local `datetime` object is replaced only inside the disposable reference
process so that its synthetic import/evaluation metadata is deterministic. The
reference source files themselves remain unchanged. Collection operations use
their supported injected-clock API. Final view evaluation is fixed at
**12 December 2026, 08:20 UTC**.

## Historical fixtures exercised

| Format | Constructed reference history |
|---|---|
| Original top-level v2 evidence | Three synthetic authentication failures followed by success, with its legacy event identities and finding |
| Collection database schema 1 | An expected source plus an observed source; successful import, identical retry, rejection of the eight/nine-digit padded file and a missing-file failure |
| Collection database schema 2 | The same initial attempts, then configuration A → B, retry under B, explicit retirement/reactivation, genuinely new seven-digit evidence, return to A as version 3, and retirement of an unused expected source |

The schema-2 main source ends its reference history at lifecycle revision 5,
configuration version 3. Its earlier failed/rejected attempts, prior bindings
and lifecycle operations remain present. The two padded rows refer to one
original observation and use synthetic source times `.07308150Z` and
`.073081500Z`. The old package rejects both; the current collection path accepts
both occurrences as one original observation.

These are **newly generated fixtures from earlier code**, not real production
databases or a claim that a live historical capture has been validated. No real
identity, credential, endpoint or network was used.

## Exact checks and observed outcomes

For all three formats, the current implementation reproduced the pinned
reference's **complete verified view**. It also preserved each exact SQL column
value and its canonical string bytes while reading. Backup reproduced both the
view and the table values. Each original source file retained its physical
SHA-256 and byte length after read/backup.

The supported-time oracle contains **11 cases**: fractional widths zero through
seven, a nonzero seventh digit, and equivalent positive/negative UTC offsets.
Each case records the old legacy event ID, normalized event fields, precision
accounting and complete collection envelope. All current values matched the
reference exactly. This checks the unchanged supported input path independently
of the new padded-time acceptance tests.

The legacy adapter still rejected both padded spellings. Attempting to ingest
that rejected batch left the old evidence database unchanged. An ordinary write
to collection schema 1 was refused without changing its bytes.

Copy migration preserved the reference's sources, batches, envelopes, attempts,
events, findings and evaluation ID. The comparison projected the upgraded SQL
tables onto every original column and checked the archived old `scope_state`
against the original rows. Initial registration times stayed null with explicit
migration provenance. The original schema-1 file remained unchanged.

The current parser then imported the same formerly rejected padded file into
both the historical schema-2 ledger and the migrated ledger. Each new import
accepted two occurrences as one new original observation. The complete earlier
attempt prefix, including the old rejection, remained equal to its reference
value. Every earlier SQL row other than the intentionally recomputed current
scope state remained present with its exact column values. Coverage remained
`unknown` in both the ledger view and health projection.

The three compatibility modules `adapters.py`, `replay.py` and `journal_v1.py`
were additionally checked for byte equality with the pinned source. The frozen
`journal_v1.py` module imports collection helpers from the current package. Its
supported **reader** behavior is the compatibility promise tested here. The
harness does not claim that calling its old-format writer directly under a new
package is a supported production API; old-format fixture creation uses the
complete pinned package instead.

### Preserved evaluation fingerprints

| Reference format | Evaluation ID before and after the current read |
|---|---|
| Original v2 evidence | `d6e695230f2c73394ca577d3444e552ce20d5f465e7ce60760c0497f6c3c93fb` |
| Collection schema 1 | `c5e0cfb6dc368068c560af3536d419569febad57b76031265705e6143bd7db81` |
| Collection schema 2 | `6dd7390412cba268a5d4873d2b0484efbb613139467e39f97a3c780c013aebbc` |

The migrated schema-1 evaluation ID also remained
`c5e0cfb6dc368068c560af3536d419569febad57b76031265705e6143bd7db81`.
Migration adds lifecycle metadata and changes the collection state fingerprint;
it does not change the historical detection evaluation. New supported imports
can legitimately change subsequent evidence/evaluation fingerprints.

## Exact execution and failed experiment

Runtime: **Python 3.12.16, SQLite 3.53.1, Linux x86_64**.

The successful reference worker ran in **0.376368 seconds** and the current
worker in **0.269935 seconds**, both exiting 0. These are small-fixture worker
durations, not throughput or capacity results. The successful record has
`completed: true`, no failures, confirmation that its frozen current source
files stayed unchanged during execution, and confirmation that temporary source
copies, databases and full oracle data were removed afterward.

The first run passed its four reference checks but failed while serializing the
oracle's accounting data:

```text
TypeError: Object of type mappingproxy is not JSON serializable
```

The immutable collection count mapping was copied to an ordinary dictionary for
the JSON record. No Sentinel runtime change was required. The first run correctly
recorded failed/incomplete status despite its earlier passing assertions; it
never started the current-code comparison. Its exact record is linked above.
The corrected run then passed all four reference checks and 28 current checks.

Successful harness SHA-256:

```text
7b97fdb1c08f3448ba1a91f2e80c79961b463cd358a4949484cae3e28c2a1671
```

Successful JSON record SHA-256:

```text
751736e8193988cb548fb9fbe65a99dfe35a4502ab0431522543e0a4f1976f34
```

The record lists all frozen source inputs and the **11 modules actually loaded
by the workers**. CLI/report/capture modules are not executed by this direct-API
historical experiment. Later unrelated CLI additions do not extend its scope;
match the loaded-module fingerprints before treating these results as evidence
for a later runtime. A material change to a loaded module requires a fresh run.

## Limits and decisions

This experiment establishes bounded compatibility on the stated host and
synthetic fixtures. It does not establish Python 3.11/Windows execution, live
Wazuh export shapes, authentication, telemetry completeness, tamper-proof
custody, filesystem crash behavior or concurrent-writer safety. It does not
replace the independent timestamp adversarial tests, migration failure tests or
installed-package checks.

Old receipts are historical statements about the import attempt that produced
them. The new parser's ability to accept an equivalent spelling must not change
those old outcomes. The old package is reconstructed from the pinned source on
each run so that current parser behavior cannot silently redefine the oracle.
