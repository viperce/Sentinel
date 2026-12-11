# Security platform evaluation — 11 December 2026

Status: primary-documentation review plus targeted source inspection; no upstream
package was installed or benchmarked during this review. This is a shortlist and
an integration-risk assessment, not a claim that Sentinel outperforms any product.

## Decisions supported by this review

1. Use **upstream Wazuh** as the first endpoint/security baseline, accessed through
   supported interfaces and exported synthetic fixtures. Keep its distribution
   intact initially.
2. Evaluate **standalone OpenSearch Security Analytics** as a comparison for
   detection and correlation. Do not assume its latest plugin can be installed
   in the indexer bundled by Wazuh.
3. Use **Malcolm** as the principal open network-analysis reference. Compare a
   small Suricata sensor first; add Zeek/Arkime/NetBox only when their benefit and
   resource cost are demonstrated.
4. Study **Security Onion** for analyst workflows and operational reliability,
   but keep its ELv2 distribution out of an unrestricted open-source core.
5. Reclassify **UTMStack** as a mixed implementation. An AGPL repository exists,
   but the current event-processing engine is explicitly non-public. It is not
   an acceptable mandatory engine for the stated fully open core goal.
6. Treat **Elastic Security, Graylog and SIEMonster** as feature and workflow
   comparators. Product-level feature availability and component licensing need
   separate checks; a free installation is not a redistribution grant.

These are engineering recommendations based on the sources below. Performance,
alert quality, maintenance burden and interoperability remain unmeasured.

## Comparison

| Platform | Useful role | Rights / edition caveat | Proposed disposition |
| --- | --- | --- | --- |
| Wazuh | Agent management, endpoint events, FIM, configuration and vulnerability assessment | Official quickstart identifies GPLv2 and Apache-2.0 components; review the exact package inventory before distributing an appliance | First endpoint/security baseline |
| OpenSearch Security Analytics | Sigma-oriented detectors, findings, correlation and search APIs | Plugin repository is Apache-2.0; bundled rule content and dependency notices need their own inventory | Independent analytics baseline |
| Malcolm | Network metadata, packet investigation and asset context | Malcolm framework is Apache-2.0, with independently licensed bundled tools | Network comparison lab; optional integration |
| Security Onion 3 | Integrated alerts, hunt, cases and network investigation | Security Onion software, including free functionality, is ELv2; third-party components have separate licenses | Workflow reference; optional external connector, not core redistribution |
| UTMStack 12 | Unified event pipeline, triage, incident and response workflow | Public repository says AGPLv3; current EventProcessor source is not public | Comparator only unless the mandatory engine's rights change |
| Elastic Security | Search and investigation workflows | Free portions of Elasticsearch/Kibana source have AGPL/SSPL/ELv2 choices; default distributions remain ELv2; paid capabilities remain separate | Optional external connector / workflow reference |
| Graylog Open / Security | Log pipelines and analyst workflows | Open is SSPL source-available; commercial editions supply additional correlation/security capabilities | Log-management comparator; avoid mandatory dependency |
| SIEMonster V5 | Integration and appliance operation | Commercial platform containing upstream tools and vendor implementation; local pricing via sales, no current Community Edition | Architectural reference only |

Sources: [Wazuh quickstart][wazuh-quickstart], [OpenSearch repository][os-repo],
[Malcolm overview][malcolm-overview], [Security Onion license][so-license],
[UTMStack repository][utm-repo] and [engine documentation][utm-engine],
[Elastic licensing FAQ][elastic-license], [Graylog editions][graylog-pricing],
[SIEMonster solution][siemonster-solution].

## Verified release evidence

Versions below were observed in official release metadata/documentation on
11 December 2026. They are candidates, not a tested compatibility lockfile.

| Project | Observed version | Official release date / evidence |
| --- | --- | --- |
| Wazuh | 4.14.11 | 25 November 2026; official release index and release notes |
| OpenSearch | 3.10.1 | 24 November 2026; official release-history table |
| Security Onion | 3.5.0 | 8 December 2026; official release notes |
| Malcolm | v26.12.0 | GitHub release `published_at`: 2026-12-04T21:08:22Z; not marked prerelease |
| UTMStack | v12.0.5 | GitHub release `published_at`: 2026-12-10T17:18:46Z; not marked prerelease |

