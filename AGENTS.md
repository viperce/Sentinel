# Continuation instructions

Read `docs/PROGRESS.md`, `docs/NEXT-STEPS.md` when present, and the current README before starting work. Check the remote branch and working tree; preserve user changes. The repository is a generic monitoring integration project. Priory is the first prospective deployment, not a hard-coded dependency.

The owner has authorised autonomous research, local implementation, meaningful tests, documentation, and saving progress to this private GitHub repository. Do not repeatedly request approval for those tasks. Production changes, live data collection, paid resources, public release, and publishing other people's data are outside the current development scope. Keep secrets and organisation-specific configuration outside this repository.

Prefer current primary sources and upstream APIs to forks. Record exact source URLs, versions, limitations, observed test results and remaining gaps. Distinguish an upstream feature from an implemented adapter, a documentation review from an audit, and a passing synthetic test from validated detection quality. Never claim the prototype is production ready or better than an incumbent without a reproducible comparison.

Keep offline commands runnable with Python 3.11+ and standard library dependencies unless a documented benefit justifies a dependency. Core operation must not require cloud services or an AI provider. Treat telemetry as untrusted data. Preserve source identity and organisation scope and make ingestion failures visible.

Use separate, focused commits for recovered baseline, implementation, and research. Update progress and next steps before a session ends. Record failed experiments and unavailable runtime capabilities so the next session does not repeat them. Do not put session tokens, private tool responses, or transient signed URLs in the repository.

## Mandatory session checkpoints and handoff (owner instruction, 2026-12-12)

- Save substantive work incrementally to the private GitHub repository, not only at session end. Preserve user changes; use focused commits and non-forced ref updates. Keep unvalidated work explicitly labelled; do not present it as a tested release.
- Before ending every development session, record completed and incomplete work, architecture decisions and rationale, exact test commands and results, unsuccessful experiments, known risks, blockers, environment limitations and ordered next steps. Update `docs/PROGRESS.md`, `docs/NEXT-STEPS.md` and the applicable validation records; maintain relevant code/configuration and tests in GitHub.
- Verify the saved remote branch/commit and report its link and any unsaved work or failed verification honestly. Never claim a checkpoint succeeded if it did not.
- At the end of every session, include an exact, copy-ready **next Pro-mode prompt** tailored to the latest verified checkpoint, and save the same prompt in `docs/NEXT-STEPS.md`. State whether any action is required from the owner. This applies even if a session ends early or encounters a blocker.
- Keep the continuation prompt current rather than accumulating obsolete prompts. Use the current repository head as the authority, not conversation memory. Pro selection is the owner's action; no unattended development after a session is implied.
