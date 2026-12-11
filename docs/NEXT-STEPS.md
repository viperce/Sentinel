# Next steps — read before continuing

## Current working state

The repository is a generic project, temporarily private. The owner authorised autonomous research, implementation, local tests and GitHub checkpoints. Continue those activities without asking the same permission again. Public release, paid infrastructure and live operational changes have not been requested. Keep site deployments separate from the potential public core.

Version 0.0.3 is an offline integration lab: Wazuh-shaped Windows exports and normalized fixtures -> configured identities -> evidence database -> example findings -> static report/export -> consistent backup. No live upstream component is installed. The current scope boundary is an identity namespace, not user authorisation.

## Resume checklist

1. Read `AGENTS.md`, `README.md`, `docs/PROGRESS.md` and `docs/TEST-RESULTS.md` at the current remote head. Inspect repository/branch state before editing and preserve later user changes.
2. Run `python3 scripts/check_project.py` and `python3 -m unittest discover -s tests -v`.
3. Read `docs/validation/INDEPENDENT-REVIEW-2026-12-11.md` and the false positives/misses in `docs/validation/benchmark-2026-12-11.json`. Do not rediscover already documented limitations or describe rule conformance as real-world accuracy.
4. Select one bounded work item below, keep a reproducible fixture and acceptance result, and checkpoint code and notes in GitHub. Recheck upstream versions when returning after time has passed.

## Ordered engineering work

### 1. Extend the event/provenance contract before adding many adapters

Preserve the stable v2 fixture reader while designing a versioned richer envelope. Include upstream event/rule identity, source and receipt timestamps, logon type, raw evidence references, parse status, completeness and identity-resolution confidence. Do not claim OCSF compatibility until mappings validate against an exact pinned OCSF release. Retain operational metrics in their own suitable schema.

Resolve the known duplicate-observation problem across source instances: one underlying failed login forwarded by three configured collectors currently becomes three observations. Require a trusted, explicit original-observation namespace; do not deduplicate by matching text or collapse different customers' identities. Add tests for forwarding copies, record-number reuse, log reset and independent coincident events.

### 2. Add collection health and durable failure accounting

Use an injected clock to test source freshness, missing heartbeats, parser error rates, stale data, retries and clock skew. Persist bounded summaries of rejected imports without retaining raw secrets. Keep current-state health separate from security findings and from unsupported-source coverage. Unknown or stale inputs must not produce a healthy status.

### 3. Establish the first real Wazuh lab baseline

Follow `docs/lab/WAZUH-LAB.md` and `docs/lab/ACCEPTANCE.md`. Resolve container image digests and certificate-tool inputs; retain exact tags/commits and compare provenance. All upstream profiles currently say `not_deployable`. Do not promote them merely because source metadata exists.

In a Docker-capable isolated environment, install upstream Wazuh without modifying its engine. Keep management bindings restricted, replace example secrets, verify TLS and disable active response. Use one laboratory endpoint and synthetic events. Verify which records survive Wazuh's filter/threshold defaults. Test restart, failed import, retention and a complete restore. Record measured resources.

Docker and a hypervisor are unavailable in the current execution environment; no appliance was started here. The user does not need to create a production VM for the code/schema work above. When a lab is necessary, ask only for the specific missing capacity/access information; never ask for passwords in chat.

### 4. Compare detection on equivalent evidence

Use the same underlying Windows event corpus for Wazuh `wazuh-logtest` and Sentinel's integration path. Measure upstream detection plus the extra integration's contribution. Alert-only exports introduce selection bias and are not complete raw telemetry. Preserve legitimate failed-logon cases, stolen-password successes and password spraying, rather than choosing cases that flatter the prototype rule.

Evaluate OpenSearch Security Analytics separately on a pinned compatible engine/plugin set. Do not add arbitrary Security Analytics plugins to Wazuh's packaged indexer. Record unsupported Sigma features and identity/time mapping differences.

### 5. Add one infrastructure adapter

Start with recorded **LibreNMS API v0** response fixtures tied to a chosen stable version. Include pagination, explicit IDs, alert transitions/recovery, poller freshness and partial response handling. Zabbix remains an alternative baseline, with its problem/event lifecycle tested separately. An absent item in a partial API response must not be marked resolved.

### 6. Add optional passive network evidence

Suricata EVE import is the first candidate. Preserve signature/revision, action, sensor identity and flow context. Test timestamps, large records, duplicates and unsupported types. A VM needs an explicitly configured traffic feed; it does not see an entire network automatically. Add Zeek/Arkime only after measured investigative benefit, loss/volume and retention tests.

### 7. Move beyond the offline lab deliberately

Define streaming checkpoints/watermarks, bounded durable queues, backpressure, end-to-end delivery accounting, schema migrations, identity assurance, access control, encrypted deployment storage and retention before introducing listeners. SQLite batch recomputation is a development model, not the production scaling decision. Reuse existing case management rather than building a second one without a demonstrated need.

## Operational and publication decisions still open

- Final public project name and original-code licence; component, image, feed and rule-content notices; no public release is authorised yet.
- Production log sources, retention and resource capacity; no production credentials or telemetry requested.
- Whether/when to run GitHub-hosted CI. A manual-only workflow is defined; it has not been dispatched. Local tests have run on Python 3.12.16; the declared 3.11 floor still needs execution.
- Proper installable-package build and clean-host test; `pyproject.toml` is metadata, not a validated wheel or appliance.

## Avoid repeating these mistakes

- Do not infer an entirely open runtime from an AGPL-labelled top-level repository: UTMStack's engine is non-public.
- Do not treat Netdata Agent and dashboard licences as identical.
- Do not use a moving `latest` image tag or assume an image-code rollback reverses database migrations; MISP 3.0 is a concrete case.
- Do not count copied alert wrappers, equivalent timestamp spellings, null SIDs or matching display names as independent trustworthy evidence.
- Do not promise a 16-GB VM can run every security package together.
- Do not present a synthetic throughput observation as a production capacity estimate or a competitor win.
