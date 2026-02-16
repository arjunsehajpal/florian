# Florian MVP Implementation Contract (v0)

## 1. Purpose
This document is the implementation contract for the Florian MVP. It converts product intent into an executable technical specification for a backend-first build.

Authoritative precedence for implementation:
1. `spec.md` (this document)
2. `mvp.md`
3. `florian.md`
4. `Florian-Prd-V1.pdf`

If another document conflicts with this spec, this spec wins.

## 2. Locked Decisions

### 2.1 Architecture Order (Backend-First)
Implementation order:
1. LangGraph state machine (source of truth)
2. Sandbox runtime (Docker + Git worktree)
3. FastAPI transport layer (REST + WebSocket)
4. React UI (state renderer)

### 2.2 Agent Runtime
- Orchestration framework: LangGraph
- Providers enabled in MVP: OpenAI, Anthropic
- Provider selection is per task (or global default)
- Main orchestrator agent has tool access
- Sandbox execution environment has no agent tool access

### 2.3 Sandbox Isolation
- Ephemeral branch per task: `feature/task-{short_id}`
- Worktree path: `.florian/worktrees/{task_id}/`
- Docker container mounts only that worktree path
- Container must not mount parent directories
- Default network mode: disabled

### 2.4 Merge Strategy
- Merge method: squash-and-merge into `main`
- Final commit format: `feat: {intent} (Florian Task #{id})`

### 2.5 Policy Defaults
Required:
- tests pass
- `spec.json` attached
- `plan.json` attached

Optional:
- lint pass

## 3. System Boundaries

### 3.1 In Scope (MVP)
- Single-user, local-first execution
- Task lifecycle: `Specify -> Plan -> Implement -> Review -> Commit`
- Two modes:
  - Serendipity (autonomous until blocked)
  - Engineer (human gating)
- SQLite persistence
- Live logs over WebSocket
- Monaco-based plan editor and diff review UI

### 3.2 Out of Scope (MVP)
- Team collaboration
- Cloud execution plane
- RBAC
- Full CI integration
- Multi-repo orchestration

## 4. Domain Model

### 4.1 Entities
- `Task`: one user intent and full lifecycle state
- `TaskArtifact`: generated files (`spec.json`, `plan.json`, metadata)
- `TaskRun`: execution attempt in implementation phase
- `TaskEvent`: durable event trail for state transitions
- `PolicyResult`: pre-commit policy evaluation output

### 4.2 Task Modes
- `SERENDIPITY`
- `ENGINEER`

### 4.3 Task Phases
- `SPECIFY`
- `PLAN`
- `IMPLEMENT`
- `REVIEW`
- `COMMIT`
- `DONE`
- `FAILED`
- `CANCELLED`

## 5. State Machine Contract (LangGraph)

### 5.1 High-Level Flow
1. `SPECIFY_NODE`
2. `PLAN_NODE`
3. `IMPLEMENT_LOOP_NODE`
4. `REVIEW_NODE` (always in ENGINEER, conditional in SERENDIPITY)
5. `COMMIT_NODE`
6. terminal (`DONE`/`FAILED`)

### 5.2 Transition Rules
- `SPECIFY -> PLAN` on successful spec generation
- `PLAN -> IMPLEMENT`:
  - Serendipity: automatic
  - Engineer: requires `plan_approved=true`
- `IMPLEMENT -> REVIEW`:
  - Engineer: always
  - Serendipity: only if policy requires manual review
- `IMPLEMENT -> COMMIT`:
  - Serendipity only, when tests + required policies pass and no review requirement
- `REVIEW -> IMPLEMENT` if user requests changes
- `REVIEW -> COMMIT` if approved
- `COMMIT -> DONE` if squash merge succeeds

### 5.3 Retry and Escalation
- Implementation retry counter default: `max_retries=3`
- Retry increments only on failed test/policy-execution attempts
- On exceeding max retries in Serendipity:
  - mode changes to `ENGINEER`
  - phase set to `PLAN` if plan mutation required, else `REVIEW`
  - emit event `TASK_ESCALATED_TO_ENGINEER`

### 5.4 Pause/Resume Semantics
Pause reasons:
- waiting for plan approval
- waiting for diff approval
- waiting for human fix request response
- waiting for missing credentials/provider config

Resume API must be explicit (`POST /tasks/{id}/resume`) with action payload.

## 6. API Contract (FastAPI)

Base URL: `/api/v1`

### 6.1 Health
- `GET /health`
  - response: `{ "status": "ok" }`

### 6.2 Tasks
- `POST /tasks`
  - creates task from natural language intent
  - request:
```json
{
  "intent": "Add endpoint to export CSV report",
  "mode": "SERENDIPITY",
  "provider": "openai",
  "model": "gpt-5",
  "require_review": false
}
```
  - response:
```json
{
  "task_id": "TASK-0001",
  "short_id": "0001",
  "phase": "SPECIFY",
  "status": "RUNNING"
}
```

