from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


@router.websocket("/ws/tasks/{task_id}")
async def task_events_ws(websocket: WebSocket, task_id: str) -> None:
    await websocket.accept()

    service = websocket.app.state.task_service
    try:
        service.get_task(task_id)
    except Exception:
        await websocket.send_json({"type": "ERROR", "payload": {"message": "task not found", "task_id": task_id}})
        await websocket.close(code=1008)
        return

    last_seq = 0
    try:
        while True:
            events = service.timeline(task_id)
            for event in events:
                seq = int(event.get("seq", 0))
                if seq > last_seq:
                    await websocket.send_json(event)
                    last_seq = seq
            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        return
