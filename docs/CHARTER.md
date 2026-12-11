# Charter — 2026-12-11

## Mission
Create a local-first security operations and infrastructure monitoring appliance for organisations ranging from home labs and small schools to larger IT teams; prioritise usability for a single administrator. The goal is actionable, evidence-backed findings rather than more dashboards to watch. Minimise recurring software fees; account for hardware, power, storage and maintenance separately.

## Design principles
- Retain and configure upstream security engines; write adapters, evidence correlation, and a unified view where needed. Fork upstream only for a demonstrated defect with tests and an upgrade plan.
- Monitor-only first. No active response, automated scans, endpoint isolation, firewall changes, agent rollout or credential changes without separately approved scope.
- The essential local monitoring pipeline must not depend on AI, a cloud service or internet access. External feed updates and cloud audit collection may require connectivity.
- Start with a single small lab deployment; separate sensor, indexing and other workloads when evidence warrants it. Do not force every candidate onto one VM.
- Keep versions, licences, dependency provenance, test failures and decision rationale recorded. Build reproducibly; pin reviewed releases and verify signatures/digests when available.
- Protect logs as sensitive records. Use synthetic fixtures initially; keep any authorised real data local, minimised, access-controlled and outside Git.

## Ownership and approval
Deployment owner approves production access, resources, data collection, retention and operational changes. Development can progress with synthetic data and public upstream documentation without production access. Core repository initially private; publication and licence require owner approval and a licence audit. Keep organisation-specific deployment configuration in a separate private repository, not a branch of the future public core. Priory is the first intended pilot, not a hard-coded dependency. No secrets or personal data in issues, commits, artifacts or CI logs.