- `GET /tasks`
  - list tasks with phase/status summary

- `GET /tasks/{task_id}`
  - full details including plan/spec snapshots

- `GET /tasks/{task_id}/artifacts`
  - returns artifact metadata and file references

- `PATCH /tasks/{task_id}/plan`
  - updates editable `plan.json`
  - available only in ENGINEER mode or paused state

- `POST /tasks/{task_id}/approve-plan`
  - sets plan approval and resumes graph

- `POST /tasks/{task_id}/review`
  - request:
```json
{
  "action": "approve"
}
```
or
```json
{
  "action": "request_changes",
  "feedback": "Split service and repository responsibilities"
}
```

- `POST /tasks/{task_id}/resume`
  - generic resume for paused nodes

- `POST /tasks/{task_id}/cancel`
  - transitions to `CANCELLED`

### 6.3 Policies
- `GET /tasks/{task_id}/policies`
  - returns latest policy evaluation results

### 6.4 Logs
- `GET /tasks/{task_id}/logs`
  - paginated historical log lines

## 7. WebSocket Contract

Endpoint: `/api/v1/ws/tasks/{task_id}`

### 7.1 Event Envelope
```json
{
  "type": "TASK_PHASE_CHANGED",
  "task_id": "TASK-0001",
  "timestamp": "2026-02-16T08:00:00Z",
  "payload": {}
}
```

### 7.2 Event Types
- `TASK_CREATED`
- `TASK_PHASE_CHANGED`
- `TASK_STATUS_CHANGED`
- `TASK_LOG_LINE`
- `TASK_RETRY_INCREMENTED`
- `TASK_ESCALATED_TO_ENGINEER`
- `TASK_POLICY_EVALUATED`
- `TASK_REVIEW_REQUIRED`
- `TASK_COMPLETED`
- `TASK_FAILED`

### 7.3 Ordering
- Event order is guaranteed per task by sequence number in payload (`seq`).
- Clients must reconcile by sequence and ignore duplicates.

## 8. Persistence Contract (SQLite)

### 8.1 Tables

#### `tasks`
- `id` TEXT PK (e.g., `TASK-0001`)
- `short_id` TEXT UNIQUE
- `intent` TEXT NOT NULL
- `mode` TEXT NOT NULL
- `phase` TEXT NOT NULL
- `status` TEXT NOT NULL
- `provider` TEXT NOT NULL
- `model` TEXT NOT NULL
- `branch_name` TEXT
- `worktree_path` TEXT
- `retry_count` INTEGER DEFAULT 0
- `max_retries` INTEGER DEFAULT 3
- `created_at` TEXT NOT NULL
- `updated_at` TEXT NOT NULL

#### `task_artifacts`
- `id` INTEGER PK AUTOINCREMENT
- `task_id` TEXT FK -> tasks.id
- `kind` TEXT NOT NULL (`spec_json`, `plan_json`, `diff_patch`, `policy_report`)
- `path` TEXT NOT NULL
- `version` INTEGER NOT NULL
- `created_at` TEXT NOT NULL

#### `task_events`
- `id` INTEGER PK AUTOINCREMENT
- `task_id` TEXT FK -> tasks.id
- `seq` INTEGER NOT NULL
- `type` TEXT NOT NULL
- `payload_json` TEXT NOT NULL
- `created_at` TEXT NOT NULL

#### `task_runs`
- `id` INTEGER PK AUTOINCREMENT
- `task_id` TEXT FK -> tasks.id
- `attempt` INTEGER NOT NULL
- `command` TEXT NOT NULL
- `exit_code` INTEGER
- `started_at` TEXT
- `finished_at` TEXT

#### `policy_results`
- `id` INTEGER PK AUTOINCREMENT
- `task_id` TEXT FK -> tasks.id
- `attempt` INTEGER NOT NULL
- `tests_passed` INTEGER NOT NULL
- `spec_attached` INTEGER NOT NULL
- `plan_attached` INTEGER NOT NULL
- `lint_passed` INTEGER
- `blocked` INTEGER NOT NULL
- `report_json` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 8.2 ID Generation
- task IDs: `TASK-{4-digit}` (zero-padded)
- short IDs: matching numeric section, e.g. `0001`

## 9. Sandbox Execution Contract

### 9.1 Worktree Lifecycle
For each task:
1. create branch `feature/task-{short_id}` from `main`
2. create worktree at `.florian/worktrees/{task_id}/`
3. execute all generated code changes inside this worktree only
4. remove worktree on completion/cancel/fail (configurable retain-on-failure)

### 9.2 Docker Lifecycle
- one container per task attempt
- mount read-write:
  - host: `.florian/worktrees/{task_id}`
  - container: `/workspace`
- working directory: `/workspace`
- network: disabled by default
- no privileged mode
- configurable CPU/memory/timeouts

### 9.3 Shell Command Policy
Allowed command categories (MVP default):
- dependency install
- tests
- lint
- formatting
- build

