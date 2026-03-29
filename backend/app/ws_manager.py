import asyncio
from fastapi import WebSocket

class WebSocketManager:
    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}
    
    async def connect(self, job_id: str, websocket: WebSocket):
        await websocket.accept()
        self._connections.setdefault(job_id, []).append(websocket)

    def disconnect(self, job_id: str, websocket: WebSocket):
        conns = self._connections.get(job_id, [])
        if websocket in conns:
            conns.remove(websocket)
    
    async def broadcast(self, job_id: str, data_message: dict):
        for websocket in list(self._connections.get(job_id, [])):
            try:
                await websocket.send_json(data_message)
            except Exception:
                # Handle exceptions (e.g., connection closed)
                self.disconnect(job_id, websocket)

ws_manager = WebSocketManager()