# Isolated Wazuh laboratory runbook

Prepared 11 December 2026. **Design ready for VM preparation; deployment has not
been executed or validated.** Docker is unavailable in the development runtime.
The [candidate manifest](../../deployment/candidates.json) intentionally marks
upstream profiles `not_deployable` until its unresolved gates are completed.
No production network or agent rollout is part of this procedure.

## Profiles and capacity

| Profile | Purpose | Status | Resource evidence / proposed starting point |
| --- | --- | --- | --- |
| `offline-core` | Replay supplied synthetic fixtures and test original code | Runnable experimental code; see current README/test record | Python 3.11+, standard library, no administrator access or listeners. No production sizing claim. |
| `wazuh-baseline` | Compare upstream endpoint detections and exported alerts with Sentinel | Not yet deployable/tested | Upstream Docker minimum: 4 cores, 8 GB RAM, 50 GB storage. Proposed disposable VM: Ubuntu 24.04 LTS, AMD64, 8 vCPU, 16 GiB, 250 GB SSD-backed disk. |
| `passive-sensor` | Offline packet replay, later a dedicated isolated capture segment | Not yet deployable/tested | Suricata 8.0.8 candidate; no universal throughput sizing. Start with offline PCAP and measure before allocating live-capture resources. Separate from the Wazuh VM. |

Sources: [Wazuh Docker prerequisites][docker-doc], [Suricata release][suri-release].
The Wazuh allocation is a project proposal, not the requirement for a complete
SOC. Indexed alerts, complete logs and packet capture have different storage
costs. Malcolm, if later tested as a full suite, documents a 24 GB RAM minimum
and 8 CPU cores; use a separately sized lab [Malcolm requirements][malcolm].

## 1. Establish the isolated VM

Create a new lab VM when resources are available. Record hypervisor version,
Ubuntu ISO checksum, VM hardware, disk location, lab subnet, private hostname,
and source-control commit in the local run record. These are site records,
not material for the generic core repository.

Use a dedicated lab network with no route to production subnets. Allow the
operator's management path and, temporarily, the explicitly required software
download destinations. Do not attach a production mirror/SPAN port. The later
Windows test endpoint must also be disposable and isolated; start with only
one selected agent. The VM does not need a GPU or a public IP address.

Before installation, record OS/architecture, free memory/disk, time-sync status,
Docker Engine and Compose versions, current listeners, and existing routes.
Wazuh documents `vm.max_map_count=262144` as a prerequisite; inspect the current
value before planning that host change. Docker/Compose versions and host package
checksums still need selection and review. Check disk availability in the
actual container-data location, not merely the VM's nominal disk capacity.

## 2. Complete the provenance gate

The `wazuh/wazuh-docker` tag `v4.14.11` resolves to commit
`5eb6bcd01bd1b231f391d20634a3e34b443090e2`. GitHub reported its annotated-tag
signature as valid; no independent local signature verification has been run.
Use this commit, not a moving branch. The manifest records the tag object and
individual reviewed-file blob IDs.

Before producing a runnable deployment definition:

1. Review the pinned upstream `single-node` configuration and create a separate
   local deployment copy. Keep upstream unchanged for comparison.
2. Resolve the manager/indexer/dashboard **and certificate-generator** images
   to their AMD64 manifest digests. Verify registry origin and available
   provenance/signatures, and record exact SBOM/dependency results.
3. Audit the generator's tooling inputs. The upstream generator configuration
   uses image `0.0.5` and `CERT_TOOL_VERSION=4.14`; establish what it downloads,
   and pin/retain those bytes as necessary. A pinned Git commit alone does not
   make image contents or downloaded tooling reproducible.
4. Confirm license/notice obligations for the eventual redistribution plan.
   This runbook does not bundle upstream code or images.

Pinned references: [compose][compose], [generator configuration][generator],
[manager configuration][manager-config]. Do not change the manifest's
`not_deployable` status merely because an image tag resolves.

## 3. Separate management from collection

The upstream example exposes host ports and contains demonstration credentials.
Replace those settings before the first start. Suggested isolated-lab bindings:

| Service | Binding / access design |
| --- | --- |
| Dashboard HTTPS | Host loopback, for example `127.0.0.1:8443` to container port 5601; reach through an authenticated management tunnel |
| Manager API, TCP 55000 | Container network only unless an explicit management-only export is required |
| Indexer API, TCP 9200 | Container network only; no general lab or external listener |
| Agent traffic, TCP 1514 | Only lab interface and the single test agent; source allowlist plus enrollment identity |
| Enrollment, TCP 1515 | Only the selected lab endpoint during controlled registration; restrict afterwards |
| Syslog, UDP/TCP 514 | Unpublished/disabled for this baseline; add authenticated/encrypted relay transport only as a separate source experiment |

