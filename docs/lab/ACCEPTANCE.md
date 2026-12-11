# Laboratory acceptance record template

Prepared 11 December 2026. All VM gates below are **NOT RUN**. Passing Python
unit tests does not change their status. Record `PASS`, `FAIL`, `NOT RUN`, or
`NOT APPLICABLE`, with an evidence file and reason; an empty cell never means
success. Only offline synthetic evidence may be committed. Keep hostnames,
credentials, packet captures and real telemetry in the private lab record.

Record: run ID, UTC date, operator, repository commit, image digests, ruleset
version, OS/Docker/Compose versions, VM resources, input-corpus checksum and
expected findings. A lab acceptance is not production approval.

## Wazuh baseline

| Gate | Exact pass condition | Required evidence | Status |
| --- | --- | --- | --- |
| L01 — provenance | Source commit matches manifest; every executable image/tooling input is immutable and origin reviewed; license/SBOM review recorded | Image inventory, digests, signature/provenance result and limitations | NOT RUN |
| L02 — isolation | VM/test endpoint cannot reach production networks; only documented management/download paths work | Effective routes and authorized reachability checks | NOT RUN |
| L03 — capacity | At least proposed resources or documented revision; no OOM and no restart loop during a 60-minute fixed synthetic replay | CPU/RAM, disk growth, process/container exits, replay rate | NOT RUN |
| L04 — listeners | Effective listeners exactly match the planned table; unauthorized lab client cannot reach management, indexer or enrollment | Listener inventory and allow/deny reachability results | NOT RUN |
| L05 — authentication/TLS | Old example credentials rejected; deployment credentials work; wrong password rejected; valid hostname verifies under configured CA; bad/untrusted certificate fails | Redacted request results, certificate metadata | NOT RUN |
| L06 — active response | Effective manager and test-agent settings show disabled; synthetic triggering events cause no response execution, account or firewall change | Configuration check and before/after lab-state comparison | NOT RUN |
| L07 — scope and identity | Configured source/scope/asset mapping retained; unmapped agent rejected; unrelated domains/sites do not correlate; null SID never becomes a shared key | Named positive/negative fixture outcomes | NOT RUN |
| L08 — upstream detections | `wazuh-logtest` results are captured for each fixture; matching/ignored rules and levels explained; expected verdict table approved before comparison | Rule IDs, event IDs, exact config/corpus version | NOT RUN |
| L09 — integration | Export/import preserves original event time and evidence reference; identical import does not add independent observations; malformed input is visible | Input/accepted/skipped/rejected/duplicate counts and finding refs | NOT RUN |
| L10 — source health | Stopping the single lab agent/collector produces a visible coverage warning within the predeclared test deadline (initial target 120 seconds); recovery clears it | Timestamped outage/recovery record | NOT RUN |
| L11 — restart | After ordinary VM reboot, intended services resume with same identities and evidence; no demonstration credentials or public listeners reappear | Pre/post IDs, listeners, health and restart logs | NOT RUN |
| L12 — bounded retention | With short synthetic retention, expired test data is removed as configured and newer evidence remains; storage growth is measured | Before/after index/file age, counts, disk use | NOT RUN |
| L13 — offline operation | After initial artifacts/configuration are present, a 30-minute disconnected test still collects local lab data; unavailable feeds are identified | Local events plus connection/outage logs | NOT RUN |
| L14 — restore | Separate same-version restore recovers selected evidence IDs, counts/time ranges, identities, users/roles and saved searches; secrets remain protected | Backup/restore manifest and comparison | NOT RUN |
| L15 — uninstall/stop | Lab services and test-agent connection stop; unrelated host data is untouched; persistent evidence retained or explicitly disposed according to plan | Service/listener and file inventory comparison | NOT RUN |

No gate authorizes scanning, credential attacks, production log collection or
automatic response. Simulated failures occur only inside the isolated lab.
If a planned feature such as collector health is unimplemented, record `FAIL`
or `NOT RUN`, not an upstream dashboard screenshot as a substitute.

## Passive sensor gate (separate profile)

1. Start with **offline PCAP replay** using original synthetic captures and
   pinned Suricata 8.0.8 rules/configuration. `-r` is the documented replay mode;
   do not use file-deletion options. Check packet and file checksums before/after.
2. Pass only if all expected test alerts map to original packet/flow evidence,
   malformed inputs do not crash the process, and EVE JSON parsing accounts for
   every input row. Unsupported event types must be counted explicitly.
3. Record packets/second, elapsed time, peak CPU/RAM and output bytes. These
   measurements characterize the test corpus and host only.
4. Before live lab capture, require a dedicated sniffing interface with no IP,
   a documented isolated mirror/TAP path and verified sensor visibility. Check
   capture loss at the declared lab traffic rate. No production mirror exists
   merely because the VM has an interface.
5. Run in passive IDS mode: no NFQUEUE/inline bridge/automatic firewall actions.
   Confirm the sensor cannot interrupt the traffic path. Declare encryption and
   capture-placement blind spots; do not interpret unseen payload as safe.

Source: [Suricata 8.0.8 command reference](https://docs.suricata.io/en/suricata-8.0.8/command-line-options.html).
Sensor status: **NOT RUN**. The manifest's unresolved source-signature and
artifact/package gates must be completed before installation.

## Completion rule

Accept a profile only after all mandatory gates pass or a specific gate is
explicitly ruled irrelevant with rationale. Record every failed attempt and
the correction, not just the final pass. Retest the affected gates after version,
schema, credential, network, storage or ruleset changes. Keep a working rollback
reference and continue to distinguish lab validation from production readiness.
