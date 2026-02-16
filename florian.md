# Florian MVP Implementation Contract (v2)

## 1. Purpose
This document is the implementation contract for Florian MVP using a backend-first architecture with executor adapters (`Codex CLI`, `Claude Code`, `Amp/OpenCode`) and an append-only lifecycle.

## 2. Locked Architecture

### 2.1 System Topology
- `Kanban UI` <-> `API` (source of truth)
- `API` -> `Workflow Engine` (phase transitions, approvals, policies)
- `Workflow Engine` -> `Executor Supervisor`
- `Executor Supervisor` -> `Executor Adapters`
  - `codex`
  - `claude`
  - `amp`
- Adapters run subprocess CLIs in sandboxed worktrees.
- Integration is handled by Florian GitOps.
- PR creation remains manual by user after task reaches `ReadyForPR`.

### 2.2 Canonical Flow
`Specify -> Plan -> Task -> Implementation -> Verification -> Integration -> ReadyForPR`

### 2.3 Phase Intent
- `Specify`: user creates a job/feature card.
- `Plan`: agent asks clarifying questions and collects answers.
- `Task`: agent writes a concrete spec artifact from context.
- `Implementation`: agent implements from frozen spec.
- `Verification`: agent executes checks and self-fixes within retry budget.
- `Integration`: Florian commits in worktree branch and merges into target feature branch.
- `ReadyForPR`: user reviews integrated change and optionally raises PR.

### 2.4 Source of Truth
- API + SQLite is the source of truth.
- Database must reconstruct complete lifecycle without replaying executor processes.

## 3. Core Design Rules (Append-Only)

1. Never overwrite artifacts.
2. Every retry creates a new `task_run` row.
3. Plan edits reset `retry_count_current_phase` only.
4. Maintain `retry_count_total` without reset.
5. Diff is stored per attempt.
6. Logs are persisted on disk and referenced in DB.
7. Policy results are versioned per attempt.
8. Events are append-only.
9. Approvals are immutable records.

### 3.1 Artifact Format Rule
- Canonical task documents are Markdown.
- Spec artifact format: `spec.v{n}.md`
- Plan artifact format: `plan.v{n}.md`
- JSON is allowed only for machine metadata (events, policy reports, command payloads), not as canonical spec/plan content.

## 4. Scope

### 4.1 In Scope
- Single-user local-first orchestration
- Kanban phase progression
- Multi-executor CLI adapters
- Spec generation from user input + repo context
- Sandboxed implementation and checks
- Integration via squash merge to target branch
- Real-time events/logs

### 4.2 Out of Scope
- Team collaboration and RBAC
- Hosted cloud orchestrator
- Auto-PR creation
- Distributed workers

## 5. Modes

### 5.1 Serendipity Mode
- Auto progression through phases.
- Plan questions are still asked when needed.
- Task/spec approval is automatic after spec generation.
- Verification retries happen automatically.

### 5.2 Engineer Mode
- User must answer plan questions.
- User must explicitly approve spec in `Task` phase.
- Verification and Integration still automated once spec is approved.

## 6. State Machine Contract

### 6.1 Transition Rules
- `Specify -> Plan` when task card is created.
- `Plan -> Task` when required clarifications are complete.
- `Task -> Implementation`:
  - Serendipity: auto after spec is generated.
  - Engineer: requires `spec_approved=true`.
- `Implementation -> Verification` when code changes are produced.
- `Verification -> Implementation` on failed checks with retries remaining.
- `Verification -> Task` if repeated failure requires spec adjustment.
- `Verification -> Integration` when required checks pass.
- `Integration -> ReadyForPR` when squash merge to target branch succeeds.

### 6.2 Failure and Cancel
- Any executor crash can transition phase to `Failed` if unrecoverable.
- Any phase can transition to `Cancelled` via user action.
- Integration merge conflict transitions back to `Task` in Engineer mode.

### 6.3 Retry Accounting
- `retry_count_current_phase` resets only after new plan/spec version.
- `retry_count_total` never resets.

## 7. Executor Model

### 7.1 Subprocess Interface
Each adapter must run CLIs via subprocess:

```python
process = subprocess.Popen(
    cli_command,
    cwd=workspace_path,
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
)
```

Required behavior:
- stream stdout/stderr incrementally
- write logs to files
- emit run events while running
- enforce timeout and hard kill
- capture exit code and runtime metadata
- normalize adapter output to common schema

### 7.2 Normalized Adapter Result
- `status`: `success|failed|timeout|crashed|invalid_output`
- `exit_code`
- `summary`
- `generated_files[]`
- `diff_path`
- `check_results` (if available)
- `session_id` (if available)

