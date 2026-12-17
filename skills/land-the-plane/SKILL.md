---
name: land-the-plane
description: On request, close a Florian session and append a brief handover of engineering or brainstorming milestones.
---

# Hand over

Use the activated project root. If missing, offer florian-init. No Git operations. Never perform implementation as part of landing.

1. Read the latest entries in specs/STATUS.md and the relevant feature decisions. Reconcile session outcomes with the files. Keep proposals distinct from approvals. Preserve approved scope. Record reasons, assumptions and revisit triggers in the feature. Update PROJECT.md only for project-wide changes or index maintenance.
2. Include design-only progress. For interrupted work record uncertainty. Report verification only when evidenced. For suspended work preserve dependency, reason and resume condition in feature metadata.
3. Recheck the tail before writing. If no meaningful delta since the last handover, skip the append. Otherwise append one dated heading with the next daily sequence and at most six concise bullets. Link relative to specs/ to the affected feature or PROJECT.md. Mention milestones, evidence or unverified work, blockers and a concrete next step. Omit secrets, transcripts, task lists and commit details.
4. Use append mode only. Never rewrite old entries, even for corrections. Check that prior bytes remain unchanged and links resolve. Report the next step and any write failure. If concurrent changes are detected, reconcile before retrying.
