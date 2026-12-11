# Offline replay benchmark

This benchmark measures **the current example replay rule**, using original synthetic inputs. It does not benchmark Wazuh, SIEMonster, Security Onion or any other platform. It provides no evidence that Sentinel is superior to them.

## Run

From the repository root, using Python 3.11 or later:

```bash
python3 scripts/benchmark_replay.py
```

The default runs the fixed scenario corpus, then one shuffled 10,000-event volume batch with seed `20261211`. It emits a JSON report to standard output. To retain a new report:

```bash
python3 scripts/benchmark_replay.py --output /tmp/sentinel-benchmark.json
```

The output destination must be a new file. Existing files and symbolic links are never overwritten. The optional `--events` argument accepts 1–10,000 events; `--seed` controls the deterministic shuffle. No extra packages, privileges, network connections, credentials or production inputs are needed.

## Two distinct questions

### 1. Does the implementation obey its declared rule contract?

Each scenario contains a manually declared `rule_contract_expected` boolean. The test checks whether the replay emits the expected authentication finding. Contract conformance is a software correctness check. It does not mean the rule identifies every attack or every benign situation accurately.

### 2. Does that finding agree with the scenario's stipulated incident label?

The independent `incident_expected` label is true when the scenario author stipulates malicious authentication activity warranting investigation. It does not require a successful compromise. The rule receives only normalized events and cannot see the stated intent. A scenario is counted as detector-positive if at least one `LAB-AUTH-001` finding appears.

The report gives the confusion matrix, precision and recall **on this deliberately selected corpus only**, along with the false-positive and false-negative scenario names. These ratios are not estimates of real-world effectiveness or deployment alert rates.

For example, three password mistakes followed by success can describe either a legitimate user or an attacker. The two scenarios deliberately use identical event shapes but different ground truth. A simple event rule cannot distinguish their intent. A stolen password that works on the first try also falls outside this rule's three-failure condition. These are documented limitations, not hidden failures to tune away from the corpus.

The current corpus includes:

| Scenario | Stipulated incident? | Expected rule finding? | Purpose |
|---|---:|---:|---|
| Malicious brute force followed by success | Yes | Yes | Basic positive contract |
| Legitimate user's typing mistakes | No | Yes | Ambiguous benign false positive |
| Stolen password succeeds first time | Yes | No | Coverage limitation |
| One legitimate typo | No | No | Basic negative contract |
| Failed password spray across identities | Yes | No | Attack without this rule's success pattern |
| Separate scope namespaces | No | No | Prevent incorrect identity joins |
| Replayed record with identical source ID | No | No | Deduplicate transport replay |
| One observation forwarded by distinct sources | No | Yes | Missing trusted cross-source provenance |
| Intervening legitimate success | No | No | Reset the previous failure sequence |
| Exactly ten-minute boundary | Yes | Yes | Inclusive window behavior |
| One microsecond outside the window | Yes | No | Threshold limitation |
| All records share one timestamp | Yes | No | Ambiguous ordering and clock precision |

The data lives in [auth-scenarios.json](auth-scenarios.json). Corpus, implementation and script SHA-256 hashes are included in each report. Labels are declared in the file, not generated from observed detector output. All fixtures use synthetic identities.

## Volume measurement

The volume batch uses distinct synthetic principals and assets. Each complete group contains three failures and one later success. The final incomplete group, if any, has no success. The expected finding count is therefore declared independently as `event_count // 4`.

Only `analyse(events)` is timed. That call includes validation, normalization, deduplication, sorting, correlation and finding-ID generation. Input construction and JSON decoding, SQLite writes, HTML generation, network transport, packet capture and upstream detection engines are excluded. Scenario checks run before the volume measurement, so this is not a cold-start measurement.

The report records:

- Input size, seed, deterministic input/output hashes and expected/actual findings.
- Wall time, process CPU time and events per wall-clock second for one run.
- Python implementation/version, platform, architecture and host-reported CPU count.
- Process-lifetime peak resident memory before/after the timed section, where supported. This includes fixtures and previous scenario checks; it is not isolated detector allocation. The CPU count may exceed a container's actual CPU quota.

There are no repeated high-load tests, percentile estimates or sustained-throughput promises. Results from a shared container are observations of that environment. A deployment sizing decision requires realistic telemetry, parser/storage costs, sustained ingestion, recovery tests and measurements on the intended hardware.

## Exit status

- `0`: the declared rule contracts and generated volume finding count matched.
- `1`: a declared rule contract or volume finding count differed.
- `2`: input, environment or output error prevented a successful benchmark.

A deliberately exposed incident false positive or false negative does not by itself make the command fail: efficacy limitations and implementation contract regressions are reported separately.

## Next evidence needed

Use independent labeled validation data, richer identity/provenance, more detectors and realistic benign background activity. Then run named baseline products with pinned versions, compatible telemetry and equivalent hardware. Until that is done, do not present these numbers as a comparative security ranking.
