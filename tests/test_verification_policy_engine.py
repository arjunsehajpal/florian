from __future__ import annotations


def test_verification_records_compile_test_lint_policy(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Policy checks", "mode": "SERENDIPITY", "executor": "codex"},
    )
    task_id = created.json()["task_id"]

    client.post(f"/api/v1/tasks/{task_id}/plan/start")
    client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan"})
    client.post(f"/api/v1/tasks/{task_id}/spec", json={"markdown": "# Spec"})

    impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "impl", "command_override": ["sh", "-lc", "echo ok"]},
    )
    assert impl.status_code == 200

    verify = client.post(
        f"/api/v1/tasks/{task_id}/verification/run",
        json={"instruction": "verify", "command_override": ["sh", "-lc", "echo tests-ok"]},
    )
    assert verify.status_code == 200
    assert verify.json()["task"]["phase"] == "Integration"

    policies = client.get(f"/api/v1/tasks/{task_id}/policies")
    assert policies.status_code == 200
    assert len(policies.json()) >= 1
    latest = policies.json()[-1]
    checks = latest["report"]["checks"]
    names = [c["name"] for c in checks]
    assert names == ["compile_passed", "tests_passed", "lint_passed"]
    assert latest["blocked"] is False


def test_retry_escalates_serendipity_to_engineer_after_threshold(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Escalate on failures", "mode": "SERENDIPITY", "executor": "codex"},
    )
    task_id = created.json()["task_id"]

    client.post(f"/api/v1/tasks/{task_id}/plan/start")
    client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan"})
    client.post(f"/api/v1/tasks/{task_id}/spec", json={"markdown": "# Spec"})

    impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "impl", "command_override": ["sh", "-lc", "echo ok"]},
    )
    assert impl.status_code == 200

    # max_retries in test settings is 2. Third failed verification should escalate and move to Task.
    for _ in range(3):
        res = client.post(
            f"/api/v1/tasks/{task_id}/verification/run",
            json={"instruction": "verify", "command_override": ["sh", "-lc", "exit 1"]},
        )
        assert res.status_code == 200
        # Failed verification transitions back to Implementation until escalation threshold is reached.
        phase = res.json()["task"]["phase"]
        if phase == "Implementation":
            back_to_verification = client.post(
                f"/api/v1/tasks/{task_id}/implementation/run",
                json={"instruction": "impl", "command_override": ["sh", "-lc", "echo ok"]},
            )
            assert back_to_verification.status_code == 200
            assert back_to_verification.json()["task"]["phase"] == "Verification"

    task = client.get(f"/api/v1/tasks/{task_id}").json()
    assert task["phase"] == "Task"
    assert task["mode"] == "ENGINEER"

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline").json()
    event_types = [e["type"] for e in timeline]
    assert "TASK_ESCALATED_TO_ENGINEER" in event_types