Disallowed by default:
- docker-in-docker
- host-level package manager commands
- commands that attempt to traverse outside mount

## 10. Git Integration Contract

### 10.1 Commit Strategy
- Agent may create iterative commits in feature branch (optional)
- final merge to `main` is always squash
- final commit message:
  - `feat: {intent} (Florian Task #{id})`

### 10.2 Merge Preconditions
Required before squash:
- task is in `COMMIT`
- latest policy result `blocked=false`
- required artifacts attached (`spec.json`, `plan.json`)

### 10.3 Conflict Handling
If merge conflict occurs:
- task transitions to `REVIEW`
- mode forced to `ENGINEER`
- event: `TASK_MERGE_CONFLICT`

## 11. Policy Engine Contract

### 11.1 Rule Definition (MVP)
`florian/policies/rules.py` must expose deterministic evaluators:
- `rule_tests_passed`
- `rule_spec_attached`
- `rule_plan_attached`
- `rule_lint_passed` (optional)

### 11.2 Evaluation Output
```json
{
  "blocked": false,
  "checks": [
    {"name": "tests_passed", "required": true, "result": true},
    {"name": "spec_attached", "required": true, "result": true},
    {"name": "plan_attached", "required": true, "result": true},
    {"name": "lint_passed", "required": false, "result": null}
  ]
}
```

## 12. Context Layer (Librarian)

### 12.1 File
- context memory file: `agents.md` (project root)

### 12.2 Update Trigger
Librarian runs deterministically:
- after each phase completion
- after user plan edit
- before policy evaluation

### 12.3 Content Sections
- repo file tree snapshot
- key module signatures
- active task constraints
- recent task outcomes

## 13. Provider Abstraction Contract

### 13.1 Interface
`florian/agents/providers/base.py`
- `generate_spec(intent, context) -> spec_json`
- `generate_plan(spec_json, context) -> plan_json`
- `implement(plan_item, context, tools) -> implementation_result`
- `summarize_diff(diff_text) -> review_summary`

### 13.2 Factory
`florian/agents/providers/factory.py`
- resolves provider by task config (`openai`, `anthropic`)
- raises typed error for missing credentials

## 14. Configuration Contract

Environment variables (MVP):
- `FLORIAN_DB_PATH` (default: `.florian/tasks/florian.db`)
- `FLORIAN_DEFAULT_PROVIDER` (`openai`)
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `FLORIAN_DOCKER_IMAGE` (default: `python:3.12-slim`)
- `FLORIAN_CONTAINER_NETWORK` (`none` default)
- `FLORIAN_MAX_RETRIES` (default `3`)

## 15. CLI Contract

Command surface (MVP):
- `florian start` -> launch FastAPI server + open browser
- `florian doctor` -> validate Docker, Git, provider credentials
- `florian config show` -> print resolved runtime config

## 16. UI Contract (Renderer-Only MVP)

UI is not source-of-truth. It renders backend state and emits approval actions.

Mandatory screens:
- Mission Control (task cards and current phase)
- Plan Editor (Monaco JSON)
- Review Diff (Monaco diff)
- Live Logs panel (WebSocket stream)

## 17. Directory Structure

```text
.
├── .florian/
│   ├── logs/
│   ├── tasks/
│   └── worktrees/
├── docs/
│   └── adr/
├── florian/
│   ├── api/
│   │   └── routes/
│   ├── agents/
│   │   └── providers/
│   ├── context/
│   ├── db/
│   │   └── migrations/
│   ├── orchestrator/
│   │   └── nodes/
│   ├── policies/
│   ├── sandbox/
│   ├── schemas/
│   └── services/
├── ui/
│   └── src/
├── mvp.md
├── florian.md
├── spec.md
└── Florian-Prd-V1.pdf
```

## 18. Milestone Plan (Execution-Ready)

### Milestone 1: Core Backend Skeleton
- config loader
- SQLite initialization
- task creation API
- LangGraph scaffold with stub nodes

### Milestone 2: Sandbox + Implement Loop
- worktree manager
- Docker command runner
- retry accounting + escalation
- log streaming pipe

### Milestone 3: Policy + Commit
- policy engine
- squash merge executor
- artifact persistence

### Milestone 4: UI Binding
- task list + phase rendering
- plan edit + approve
- diff review + approve/reject

## 19. Acceptance Criteria (Go/No-Go)

MVP is acceptable when all are true:
1. A new task can run end-to-end from intent to commit in Serendipity mode.
2. Failing implementation retries escalates to Engineer mode after max retries.
3. Engineer mode requires explicit approvals at plan and review gates.
4. Sandbox cannot write outside `.florian/worktrees/{task_id}`.
5. Final merge to `main` is squash with required commit message format.
6. `spec.json` and `plan.json` are persisted and attached to the task.
7. UI reflects backend state transitions in real-time.

## 20. Open Decisions (Non-Blocking)
- Exact default model names per provider
- Whether to retain failed task worktrees by default
- Optional lint rule profile per language stack

