# Historical compatibility — final 0.0.9 candidate

Executed on **13 December 2026**, Africa/Johannesburg session date. The first run of the unchanged historical harness on frozen version 0.0.9 passed **four pinned-reference construction checks and 28 current compatibility checks**, with no failures or repairs. It verifies earlier evidence interpretation independently of the new LibreNMS recordings; it is not a live-source experiment.

## Exact execution

From the repository root:

```bash
python3 scripts/check_historical_compatibility.py --output docs/validation/historical-compatibility-0.0.9-2026-12-13.json --date 2026-12-13
```

Outer process exit **0**, wall time **0.788864 seconds**, stderr empty. Exact stdout:

```json
{
  "status": "passed",
  "baseline_commit": "fac2928ed9e4c1b55daa936e586a3c856124a48d",
  "reference_checks": 4,
  "current_checks": 28,
  "failures": []
}
```

The [complete machine-readable record](historical-compatibility-0.0.9-2026-12-13.json) is **76,726 bytes**, SHA-256 `7cd08c4c24adbee04cc6ab62aa9c13bf69a346c2c46abc249c3d1839c653bd3d`. It retains pinned/current source fingerprints, loaded-module hashes, exact worker commands/stdout/stderr, synthetic-input fingerprints, check results and limitations. The [harness](../../scripts/check_historical_compatibility.py) remains **25,212 bytes**, SHA-256 `7b97fdb1c08f3448ba1a91f2e80c79961b463cd358a4949484cae3e28c2a1671`, unchanged from the starting 0.0.8 tree.

The isolated pinned-0.0.5 reference worker used existing local Git commit `fac2928ed9e4c1b55daa936e586a3c856124a48d` and completed in **0.402385 seconds**. The current worker completed in **0.272432 seconds**. These workers perform different work; their timings are not comparative throughput or production sizing. Neither fetched repository history or dependencies. Python **3.12.16**, SQLite **3.53.1**, Linux x86_64 were the executed environment. Both workers installed their network audit guard. Temporary packages/evidence were removed.

## What the 28 current checks preserve

The separate original v2 evidence store, collection schema 1 and collection schema 2 all retain exact historical interpretation, original SQL values, state and source bytes under reads/backups. Restored backups reproduce the verified views and table values. Old schema-1 writes remain refused without mutation.

Explicit copy upgrade preserves every original evidence column and archived state, historical interpretation and unknown registration times while leaving the source file unchanged. Subsequent current schema-2 imports preserve all earlier rows except legitimately recomputed derived state, retain the original attempt prefix including rejection, and keep coverage unknown. A padded timestamp file first rejected under the older profile may later commit without pulling that rejected receipt's later batch into its archived prefix.

All **eleven supported timestamp identity/original-envelope cases** match the pinned oracle. The legacy adapter still rejects both padded spellings and preserves bytes on rejection. The current collection path accepts supported padded input as one original with two deliveries. No old identity, profile constant, historical document or failed receipt is relabelled.

The harness stages **15 selected current modules** and records the **11 actually loaded modules**. All staged and loaded hashes match the final candidate, and the source set stayed unchanged during execution. Ten of the eleven loaded modules are byte-identical to the starting 0.0.8 versions; only loaded package version metadata differs. The CLI dispatcher is staged but not loaded by this direct-module historical worker; the separate [installed package run](PACKAGE-LIBRENMS-0.0.9-2026-12-13.md) exercises its old and new command routing.

## Exact compatibility boundary against 0.0.8

Compared with commit `af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da` using exact Git blob bytes and current files, all **19 pre-existing behavioral modules** are unchanged. Their shared SHA-256 values are:

| Module | Identical old/current SHA-256 |
|---|---|
| `sentinel/adapters.py` | `ad3292f75577c5e34a233183ab497bbf4697fec799330924c149455df2ecda79` |
| `sentinel/bridge.py` | `ced7377328cbf72e4590c2dba7e749c1a21a3f5f306759f8d1e768391b55b52f` |
| `sentinel/bridge_contract.py` | `8875d6f7297744963a4b097f10f731f8e61657a838f7634783f353110e25a24c` |
| `sentinel/bundle.py` | `e0b0eeacc1fc34cd2531220db0d2bbe38ee10d6ab62dbd5004a229c64402514d` |
| `sentinel/bundle_verify.py` | `988e3da21679f8f67f418bc1d74a32bd49cf1a06827995868cc69560dbe1824f` |
| `sentinel/capture.py` | `e3434e9b5635eabe31c92399804e61de82bff96f85827dce23855bc9ecc518a1` |
| `sentinel/capture_cli.py` | `4a445dc98b04822b467c6e3bde61e6841e436ba2821dc997321fef52a5348eca` |
| `sentinel/collection.py` | `cf1583f5c751260e87fa42407e88aa3b47b4026d3310073e9847f9cab5fa74b9` |
| `sentinel/collection_cli.py` | `dcd6630888308496c8e809d4725b003cd4a922dd0f3157ffb3454399359b457e` |
| `sentinel/collection_report.py` | `0d4a93cf9a805c0603a3798aea414388e8660cf957dc5cb91d7e644b7e356361` |
| `sentinel/envelope.py` | `42f2e65124c6fb25c5b3c305b0c89a0186319332b390161d20c3a43185141912` |
| `sentinel/evidence.py` | `2928ec0e2be265eb3dd5aeec74f4abcecbb714e5e4554d1c85078bb383d092ec` |
| `sentinel/health.py` | `a888a5a64a650351050cf7c3e491e57743b48e8ad675305497e4725dad31b2d9` |
| `sentinel/journal.py` | `8d734929547125a5b5e80ba8f1c68a2566c7c8fe34af542b4ec845689a982161` |
| `sentinel/journal_v1.py` | `109f665fe2d541dac32931275c9237d71960094cb75450d24b380f3dd63408db` |
| `sentinel/lifecycle.py` | `2b3cea00507590b227cc5f4443665cefce9cd32a0c89969c0807b29b58ad2a84` |
| `sentinel/migration.py` | `a5017dafdba272f8a86319c538b1e9dee2b610dc7bf48120e0aa675dfcbd17cc` |
| `sentinel/replay.py` | `75a9119f9b618ad037c66b2e8ab9e343e8f06f956e89a83edb63d3bf2d139694` |
| `sentinel/report.py` | `6f336fd869b682f63e18ade452ea097398b6c41800dc2e44db9b13769ee2443a` |

The old files that differ are `sentinel/__init__.py` (version metadata) and `sentinel/__main__.py` (new command routing). New files are `sentinel/librenms.py` and `sentinel/librenms_cli.py`. Source hashes at build, including those four files, are retained in the installed-package record.

The costly 0.0.8 migration-prefix timing comparison was not repeated because its implementation and identity/projection dependencies are byte-identical. Its old results are not relabelled as a new timing run. The full current regression suite and all retained installed migration/prefix/backup/bridge gates supply regression coverage; this historical run separately establishes the pinned earlier-format comparison on the final version.

## Failures and limits

No unsuccessful historical run preceded this result and no repair/rerun was needed. The wrapper independently confirmed runtime/README/metadata/harness hashes were unchanged. Subsequent post-run fingerprint comparison also passed.

These are bounded synthetic local fixtures under quiescent-file conditions. They do not authenticate original telemetry, establish complete upstream coverage, execute a real restart/reset/restore, prove hostile-concurrent-writer safety, or test Windows, Python 3.11, network storage or power loss. The frozen old writer's injected clock is used only in its disposable reference process; original historical files remain unchanged. Earlier dated failures and measurements remain in their original version-specific records.
