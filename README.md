# Florian

Personal project continuity for Codex and Claude Code. Markdown skills help clarify intent, challenge decisions and resume work across coding agents. The Go CLI manages installation and releases; the coding harness does the reasoning and implementation.

## Install

Download the executable for your platform and `checksums.txt` from the same GitHub release. Verify the executable's SHA-256 against that file before running it. Assets are named `florian_darwin_arm64`, `florian_darwin_amd64`, `florian_linux_amd64` and `florian_linux_arm64`. For example, on an Apple Silicon Mac:

```sh
shasum -a 256 florian_darwin_arm64
chmod +x florian_darwin_arm64
./florian_darwin_arm64 install
```

The installer previews its changes and asks for confirmation. Use `--harness codex` or `--harness claude` to select one harness; the default is both. `--yes` explicitly confirms the displayed plan without an interactive prompt.

Installation copies the executable into `~/.local/bin/florian`. Add `~/.local/bin` to your PATH yourself. Skills are copied into `~/.agents/skills` for Codex and `~/.claude/skills` for Claude Code, respecting `CLAUDE_CONFIG_DIR` when set. No checkout is needed afterwards. Restart the harness after installation or updates.

Exact V0.1 skill installations can be adopted with backups. Modified, incomplete or unrelated same-name installations are refused and left untouched. Move conflicting folders to a backup outside skill discovery directories if you want Florian to install its own copies; inspect them first. The old `install.sh` remains for V0.1 compatibility; do not use it to change a CLI-managed installation.

## Lifecycle

```sh
florian version
florian doctor
florian update --check
florian update
florian uninstall --harness claude
florian help
```

Updates fetch the latest stable GitHub release from the repository embedded in the executable, verify checksums and propose changes to the CLI, skills and templates together. Applying changes requires confirmation. HTTPS and checksums detect corruption; independent publisher signature verification is an open issue. Checking updates downloads and inspects a verified candidate but does not change installed files. Development builds such as `0.2.0-dev` cannot update themselves into stable builds; start from a stable release executable.

Ownership records and recovery backups live in `${XDG_DATA_HOME:-~/.local/share}/florian`. Modified managed files block updates. Uninstall preserves modified files, unrelated files and project documents; it retains ownership of preserved modifications so doctor can report them. Backups are not automatically deleted. Keep state until you have inspected any interrupted operation and preserved files.

If a lifecycle operation is interrupted, the next mutating invocation attempts to restore the previous state before continuing. Doctor reports pending recovery without modifying files. Recovery stops if files have unexpected edits or permissions prevent restoration; retain the journal/backups and resolve the reported conflict before retrying. Empty skill directories may be cleaned up, but directories with user contents remain.

## Use the skills

| Codex prompt | Claude Code prompt | Purpose |
|---|---|---|
| `$florian-init` | `/florian-init` | Activate a project and interview its owner |
| `$spec` | `/spec` | Draft, revise or archive a feature |
| `$grill-me` | `/grill-me` | Challenge one decision at a time |
| `$land-the-plane` | `/land-the-plane` | Append milestones and next action |
| `$take-off` | `/take-off` | Resume from local evidence |

Open your project root to initialise it. The init skill adds a marked block to AGENTS.md and CLAUDE.md and creates missing documents in specs/. Existing V0.1 project records remain compatible. No project Git operations or background processes are introduced.

## Local development

Go is needed only to build and test. The CLI has no third-party Go dependencies.

```sh
go build -buildvcs=false -o /tmp/florian ./cmd/florian
/tmp/florian help
go test ./...
go vet ./...
```

A local build has no default update repository. Release builds embed their repository and version. To cross-compile all four platforms with release metadata, run `sh scripts/build.sh 0.2.0 OWNER/REPOSITORY`; output and checksums go into `dist/`. This only builds files; it does not publish anything.

`florian dev codex` and `florian dev claude` currently return an explanatory error and change nothing. Reliable isolation from stable skills and authentication reuse remain [open issues](specs/STATUS.md#open-issues). Do not rely on environment overrides, symlinks or same-name precedence as isolation.

## Handover exercise

1. In a fresh temporary directory start Codex. Enter `$florian-init I want a personal bookmark manager. Help me define the first feature. No implementation yet.`
2. During discovery try `$grill-me I want Kafka for local bookmarks.` Explain that learning Kafka is a goal. The agent should record the reason and avoid repeating the challenge.
3. Say “I agree to the proposed assumption, but defer implementation.” Run `$land-the-plane` twice. Check that the second run adds no duplicate entry and no application code exists.
4. Open Claude Code in that same directory. Run `/take-off`. Expect the agreed assumption, the pending approval and one next step, without edits.
5. After explicit implementation approval, check the agent verifies the agreed outcomes. Land in Claude Code and resume in Codex.

## CI and releases

GitHub Actions runs Go formatting, vet and race tests on Linux/macOS, cross-compilation, legacy installer checks, ShellCheck, skill metadata and local Markdown link checks. All automated filesystem tests use temporary installations. Tests never use your actual global skill installation. Some tests start a loopback HTTP release fixture.

Pushing a stable `vMAJOR.MINOR.PATCH` tag triggers release tests and builds. The release job creates a draft, uploads all four executables and checksums, then publishes it. Repository write permissions are confined to that job. No release has been published as part of the V0.2 implementation. Required checks and tag protections are configured separately in GitHub settings.

Markdown guides the agent; it does not enforce approval boundaries or serialize concurrent document edits. The [core acceptance scenarios](specs/001-core-workflow/SPEC.md#acceptance-scenarios) need behavioral testing with a model. Use one writer per project at a time and keep both harnesses on the same local files.
