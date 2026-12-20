---
id: "003"
title: "V0.2 CLI, installation and lifecycle management"
status: in-progress
revision: 2
approved_revision: 2
depends_on: ["001", "002"]
---

# V0.2 CLI, installation and lifecycle management

Revision 2 · 19 December 2026. The user authorized building the first version and keeping development isolation in STATUS.md Open Issues. The implementation scope and first-version defaults below govern the earlier draft discussion, which is retained for rationale.

## Approved first increment and implementation defaults

- Implement the Go CLI and unified embedded release lifecycle. Keep development launchers as explicit unsupported errors with no stable installation changes; reliable isolation remains an open issue rather than a claimed feature.
- Use copies, stdlib flag parsing, SHA-256 file ownership and a recoverable per-file transaction. Serialize mutating commands with a nonblocking OS file lock. Recover interrupted transactions on the next mutating invocation; doctor diagnoses without mutation.
- Install defaults to both harnesses, with `--harness codex|claude|both` selection. Copy the executable into `~/.local/bin/florian`; do not change PATH or shell files. State resides in `${XDG_DATA_HOME:-~/.local/share}/florian`. Claude honors CLAUDE_CONFIG_DIR; Codex uses its documented user skills location.
- Always preview changes; interactive yes or `--yes` authorizes installation, update or removal. Cancellation is nonzero. Missing or edited owned files block updates; uninstall preserves modified files and their ownership records, unrelated files and project data. Empty managed skill directories may be removed; user contents remain.
- Freeze V0.1 fingerprints separately from the evolving payload. Adopt only exact complete legacy skill copies and back them up. Refuse modified or unknown installations, without inventing a merge or force mode.
- Publish raw `florian_OS_ARCH` executables and `checksums.txt`. Embed the release version and GitHub repository at build time. Local builds need an explicit repository to check updates; the release workflow uses its own repository identity.
- First-version integrity means HTTPS plus SHA-256 checksums. This does not establish independent publisher authenticity; signing/key policy remains open. Verified candidates expose their embedded payload through an internal inspection command before planning an update. No public rollback command is added.
- Journal preimages and intended writes privately outside discovery roots. Recover previous bytes after interrupted writes, preserve unexpected edits, and stop with recovery evidence if restoration is blocked. Keep backups for manual inspection; automatic pruning is deferred. Unexpected power loss/filesystem behavior and leftover temporary files after SIGKILL remain limits to verify, not guaranteed durability claims.
- Invalid usage and detected operational/doctor failures return nonzero. The first version uses status 1; finer status classes are deferred. Help and version are offline.
- Release workflows are authored but not executed or published by this task. Hosted CI and live release validation remain open verification items. Performance is measured locally without inventing a fixed budget.

## Problem and outcome

V0.1 provides portable Markdown workflows, but installing, upgrading and removing copied skills requires manual ownership decisions. A standalone CLI should make these deterministic operations safe while preserving Markdown, user changes, project records and harness independence. A developer should also be able to test unpublished skills without disturbing stable installations.

## Observed implementation and reuse

- Five skills in `skills/` and shared files in `templates/` define the product. Keep their behavioral philosophy and V0.1 project document compatibility.
- `install.sh` copies skills into `~/.agents/skills` and `${CLAUDE_CONFIG_DIR:-~/.claude}/skills`. It stages template copies for florian-init and spec, skips identical installations and checks all destinations before writing. It hardcodes skill names and has no ownership manifest, update or uninstall support.
- `test.sh` uses temporary directories and covers repeat installation, a second-destination conflict and a configured Claude directory. Reuse these scenarios in Go tests.
- Existing CI checks shell syntax, installer behavior on Linux/macOS, metadata and local links. Extend it; retain useful document checks. Hosted execution has not been verified in the recorded history.
- The old backend has been removed. No Go module or release workflow exists. The earlier MIT-license request was interrupted; no LICENSE is currently present. Licensing is separate from this draft.

## Scope and exclusions

