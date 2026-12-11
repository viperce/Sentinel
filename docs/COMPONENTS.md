# Component register — initial hypotheses

**Current selection:** see [platform review](research/PLATFORMS-2026-12-11.md), [network review](research/NETWORK-2026-12-11.md) and [deployment candidates](../deployment/candidates.json). Rows below are the initial shortlist, not a commitment to install every component.

This is an evaluation register, not a verified bill of materials. Links are upstream starting points; all candidate versions, licences, dependencies, provenance, patch history and resource requirements need validation before installation. Do not assume that every upstream component or edition is entirely open-source or free of commercial restrictions. No upstream proprietary software will be copied.

| Candidate | Role | Initial decision | Upstream |
|---|---|---|---|
| Wazuh server, indexer, dashboard | Security event detection and storage | First pilot; use integrated indexer | https://documentation.wazuh.com/current/quickstart.html |
| LibreNMS | SNMP network performance and availability | Second pilot | https://docs.librenms.org/ |
| Oxidized | Configuration backup and change history | Evaluate after SNMP; separate credentials | https://docs.librenms.org/Extensions/Oxidized/ |
| Suricata | Passive network IDS | Later; requires approved mirror/TAP and capacity test | https://docs.suricata.io/ |
| Zeek | Network metadata | Compare with Suricata; avoid unnecessary duplicated capture | https://docs.zeek.org/ |
| MISP | Threat intelligence | Evaluate local feeds, privacy and data sharing defaults | https://github.com/MISP/MISP |
| DFIR-IRIS | Case management | Compare stable release with alternatives | https://github.com/dfir-iris/iris-web |
| Shuffle | Automation | Evaluate later; read-only workflows first | https://github.com/Shuffle/Shuffle |
| DefectDojo | Vulnerability findings tracking | Evaluate after initial detection | https://github.com/DefectDojo/django-DefectDojo |
| Greenbone Community | Vulnerability scanning | Separate explicit scan approval required | https://greenbone.github.io/docs/latest/ |
| Grafana | Operational visualisation | Add only if a distinct need remains | https://grafana.com/oss/grafana/ |
| Apache NiFi / Kafka | Ingestion and event streaming | Defer until measured need; start simpler | https://nifi.apache.org/ / https://kafka.apache.org/ |
| OpenCTI | Threat intelligence modelling | Compare with MISP; defer | https://github.com/OpenCTI-Platform/opencti |
| Sentinel integration layer | Normalisation, correlation, evidence, summary | Original development; offline prototype started | This repository |

## First evidence checks
Wazuh official quickstart documents an all-in-one deployment for approximately up to 100 agents; its suggested resources for 51–100 agents are 8 vCPU, 8 GiB RAM, 200 GB for 90 days of indexed alerts. That is Wazuh alone, not a sizing guarantee for school firewall telemetry or the other components. Its central components are GPLv2 and Apache 2.0 licensed according to its documentation.

LibreNMS documents Oxidized integration for configuration history and diffs; credential isolation and device-specific permissions require testing. IRIS upstream documents a beta development branch/release; select and verify an appropriate stable version rather than adopting beta for production.

Sources reviewed 2026-12-11: https://documentation.wazuh.com/current/quickstart.html ; https://docs.librenms.org/Extensions/Oxidized/ ; https://github.com/dfir-iris/iris-web . Other links are evaluation leads, not completed reviews.

## Release evaluation checklist
For each proposed package record exact upstream URL, version/tag, verified commit or digest, licences (including dependencies and edition restrictions), security advisories, update cadence, runtime privileges, network connections, persistent state, CPU/RAM/disk measurements, backup/restore and removal tests, integration contract, and reason for adoption or rejection. Never select a version just because it is newest.

## Expanded evaluation
See [comparative research](RESEARCH-2026-12-11.md) for additional competitors, open standards and official documentation evidence. This register is not a release lockfile.
