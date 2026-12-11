# Evidence-based quality and comparison plan

These are proposed experiments, not achieved performance figures. Establish the baseline with a repeatable configuration, exact version, machine specification, fixed input corpus and fixed test seed. Record failures as well as successes. Compare tools within their intended functions, not with an artificial all-in-one ranking.

| Metric | Test | Proposed gate / decision |
|---|---|---|
| Detection recall and precision | Labeled synthetic and benign event sequences; include missing logs, failed parses, clock skew, duplicate events and false alarms | Report confusion matrix, coverage, per-scenario misses; tune against a separate validation corpus |
| Correlation integrity | Identical IPs, hostnames and user names in different scopes; ambiguous identity and duplicated observations | Zero cross-scope joins in regression corpus; unresolved identities remain unresolved |
| Evidence | Verify each finding against original record references and rule version | Every emitted finding traceable; no invented evidence |
| Ingestion reliability | Fixed replay rates; restart collectors, fill queues, interrupt output; track accepted, dropped, retried and duplicate events | No silent loss; explicit loss/coverage reporting. Establish recovery thresholds based on measurements |
| Latency and capacity | Report P50/P95/P99 event-to-finding latency, sustainable events/second, peak RAM, CPU, disk/day | Compare same workloads and hardware; select justified sizing |
| Alert fatigue | Measure alerts per incident, duplicate suppression and analyst time to triage | Compare baseline and integrated view; preserve high-confidence evidence |
| Network visibility | Authorized synthetic capture replay and isolated sensor tests | Report packet loss, capture scope, protocol and encryption limits; no production traffic needed |
| Deployment and recovery | Fresh install, disconnected restart, failed upgrade, restore from backup | Reproducible and documented; pass restore test before release |
| Security of monitor | Malformed input, secrets scan, dependency/SBOM review, roles, authentication, isolation and external connection review | No unresolved critical release-blocking issues; independent review before production |
| Licence / maintenance | Review each component and detection/feed content; pin exact releases and preserve required notices | No unreviewed dependency in distributable appliance; documented obligations |

## Next work
Implement an adapter contract with trusted scope assignment, OCSF mapping fixtures and validation; select candidate log transport; construct baseline Wazuh deployment in an isolated lab; compare the same event corpus with existing detection rules. The current Python replay is only a small offline contract experiment. It cannot establish that Sentinel is more effective than another platform. Benchmark data may not contain live identifiers or personal data.
