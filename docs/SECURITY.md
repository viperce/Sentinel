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

See the [collection contract](COLLECTION-LAB.md) and [legacy offline contract](OFFLINE-LAB.md) for exact limits and integrity checks. Scope is an identity namespace, not an access-control boundary. Configured origin generations and identities are assertions, not authenticated provenance. Normalized input identities remain explicitly unverified.

The collection ledger durably records bounded import failures when its configuration and storage are valid. A rejected batch supplies no partial evidence. Storage errors, invalid configuration and full ledgers cannot guarantee a receipt; callers must observe the nonzero exit status. There is no external notification service or automatic response.

Canonical identities/timestamps and even rejected-file hashes may be sensitive. The ledger is plaintext; original payloads and the account-name lookup table are omitted, but that does not make all retained information anonymous. Store originals separately if raw-byte verification is required. Do not place live data in Git.

This single-operator tool has no authentication service, multi-user permissions, deployment encryption or live retention policy. Do not expose it as a web service. Hashes detect inconsistent alterations; they are not forensic signatures or protection against an owner who rewrites a database and its hashes. A backup needs semantic verification before it is treated as a recovered evidence set.

## Offline capture assessment boundaries

Capture assessment validates a strict bounded manifest and only its declared normalized JSONL artifacts. It checks exact hashes, byte/record counts, allowed identifiers, scope/source/origin bindings and semantic conflicts. The CLI refuses symlink/non-regular leaf inputs and existing outputs; on this tested Linux host a FIFO is refused without blocking. Caller-selected parent directories remain trusted, and this does not establish hostile filesystem-owner race resistance or Windows behavior.

The manifest's lineage review, selection scope, timestamps and phase labels are operator assertions. A matching hash cannot prove that a normalized measurement came from a native event or verified ledger. Missing stages/phases retain null counts and unknown comparisons. Even fully matching samples report unknown real coverage; set differences are not automatically classified as transport loss. There is no live collection, reset inference, source-file discovery or automatic generation assignment. Raw export conversion and signed provenance remain unimplemented. See [the complete contract](CAPTURE-FIXTURES.md).

## Source lifecycle and upgrade boundaries

Configuration versions and lifecycle revisions are retained independently. Expected-revision checks prevent a stale operation from replacing a newer choice; they are concurrency checks, not permissions. Actor labels and reasons are unverified local assertions and must not contain secrets. Retirement never deletes earlier findings, failed attempts or source bindings, and reactivation never counts as a successful import.

Historical attempts and deliveries retain their original configuration version. Configuration and activation boundaries use ordered attempt sequences, so a tied or regressed clock cannot move old evidence into a new freshness period. Earlier failed/rejected imports remain unresolved until supported new evidence recovers them. Administrative changes cannot clear those failures or reset original-observation retry memory.

Collection schema-1 writes require an explicit upgrade into a new file. The upgrade checks the frozen table contract and every scope, takes a consistent SQLite backup in private staging, retains exact historical document/hash columns and old state records, verifies before and after commit, and publishes without replacing an existing destination. It refuses unexpected schema objects, unsupported database identities, incomplete histories, oversized stores and unsupported no-replacement publication. This is not an in-place migration or a migration of the original top-level v2 evidence database.

Upgrade manifests and old-state fingerprints are local consistency evidence, not external authentication or immutable custody. The original registration time was not recorded in schema 1 and remains unknown after migration. A concurrent writer may change the original independently; the manifest identifies the verified consistent snapshot. Filesystem race resistance against a hostile owner, power-loss guarantees and Windows runtime behavior have not been established. Ordinary backup requires a separate semantic `verify` and does not have the upgrade's staged publication guarantee. See [the operator contract](SOURCE-LIFECYCLE.md) for exact recovery and refusal behavior.

## Verified ledger bridge and completed bundles

The [bridge](LEDGER-CAPTURE.md) verifies an actual selected-scope schema-2 snapshot and matches explicit expected logical hashes before deriving a bounded Sentinel sample. It requires truthful synthetic provenance and reviewed origin generations; it never classifies arbitrary local evidence as synthetic. All selected-source historical configurations, lifecycle operations and attempts accompany the sample. Failure history is not filtered by event time. Neither JSON exports nor caller-supplied hashes are accepted as substitute ledger verification.

