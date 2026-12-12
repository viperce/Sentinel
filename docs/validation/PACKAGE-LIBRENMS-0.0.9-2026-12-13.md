# Installed-package validation — 0.0.9 LibreNMS recordings

Executed on **13 December 2026**, Africa/Johannesburg session date. This is the **first installed-package execution of the frozen 0.0.9 candidate**. It passed **77 of 77 checks across 82 commands**, retaining all 64 previous gates and adding 13 LibreNMS gates. No failed package execution preceded this result; there was no repair/rerun. Expected refusals are successful negative checks.

## Exact execution and evidence

Run from the repository root with already installed local build tools:

```bash
python3 scripts/validate_package.py --output docs/validation/package-librenms-0.0.9-2026-12-13.json --date 2026-12-13
```

Process exit **0**, outer wall time **6.898158 seconds**, stderr empty. Exact stdout:

```json
{
  "status": "passed",
  "checks_passed": 77,
  "checks_recorded": 77,
  "commands": 82,
  "failures": []
}
```

The [complete command/check/source record](package-librenms-0.0.9-2026-12-13.json) retains every subprocess argv, working directory, expected/actual exit, stdout/stderr, measured command duration, check result and final failure list. It contains **1,259,021 bytes**, SHA-256 `79f7d4ba5a5ec1befe920f32169ba7ce60d56e42917afbb1ecb54ab812b0b39c`. Absolute temporary/check-out paths are replaced by explicit placeholders by the harness; no output content is silently omitted. The [harness](../../scripts/validate_package.py) was **96,127 bytes**, SHA-256 `68b249654f5084ba052fb3fa80dee6dfbc174b7aaa2c606ca7bd28f6fb430e19` and remained unchanged through execution and post-run comparison.

Of 82 commands, **63 exited 0** and **19 expected refusals exited 2**. The recorded command-duration sum is **6.0060 seconds**; it excludes outer bookkeeping and is not a throughput benchmark. The LibreNMS section adds ten commands: five successful assessments, one output-overwrite refusal and four fatal-input refusals. A successful assessment may contain unsuccessful attempt receipts; their failure accounting is preserved rather than mapped to a fatal CLI error.

## Environment and isolation

Python **3.12.16**, SQLite **3.53.1**, Linux x86_64 (recorded platform `Linux-6.18.64-x86_64-with-glibc2.41`). Existing setuptools **84.2.1**, wheel **0.48.0** and pip **26.2.2** built and installed a wheel without dependency download. Runtime smoke commands used a fresh virtual environment outside the checkout, `python -I`, and a deliberately ignored checkout `PYTHONPATH`. The installed module paths, distribution inventory and every module's bytes were inspected.

The build, pip driver and virtual-environment children had Python audit hooks refusing `socket.*` events. The active installed guard was itself checked. These are validation instrumentation, not operating-system isolation. No source service, listener, production data, hosted CI, public release or paid resource was used.

## Wheel and frozen inputs

The wheel `sentinel_lab_prototype-0.0.9-py3-none-any.whl` was **109,524 bytes**, SHA-256 `94eb181a65f3f49abe346e7847ea111bf4b00942fe43d5f0c6cc2309a337ed7c`. It contained exactly **23 Python modules and four metadata files**, version 0.0.9, Python floor `>=3.11`, the private-development classifier and no declared runtime dependency. Every packaged module matched its frozen source. Temporary wheel, staging, environment and generated evidence were removed at completion; the package was not published or retained as an installation artifact.

All **25 build inputs** (23 modules, README and pyproject), **11 capture fixture files**, **13 LibreNMS manifest/body files**, and the harness matched their executed fingerprints after the run. The exact byte lengths and SHA-256 values are in `sources_at_build`, `capture_fixtures_at_validation`, `librenms_fixtures_at_validation` and `validation_script` in the JSON record. A separate post-run comparison also matched every listed input.

The LibreNMS fixtures copied byte-for-byte outside the checkout are [complete](../../fixtures/librenms/complete/manifest.json), [history](../../fixtures/librenms/history/manifest.json) and [attempts](../../fixtures/librenms/attempts/manifest.json). Only declared bodies and manifests are copied; the historical PLAN-DRAFT is not treated as an executable recording.

## Installed LibreNMS behavior observed

| Fixture | Preserved result |
|---|---|
| Complete visible selection | 2 accepted unique attempts; 7 observations; 2 bodies totaling 3,400 bytes |
| Configuration/rename/generation history | 6 accepted attempts; 9 observations; 3 configurations and 4 bodies |
| Failure/retry/lifecycle history | 11 input entries; 10 unique attempts; 1 replay; 4 accepted, 5 failed and 1 rejected; 3 observations; 4 bodies totaling 1,326 bytes |

