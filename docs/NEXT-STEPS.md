# Next steps — read before continuing

## In-progress 0.0.5 implementation checkpoint — 12 December 2026

Source lifecycle/schema-2 implementation is now present and the first integrated run passed **324 tests in 2.088 seconds**. The sections below still describe the preceding 0.0.4 handoff and will be replaced by the final session handoff. If this session is interrupted, start by reading the latest progress entry, finish the independent integrity review, run the new lifecycle demonstration, validate the 0.0.5 installed package and update the final test evidence and next prompt. Do not repeat the already implemented lifecycle design or mistake the old test artifacts for current results. All earlier data and legacy interfaces remain preserved.

## Current verified checkpoint

Version **0.0.4**, implemented on 12 December 2026. Implementation commit: `db34537e1aa7c8e652bd1cbbcb246e82b0ceed01`. Read the current remote head because validation and handoff notes follow that commit. The owner authorised autonomous research, implementation, synthetic tests and private GitHub checkpoints. Continue those activities without asking the same permission again. Public release, paid resources and production changes have not been requested.

The project remains a generic offline integration lab. The new `collection` command group implements configured original-observation provenance, cross-collector deduplication, durable bounded attempt accounting, explicit source freshness, static reporting and backup verification. Legacy v2 commands and databases remain supported separately. Neither path is a running collector, complete SIEM or deployable VM.

Read [COLLECTION-LAB.md](COLLECTION-LAB.md) for the exact new contract and [OFFLINE-LAB.md](OFFLINE-LAB.md) for legacy behavior. The collection database has a distinct SQLite application ID. Do not mix the files or change the legacy adapter/rule version constants casually; their values are part of existing evidence verification.

## Resume procedure

