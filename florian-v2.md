# Florian v2: Agentic-Agile Workbench

## 1. Direction

Florian v2 pivots from a backend-first task orchestration engine into an agentic-agile workbench for governed human-agent software delivery.

The product goal is to turn human intent into structured backlog stories, freeze those stories as executable contracts, run coding agents within explicit constraints, validate the result, preserve review evidence, and improve the process through retrospectives.

Florian should operationalize agentic-agile practice as software. The value is not only that it can run agents. The value is that it gives agents and humans a durable process layer: backlog, story contracts, file ownership, validation gates, review gates, integration history, and measurable improvement.

## 2. Product Positioning

Current framing:

> Florian is a backend-first workflow engine for append-only task orchestration.

v2 framing:

> Florian is an agentic-agile workbench for turning human intent into governed, spec-first agent delivery. It manages backlog stories, agent execution, verification gates, review evidence, and retrospectives across human-agent teams.

## 3. Methodology Alignment

Agentic-agile development is based on the idea that agents fail less from lack of model capability and more from lack of coordination, weak contracts, unclear acceptance criteria, and missing governance.

Florian v2 should formalize the following principles:

1. Start from backlog stories, not prompts.
2. Treat acceptance criteria as the execution contract.
3. Preserve the originating human prompt for traceability and retrospectives.
4. Make file ownership explicit before agent execution.
5. Group independent stories into delivery waves.
6. Put governance, validation, and review gates into the workflow from day one.
7. Keep agent instructions persistent in repository documentation.
8. Measure delivery quality and improve the human-agent process continuously.

## 4. Lifecycle Shift

The current Florian flow is:

```text
Specify -> Plan -> Task -> Implementation -> Verification -> Integration -> ReadyForPR
```

The v2 agentic-agile framing should be:

```text
Intake -> Story Grooming -> Contract Freeze -> Agent Execution -> Validation -> Review Gate -> Integration -> Retro
```

Mapping from v1 to v2:

| Current Phase | v2 Phase | Purpose |
| --- | --- | --- |
| Specify | Intake | Capture the originating prompt and initial intent. |
| Plan | Story Grooming | Clarify scope, dependencies, file ownership, and acceptance criteria. |
| Task | Contract Freeze | Produce an immutable agentic story contract. |
| Implementation | Agent Execution | Run the selected agent against the frozen contract. |
| Verification | Validation | Run tests, lint, policy checks, and contract validation. |
| Integration | Integration | Commit and merge validated work. |
| ReadyForPR | Review Gate | Present evidence for human review and PR readiness. |
| Missing | Retro | Measure delivery quality and update process guidance. |

The existing phases do not need to be discarded immediately. v2 can first add agentic-agile concepts around them, then rename the API/UI language later.

## 5. Core v2 Concepts

### 5.1 Epic

An epic is a larger capability that must be decomposed into agentic stories.

Required fields:

- title
- summary
- business or user motivation
- target branch
- status
- stories
- dependency graph
- wave plan

### 5.2 Agentic Story

An agentic story is the atomic work unit for a human-agent delivery process.

Each story must include:

- summary
- originating prompt
- context / motivation
- files to create or modify
- interfaces to implement
- invariants to preserve
- acceptance criteria
- negative constraints
- dependencies
- file ownership
- validation commands
- review checklist
- selected executor and model
- approval state

No agent execution should begin until the story contract is frozen.

### 5.3 Story Contract

The story contract replaces the generic v1 spec artifact.

The contract should be Markdown as the canonical human-readable artifact, with optional JSON metadata for machine indexing.

Recommended artifact path:

```text
.florian/artifacts/{story_id}/contract/v{n}.md
```

The contract is immutable once frozen. Any change creates a new version.

### 5.4 Wave

A wave is a batch of stories that can run in parallel.

Rules:

- stories in the same wave must not own overlapping files
- stories in the same wave must not have direct dependencies on each other
- dependent stories must run in later waves
- shared interfaces should be defined in an earlier wave before implementation stories depend on them
- each wave ends with a review gate

### 5.5 File Ownership

Every story declares the files or directories it owns.

Florian should detect and block risky parallelism:

