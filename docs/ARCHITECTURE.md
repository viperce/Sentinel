# Architecture decisions — draft, 2026-12-11

Implementation checkpoint: [0.0.4 collection/provenance contract](COLLECTION-LAB.md), with the [compatible v2 offline contract](OFFLINE-LAB.md) retained separately. Original candidate decisions below remain proposals unless supported by the current [research](research/PLATFORMS-2026-12-11.md) and [next steps](NEXT-STEPS.md). No live service or complete virtual appliance is implemented.

## Scope and ownership
Build a reusable integration platform, not a rebranded third-party distribution. Priory is the first intended pilot. Generic source, synthetic tests, deployment templates and docs belong in the core repository; site-specific config, assets, credentials and real events remain separate and private. Keep secrets outside Git entirely. Do not publish until rights and repository history are reviewed. Working name is provisional; perform trademark/name checks before a public release.

## Proposed data path
Sources (agents, firewall syslog, SNMP, cloud audit APIs, network sensors) -> authenticated adapters and bounded durable buffering -> normalization and identity resolution -> upstream detectors / optional portable rules -> findings and evidence references -> deterministic incident correlation -> analyst UI and notifications. Health metrics remain in their native time-series store when practical. Packet data stays at an optional sensor, with constrained retention. Keep provenance and rule versions. Show collection outages and dropped events as coverage warnings, not a healthy green status.

## Decisions and experiments
- ADR-001: use OCSF as the target for security event mappings; evaluate schema version and validation tooling. The v2 replay schema is deliberately minimal and is not OCSF-compliant. Operational metrics need a separate contract, not forced into security event classes.
- ADR-002: prefer Wazuh as the first endpoint baseline; compare OpenSearch Security Analytics and UTMStack on identical logs before building a production detection engine. Do not install third-party plugins into Wazuh's packaged indexer without compatibility evidence. Use API integration rather than modifying vendor internals by default.
- ADR-003: compare LibreNMS (network-first) and Zabbix (mixed infrastructure) as alternatives, not duplicate pollers by default. Consider NetBox for optional inventory and Oxidized for configuration history.
- ADR-004: compare a Suricata-only passive sensor to Zeek + Suricata and a Malcolm reference deployment. Join flows using compatible community IDs and timestamps, with sensor and site scope. Packet capture is optional and disabled initially. No assumption of TLS payload visibility.
- ADR-005: prefer existing portable detection standards (Sigma, MITRE ATT&CK mapping) and existing incident management (IRIS or alternatives). Audit rules separately from code licences; not every ruleset is freely redistributable.
- ADR-006: start with a bounded Python replay tool and native upstream APIs. Compare durable buffering choices (rsyslog/Vector, then brokers when needed). Use persistent queues, checkpoints, backpressure, idempotent ingestion and health metrics in the future service. No Kafka/Kubernetes merely for completeness.
- ADR-007: configurable small appliance and optional external sensors, not a single VM containing every tool. Pin compatible stable versions, verify signatures/digests where published, build SBOMs and document rollback. Do not assume newest is safest.
- ADR-008: core detection must run without AI. Optional local analyst may retrieve evidence, explain alternatives and recommend steps; no direct remediation authority and no treating log content as executable instructions.

## Prototype v2 contract
Required fields: scope, source, event_id, timestamp, kind, principal, asset. Scope represents an administrative identity namespace, source represents a configured source instance, and event_id is stable within both. Evidence is addressed by the three-part tuple. Use canonical principal and asset identifiers, not display names. Future adapters must supply identity context and mark ambiguous joins as unresolved. Replay rejects missing scope and conflicting duplicate keys, normalizes timestamps, sorts the bounded input, and correlates only matching scope/principal/asset. It does not authenticate inputs, enforce tenant access control, guarantee detection, or offer live services. Cross-source copies of the same underlying observation need a future provenance-aware deduplication mechanism. Do not deploy.

## Release profiles (proposals)
Core lab: replay + synthetic data; baseline security: Wazuh + a selected collector; network: selected infrastructure monitor and optional passive sensor; investigation: optional case management and intelligence; distributed: independent service roles as justified by measurements. Profiles must have explicit dependency locks and acceptance results before they are advertised as supported.