The Malcolm and UTMStack dates were read through GitHub's REST release API,
not inferred from search snippets. Some cached snippets still showed older
UTMStack v11 releases. No exact Elastic or Graylog build was selected.
Security Onion's EOL page says 2.4 reached end of life on 1 October 2026;
new comparisons should use its 3.x documentation. Sources:
[Wazuh releases][wazuh-releases], [OpenSearch releases][os-releases],
[Security Onion releases][so-releases], [Security Onion EOL][so-eol],
[Malcolm release][malcolm-release], [UTMStack release][utm-release].

## Targeted source inspection: Wazuh

Reviewed at tag `v4.14.11`, with Git blob IDs retained for reproducibility:

| File | Blob SHA | Finding |
| --- | --- | --- |
| `wazuh/wazuh` — `etc/ossec-server.conf` | `b816819cc54d26084aa30ec2d6d18c390029e0f5` | Default alert threshold is 3; complete text/JSON event archiving is disabled. Defined response commands are not proof that responses are enabled. |
| `wazuh/wazuh` — `ruleset/rules/0580-win-security_rules.xml` | `7e092c15661adb346943a3e1d7a71d8939152d9c` | 4624 succeeds at level 3; some service-logon cases are suppressed at level 0; rule 60204 already correlates repeated failures by source IP. |
| `wazuh/wazuh-docker` — `single-node/docker-compose.yml` | `903eb784802e5f2fd6824c5d678599b76eeb0a38` | Sample compose includes published host ports, example passwords and persistent state volumes. It must not be treated as a secured deployment unchanged. |

Implications for original Sentinel adapters:

- An alert stream is not a complete record of collected activity. Show the
  adapter's coverage and upstream filter/threshold assumptions. Absence of an
  alert must not be presented as absence of an event.
- Preserve upstream rule ID, level, source event ID, timestamp, source instance
  and configured scope. Correlate original observations rather than counting a
  summary alert and its underlying records as independent incidents.
- The Wazuh server API manages agents/configuration; indexed security data is
  retrieved through the indexer API. Distinguish these credentials and privileges.
- Compare original correlation ideas against upstream rules before duplicating
  them. Event-domain/asset identity requires explicit mapping; display names and
  IP addresses alone are not globally unique identities.
- Rotate all demonstration credentials; restrict listener bindings and allowlists;
  explicitly establish monitor-only behavior; test certificates, permissions,
  restart, archive retention and restore. No live changes are implied here.

Source files: [manager config][wazuh-config], [Windows rules][wazuh-win-rules],
[upstream compose][wazuh-compose]. API/data-path evidence:
[indexer indices][wazuh-indices], [alert management][wazuh-alerts],
[server API][wazuh-api]. Only the listed files were reviewed; this is not a
full source audit or vulnerability assessment. No upstream source was copied
into the original implementation.

### Exported Windows alert field contract

The official [Wazuh alert example][wazuh-alert-example] confirms this JSON
envelope. Its example concerns Defender; the tagged Windows-security rules
above confirm the authentication field spelling. Fixtures should be original
synthetic examples using the same field structure.

| Path | Meaning / handling |
| --- | --- |
| `id` | Wazuh alert identifier, scoped to configured manager/source instance |
| `timestamp` | Wazuh alert timestamp; keep separately from original event time |
| `agent.id`, `agent.name` | Agent identity/display name; use configured asset mapping |
| `manager.name` | Reported manager label; not a trusted tenant identifier |
| `decoder.name` | Expected `windows_eventchannel` for this narrow adapter |
| `data.win.system.eventID` | Original Windows event type; string in documented JSON |
| `data.win.system.systemTime` | Original event time, including timezone and fractional seconds |
| `data.win.system.eventRecordID` | Event-log record number, scoped to computer/channel/log lifetime |
| `data.win.system.computer`, `.channel`, `.providerName` | Source context; retain and validate |
| `data.win.eventdata.targetUserName`, `.targetDomainName`, `.targetUserSid` | Attempted/new logon account; not the reporting subject account |
| `data.win.eventdata.logonType`, `.ipAddress` | Authentication context, where supplied |