- same file owned by two stories in one wave
- parent directory and child file ownership conflicts
- cross-cutting files modified without explicit approval
- generated code or migrations modified without validation commands

### 5.6 Review Gate

The review gate is a required checkpoint after validation and before integration or PR readiness.

Review evidence should include:

- story contract version
- diff
- changed files
- validation results
- policy results
- acceptance criteria checklist
- negative constraint checklist
- executor, model, and run metadata
- unresolved warnings
- human reviewer decision

### 5.7 Retrospective

A retrospective is a process improvement artifact created after a story, wave, or epic.

Retrospectives should answer:

- Did the story pass validation on the first attempt?
- Were acceptance criteria clear enough?
- Did the agent modify files outside ownership boundaries?
- Were there merge conflicts?
- Did the human need to intervene?
- Did the contract miss important constraints?
- What should change in `AGENTS.md`, `STYLE.md`, `PROCESS.md`, or future story templates?

## 6. Data Model Additions

v2 should add these concepts while preserving the append-only design.

### 6.1 `epics`

- `id`
- `title`
- `summary`
- `motivation`
- `status`
- `target_branch`
- `created_at`
- `updated_at`

### 6.2 `stories`

This can either replace `tasks` over time or extend the existing task model.

Additional fields:

- `epic_id`
- `originating_prompt`
- `summary`
- `contract_version`
- `wave_id`
- `review_status`
- `retro_status`

### 6.3 `story_contracts`

- `id`
- `story_id`
- `version`
- `path`
- `hash`
- `frozen`
- `created_by`
- `created_at`

### 6.4 `story_file_ownership`

- `id`
- `story_id`
- `path`
- `ownership_type` (`file|directory|glob`)
- `exclusive`
- `notes`
- `created_at`

### 6.5 `story_dependencies`

- `id`
- `story_id`
- `depends_on_story_id`
- `dependency_type`
- `created_at`

### 6.6 `waves`

- `id`
- `epic_id`
- `name`
- `sequence`
- `status`
- `created_at`
- `updated_at`

### 6.7 `review_gates`

- `id`
- `story_id`
- `contract_version`
- `status`
- `reviewer`
- `decision`
- `evidence_json`
- `created_at`
- `updated_at`

### 6.8 `retrospectives`

- `id`
- `scope_type` (`story|wave|epic`)
- `scope_id`
- `metrics_json`
- `findings_markdown_path`
- `created_at`

## 7. Story Contract Template

Canonical Markdown format:

```markdown
# Agentic Story: {title}

## Summary

{one sentence outcome}

## Originating Prompt

{original human request}

## Context / Motivation

{why this work matters}

## Scope

### Files to Create or Modify

- `path/to/file.ext` - intended change

### Interfaces to Implement

- {API, module, command, schema, or integration contract}

### Invariants to Preserve

- {existing behavior or architectural constraint}

## Acceptance Criteria

- [ ] {testable condition}

## Negative Constraints

- Does NOT modify {path or behavior}
- Does NOT introduce {dependency or capability}
- Does NOT change {contract}

## Dependencies

- Depends on {story id}
- Blocked by {story id or condition}

## File Ownership

| File or Path | Ownership | Notes |
| --- | --- | --- |
| `path/to/file.ext` | exclusive | |

## Validation

- Compile: `{command}`
- Test: `{command}`
- Lint: `{command}`
- Policy: `{policy name}`

## Review Checklist

- [ ] Acceptance criteria met
- [ ] Negative constraints respected
- [ ] Tests pass
- [ ] No unrelated changes
- [ ] Documentation updated if needed
- [ ] Review findings resolved or tracked
```

## 8. Runtime Behavior

### 8.1 Intake

Florian captures the originating prompt and creates a backlog story candidate.

The story is not executable yet.

### 8.2 Story Grooming

The agent or human clarifies:

- what outcome is expected
- which files are likely touched
- which interfaces are involved
- what must not change
- how success will be validated
- what dependencies exist

### 8.3 Contract Freeze

Florian writes a versioned story contract and freezes it.

Engineer mode requires explicit human approval.

Serendipity mode may auto-freeze only when minimum contract quality checks pass.

### 8.4 Agent Execution

The selected executor runs against the frozen contract, not a free-form prompt.

