from __future__ import annotations


def test_api_lifecycle_engineer_mode(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Add endpoint", "mode": "ENGINEER", "executor": "codex"},
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    assert client.post(f"/api/v1/tasks/{task_id}/plan/start").status_code == 200
    assert client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan"}).status_code == 200

    # Task phase: create spec and approve.
    assert client.post(f"/api/v1/tasks/{task_id}/spec", json={"markdown": "# Spec"}).status_code == 200
    approve = client.post(f"/api/v1/tasks/{task_id}/spec/approve", json={"actor": "local_user"})
    assert approve.status_code == 200
    assert approve.json()["phase"] == "Implementation"

    impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "implement", "command_override": ["sh", "-lc", "echo impl-ok"]},
    )
    assert impl.status_code == 200

    verify = client.post(
        f"/api/v1/tasks/{task_id}/verification/run",
        json={"instruction": "verify", "command_override": ["sh", "-lc", "echo verify-ok"]},
    )
    assert verify.status_code == 200
    ready = client.post(f"/api/v1/tasks/{task_id}/integration/complete")
    assert ready.status_code == 200
    assert ready.json()["phase"] == "ReadyForPR"

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline")
    assert timeline.status_code == 200
    event_types = [ev["type"] for ev in timeline.json()]
    assert "TASK_CREATED" in event_types
    assert "TASK_PLAN_VERSION_CREATED" in event_types
    assert "TASK_SPEC_VERSION_CREATED" in event_types
    assert "TASK_READY_FOR_PR" in event_types