### 7.3 Adapter Capability Flags
- `supports_json_output`
- `supports_resume_session`
- `supports_allowed_tools`
- `supports_non_interactive_mode`
- `supports_model_override`

### 7.4 Supervisor Loop
Supervisor includes:
- bounded attempts
- backoff/rate-limit handling
- progress detection (avoid stuck loops)
- explicit stop conditions

## 8. Context Contract

### 8.1 Mandatory Inputs per Run
- latest user intent
- latest plan/clarifications
- current spec artifact
- `agents.md`
- `project.md`
- previous run summary

### 8.2 Task-Phase Spec Generation
In `Task`, the agent must produce spec from:
- user Q/A from `Plan`
- `agents.md`
- `project.md`

Spec is versioned and immutable.
Canonical spec output is Markdown.

### 8.3 Context Snapshotting
Every run references immutable context snapshot metadata:
- `context_snapshot_id`
- hashes of spec/plan/context files
- timestamp

## 9. API Contract (FastAPI)

Base path: `/api/v1`

### 9.1 Runtime Endpoints
- `GET /health`
- `GET /executors` (availability, versions, capabilities)
- `GET /doctor` (dependency and sandbox diagnostics)

### 9.2 Task Endpoints
- `POST /tasks` (create card in Specify)
- `GET /tasks`
- `GET /tasks/{task_id}`
- `GET /tasks/{task_id}/timeline`
- `POST /tasks/{task_id}/cancel`

### 9.3 Plan/Clarification Endpoints
- `GET /tasks/{task_id}/questions`
- `POST /tasks/{task_id}/answers`
- `POST /tasks/{task_id}/plan/complete`

### 9.4 Task/Spec Endpoints
- `GET /tasks/{task_id}/spec/versions`
- `GET /tasks/{task_id}/spec/{version}`
- `POST /tasks/{task_id}/spec/approve` (Engineer mode gate)

### 9.5 Runs and Logs
- `GET /tasks/{task_id}/runs`
- `GET /tasks/{task_id}/runs/{run_id}`
- `GET /tasks/{task_id}/runs/{run_id}/logs`
- `GET /tasks/{task_id}/runs/{run_id}/diff`

### 9.6 Integration/Output
- `GET /tasks/{task_id}/integration`
- `POST /tasks/{task_id}/ready-for-pr/ack` (optional user acknowledgment)

## 10. WebSocket Contract

Endpoint: `/api/v1/ws/tasks/{task_id}`

Envelope:
```json
{
  "type": "TASK_RUN_LOG",
  "task_id": "TASK-0001",
  "seq": 101,
  "timestamp": "2026-02-16T12:00:00Z",
  "payload": {}
}
```

Event types:
- `TASK_CREATED`
- `TASK_PHASE_CHANGED`
- `TASK_STATUS_CHANGED`
- `TASK_QUESTION_ASKED`
- `TASK_ANSWER_RECORDED`
- `TASK_SPEC_VERSION_CREATED`
- `TASK_SPEC_APPROVED`
- `TASK_RUN_STARTED`
- `TASK_RUN_LOG`
- `TASK_RUN_COMPLETED`
- `TASK_RETRY_INCREMENTED`
- `TASK_POLICY_RESULT_CREATED`
- `TASK_INTEGRATION_COMPLETED`
- `TASK_READY_FOR_PR`
- `TASK_FAILED`

Ordering:
- monotonic `seq` per task
- clients dedupe by `seq`

## 11. Persistence Contract (SQLite)

### 11.1 `tasks`
- `id` TEXT PK (`TASK-0001`)
- `short_id` TEXT UNIQUE
- `intent` TEXT NOT NULL
- `mode` TEXT NOT NULL (`SERENDIPITY|ENGINEER`)
- `phase` TEXT NOT NULL
- `status` TEXT NOT NULL
- `selected_executor` TEXT NOT NULL
- `selected_model` TEXT
- `target_branch` TEXT NOT NULL DEFAULT `main`
- `worktree_path` TEXT
- `retry_count_current_phase` INTEGER NOT NULL DEFAULT 0
- `retry_count_total` INTEGER NOT NULL DEFAULT 0
- `created_at` TEXT NOT NULL
- `updated_at` TEXT NOT NULL