The complete case preserves the exact original manifest fingerprint, unchanged manifest document, raw response lengths/SHA-256, JSON Pointers and independently recomputed canonical item fingerprints. Six distinct fault identities retain IDs 101–106 and all six state values; the naive timestamp `2026-12-13 07:59:00.123456` retains its raw text alongside `2026-12-13T07:59:00.123456Z` under the explicit UTC profile. Device ISO text is retained separately. Fault device-reference resolution and physical recovery stay unknown.

A successful device request finishing at 08:00:01 retains its 07:00:00 poll time as **stale**, with age **3,601,000,000 microseconds** against a 300-second threshold. Request completion does not refresh the source poll. The history case keeps a device entity stable across rename and a visibility/configuration change, while an explicitly changed generation creates a distinct entity. No generation is inferred.

The attempts fixture retains timeout, HTTP-403, partial, retired-source, unknown-completion and source-error receipts, as well as successful empty input. HTTP receipt completion remains distinct from source/attempt success. The exact replay points back to input entry 3 and emits no additional observations. Later successful `devices-7` retains retry root `devices-1` and first successful attempt `devices-3`; earlier unsuccessful receipts are not rewritten.

Two complete-fixture assessments produced byte-identical stdout. Optional new-file output parsed identically to stdout, and an existing output was preserved on exit-2 refusal. A device source time with seven fractional digits rejected the **whole device response** with `timestamp_unsupported` and zero device observations; the independently valid six fault observations survived in the exit-0 assessment.

Four fatal variants used a wrong declared body hash, a declaration claiming real data, an actual 1,048,577-byte body with the corresponding oversized declaration, and a non-null synthetic `authpass` value. All exited 2 with no stdout assessment, no output file and unchanged inputs. The synthetic secret marker was absent from stdout/stderr. The oversize case demonstrates refusal of this declaration/evidence pair, not a live stream or operating-system memory benchmark.

All assessment outputs retained unknown population/transition coverage, `cross_endpoint_snapshot: false`, `upstream_authenticated: false`, `synthetic_origin_verified: false`, and no incident actions. Source fixture bytes and the separately exercised authentication ledgers remained unchanged.

## Retained historical, migration, backup and bridge gates

All 64 previous gates remain. The installed smoke checks still cover exact legacy reader bytes, original v2/collection formats, copy upgrade, configuration/lifecycle history, timestamp identities, backed-up/restored ledgers, capture fixtures, published bundle consistency, migration-prefix preservation and refused rehashed archive corruption. The new LibreNMS commands run after those paths and do not mutate their database files.

The [unchanged historical harness](HISTORICAL-COMPATIBILITY-0.0.9-2026-12-13.md) also passed four reference and 28 current checks on this final candidate. A direct comparison with pinned 0.0.8 head `af5f1b3a5d4af518ef807d6bc3bd4fd2bfa049da` found all **19 pre-existing behavioral runtime modules byte-identical**. Only the old package metadata and CLI dispatcher changed, and two new LibreNMS modules were added. The migration-prefix warm-timing experiment was therefore not repeated solely for new routing/metadata; its earlier measurements remain labelled 0.0.8. The full regression suite and retained installed gates exercise migration/backup/bridge behavior independently.

## New gate inventory

- `installed_librenms_existing_output_is_preserved`
- `installed_librenms_failure_replay_retry_and_lifecycle_receipts_remain_explicit`
- `installed_librenms_fatal_hash_provenance_capacity_and_secret_errors_are_safe`
- `installed_librenms_identity_survives_rename_with_explicit_generation_context`
- `installed_librenms_leaves_source_fixtures_and_authentication_ledgers_unchanged`
- `installed_librenms_preserves_raw_pointers_native_entities_and_source_times`
- `installed_librenms_recent_recording_keeps_stale_source_poll_separate`
- `installed_librenms_repeat_is_byte_deterministic`
- `installed_librenms_retains_manifest_and_explicit_unknowns`
- `installed_librenms_unsupported_precision_rejects_response_without_partial_projection`
- `installed_librenms_written_assessment_matches_stdout`
- `librenms_fixture_files_unchanged_at_end`
- `librenms_fixtures_are_copied_exactly_outside_checkout`

## Limitations and unsuccessful work

This first package execution had no unexpected failures and required no runtime or harness repair. The earlier preparatory AST, fixture-hash and whitespace checks passed; they were not package validation runs. The starting [0.0.8 baseline](librenms-baseline-0.0.8-2026-12-13.json) remains separately labelled and frozen.

This validates this host's installed offline package, not a clean OS, Windows, Python 3.11, dependency resolution, source distribution, signed or reproducible build, real LibreNMS API/poller, source authenticity, full coverage, production alert accuracy or deployment readiness. The virtual environment shares the host standard library. Source provenance is an explicit synthetic author assertion; hashes do not prove the origin of real data. No durable LibreNMS ledger, source lifecycle mutation, incident reconciliation, production network request or live collector was added by these checks. Parent paths remain trusted operator choices. Existing report browser-rendering and non-local filesystem/power-loss limitations remain.
