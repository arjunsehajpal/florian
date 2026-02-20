from __future__ import annotations

import subprocess


def test_integration_creates_squash_commit_and_ready_for_pr(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "Integrate feature", "mode": "SERENDIPITY", "executor": "codex"},
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    assert client.post(f"/api/v1/tasks/{task_id}/plan/start").status_code == 200
    assert client.post(f"/api/v1/tasks/{task_id}/plan/complete", json={"markdown": "# Plan"}).status_code == 200
    assert client.post(f"/api/v1/tasks/{task_id}/spec", json={"markdown": "# Spec"}).status_code == 200

    impl = client.post(
        f"/api/v1/tasks/{task_id}/implementation/run",
        json={"instruction": "implement", "command_override": ["sh", "-lc", "echo '# change' >> README.md"]},
    )
    assert impl.status_code == 200

    verify = client.post(
        f"/api/v1/tasks/{task_id}/verification/run",
        json={"instruction": "verify", "command_override": ["sh", "-lc", "test -f README.md"]},
    )
    assert verify.status_code == 200
    assert verify.json()["task"]["phase"] == "Integration"

    integrated = client.post(f"/api/v1/tasks/{task_id}/integration/complete")
    assert integrated.status_code == 200
    assert integrated.json()["phase"] == "ReadyForPR"

    repo_root = client.app.state.settings.repo_root
    head_msg = subprocess.run(
        ["git", "-C", str(repo_root), "log", "-1", "--pretty=%s"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert f"Florian Task #{task_id}" in head_msg

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline").json()
    event_types = [ev["type"] for ev in timeline]
    assert "TASK_INTEGRATION_COMPLETED" in event_types
    assert "TASK_READY_FOR_PR" in event_types
