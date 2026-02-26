# Florian

Florian is a backend-first workflow engine for append-only task orchestration.

## Prerequisites

### Required
- Python `3.12+`
- Git
- Docker Desktop (for containerized test/runtime)

### Coding Agent CLI Access
At least one supported executor should be installed and available in `PATH`:
- `codex`
- `claude`
- `amp`

Check availability:

```bash
which codex
which claude
which amp
```

Auth readiness is executor-specific. Common env vars:
- `OPENAI_API_KEY` (Codex-related flows)
- `ANTHROPIC_API_KEY` (Claude-related flows)

## Environment Configuration

Optional but recommended environment variables:

```bash
export FLORIAN_REPO_ROOT="$(pwd)"
export FLORIAN_RUNTIME_DIR=".florian"
export FLORIAN_DB_PATH=".florian/tasks/florian.db"
export FLORIAN_DEFAULT_EXECUTOR="codex"
export FLORIAN_TARGET_BRANCH="main"
export FLORIAN_MAX_RETRIES="3"
export FLORIAN_RUN_TIMEOUT_SECONDS="1800"
export FLORIAN_SANDBOX_MODE="local"      # local | docker
export FLORIAN_SANDBOX_NETWORK="none"
export FLORIAN_EXECUTOR_ALLOWLIST="codex,claude,amp"
```

Verification policy controls:

```bash
export FLORIAN_VERIFICATION_REQUIRE_LINT="false"
export FLORIAN_VERIFICATION_COMPILE_COMMAND="true"
export FLORIAN_VERIFICATION_TEST_COMMAND="true"
export FLORIAN_VERIFICATION_LINT_COMMAND="true"
```

## How to Start

### Option A: Docker (recommended)

Run API + UI:

```bash
docker compose up api
```

Open:
- UI: `http://localhost:8000`
- API base: `http://localhost:8000/api/v1`

### Option B: Local Python

Install deps and run:

```bash
pip install -r requirements.txt
python -m uvicorn florian.main:app --host 0.0.0.0 --port 8000
```

## Run Tests

### Docker

```bash
docker compose run --rm tests
```

Apple Silicon explicit platform:

```bash
DOCKER_PLATFORM=linux/arm64 docker compose run --rm tests
```

## Runtime Checks (Doctor)

### API endpoints
- `GET /api/v1/health`
- `GET /api/v1/executors`
- `GET /api/v1/doctor`
- `GET /api/v1/config`

### CLI

```bash
florian doctor
florian config show
```

## Common Issues

### Docker daemon not running
If you see:
`Cannot connect to the Docker daemon ...`

1. Start Docker Desktop
2. Verify:

```bash
docker info
```

3. Retry:

```bash
docker compose up api
```

### Executor binary not found
Install the CLI and confirm with `which <executor>`.

### Auth readiness unknown
Set provider keys or sign in via executor’s native auth flow, then re-run `florian doctor`.