Mandatory run context:

- story contract
- project instructions
- style guide
- process guide
- previous run summary
- file ownership constraints

### 8.5 Validation

Validation checks:

- compile/build
- tests
- lint if configured
- policy engine
- ownership boundary check
- acceptance criteria evidence
- negative constraint evidence

### 8.6 Review Gate

Florian presents evidence and blocks integration until review is complete.

Review can result in:

- approved
- rejected with required fixes
- deferred with follow-up story
- needs contract revision

### 8.7 Integration

Integration remains GitOps-driven.

Commit metadata should include:

- story id
- epic id if present
- wave id if present
- contract version
- executor and model
- run id
- validation result id
- review gate id

### 8.8 Retro

After story or wave completion, Florian generates metrics and a retrospective artifact.

Retrospective outputs can update:

- `AGENTS.md`
- `STYLE.md`
- `PROCESS.md`
- story templates
- validation policies

## 9. Repository Documentation

Florian v2 should generate and maintain persistent agent context files:

- `AGENTS.md` - agent behavior, tool usage, project rules
- `PROJECT.md` - product purpose, architecture, repository map
- `STYLE.md` - code, docs, commit, and PR conventions
- `PROCESS.md` - agentic-agile workflow and governance rules
- `.github/copilot-instructions.md` - concise Copilot-specific subset
- `.github/ISSUE_TEMPLATE/agentic-story.md` - GitHub issue version of the story contract

Documentation update rules:

| Document | Update When |
| --- | --- |
| `README.md` | Product scope, setup, or usage changes |
| `AGENTS.md` | Agent instructions, tools, or constraints change |
| `PROJECT.md` | Architecture or repository structure changes |
| `STYLE.md` | Coding or documentation conventions change |
| `PROCESS.md` | Workflow, review, or governance process changes |
| Story template | Required story contract fields change |

## 10. UI Changes

The v1 UI is a renderer for task phase state.

The v2 UI should become an agentic delivery board with these views:

- Backlog
- Story Grooming
- Ready for Agent
- In Wave
- Validation
- Review Gate
- Integrated
- Retro Needed

Additional views:

- Epic decomposition
- Wave planning
- File ownership map
- Story contract editor
- Validation and review evidence
- Retrospective dashboard

## 11. Metrics

Florian v2 should measure:

- first-pass acceptance rate
- verification retry count
- escaped defects
- merge conflicts
- spec churn
- human intervention count
- time from intake to review-ready
- time from review-ready to integration
- stories blocked by unclear acceptance criteria
- stories blocked by file ownership conflicts
- stories requiring contract revision

These metrics should be computed from append-only events and persisted run records.

## 12. Implementation Priorities

### Phase 1: Reframe Without Rebuild

- Update README and product language.
- Add `AGENTS.md`, `PROJECT.md`, `STYLE.md`, and `PROCESS.md`.
- Replace generic generated specs with the agentic story contract template.
- Add originating prompt, negative constraints, acceptance criteria, and file ownership fields to task/story APIs.

### Phase 2: Backlog and Contract Model

- Add epics.
- Add stories as first-class objects or extend tasks.
- Add story contract versions.
- Add file ownership records.
- Add dependency records.
- Enforce no execution before contract freeze.

### Phase 3: Wave Planning

- Add waves.
- Add dependency graph validation.
- Add file ownership conflict detection.
- Add wave-level review gates.

### Phase 4: Review Gates and Evidence

- Add review gate records.
- Add evidence bundle generation.
- Add human review decisions.
- Block integration until review is approved or explicitly bypassed.

### Phase 5: Retrospectives and Continuous Improvement

- Add story, wave, and epic retrospectives.
- Compute delivery metrics.
- Generate process improvement recommendations.
- Track updates to agent instruction files.

## 13. Key Differentiator

The Microsoft agentic-agile template provides a strong documentation and GitHub issue pattern.

Florian v2 should go further by making that pattern executable:

- backlog stories become structured contracts
- file ownership becomes enforceable
- waves become schedulable
- validation becomes evidence
- review gates become required workflow state
- retrospectives become measurable process improvement

The pivot is not from one agent runner to another. The pivot is from agent execution to agentic-agile delivery governance.