Provide `florian install`, `update`, `uninstall`, `version`, `doctor`, `dev codex`, `dev claude` and `help`. Install/uninstall accept a single harness or both; exact flags and defaults remain to settle. Respect supported harness configuration directories and report resolved paths.

Ship one stable semantic-versioned lifecycle for CLI, embedded skills and templates. Build standalone binaries for darwin/arm64, darwin/amd64, linux/amd64 and linux/arm64. No runtime Python, Node.js, database, Docker, external service dependency for local operations, telemetry or background process. GitHub access is limited to explicit release/update operations; normal skill execution stays offline. Harnesses retain their own requirements.

Exclude Windows, nightly/multiple channels, per-project pinning, arbitrary historical version management, an exposed rollback command, automatic session updates, marketplaces, MCP, GUI and changes to workflow behavior. Florian performs no Git operations on user projects. CI checkout and authorized release publication are repository automation, separate from project behavior.

## Requirements and failure modes

### Installation and ownership

- Discover embedded skill directories from SKILL.md files without a fixed name list. Validate unique names and valid metadata before planning writes.
- Render self-contained copies with their supporting templates. Installation must work after moving or deleting the development checkout.
- Record version, canonical destinations and content hashes for every managed file in a private manifest. Never infer ownership from a skill name alone.
- Repeated installation with identical payloads is a no-op. An unrelated same-name skill is a conflict.
- Detect legacy candidates using the known V0.1 payload, including generated template copies. Identical copies may be adopted only after an explicit migration plan and backup. Modified or unknown copies must be preserved and reported; do not silently claim ownership.
- Preserve unrelated files, extra files, user edits, project documents and activation blocks. Detect symlink/path escapes and overlapping destinations before writing. Do not follow user-controlled links when applying changes.
- Summarize additions, replacements, removals, preserved conflicts and backup locations before mutation. Recheck the planned preconditions immediately before applying.

### Updates and recovery

- `update --check` reports current/available versions and proposed CLI/skill/template changes without installing, prompting or changing managed state. Temporary downloads may be necessary to compare payloads and must be cleaned up.
- Resolve the latest non-draft, non-prerelease stable SemVer release from the designated GitHub repository. Do not downgrade or trust malformed versions, missing assets or mismatched platform metadata.
- Applying an update requires affirmative confirmation. Noninteractive invocation without explicit consent fails clearly; confirmation flag policy remains open.
- Verify artifacts before executing or replacing anything. Checksums detect corruption; release authenticity needs a separately approved trust model.
- Treat CLI and all registered harness destinations as one recoverable transaction. Stage on the destination filesystem, retain previous bytes, journal transaction state and use atomic renames where supported. Multi-directory changes are recoverable, not globally atomic.
- On ordinary errors restore previous managed state. After process interruption, detect the journal and recover before another mutating operation. Diagnostics must describe pending recovery; disk/permission failures must preserve evidence and provide an actionable error rather than claim successful recovery.
- Detect new, modified and removed upstream skills. Modified managed files and unowned additions block destructive changes by default. No silent merge or force overwrite. Retain recoverable backups outside harness discovery directories; retention policy remains open.
- Self-update only a clearly identified user-owned managed executable. Never replace an arbitrary PATH entry, package-manager binary or symlink target. Initial bootstrap path and self-update mechanics remain decisions.

### Uninstall and doctor

- Uninstall previews exact managed removals and preserved modified files, then requests confirmation. Remove only unchanged files proven owned by the manifest. Preserve directories with unrelated contents, backups and project data. Explain any residual files and PATH implications.
- Doctor runs offline and checks manifest/payload integrity, installed versions, resolved skill locations, harness executable availability, missing files, conflicts, symlinks and unfinished transactions. Distinguish missing harness binaries from bad skill installs. Do not read or expose authentication secrets, repair automatically or start a model session.
- Version/help remain fast and offline. Errors name the failed operation, affected path and recovery action; define stable nonzero statuses for failure and detected unhealthy state.

### Local development isolation