### 11.2 `task_questions`
- `id` INTEGER PK
- `task_id` TEXT FK
- `question` TEXT NOT NULL
- `asked_by` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.3 `task_answers`
- `id` INTEGER PK
- `task_id` TEXT FK
- `question_id` INTEGER FK
- `answer` TEXT NOT NULL
- `answered_by` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.4 `task_specs`
- `id` INTEGER PK
- `task_id` TEXT FK
- `version` INTEGER NOT NULL
- `path` TEXT NOT NULL
- `hash` TEXT NOT NULL
- `created_by_executor` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.5 `task_spec_approvals`
- `id` INTEGER PK
- `task_id` TEXT FK
- `spec_version` INTEGER NOT NULL
- `actor` TEXT NOT NULL
- `approved` INTEGER NOT NULL
- `comment` TEXT
- `created_at` TEXT NOT NULL

### 11.6 `task_runs`
- `id` INTEGER PK
- `task_id` TEXT FK
- `phase` TEXT NOT NULL (`IMPLEMENTATION|VERIFICATION`)
- `attempt` INTEGER NOT NULL
- `executor` TEXT NOT NULL
- `executor_version` TEXT
- `provider` TEXT
- `model` TEXT
- `session_id` TEXT
- `command_json` TEXT NOT NULL
- `prompt_hash` TEXT
- `context_snapshot_id` INTEGER
- `status` TEXT NOT NULL
- `exit_code` INTEGER
- `started_at` TEXT NOT NULL
- `finished_at` TEXT

### 11.7 `task_run_diffs`
- `id` INTEGER PK
- `task_run_id` INTEGER FK
- `path` TEXT NOT NULL
- `hash` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.8 `task_policy_results`
- `id` INTEGER PK
- `task_id` TEXT FK
- `task_run_id` INTEGER FK
- `version` INTEGER NOT NULL
- `blocked` INTEGER NOT NULL
- `report_json` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.9 `task_integrations`
- `id` INTEGER PK
- `task_id` TEXT FK
- `task_run_id` INTEGER FK
- `task_branch` TEXT NOT NULL
- `target_branch` TEXT NOT NULL
- `squash_commit_sha` TEXT NOT NULL
- `message` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.10 `task_events`
- `id` INTEGER PK
- `task_id` TEXT FK
- `seq` INTEGER NOT NULL
- `type` TEXT NOT NULL
- `payload_json` TEXT NOT NULL
- `created_at` TEXT NOT NULL

### 11.11 `task_logs`
- `id` INTEGER PK
- `task_id` TEXT FK
- `task_run_id` INTEGER FK
- `stream` TEXT NOT NULL (`stdout|stderr|system`)
- `file_path` TEXT NOT NULL
- `created_at` TEXT NOT NULL

## 12. Artifacts and Filesystem Layout

Runtime base `.florian/`:
- `.florian/tasks/florian.db`
- `.florian/worktrees/{task_id}/`
- `.florian/artifacts/{task_id}/plan/v{n}.md`
- `.florian/artifacts/{task_id}/spec/v{n}.md`
- `.florian/artifacts/{task_id}/diff/run-{run_id}.patch`
- `.florian/logs/{task_id}/run-{run_id}.stdout.log`
- `.florian/logs/{task_id}/run-{run_id}.stderr.log`

No artifact file may be overwritten.

## 13. Sandbox-as-Tool Contract

### 13.1 Isolation
- branch: `feature/task-{short_id}`
- worktree: `.florian/worktrees/{task_id}/`
- executor cwd must be worktree path
- container/mount exposes only worktree path
- no writes outside mounted path

### 13.2 Defaults
- network disabled
- CPU/memory limits enabled
- per-run timeout enabled

### 13.3 Guardrails
Disallowed:
- privileged execution
- path traversal outside worktree
- nested docker operations

Allowed by policy:
- compile/test/lint/build/format/package install in worktree

## 14. Verification and Integration Rules

### 14.1 Verification
Required checks:
- compile/build (if applicable)
- tests pass
- spec artifact exists

Optional:
- lint pass

Failing verification creates another `task_run` attempt until retry budget exhausted.

### 14.2 Integration
When verification passes:
1. commit in task branch/worktree
2. squash merge into `target_branch`
3. persist integration metadata
4. emit `TASK_READY_FOR_PR`

Commit message format:
`feat: {intent} (Florian Task #{id})`

Required commit/task metadata:
- executor name/version
- provider/model (if available)
- prompt hash
- run id
- spec version

## 15. Dependency and Portability Contract

Sandbox isolation does not remove tooling drift risk. MVP must include:
- executor discovery (`which codex`, `which claude`, etc.)
- minimum version checks
- capability probing
- `doctor` endpoint and CLI command
- clear error when selected executor unavailable

## 16. Executor Prerequisites

### 16.1 Supported Executors
- `codex`
- `claude`
- `amp`

