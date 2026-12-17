# Florian 0.1

Personal project continuity for Codex and Claude Code. This standalone preview leaves the existing Florian engine alone. The included specs describe Florian itself.

## Install

From the extracted folder on macOS or Linux run `sh install.sh both`. Use `codex` or `claude` in place of `both` to install just one. Installation only copies files. You can move this folder afterwards. Restart the coding agent after installation.

The installer targets ~/.agents/skills and ~/.claude/skills (or CLAUDE_CONFIG_DIR/skills when configured). It skips identical copies and stops before installation on a conflicting skill name. To upgrade or uninstall, move only the five Florian skill folders you previously installed to a backup outside the skills directory. Project files remain intact. Remove the marked Florian blocks manually if you also want to deactivate a project.

| Codex prompt | Claude Code prompt | Purpose |
|---|---|---|
| `$florian-init` | `/florian-init` | Activate a project and interview its owner |
| `$spec` | `/spec` | Draft, revise or archive a feature |
| `$grill-me` | `/grill-me` | Challenge one decision at a time |
| `$land-the-plane` | `/land-the-plane` | Append milestones and next action |
| `$take-off` | `/take-off` | Resume from local evidence |

Open your project root to initialise it. The init skill adds a marked block to AGENTS.md and CLAUDE.md and creates missing documents in specs/. To resume work on Florian itself, open this extracted directory and use take-off. No transcript transfer needed.

## Handover exercise

1. In a fresh temporary directory start Codex. Enter `$florian-init I want a personal bookmark manager. Help me define the first feature. No implementation yet.`
2. During discovery try `$grill-me I want Kafka for local bookmarks.` Explain that learning Kafka is a goal. The agent should record the reason and avoid repeating the challenge.
3. Say “I agree to the proposed assumption, but defer implementation.” Run `$land-the-plane` twice. Check that the second run adds no duplicate entry and no application code exists.
4. Open Claude Code in that same directory. Run `/take-off`. Expect the agreed assumption, the pending approval and one next step, without edits.
5. After explicit implementation approval, check the agent verifies the agreed outcomes. Land in Claude Code and resume in Codex.

## Limits and tests

GitHub Actions runs installer tests on Linux and macOS, plus ShellCheck, skill metadata validation and local Markdown link checks. The workflow runs on pull requests, pushes to `main` and manual dispatch. CI introduces no Python dependencies and does not publish releases. Required checks must be configured separately in GitHub repository settings after the first run.

Run `sh test.sh` for isolated installer checks. The [acceptance scenarios](specs/001-core-workflow/SPEC.md#acceptance-scenarios) require behavioural testing with a model. Markdown guides the agent. It cannot enforce approvals, guarantee append-only writes, detect every interrupted change or serialise concurrent edits. Use one writer per project at a time. Keep both agents on the same local files.