- Read current checkout skills/templates, including unpublished additions, and stage the same payload layout used for releases. A fresh invocation captures checkout edits; live reload is not required.
- No stable install mutation, global configuration writes, temporary renaming of global skills or project configuration edits. Child exit/crash must leave stable discovery and user data unchanged.
- Preserve ordinary authentication where feasible without copying secrets into test fixtures or logs. Do not silently enable API billing instead of existing subscription authentication.
- Prove the effective catalog contains only the intended Florian development versions, with no ambiguous same-name stable copies. Test activation, supporting templates, child exit status, signals and cleanup. Stub-process tests alone do not establish real harness discovery behavior.
- Candidate strategies require version-specific capability checks and actual catalog evidence before adoption. Fail clearly for unverified/unsupported harness versions; do not silently fall back to unsafe precedence.

## Design and decisions

### Proposed minimal architecture

Use Go and its standard library: flag parsing, HTTP, JSON, SHA-256, filesystem operations, subprocesses and archive handling. One entry point, a small internal lifecycle implementation, embedded payload and tests. Avoid plugin interfaces or a generic harness abstraction until the two concrete adapters require shared code. No third-party dependency is approved.

Use `go:embed` from a package that can directly access the existing skills/templates tree; a small root payload package avoids duplicating source assets or a generation pipeline. Go is justified by transactional filesystem work, portable binaries, HTTP and testing; shell remains smaller for copy-only installation but becomes fragile for the requested lifecycle. Set CGO_ENABLED=0 for distribution. Measure startup, binary size and install footprint before accepting performance claims; numerical budgets remain open.

Prefer installed copies over symlinks: copies are independent of the checkout and permit hash-based ownership. Symlinks save duplication but couple stable behavior to mutable external paths. Development staging may use copies too; links alone provide no isolation.

Prefer raw per-platform executables with a release checksum manifest, avoiding archive extraction for normal update. The exact asset names and immutable release source must be set before implementation. Binary embeds the entire matching payload and build version. Signing/checksum strategy and binary replacement protocol require review before final approval.

### Draft architectural challenges and rationale

1. Go is proportionate to the full lifecycle, but self-update/recovery drives much of the complexity. Could executable updates be manual while CLI still manages skills? That would change the requested unified update contract and needs approval.
2. Embed is appropriate for offline unified releases; independent skill updates and reading the checkout during stable installation are excluded.
3. Copies are the proposed stable default. Preserve changes by refusing destructive updates rather than implementing a merge engine.
4. Ownership uses file hashes and manifests, with V0.1 fingerprint migration; unknown legacy variations require a user decision.
5. Development isolation is the first blocking decision. Prefer supported session-scoped discovery controls if demonstrably reliable. An isolated OS user/home offers stronger separation but can lose authentication and normal tool configuration. Namespaced development skills avoid naming collisions but do not exclude stable behavior. Deferring dev is a scope reduction, not an equivalent implementation.
6. HTTPS plus co-published SHA-256 catches damaged downloads but cannot protect against replacement of both binary and checksums by a compromised release publisher. An embedded Ed25519 verification key permits stdlib verification, but adds key custody/rotation and CI signing-secret responsibilities. GitHub attestations offer another model but must not create a runtime dependency on gh or other verification tooling. Choose a threat model before claiming authenticity.
7. Defer completion scripts, JSON output, auto-repair, live reload and configurable release channels. Do not defer required data-preservation or recovery checks.

## Harness investigation · 18 December 2026

Observed locally: `codex --version` reports 0.178.0. CLI help provides command-line config overrides and a no-daemon option. Claude Code is unavailable on PATH. No authenticated sessions or modifications to global installations were performed.