### 16.2 Required Runtime Checks
For each configured executor, Florian must validate:
- binary is discoverable in `PATH`
- executable version is readable and meets minimum supported version
- adapter capability profile is available
- non-interactive invocation path is supported for task runs

### 16.3 `doctor` Output Requirements
`GET /doctor` and `florian doctor` must report per executor:
- `installed`: `true|false`
- `path`: resolved binary path or `null`
- `version`: parsed version string or `unknown`
- `supported`: `true|false`
- `auth_ready`: `true|false|unknown` (best-effort check)
- `capabilities`: adapter capability flags
- `issues`: list of blocking and non-blocking problems

### 16.4 Executor-Specific Notes
- `codex`: must be installed and callable from shell; adapter validates non-interactive run mode.
- `claude`: must be installed and callable from shell; adapter validates non-interactive run mode.
- `amp`: optional for MVP; if missing, API must still function and surface executor as unavailable.

## 17. Configuration and Environment

### 17.1 Core Environment Variables
- `FLORIAN_RUNTIME_DIR` (default: `.florian`)
- `FLORIAN_DB_PATH` (default: `.florian/tasks/florian.db`)
- `FLORIAN_DEFAULT_EXECUTOR` (default: `codex`)
- `FLORIAN_TARGET_BRANCH` (default: `main`)
- `FLORIAN_MAX_RETRIES` (default: `3`)
- `FLORIAN_RUN_TIMEOUT_SECONDS` (default: `1800`)
- `FLORIAN_SANDBOX_NETWORK` (default: `none`)
- `FLORIAN_EXECUTOR_ALLOWLIST` (default: `codex,claude,amp`)

### 17.2 Optional Environment Variables
- `FLORIAN_LOG_LEVEL` (default: `INFO`)
- `FLORIAN_KEEP_FAILED_WORKTREES` (default: `false`)
- `FLORIAN_ARTIFACT_COMPRESSION` (default: `none`)

### 17.3 Executor Credential Environment
Florian does not define provider credentials directly for executor CLIs. Each executor manages its own authentication and tokens via its native setup.

Florian responsibilities:
- detect when executor auth is likely missing
- surface actionable diagnostics in `doctor`
- block task execution when selected executor is not auth-ready

### 17.4 `.env` Loading Behavior
- load `.env` from project root if present
- environment variables from shell take precedence over `.env`
- resolved config must be visible via `florian config show`

## 18. API-Owned Kanban Contract

Lanes rendered by UI from API phase:
- `Specify`
- `Plan`
- `Task`
- `Implementation`
- `Verification`
- `Integration`
- `ReadyForPR`

UI is renderer-only:
- no transition logic in UI
- UI sends user actions only (answer question, approve spec, cancel)

## 19. Directory Structure (MVP)

```text
.
├── .florian/
│   ├── artifacts/
│   ├── logs/
│   ├── tasks/
│   └── worktrees/
├── docs/
│   └── adr/
├── florian/
│   ├── api/
│   │   └── routes/
│   ├── context/
│   ├── db/
│   │   └── migrations/
│   ├── executors/
│   │   ├── adapters/
│   │   └── supervisor/
│   ├── gitops/
│   ├── policies/
│   ├── sandbox/
│   ├── schemas/
│   ├── services/
│   └── workflow/
├── ui/
│   └── src/
├── florian.md
├── mvp.md
└── spec.md
```

## 20. Implementation Plan

### Milestone 1: Append-Only Core
- SQLite schema + migrations
- task + phase engine
- event append service
- artifact version writer

### Milestone 2: Plan/Task Flow
- clarification Q/A APIs
- spec generation in Task phase
- spec approval gate (Engineer mode)

### Milestone 3: Executor + Verification
- adapter interface and implementations
- subprocess supervision
- verification checks and retry loop

### Milestone 4: Integration
- branch/worktree manager
- squash merge to target branch
- integration metadata persistence
- ReadyForPR transition

### Milestone 5: UI Binding
- kanban lane renderer
- plan Q/A interaction
- spec approval actions
- run logs and status

## 21. Acceptance Criteria

MVP is complete when:
1. Lifecycle is reconstructable from DB + artifact references alone.
2. No artifact is overwritten across retries/edits.
3. Every retry creates distinct run row + diff artifact.
4. Plan/spec edits reset only `retry_count_current_phase`.
5. Spec approval in Engineer mode is immutable and version-linked.
6. Verification gates Integration.
7. Integration writes squash metadata and transitions task to `ReadyForPR`.
8. API reports executor availability/capabilities.
9. UI reflects state transitions and live logs in real time.

## 22. Open Items (Non-Blocking)
- default model per executor
- strict command allowlist by language stack
- failed worktree retention policy
