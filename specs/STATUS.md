# Florian session history

## 2026-12-16 · 01
- Agreed on [project direction](PROJECT.md), including a living architecture overview, brainstorming handovers and parallel feature work.
- Drafted [001 · Core workflow](001-core-workflow/SPEC.md). No implementation or approval yet.
- Next — Settle how approval applies to small fixes, then review the draft for implementation.

## 2026-12-16 · 02
- Resolved the [approval boundary](001-core-workflow/SPEC.md). Direct fixes within approved intent can proceed autonomously.
- Next — Review draft 2 for explicit implementation approval.

## 2026-12-16 · 03
- [Core workflow](001-core-workflow/SPEC.md) now recommends a concrete assumption when a material question remains and asks to implement under it.
- Next — Seek explicit approval to implement draft 3.

## 2026-12-17 · 01
- Approved [core workflow revision 3](001-core-workflow/SPEC.md) and chose Markdown plus a shell installer.
- Implemented five skills and templates. Installer checks passed and Codex listed all five skills.
- Pending — Live cross-harness behaviour, including a deferred approval and repeated landing.
- Next — Run the [handover exercise](../README.md#handover-exercise) in a separate test project.

## 2026-12-17 · 02
- Replaced the legacy repository with V0.1 and committed the migration in three user-approved commits.
- Approved and implemented [repository CI](002-ci/SPEC.md): Linux/macOS installer checks, ShellCheck, skill metadata and local Markdown links.
- Local shell syntax, installer tests, workflow YAML parsing and skill metadata checks passed. ShellCheck and lychee were unavailable locally; hosted execution remains unverified.
- Next — Push the workflow, inspect its first GitHub Actions run and configure required checks. Cross-harness behavioral testing remains pending.

## 2026-12-19 · 01
- Approved and implemented the first [V0.2 CLI increment](003-cli-lifecycle/SPEC.md), with embedded skills/templates, ownership manifests, exact V0.1 migration backups, confirmation and recoverable updates/removal.
- Added Go CI and tag-triggered release workflows for macOS ARM64/AMD64 and Linux ARM64/AMD64. No Git operations or release publication were performed.
- Verification — Go race tests pass (75.3% lifecycle-package coverage), vet/formatting and legacy installer checks pass; all four binaries cross-compile. Actual global installations were not modified by tests.
- Development commands safely refuse to launch while isolation remains unresolved. Hosted workflows and live release validation remain pending.
- Next — Review the first increment, run hosted CI when explicitly authorized, and resolve the open issues below before claiming all V0.2 acceptance scenarios complete.

## Open Issues

- **Development isolation:** `florian dev codex` and `florian dev claude` currently report an unsupported operation and make no changes. Verify session-scoped skill discovery, duplicate exclusion and authentication preservation against actual supported harness versions. If reliable isolation is unavailable, discuss a dedicated development profile and separate authentication before implementing it. See the [harness investigation](003-cli-lifecycle/SPEC.md#harness-investigation--18-december-2026).
- **Release authenticity:** the first version verifies HTTPS downloads against published SHA-256 checksums. Independent publisher signatures and signing-key policy are unresolved; checksums are not a publisher-authentication guarantee.
- **Release validation:** hosted CI, macOS downloaded-binary execution/signing requirements and a real GitHub release update have not been exercised. Cross-compilation alone does not establish execution on Linux ARM64 or Intel macOS. Update fetching currently supports public GitHub Releases; private-release authentication is not implemented.
- **Recovery and footprint:** interruption tests cover file-write boundaries and permission failures. Abrupt power loss, filesystem-specific durability and SIGKILL during temporary-file creation need further validation. Backups are retained without automatic pruning; choose a retention policy before promising bounded disk use.
- **Behavioral continuity:** the V0.1 live Codex-to-Claude handover exercise remains unverified, including deferred approval and repeated landing.
