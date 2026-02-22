from __future__ import annotations


def test_plan_task_ux_and_engineer_spec_gate(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Add auth middleware", "mode": "ENGINEER", "executor": "codex"},
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    assert client.post(f"/api/v1/tasks/{task_id}/plan/start").status_code == 200

    q = client.post(
        f"/api/v1/tasks/{task_id}/questions",
        json={"question": "Which routes need auth?", "asked_by": "agent"},
    )
    assert q.status_code == 200
    qid = q.json()["id"]

    a = client.post(
        f"/api/v1/tasks/{task_id}/answers",
        json={"question_id": qid, "answer": "All private API routes", "answered_by": "user"},
    )
    assert a.status_code == 200

    questions = client.get(f"/api/v1/tasks/{task_id}/questions")
    answers = client.get(f"/api/v1/tasks/{task_id}/answers")
    clarifications = client.get(f"/api/v1/tasks/{task_id}/clarifications")
    assert questions.status_code == 200
    assert answers.status_code == 200
    assert clarifications.status_code == 200
    assert len(clarifications.json()) == 1
    assert clarifications.json()[0]["answers"][0]["answer"] == "All private API routes"

    assert client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan\n- secure routes"}).status_code == 200

    generated = client.post(f"/api/v1/tasks/{task_id}/spec/generate", json={"created_by_executor": "codex"})
    assert generated.status_code == 200
    assert generated.json()["task"]["phase"] == "Task"
    assert "Clarifications" in generated.json()["markdown"]

    # Engineer mode gate: implementation should be blocked until explicit spec approval.
    blocked_impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "implement", "command_override": ["sh", "-lc", "echo blocked"]},
    )
    assert blocked_impl.status_code == 400

    approve = client.post(f"/api/v1/tasks/{task_id}/spec/approve", json={"actor": "local_user"})
    assert approve.status_code == 200
    assert approve.json()["phase"] == "Implementation"

    allowed_impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "implement", "command_override": ["sh", "-lc", "echo ok"]},
    )
    assert allowed_impl.status_code == 200
