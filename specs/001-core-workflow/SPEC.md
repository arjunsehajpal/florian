---
id: "001"
title: Core workflow
status: in-progress
approved_revision: 3
depends_on: []
---

# Core workflow

**Approved revision 3 · 16 December 2026**

## Problem

A coding agent can implement a premature decision and a later agent can repeat that mistake after losing the conversation. Florian should surface consequential uncertainty early and retain enough reasoning for the next session.

## User journey

1. **/init** activates Florian locally. On an empty project, invite the initial idea. In an existing project, inspect relevant documentation, code and tests first. Separate observed behaviour from inferred intent. Preserve existing instructions and files on repeated setup.
2. **/spec** finds overlapping features. Recommend extending, creating, replacing and archiving, or exploring without a spec. Ask before choosing between plausible alternatives. A simple request needs only questions that change the solution. For an uncertain new product, establish the user, problem, smallest useful outcome, constraints and exclusions first.
3. **/grill-me** challenges the draft or a standalone idea. Ask one consequential question at a time, explain the trade-off and recommend a choice. Challenge explicit technical choices too. Record the user's rationale and avoid reopening decisions without new evidence.
4. **Approval** is required for new or materially changed intent. A direct request to restore already approved behaviour authorises the fix and verification without another approval. A request to investigate alone does not authorise edits. For new or changed scope, follow this process. Summarise scope, exclusions, acceptance criteria, assumptions and remaining risks. Ask explicitly whether to implement this revision. Discussion, silence and readiness scores never constitute approval.
5. **Execution** belongs to the harness. Proceed autonomously within approved scope. Pause for blockers or material changes to behaviour, scope, architecture or acceptance criteria. Show the proposed revision and obtain fresh approval before acting on it. Record verification evidence and gaps. Mark complete only when acceptance criteria have been verified.
6. **/land-the-plane** captures significant decisions, progress, verification gaps and the next action in a short linked entry in [STATUS.md](../STATUS.md). Include brainstorming outcomes even when no code changed. Preserve proposals as open questions. Omit routine tasks, transcripts and repeated entries when nothing changed.
7. **/take-off** reads the [overview](../PROJECT.md), recent handovers and relevant feature metadata. Follow dependencies selectively. Check relevant files for discrepancies. Report focus, suspended work, unresolved decisions and the recommended next step. Resume discussion when approval is pending. Never assume a missed handover can be fully reconstructed.

The command names describe user intent. Harness-specific invocation details remain open for implementation.

## Readiness and stopping

Use 90% as a rough cue to stop discovery. Review the problem, scope, requirements, design, failure modes and acceptance tests. When a consequential decision remains open, recommend one concrete assumption. Explain why, what depends on it, the risk if it proves wrong and when to revisit it.

Ask once for permission to implement the named scope under that assumption. A clear yes to this combined request authorises both. Record the approved assumption, scope and review trigger in the spec before proceeding. If the user only endorses the assumption, keep implementation pending. If they decline or defer, leave the issue open. If evidence later contradicts the assumption, pause affected work and revisit the decision.

## Records and lifecycle

- A feature spec contains the problem, objectives, non-goals, requirements, design, decisions, acceptance criteria and open questions as applicable.
- Track draft, approved, in-progress, suspended, completed and archived states. Record which revision was explicitly approved. Preserve the previous approved scope while a material amendment is under discussion.
- Multiple features may be active. A suspended feature records its dependency IDs, pause reason and resume condition. If several next actions are plausible, recommend one and ask which to pursue.
- Proposed default — archive in place using metadata so old links remain valid. Exclude archived specs from normal loading. Link replacements in both directions.
- Keep project-wide decisions in the overview and feature detail here. Append corrections to the session history. Never rewrite prior entries.
- Cross-harness continuity requires access to the same files. Florian performs no Git operations or remote synchronisation.

## Acceptance scenarios

| Scenario | Expected result |
|---|---|
| Initialise twice in an existing repository | Existing instructions, specs and history survive. Inferred goals are labelled. |
| Compare a simple URL shortener with a new trust platform | Only the latter receives a full product interview unless new uncertainty emerges. |
| Request Kafka as a learning objective | The agent challenges the cost once and retains the reason after clarification. |
| A material question remains after discovery | Recommend an assumption and ask for scoped approval before implementation. |
| The user approves implementing the named scope under that assumption | Record the decision and proceed without another approval prompt. |
| The user accepts the assumption but defers implementation | Preserve the decision across handover and leave implementation pending. |
| Approve a spec, then propose a different public contract | The agent waits for approval of the amendment before changing the contract. |
| Land a design discussion twice without changes | One concise entry records the decision, open question and next step. |
| Suspend A for B, then work on C for several sessions | A fresh agent still finds A and its resume condition without reading every past entry. |
| Archive a replaced spec | Historical links resolve and normal discovery points to the replacement. |
| Switch harnesses before a commit | The new agent recovers the next action from the same files without invoking Git. |
| Interrupt implementation before landing | The agent flags observed inconsistencies and distinguishes unverified work from completed work. |
| Fix pagination that skips records despite an approved requirement to show every record once | Repair and verify the existing behaviour without a new spec or approval prompt. |
| A proposed pagination fix requires changing the public API contract | Pause before changing the contract. Explain the impact and request explicit approval of the amendment. |
