# Continuation instructions

Read `docs/PROGRESS.md`, `docs/NEXT-STEPS.md` when present, and the current README before starting work. Check the remote branch and working tree; preserve user changes. The repository is a generic monitoring integration project. Priory is the first prospective deployment, not a hard-coded dependency.

The owner has authorised autonomous research, local implementation, meaningful tests, documentation, and saving progress to this private GitHub repository. Do not repeatedly request approval for those tasks. Production changes, live data collection, paid resources, public release, and publishing other people's data are outside the current development scope. Keep secrets and organisation-specific configuration outside this repository.

Prefer current primary sources and upstream APIs to forks. Record exact source URLs, versions, limitations, observed test results and remaining gaps. Distinguish an upstream feature from an implemented adapter, a documentation review from an audit, and a passing synthetic test from validated detection quality. Never claim the prototype is production ready or better than an incumbent without a reproducible comparison.

Keep offline commands runnable with Python 3.11+ and standard library dependencies unless a documented benefit justifies a dependency. Core operation must not require cloud services or an AI provider. Treat telemetry as untrusted data. Preserve source identity and organisation scope and make ingestion failures visible.

Use separate, focused commits for recovered baseline, implementation, and research. Update progress and next steps before a session ends. Record failed experiments and unavailable runtime capabilities so the next session does not repeat them. Do not put session tokens, private tool responses, or transient signed URLs in the repository.
