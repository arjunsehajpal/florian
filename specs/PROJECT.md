# Florian

Florian helps a solo developer clarify an idea, challenge decisions and resume work across coding agents. The first test is whether a conversation in Codex can continue in Claude Code using only the same project files, even before the first commit.

## Direction

The legacy backend was replaced with V0.1's skills, templates and shell installer following explicit migration approval. Markdown defines the workflow. V0.2's first Go CLI increment is approved for deterministic installation and lifecycle operations. Development isolation remains unresolved; the dev commands safely refuse to launch until it is verified.

## How it works

- Install skills globally and activate Florian per project. Start with Codex and Claude Code. Keep shared instructions independent of provider syntax.
- Let the harness plan, code and test. Florian asks consequential questions, records decisions and preserves handovers. Retire guidance when the harness reliably handles it.
- Keep project-wide intent and architecture here. Update this overview when an approved decision affects multiple features. Label intended architecture separately from observed implementation.
- Keep requirements, rationale, acceptance criteria and dependencies in each feature spec. Keep a short, append-only [session history](STATUS.md) at the root of this directory.
- Use the filesystem directly. No Git operations, task database, background service or automatic cross-project memory. Personal preferences require explicit confirmation if introduced later.

## Feature index

- [001 · Core workflow](001-core-workflow/SPEC.md) covers onboarding, discovery, challenge, approval and handover.
- [002 · Repository CI](002-ci/SPEC.md) covers installer, shell and local documentation checks on GitHub Actions.
- [003 · V0.2 CLI and lifecycle](003-cli-lifecycle/SPEC.md) records the approved first increment covering installation, updates, removal, diagnostics and releases, with development isolation deferred.

## Success

A fresh agent can identify the current intent, approved scope, unresolved decisions, suspended work and next action without requiring a chat transcript. The developer can still use the documents after removing Florian.

## V0.1 implementation

Five Markdown skills and shared templates ship with a POSIX shell installer. Installation copies the required templates into each consuming skill. No process runs between sessions. No Python, database or network access is required by Florian. The chosen harness still needs its usual setup.

Keep the Markdown format stable. V0.2 uses one Go executable with embedded skills/templates and no third-party Go dependencies. Deterministic lifecycle operations belong in the CLI; reasoning remains with the harness. The V0.1 shell installer remains available for legacy installation, but must not be used to modify a CLI-managed installation. Local benchmark evidence and remaining verification gaps belong in the feature record.
