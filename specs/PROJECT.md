# Florian

Florian helps a solo developer clarify an idea, challenge decisions and resume work across coding agents. The first test is whether a conversation in Codex can continue in Claude Code using only the same project files, even before the first commit.

## Direction

The existing Florian repository describes a backend for task orchestration. This proposal moves the workflow into skills and local Markdown. The existing engine remains untouched. Its migration or removal requires a separate decision.

## How it works

- Install skills globally and activate Florian per project. Start with Codex and Claude Code. Keep shared instructions independent of provider syntax.
- Let the harness plan, code and test. Florian asks consequential questions, records decisions and preserves handovers. Retire guidance when the harness reliably handles it.
- Keep project-wide intent and architecture here. Update this overview when an approved decision affects multiple features. Label intended architecture separately from observed implementation.
- Keep requirements, rationale, acceptance criteria and dependencies in each feature spec. Keep a short, append-only [session history](STATUS.md) at the root of this directory.
- Use the filesystem directly. No Git operations, task database, background service or automatic cross-project memory. Personal preferences require explicit confirmation if introduced later.

## Feature index

- [001 · Core workflow](001-core-workflow/SPEC.md) covers onboarding, discovery, challenge, approval and handover.
- [002 · Repository CI](002-ci/SPEC.md) covers installer, shell and local documentation checks on GitHub Actions.

## Success

A fresh agent can identify the current intent, approved scope, unresolved decisions, suspended work and next action without requiring a chat transcript. The developer can still use the documents after removing Florian.

## V0.1 implementation

Five Markdown skills and shared templates ship with a POSIX shell installer. Installation copies the required templates into each consuming skill. No process runs between sessions. No Python, database or network access is required by Florian. The chosen harness still needs its usual setup.

Keep the Markdown format stable. Consider a single Go or Rust executable only when repeated failures justify deterministic operations such as concurrent appends or ID allocation. Compare cold start, installed size, peak memory and indexing time against the current workflow before choosing a language.
