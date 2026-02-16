# Florian

Backend-first workflow engine for append-only task orchestration.

## Run tests in Docker (Apple Silicon friendly)

```bash
docker compose run --rm tests
```

To force platform explicitly:

```bash
DOCKER_PLATFORM=linux/arm64 docker compose run --rm tests
```

## Run API in Docker

```bash
docker compose up api
```

API base URL: `http://localhost:8000/api/v1`
