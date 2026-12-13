# Historical compatibility — execution provenance 0.0.10

Date: **13 December 2026**, Africa/Johannesburg session date. The unchanged
historical harness passed **four pinned-reference checks and 28 current checks**
on its first 0.0.10 execution. Both worker processes and the outer driver exited
0 with empty stderr. No failed historical execution, repair or retry occurred.

The [complete exact record](historical-compatibility-0.0.10-2026-12-13.json) is
**76,727 bytes**, SHA-256
`442db2a10121204b34d3d711bbd8dde5205e1b06e7030c33df496b55972e2627`.
It retains pinned source fingerprints, actually loaded module fingerprints,
worker argv/output/timings, synthetic input hashes, complete oracle/current
results, failures and cleanup verification.

## Exact execution

```bash
python3 scripts/check_historical_compatibility.py --output docs/validation/historical-compatibility-0.0.10-2026-12-13.json --date 2026-12-13
```

The destination must be new. The required original commit must already be
available locally; the harness performs no network fetch. Complete outer stdout:

```json
{
  "status": "passed",
  "baseline_commit": "fac2928ed9e4c1b55daa936e586a3c856124a48d",
  "reference_checks": 4,
  "current_checks": 28,
  "failures": []
}
```

The outer run began at `2026-12-13T09:53:40.442652+00:00` and ended at
`2026-12-13T09:53:41.258069+00:00`, wall time **0.815403142 seconds**.
Reference worker time was **0.412626 seconds**; current worker time was
**0.306769 seconds**. Runtime was **Python 3.12.16**, **SQLite 3.53.1**, Linux
x86_64. These local timings are not production throughput measurements.

The executed **25,212-byte** harness remains byte-identical to the preceding
version, SHA-256
`7b97fdb1c08f3448ba1a91f2e80c79961b463cd358a4949484cae3e28c2a1671`.

## Method and preservation

The reference worker uses the actual pinned 0.0.5 commit
`fac2928ed9e4c1b55daa936e586a3c856124a48d`, copied to a disposable directory.
It creates original v2 evidence, collection schema-1 and collection schema-2
stores using the earlier implementation. Its synthetic history includes
successful imports, retry, rejected input, missing input, three configuration
versions and a retired source. A fixed laboratory clock makes historical
fixture construction deterministic; only the disposable legacy writer's clock
is replaced. No existing ledger is edited to manufacture compatibility.

The current worker loads the required current historical modules from a
separate disposable copy under isolated Python. Both workers install socket
audit guards. Every staged source has a byte/hash record; every actually loaded
module is independently recorded. Temporary source trees and synthetic ledgers
are removed after the checks.

The current execution establishes:

- Exact earlier views and SQL table documents remain unchanged when each of the
  three original store formats is read and backed up; source database bytes are
  unchanged, and restored copies reproduce those views/tables.
- Collection schema-1 remains read-only. Explicit copy upgrade preserves every
  original column, archived state, historical interpretation and unknown
  registration times while leaving the source untouched.
- Existing failure/rejection/retry receipts remain the original prefix when
  later supported observations are added to schema-2 and copy-upgraded ledgers.
  Only documented derived state changes; original rows remain exact.
- All **eleven timestamp identity/envelope oracle cases** agree with the pinned
  supported behavior. The legacy adapter still rejects eight/nine-digit padded
  spellings, while current collection processing accepts equivalent padding as
  one original with two occurrences. Original seventh fractional ticks survive.
- Unknown coverage remains unknown. No source generation is inferred from a
  time, a restored native identifier or a current package version.

All **15 current staged modules** and **11 actually loaded modules** match their
recorded byte lengths and SHA-256 values after execution. The separate package
run checks CLI routing and the newly added provenance modules; this older-format
worker intentionally does not load those new modules.

## Changes relative to the starting 0.0.9 head

Against starting commit `b11caf93e39337e87c26bbb655063c04e9e03592`, all **21
pre-existing behavioral runtime modules** remain byte-identical:

```text
adapters.py          bridge.py            bridge_contract.py
bundle.py            bundle_verify.py     capture.py
capture_cli.py       collection.py        collection_cli.py
collection_report.py envelope.py          evidence.py
health.py            journal.py           journal_v1.py
librenms.py          librenms_cli.py       lifecycle.py
migration.py         replay.py            report.py
```

Among the 23 previously shipped modules, only `__init__.py` version metadata
and `__main__.py` CLI dispatch changed. The two execution-provenance modules
are additions. Old adapter/rule/identity, ledger, migration-prefix, timestamp,
LibreNMS and fixed bridge contracts were not rewritten for provenance.

The unchanged migration-prefix timing experiment was not rerun. Current unit
and installed-package preservation checks cover its relevant semantic
boundaries, while no changed prefix algorithm or observed cost regression
justifies repeating the older timing exercise. Earlier measurements retain
their original version labels.

## Limits

These are bounded, explicitly synthetic histories on quiescent local files.
The experiment does not validate live sources, full coverage, authenticated
custody, hostile/concurrent writers, network storage, power-loss durability,
other Python/SQLite/OS combinations or production deployment. Passing historical
checks does not retroactively identify which build ingested an old ledger.
Execution-provenance metadata remains separate from existing identity hashes,
receipts, ledger schemas and fixed bridge inventories.