Microsoft's [4624 documentation][ms-4624] describes destination-machine logon
events and the target account. [4625 documentation][ms-4625] includes a null
target SID (`S-1-0-0`). Do not join all unknown SIDs, or key failure events by
null SID and successes by real SID. Domain/name and SID relationships require
an explicit identity policy. Domain values may be NetBIOS, DNS, or a local
computer name; avoid silently equating those namespaces. Record-number reuse,
reimported alerts and source clock precision need dedicated duplicate tests.

## OpenSearch integration boundary

The documented Security Analytics pipeline includes log-type mappings, Sigma
rules, findings, alerts and correlations. A finding is an event of interest,
not automatically evidence of compromise. Correlation scenarios require at
least two source queries and use a configured time window. Test entity joins,
timestamp semantics and missing-source behavior using our own corpus rather
than assuming that a graph edge proves the events belong to one incident.
Sources: [overview][os-overview], [correlation configuration][os-correlation].

Current documentation introduces resource sharing for detector and correlation
rule authorization (resource types onboarded in 3.8). It requires configuration
and migration from legacy role filtering. Inference: index access, dashboard
tenancy, detector ownership and Sentinel scope must be tested as separate
boundaries; one scope field cannot enforce all of them. Record version-specific
settings instead of carrying old defaults into a later release.
Source: [resource access control][os-access].

The plugin's `LICENSE` was inspected at default branch: blob
`67db8588217f266eb561f75fae738656325deac9` (Apache-2.0). That file is evidence
about the plugin; it does not license every bundled detection rule, feed, or
another project's Wazuh distribution. Pin the exact plugin and engine versions
before deployment tests. Source: [plugin license][os-license].

## Network stack and resource implications

Malcolm accepts PCAP, Zeek logs and Suricata alerts, enriches network data and
provides Arkime/OpenSearch investigation interfaces. It documents limitations:
TLS payload analysis needs traffic decrypted elsewhere; passive inventory does
not discover everything; multiple underlying interfaces can remain visible to
the analyst. These are useful boundaries for Sentinel to expose rather than
conceal. Source: [Malcolm overview][malcolm-overview].

Malcolm currently documents **8 CPU cores and 24 GB RAM minimum**, with
16+ cores/32+ GB recommended. Security Onion's standalone minimum is also
24 GB RAM and its guidance recommends more for live traffic. Their smaller
evaluation profiles do not establish production sizing. Consequently, the
previous 8-vCPU/16-GB Sentinel VM should be described only as a provisional
Wazuh-oriented lab envelope, not a full all-tools appliance promise. Sources:
[Malcolm hardware][malcolm-hardware], [Security Onion hardware][so-hardware].

Wazuh's separate quickstart estimate is 8 vCPU/8 GiB/200 GB for 51–100 agents
and 90 days of indexed alerts. That is not a storage estimate for complete
firewall logs or full packet capture. Keep packet retention at sensors and
benchmark each additional service. Source: [Wazuh quickstart][wazuh-quickstart].

## UTMStack correction and boundary

The public repository's AGPL label cannot be applied to the entire runtime.
The current 12.x event-processing documentation states that the engine source
is not public. Its public plugins communicate with that engine over Unix
sockets/gRPC. The public wiki also calls it a proprietary managed core.
We can learn from its interfaces and analyst flows, but cannot offer a
fully source-buildable Sentinel core that depends on that engine.
Sources: [engine documentation][utm-engine], [components wiki][utm-components].

A narrow source inspection confirmed that `event_processor.Dockerfile` on
branch `v12` accepts a caller-provided base image and adds a directory, rather
than building the engine. Blob: `5cca4b9968ede0943fd7199d2e2599dfdd2bdb13`.
This is supporting build evidence, not a complete audit of its images or license
terms. Source: [Dockerfile][utm-dockerfile].

## SIEMonster: documented composition, not a reusable bill of materials

The vendor's deployment guide names Wazuh, Suricata, TheHive, Cortex, MISP,
DefectDojo and AWS OpenSearch among its components; the XDR module page says
its Wazuh derivative is forked/rebranded. Its current solution page describes
AWS managed Kubernetes/Kafka, no Community Edition and sales-led local installs.
Those pages establish architecture leads, not current release pins or permission
to redistribute vendor images/configuration. We should consume the independent
upstream projects and verify each candidate's current edition. Sources:
[deployment guide][siemonster-guide], [XDR modules][siemonster-modules],
[solution][siemonster-solution].