- [Codex skill documentation](https://developers.openai.com/codex/skills) describes repository/user/admin/system discovery, duplicate names and per-skill disabling. Repository precedence is not proof of isolation.
- [Codex isolation issue](https://github.com/openai/codex/issues/46414) reports the user skills root remains visible with an isolated CODEX_HOME. This is issue evidence for an older version, not a verified result for the locally installed version.
- [Claude CLI reference](https://code.claude.com/docs/en/cli-reference) documents session plugin directories, setting-source selection and session settings. These are candidate controls, not a completed isolation proof.
- [Claude skills documentation](https://code.claude.com/docs/en/skills) describes skill visibility overrides and exclusions for marketplace plugins. Avoid treating one override as a universal discovery filter.

The approved first increment uses a safe unsupported error as its development-mode fallback. A later approved increment may include a bounded capability investigation, but dev must not be presented as working without real harness verification.

## Release engineering

Extend existing CI with Go formatting, vet and isolated unit/integration tests. Run filesystem behavior on macOS and Linux; cross-compile all four binaries. Publish only from stable `vMAJOR.MINOR.PATCH` tags after tests, verifying tag/build-version agreement. Build checksums over final artifacts and publish all assets together. Confine write permissions to the release job. No release is published as part of this specification task.

## Acceptance scenarios

| Scenario | Required outcome |
|---|---|
| Fresh install for either harness or both | Correct standalone payload and ownership manifest; unrelated files unchanged |
| Repeat install | No unnecessary writes or duplicated skills |
| Exact and modified V0.1 candidates | Explicit backup/adoption plan; modified copies preserved |
| Successful stable update | CLI, skills, templates and manifest agree on one release |
| Added/removed upstream skills | Plan identifies additions/removals; only proven unchanged owned files removed |
| User edits or extra files | No loss; conflict clearly reported |
| Corrupted/truncated/wrong-platform download | Rejected before activation; existing version retained |
| Network error, timeout or rate limit | Clear error; no partial active update |
| Failure/interruption at each transaction phase | Recover previous state or report blocked recovery with evidence intact |
| Uninstall with modified and unrelated contents | Only unchanged owned artifacts removed after preview/confirmation |
| Concurrent lifecycle processes | Serialize or refuse; no interleaved manifests or writes |
| Paths with spaces, custom harness dirs, symlink traps | Predictable supported behavior or safe refusal |
| Doctor with missing artifacts/harness | Accurate offline findings and nonzero unhealthy result |
| Dev with stable skills present | One intended Florian version discoverable; stable files unchanged on exit or interruption |
| Unsupported dev isolation | Refuse with an explanation and approved alternative |
| V0.1 project documents | Existing specs/history/activation remain usable and untouched |
| Tagged release | Four matching executables, checksums and approved authenticity evidence |

All automated filesystem tests use temporary roots and injected paths. No automated test uses the developer's actual global skills/configuration/authentication. Use controlled child-process fixtures for launch mechanics and separately evidenced live catalog checks with consenting harness setup.

## Verification evidence · 19 December 2026

- Go race tests pass on the local macOS ARM64 host, with 75.3% statement coverage in the lifecycle package. Cases include fresh/repeated installs, exact/modified V0.1 migration, verified update/check/decline, corrupted artifacts and HTTP errors, added/removed files, unowned collisions, real permission-induced failure rollback, interruption at each planned update write, fresh-install recovery and post-interruption edits.
- Tests also cover safe uninstall, custom Claude paths and single-harness selection, symlink/overlap rejection, lifecycle locking, offline diagnostics and dev refusal without installation changes. Filesystem tests use temporary roots; no actual global skills/configuration are modified.
- Go vet, formatting, legacy shell tests and shell syntax pass. Both workflow files parse as YAML; hosted execution, ShellCheck and lychee remain unverified locally.
- All four distribution binaries cross-compile. Stripped binaries measure approximately 5.8–6.3 MiB; the native ARM64 `version` launch measured a median 3.44 ms over 20 local runs. This is a development measurement, not a cross-platform performance guarantee. Peak memory has not been measured.

## Open questions

Development isolation and real-harness minimum versions, independent publisher authenticity, backup retention, power-loss/SIGKILL behavior, hosted workflows, private-release authentication and public distribution validation remain open. Updates currently target public GitHub Releases. The release workflow embeds its own repository identity; local builds require it explicitly. Track these in [STATUS.md](../STATUS.md#open-issues); keep this feature in-progress until outstanding acceptance gaps are resolved.
