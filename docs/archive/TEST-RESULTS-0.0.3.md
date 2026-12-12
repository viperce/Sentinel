# Validation record — 0.0.3, 11 December 2026

## Executed results

Environment: Python **3.12.16**, Linux. Runtime code uses the standard library. Fixtures and identities are synthetic. No production network or upstream service was contacted by the prototype.

| Check | Observed outcome |
|---|---|
| Recovered 0.0.2 baseline | 18 tests passed before modification |
| Final regression suite | **100 tests passed; zero failures, errors or skips** |
| Project metadata/candidate/fixture checks | Passed |
| Wazuh-shaped fixture import | 7 records: 5 accepted occurrences, 4 unique events, 1 duplicate, 2 explicit unsupported records, 0 rejected |
| Normalized health fixture import | 2 unique events |
| Combined evidence | 6 unique events, 3 review findings |
| Identical file retry | 0 new events; same current evaluation fingerprint |
| Local HTML and JSON export | Produced successfully; parsed structure, escaping, internal anchors and write protection covered by tests |
| SQLite backup verification | Same 6 events, 3 findings and evaluation fingerprint after reopening backup |
| Independent review additions | 12 tests included in the final 100; all passed |
| Manual CI definition | YAML parsed and pins/permissions checked; workflow not dispatched |

Exact commands/results: [test summary](../validation/test-summary.json), [unit-test output](../validation/unit-tests.txt), [project checks](../validation/project-checks.txt), [end-to-end command record](../validation/demo-2026-12-11.json). Example report: [offline-report.html](../examples/offline-report.html). Historical baseline output: [0.0.2 record](TEST-RESULTS-0.0.2.md).

## Why the added tests matter

The suite exercises direct API callers as well as file readers, invalid/deep/duplicate-key JSON, strict time and identity handling, equivalent source timestamp spellings, Unicode ambiguity, duplicate alert wrappers, conflicts and source mappings. It also injects failures into SQLite writes, checks rollback, corrupts stored evidence/accounting, tests scope separation and late-arriving events, verifies backup recovery, and exercises CLI paths with socket creation prohibited. HTML tests parse the output structure so escaped attack strings cannot be mistaken for actual script nodes.

The tests found defects during development. The fixes and their scope are documented in [core review](../validation/CORE-REVIEW-2026-12-11.md) and [independent integration review](../validation/INDEPENDENT-REVIEW-2026-12-11.md). This is an internal independent work-stream review, not external certification.

## Synthetic detection experiment

The corpus intentionally includes cases outside the example rule's capabilities. Ground-truth incident labels are declared in the synthetic scenario descriptions separately from the expected rule contract.

| Outcome on 12 deliberately selected scenarios | Count |
|---|---:|
| True positive | 2 |
| False positive | 2 |
| True negative | 4 |
| False negative | 4 |

All 12 declared rule contracts matched. Precision on these cases is 0.50 and recall 0.333; **these are not real-world accuracy estimates**. Ordinary typing mistakes and a forwarded observation under three source namespaces can trigger the toy rule; stolen credentials succeeding immediately and unsuccessful password spraying can evade it. These are explicit work items, not hidden exclusions. See [benchmark design](../../benchmarks/README.md) and [exact result](../validation/benchmark-2026-12-11.json).

One fixed-seed run of 10,000 events through `analyse()` produced 2,500 expected findings in 0.478761 seconds wall time (0.478769 seconds process CPU time). Process-lifetime peak RSS was 25,427,968 bytes. Timing includes validation, normalization, sorting, deduplication, correlation and finding-ID generation. It excludes input construction, JSON parsing, SQLite, reporting and transport. A single shared-environment observation is not a sustained throughput guarantee, whole-system capacity estimate or comparison with another product.

The benchmark output retains implementation, script, corpus, input and output fingerprints. It was run once; no repeated tuning runs were used to select a favourable result.

## Not executed / unresolved

- Wazuh, LibreNMS, Zabbix, Suricata, OpenSearch or full-suite installation and operational tests. Docker, Podman and a hypervisor are absent here.
- Actual Windows/Wazuh exported-data compatibility; the adapter's fixtures are original synthetic data based on documented fields.
- Python 3.11 execution, installable-package build or clean-host deployment.
- Browser visual layout check: Playwright's bundled Chromium is absent; the system launcher also references a missing executable. Programmatic HTML validation passed, but rendered desktop/mobile appearance remains unverified.
- Any benchmark against an incumbent product, realistic traffic/retention sizing, streaming delivery or live false-positive/missed-detection rates.
- Operational authorisation, full tenancy, encryption deployment, immutable forensic custody, schema migrations or production recovery.

Passing this record means the bounded offline contract met these checks. It does not make the product a deployable security appliance.
