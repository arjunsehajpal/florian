from __future__ import annotations


def test_implementation_and_verification_run_via_supervisor(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Run shell commands", "mode": "SERENDIPITY", "executor": "codex"},
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    assert client.post(f"/api/v1/tasks/{task_id}/plan/start").status_code == 200
    assert client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan"}).status_code == 200
    assert client.post(f"/api/v1/tasks/{task_id}/spec", json={"markdown": "# Spec"}).status_code == 200

    impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "implement", "command_override": ["sh", "-lc", "echo impl-ok"]},
    )
    assert impl.status_code == 200
    assert impl.json()["task"]["phase"] == "Verification"
    assert impl.json()["result"]["status"] == "success"

    verify = client.post(
        f"/api/v1/tasks/{task_id}/verification/run",
        json={"instruction": "verify", "command_override": ["sh", "-lc", "echo verify-ok"]},
    )
    assert verify.status_code == 200
    assert verify.json()["task"]["phase"] == "Integration"
    assert verify.json()["result"]["status"] == "success"

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline")
    assert timeline.status_code == 200
    event_types = [event["type"] for event in timeline.json()]
    assert "TASK_RUN_STARTED" in event_types
    assert "TASK_RUN_COMPLETED" in event_types
    assert "TASK_POLICY_RESULT_CREATED" in event_types
