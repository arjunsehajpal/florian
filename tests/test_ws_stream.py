from __future__ import annotations


def test_task_ws_stream_emits_events(client):
    created = client.post(
        "/api/v1/tasks",
        json={"intent": "WS stream", "mode": "SERENDIPITY", "executor": "codex"},
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    with client.websocket_connect(f"/api/v1/ws/tasks/{task_id}") as ws:
        first = ws.receive_json()
        assert first["type"] in {"TASK_CREATED", "TASK_WORKTREE_READY"}

        client.post(f"/api/v1/tasks/{task_id}/plan/start")
        seen_phase_change = False
        for _ in range(6):
            evt = ws.receive_json()
            if evt["type"] == "TASK_PHASE_CHANGED":
                seen_phase_change = True
                break
        assert seen_phase_change is True
