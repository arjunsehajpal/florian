---
name: florian-init
description: Set up Florian when explicitly requested for a new or existing project. Preserve local instructions and onboard from the user's idea or current code.
---

# Start a project

Work at the intended project root. If ambiguous, ask. Never initialise unrelated folders. Use the Markdown templates in this skill's templates directory. No Git commands.

1. Read existing instructions and specs. For an existing project inspect relevant documentation, entry points and tests. Separate observed behaviour, inferred intent and proposed direction. Ask about material contradictions instead of guessing.
2. Create only missing specs/PROJECT.md and specs/STATUS.md. Fill the overview concisely. Preserve existing content. If an existing file has a conflicting purpose or a target points outside the project, stop and ask before writing there.
3. Append the exact templates/ACTIVATION.md block once to AGENTS.md and CLAUDE.md, creating missing files. Preserve all other bytes. Skip an existing block. Flag incomplete markers. Repeated setup alone must leave files unchanged.
4. Carry the original idea into the spec skill immediately. With no idea, ask what outcome the developer wants first. For onboarding alone, summarise the project and offer the next step. Never turn inferred intent into approval.