## Practical next experiments

1. Preserve the offline evidence contract and implement a bounded Wazuh JSON
   fixture adapter with strict provenance, explicit identity mapping and rejected
   input accounting. Keep source completeness visible.
2. Establish a pinned Wazuh baseline in an isolated lab. Run our labeled benign
   and suspicious fixtures through `wazuh-logtest`; compare findings with
   Sentinel's layer. Do not count a prototype's passing unit tests as a detection
   benchmark against Wazuh.
3. Run a separate OpenSearch Security Analytics baseline against the same
   semantically mapped events. Record mapping effort and exact supported Sigma
   features. Do not expand Wazuh's indexer with an unverified plugin combination.
4. Compare Suricata alone with Zeek+Suricata, and then Malcolm, using authorized
   synthetic packet captures. Measure packet drops, CPU/RAM, retained bytes,
   detection latency and investigation usefulness.
5. Evaluate operator outcomes: install/recovery time, source-health visibility,
   duplicate findings, evidence completeness and time to explain an incident.
   These are testable opportunities for improvement, not achieved advantages.

## Source links

[wazuh-quickstart]: https://documentation.wazuh.com/current/quickstart.html
[wazuh-releases]: https://documentation.wazuh.com/current/release-notes/index.html
[wazuh-config]: https://github.com/wazuh/wazuh/blob/v4.14.11/etc/ossec-server.conf
[wazuh-win-rules]: https://github.com/wazuh/wazuh/blob/v4.14.11/ruleset/rules/0580-win-security_rules.xml
[wazuh-compose]: https://github.com/wazuh/wazuh-docker/blob/v4.14.11/single-node/docker-compose.yml
[wazuh-indices]: https://documentation.wazuh.com/current/user-manual/wazuh-indexer/wazuh-indexer-indices.html
[wazuh-alerts]: https://documentation.wazuh.com/current/user-manual/manager/alert-management.html
[wazuh-api]: https://documentation.wazuh.com/current/user-manual/api/index.html
[wazuh-alert-example]: https://documentation.wazuh.com/current/user-manual/capabilities/malware-detection/win-defender-logs-collection.html
[ms-4624]: https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4624
[ms-4625]: https://learn.microsoft.com/windows/security/threat-protection/auditing/event-4625
[os-repo]: https://github.com/opensearch-project/security-analytics
[os-license]: https://github.com/opensearch-project/security-analytics/blob/main/LICENSE
[os-releases]: https://opensearch.org/releases/
[os-overview]: https://docs.opensearch.org/latest/security-analytics/
[os-correlation]: https://docs.opensearch.org/latest/security-analytics/sec-analytics-config/correlation-config/
[os-access]: https://docs.opensearch.org/latest/security-analytics/resource-access-control/
[malcolm-overview]: https://malcolm.fyi/docs/capabilities-and-limitations.html
[malcolm-hardware]: https://malcolm.fyi/docs/system-requirements.html
[malcolm-release]: https://github.com/idaholab/Malcolm/releases/tag/v26.12.0
[so-license]: https://docs.securityonion.net/en/3/main/license/
[so-hardware]: https://docs.securityonion.net/en/3/main/hardware/
[so-releases]: https://docs.securityonion.net/en/3/main/release-notes/
[so-eol]: https://docs.securityonion.net/en/3/main/eol/
[utm-repo]: https://github.com/utmstack/UTMStack
[utm-engine]: https://docs.utmstack.com/siem/detection-engineering/how-utmstack-processes-events
[utm-components]: https://github.com/utmstack/UTMStack/wiki/Components
[utm-dockerfile]: https://github.com/utmstack/UTMStack/blob/v12/event_processor.Dockerfile
[utm-release]: https://github.com/utmstack/UTMStack/releases/tag/v12.0.5
[elastic-license]: https://www.elastic.co/pricing/faq/licensing
[graylog-pricing]: https://graylog.org/pricing/
[siemonster-solution]: https://siemonster.com/solution/
[siemonster-guide]: https://docs.siemonster.com/current/aws-ami-quick-start-guide
[siemonster-modules]: https://docs.siemonster.com/current/modules