Publication reserves a new trusted-parent directory, creates bounded exclusive members and publishes a no-replacement completion marker last. A directory alone is not complete. Pre-publication cleanup identifies owned files; post-publication failures preserve the completed result with explicit warnings. Hard links are required. This is marker atomicity, not whole-directory atomicity or crash durability. Limits fail without truncation; a quiescent main-plus-WAL size preflight is not a hostile concurrent-writer resource boundary.

The separate read-only bundle verifier checks only the marker and four fixed members, verifies their exact hashes and semantic provenance, then rechecks the marker/directory identity. It does not reopen a ledger or inspect unlisted files. Its result explicitly says `verification: internal_consistency` and `ledger_reverified: false`. A coherently rewritten collection of declarations and hashes can still pass; source authentication, signed custody and completeness against independent originals remain unimplemented. Windows/network-filesystem/power-loss behavior remains unverified.

## Retained migration-prefix verification

Version 0.0.8 reconstructs the selected migrated scope's original state from validated retained records within the same inspection transaction. It compares exact canonical archived bytes/digests and checks original source/version/revision context. Original empty sources and failures remain; later registrations and later first commits are excluded by explicit provenance/sequence boundaries. Changed archive/raw-reference/failure history cannot pass merely by repairing current hashes while leaving the original prefix inconsistent.

This check runs on reads and write-time inspection, refusing disagreement without repair. It preserves all existing source types and ledger bounds, unknown original registration time, timestamp profiles and valid bridge output. Full prefix semantics are selected-scope checks; existing migration inventory and structural checks remain global. Hashes still do not authenticate a source or prevent a coherent wholesale rewrite. Ordinary backup still needs explicit semantic verification of its restored copy. See [the contract](MIGRATION-PREFIX.md) for tested rollback/WAL boundaries and bounded cost.


## Synthetic LibreNMS recording boundary

The [schema-1 recording path](LIBRENMS-RECORDINGS.md) only admits an explicit synthetic-author declaration and a pinned local profile; it cannot prove that a dishonest author did not relabel real data. No network collector, authentication service, incident mutation or durable infrastructure ledger is introduced. Scope/generation/visibility labels are assertions rather than authorisation or source authentication.

The manifest excludes arbitrary headers and credential query keys, rejects URL-shaped request/body paths and confines body references to flat safe filenames. Allowed query values are bounded strings, not a guarantee that arbitrary contents contain no secrets. Manifest/root/body symlinks and nonregular leaves are refused; caller-selected parent directories must remain trusted and stable. Raw fingerprints, body/item/depth/count/aggregate limits and forbidden secret-shaped fields are checked across unsuccessful bodies too. No accepted subset is emitted from a rejected response. Known secret-shaped fields cause fixed safe refusal without echoing their values; arbitrary free text cannot be proven secret-free by this check. Inputs are never automatically redacted or relabelled.

Retained receipts distinguish transport completion from validation and source freshness. Zero observations or an empty visible query never constitute recovery/deletion. Source-time precision beyond the separate profile is rejected without truncation. Unknown coverage and unresolved cross-endpoint references remain explicit. Optional output uses the existing exclusive-file writer; a write I/O failure may leave an incomplete new file. This is not completion-marker publication, source authentication, atomic persistence or crash durability. An arbitrary saved assessment JSON is not verified merely by parsing it; callers must assess the manifest and exact referenced bodies.


## Optional execution-provenance boundary (0.0.10)

The separate local descriptor binds exact supplied LibreNMS artifacts. Default
binding checks supported structure and context, not observation meaning; current
reassessment is explicit. Declared module files stay declared even after their
bytes match. The inspector never imports descriptor-named code, infers historical
builds, opens a ledger or modifies an existing identity/receipt/bridge inventory.
Current executed build, historical ingestion and missing coverage stay unknown;
source authentication, synthetic-origin verification and runtime attestation are
not established. Coherent replacement of evidence and hashes can pass consistency.

Strict versioned inventories, fixed paths/types, duplicate-key refusal and
independent raw/canonical bounds reject overflow without truncation. Existing
files cannot be overwritten. Explicit input roots/leaves cannot be symlinks;
trusted stable outer parents remain an assumption. Safe fixed errors omit
payload/path details. Strict metadata keys are not a detector for secrets hidden
inside otherwise permitted labels. Optional output may remain incomplete after
an I/O failure; no joint publication or crash-durability claim is made. See the
[complete contract](EXECUTION-PROVENANCE.md).