1. Read `AGENTS.md`, current `README.md`, `docs/PROGRESS.md`, this file and `docs/TEST-RESULTS.md`. Inspect remote head, local Git and any user changes before editing.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`. The saved checkpoint has **237 tests**, zero failures/errors/skips, on Python 3.12.16.
3. Read [the independent review](validation/DESIGN-REVIEW-2026-12-12.md), [provenance experiment](validation/provenance-2026-12-12.json), and [package validation](validation/PACKAGE-BUILD-2026-12-12.md). Preserve the experiment's remaining false positive and miss; do not describe conformance as field detection accuracy.
4. For a full local demonstration, run `python3 scripts/demo_collection.py --directory local-data/NEW-NAME`. It intentionally records one rejection. Existing output directories are refused. Expected results are in [the saved command/acceptance record](validation/collection-demo-2026-12-12.json).
5. Choose a bounded engineering item below, add evidence for the material risk, update notes and checkpoint in GitHub. Avoid repeating expensive validation unless code changes or a concrete concern justify it.

## Prioritised engineering work

### 1. Define source lifecycle before adding live collection

Current source configuration is immutable. A policy/mapping/generation change requires a new source ID; the old expected source remains visible. This deliberate compatibility boundary needs an explicit lifecycle design before live adoption.

- Define versioned source configurations and an explicit retire/reactivate operation, preserving all earlier origin bindings and receipts. Retiring a source must not imply its historical coverage was complete or erase a failure.
- Keep collector identity distinct from the configured endpoint/log namespace and generation. Log resets remain a deployment assertion; investigate documented upstream reset/bookmark evidence before proposing automatic inference.
- Define a safe, explicit transfer/reimport path from the legacy database. Missing historical receipt/provenance fields must stay unknown. Never fabricate a trusted namespace or silently rewrite old observations.
- Retain tests for configuration-fingerprint changes, generation reuse, coincident independent streams, cross-scope separation, failure recovery and rollback. Design a supported schema upgrade only after the compatibility policy is clear.

### 2. Improve evidence quality using a real isolated Wazuh baseline

Follow [WAZUH-LAB.md](lab/WAZUH-LAB.md) and [ACCEPTANCE.md](lab/ACCEPTANCE.md). Resolve container image digests and certificate-tool inputs; source pins alone do not make a candidate deployable. Refresh upstream releases and advisories before a new deployment session. All upstream profiles remain `not_deployable`.

Use one laboratory endpoint, synthetic observations, restricted management bindings, replaced example secrets, verified TLS and disabled active response. Compare source events with what survives Wazuh filters/thresholds. Check missing receipt/logon metadata, the implemented seven-digit source timestamp limit, collector IDs and record-number behavior. Test restart, failed imports and a complete restore; record actual resources.

Docker, Podman, QEMU and a hypervisor were unavailable here. No upstream appliance was started. Code work can continue without the owner provisioning a production VM. When live laboratory work becomes the chosen task, request only its specific missing isolated capacity/access information; never ask for credentials in chat.

### 3. Compare detections on equivalent underlying evidence

Run the same Windows event corpus through Wazuh `wazuh-logtest` and the Sentinel integration path. Measure which records were filtered upstream and what the integration adds. Alert-only exports introduce selection bias and cannot establish full telemetry coverage. Keep benign failed logins, stolen credentials succeeding immediately, password spraying and missing-event cases.

The new provenance experiment fixes only the explicitly configured forwarded-copy case. The toy detector still flags ordinary repeated typing mistakes and misses stolen-password first success. Do not tune those cases out of the benchmark or claim superiority to an incumbent.

Evaluate OpenSearch Security Analytics on its own pinned compatible engine/plugin set. Do not install arbitrary plugins into Wazuh's packaged indexer. Record unsupported rule features and mapping differences. No OCSF or Sigma conformance is implemented yet; validate against exact pinned versions before claiming it.

### 4. Add one infrastructure adapter with lifecycle fixtures

Start with recorded **LibreNMS API v0** response fixtures tied to a chosen stable release. Define complete versus partial response manifests before deriving recovery. Include pagination, stable source/device/alert IDs, alert transitions and recovery, poller freshness, timeouts and source retirement. Absence in a partial response must not close an incident. Keep metrics in an appropriate schema rather than forcing everything into authentication events.

Zabbix remains an alternative infrastructure baseline. A separate fixture-level experiment can compare its problem/event lifecycle without installing both monitors or assuming their IDs mean the same thing.

### 5. Add optional passive network evidence after measuring its value

Suricata EVE is the first candidate. Preserve signature/revision, action, sensor identity and flow context. Test large records, duplicates, unsupported types, time and source changes. A VM requires an explicitly configured traffic feed; it does not observe the whole network automatically. Add Zeek/Arkime only when measured investigative benefit, volume/loss and retention justify them.

### 6. Address production transport and scale deliberately

The current ledger recomputes bounded evidence and permits 1,000 retained attempts per scope. It is not a persistent production queue or retention design. Before listeners, define checkpoints/watermarks, durable queues, retries/backpressure, delivery accounting, fail-safe storage exhaustion and policy-driven retention. Keep source-event time, upstream receipt time, local journal time and evaluation time distinct.

Complete source authentication, user authorisation, secret handling, encrypted deployment storage, schema upgrades, disaster recovery and separate organisation deployment repositories before pilot exposure. Reuse existing case-management tooling where it fits; no separate case UI or active response is needed to validate the current integration.

## Remaining validation and owner decisions

- **Python 3.11:** declared minimum, not executed here. Python 3.12.16 passed the suite and an installed-package check.
- **Packaging:** a local wheel/fresh virtual environment passed 19 checks using installed setuptools. Isolated build-dependency resolution, source distribution, clean OS, signing and reproducible-build claims remain untested. No wheel was published or committed.
- **Report layout:** structure, escaping and anchors are tested. The bundled Chromium and the actual system browser binary were absent in the earlier session. Do not repeat those startup attempts unless availability changes; rendered layout still needs a browser-capable environment.
- **GitHub CI:** manual-only workflow remains undispatched. Its 3.11/3.12 matrix is a useful future gate, but no hosted runtime/cost was requested for this checkpoint.
- **Publication:** original-code licence and final public name remain open. No public release or upstream binary redistribution is authorised.
- **Pilot:** source inventory, retention, resource capacity and change window remain deployment decisions. No production credentials or data are needed for the next offline engineering step.

## Preserve established corrections

Keep [the original platform research](research/PLATFORMS-2026-12-11.md) and [network review](research/NETWORK-2026-12-11.md) as dated evidence. UTMStack's public top-level licence does not expose its whole event engine; Netdata Agent/dashboard licences differ; MISP 3.0 requires migration-aware rollback; moving `latest` tags are not pins; full suites need separate sizing from a small Wazuh baseline. Verify changing facts when returning to those decisions.

Keep source files and failed experiments traceable. Progress can continue independently within a session; these notes are the durable handoff, not a promise of unattended execution after the session ends.

## Next Pro-mode prompt — current handoff

Copy this into the next development session. Replace this section with the updated prompt at the end of every session; the current GitHub head remains authoritative.

> Hal, continue Sentinel development independently from https://github.com/gregvaneyk/Priory-Sentinel. Read AGENTS.md, README.md, docs/PROGRESS.md, docs/NEXT-STEPS.md and docs/TEST-RESULTS.md at the current GitHub head. Verify the baseline and preserve existing changes. Prioritise the 0.0.5 source configuration lifecycle: versioned configurations, explicit retirement/reactivation, preservation of historical evidence and failure records, and safe compatibility or migration design. Investigate, implement, experiment, test and improve; then advance the next highest-priority offline task if practical. Save incremental checkpoints, exact test results, failed experiments, decisions, limitations and updated continuation notes to private GitHub. Do not connect production systems, publish the repository, or incur costs without approval. At the end, verify the remote checkpoint and give me the exact next Pro-mode prompt.