These are design values to validate, not an emitted Compose file. Host firewall
rules alone may not describe Docker's published-port behavior; verify effective
reachability from both an allowed management client and an unallowed lab client.
Do not enable host networking or mount the Docker socket inside Sentinel.

Generate deployment-specific certificates and keys with correct DNS/IP subject
alternative names. Keep the CA private key, admin keys, passwords and enrollment
secrets outside Git. Use normal TLS verification and install the lab CA into the
test client's trust store; an insecure TLS bypass is not an acceptance result.
Replace every example password and check rejected old credentials. Follow the
[upstream password procedure][passwords], accounting for persisted security
configuration rather than only editing environment text.

## 4. Set monitoring-only behavior before enrolling an agent

Use Wazuh's documented setting on the manager and verify its effective
configuration after startup:

```xml
<active-response>
  <disabled>yes</disabled>
</active-response>
```

The manager-side setting disables active response for the manager and agents
according to the [configuration reference][active-response]. Also disable it
explicitly on the single lab agent as defense in depth. Check that no conflicting
response configuration, external automation integration or automatic command
workflow has been added. Commands defined in an upstream configuration are not
evidence that a response is active or inactive; inspect the effective settings.

Use a dedicated read-only account for any future Sentinel query access. Agent
administration and indexer searches are different permission surfaces. Initially
export synthetic laboratory JSONL locally; the current adapter does not require
a live API credential. Do not add email/chat notifiers or external enrichment.

## 5. Verify input coverage and identity

Start with `wazuh-logtest` and original synthetic Windows 4624/4625 events, then
one disposable Windows agent only if event-channel collection is under test.
Record the selected audit policy and logs, rules, thresholds and filters. Ensure
the tests include benign logons, failures, repeated observations, a success after
failures, a missing event and identities that must remain separate.

The default `alerts.json` contains qualifying alerts, not all collected events.
Complete JSON archiving is a separate configuration/capacity decision. Some
logon events are intentionally suppressed by upstream rules. See [alert
management][alerts] and [tagged Windows rules][windows-rules]. Do not turn on
unbounded archiving merely to make a detector pass.

Preserve original `data.win.system.systemTime` separately from Wazuh's outer
`timestamp`. Use UTC for correlation and retain offsets/precision in provenance.
Assign scope/source through trusted local configuration. Map agent IDs and
computer/channel identity explicitly. A null target SID must not collapse
several accounts. Declare exported-alert completeness as unknown/partial until
the source experiment proves otherwise. Quantify ingestion, rejection, skips
and repeated imports; a healthy process does not prove complete monitoring.

## 6. Backup, restore and stop

Before any upgrade, preserve the effective configuration, secret/certificate
material, agent identity state, dashboard state and an indexer snapshot to a
separate protected location. The upstream backup guide requires both node files
and indexed-data snapshots. Its restoration procedure is for the **same version**;
adapt paths and volumes to Docker rather than copying package paths blindly.
Sources: [backup guide][backup], [restore guide][restore].

Prove restoration into a second isolated same-version VM. Verify document IDs,
counts/time ranges, saved searches, roles, credentials, agent identities and
original timestamps. Keep the restored clone unable to receive production or
duplicate live-agent traffic. A hypervisor snapshot alone is not the tested
backup/recovery procedure.

On failure, stop only the lab stack, keep diagnostic evidence, and return to the
last working lab revision/backup. Do not remove persistent volumes or agent keys
as an automatic recovery step. End the experiment by stopping the selected agent,
closing collection/enrollment access, and documenting retained/deleted lab data.
Deployment is accepted only by the [acceptance matrix](ACCEPTANCE.md).

[docker-doc]: https://documentation.wazuh.com/current/deployment-options/docker/wazuh-container.html
[compose]: https://github.com/wazuh/wazuh-docker/blob/5eb6bcd01bd1b231f391d20634a3e34b443090e2/single-node/docker-compose.yml
[generator]: https://github.com/wazuh/wazuh-docker/blob/5eb6bcd01bd1b231f391d20634a3e34b443090e2/single-node/generate-indexer-certs.yml
[manager-config]: https://github.com/wazuh/wazuh-docker/blob/5eb6bcd01bd1b231f391d20634a3e34b443090e2/single-node/config/wazuh_cluster/wazuh_manager.conf
[passwords]: https://documentation.wazuh.com/current/deployment-options/docker/changing-default-password.html
[active-response]: https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/active-response.html
[alerts]: https://documentation.wazuh.com/current/user-manual/manager/alert-management.html
[windows-rules]: https://github.com/wazuh/wazuh/blob/8305693956b88042917970c8d22b1277d41865cf/ruleset/rules/0580-win-security_rules.xml
[backup]: https://documentation.wazuh.com/current/migration-guide/index.html
[restore]: https://documentation.wazuh.com/current/migration-guide/restoring/index.html
[suri-release]: https://suricata.io/2026/10/29/suricata-8-0-8-released/
[malcolm]: https://malcolm.fyi/docs/system-requirements.html
