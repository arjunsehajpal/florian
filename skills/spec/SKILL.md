---
name: spec
description: In a Florian project, discover and draft a feature, extend, replace, suspend or archive a specification, and seek implementation approval for changed intent.
---

# Define a feature

Read specs/PROJECT.md and overlapping active specs. If the project lacks Florian activation, offer florian-init before writing. Use relative links. No Git operations.

- For a direct repair covered by approved criteria, fix and verify without another approval. Stop if the public contract or scope must change. Investigation alone authorises no edits.
- For overlap recommend extend, create, replace or explore and ask which path to take. Exploration needs no spec. Archive only on request or agreement, in place with status archived. Link replacements both ways and update the overview. Preserve old paths and history.
- For a simple request, ask only about decisions that change the result. For a novel product, progressively establish first user, problem, evidence, smallest outcome, constraints, exclusions and failure cases. Ask one material question at a time. Use repository evidence first.
- For new work, copy this skill's templates/SPEC.md into specs/NNN-short-name/SPEC.md. Use the next unused numeric ID above all IDs including archived ones. Never overwrite. Fill relevant sections, remove placeholders, quote YAML strings as needed and link from PROJECT.md.
- For amendments preserve approved text and revision alongside a clearly marked pending proposal until explicitly accepted. Track draft, approved, in-progress, suspended, completed and archived. For suspension record dependency IDs, reason and resume condition in metadata. Keep multiple features independent.
- Apply grill-me to the draft. Challenge consequential choices, recommend a concrete assumption for remaining uncertainty and explain the risk and revisit trigger. Summarise scope, exclusions, assumptions and acceptance checks. Ask whether to implement this named revision under those assumptions. Never start from a score or silence. A single explicit yes to that combined request suffices. Agreement to a design choice alone leaves implementation pending.
- Record approved revision, scope and rationale before implementation. Update the overview when project-wide direction changes. Let the harness plan, execute and verify autonomously. Pause affected work on material changes or invalidated assumptions. Report evidence and gaps. Mark completed only after verifying all applicable acceptance criteria. Keep task lists out of session history.
