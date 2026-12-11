# Security boundaries

- Initial development is offline with synthetic inputs. No inbound listener, outbound requests or live API. Explicitly selected local SQLite/report/export/backup files are written by the offline tools.
- Maintain a separate lab and management plane. Do not expose dashboards or collection interfaces to the public internet. Restrict authorised sources and use encrypted/authenticated transport where supported.
- Production integration requires approved source-specific permissions and a documented change/rollback plan. Credentials should be local secret files or a secret manager, not Git, logs, screenshots or chat.
- Treat log contents and threat intelligence as untrusted inputs; do not execute strings or instructions contained in events. Escape data when displayed in future UI. Cap input size and validate schema. Do not use a prototype replay tool as a network service.
- Monitoring-only is the default. Active response, scanning, account changes, switch changes or blocking are separately approved, tested and reversible where feasible.
- Establish jurisdiction-appropriate access, data minimisation, retention and deletion rules with each deployment owner before live collection. Review vendor telemetry and sharing defaults. Keep real data out of hosted CI and source control.
- Record upstream vulnerabilities and patches; test upgrade and restore. Separate repository branch from deployed release; never auto-deploy unreviewed code.

- Separate organisation/site namespaces at ingestion. Only authenticated adapter configuration can set scope in a future live service. A scope field alone is not a tenant isolation or authorisation boundary. Do not join unrelated accounts or assets merely because names or IPs match.
- Publication requires a history and secret scan, licence inventory, and explicit approval. Never publish the private deployment repository.

## Current prototype boundary

See [offline contract](OFFLINE-LAB.md) for exact limits, source authenticity limitations and SQLite integrity checks. Scope is an identity namespace, not an access-control boundary. This single-operator tool has no authentication service, evidence encryption, durable failed-import alerting or live retention policy. Do not expose it as a web service. Hashes are not forensic signatures.
