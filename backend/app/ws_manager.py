import asyncio
import logging
from fastapi import WebSocket

logger = logging.getLogger("app.ws_manager")

class WebSocketManager:
    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}
    
    async def connect(self, job_id: str, websocket: WebSocket):
        await websocket.accept()
        self._connections.setdefault(job_id, []).append(websocket)
        logger.debug("WebSocket connected for job %s", job_id)

    def disconnect(self, job_id: str, websocket: WebSocket):
        conns = self._connections.get(job_id, [])
        if websocket in conns:
            conns.remove(websocket)
            logger.debug("WebSocket disconnected for job %s", job_id)
    
    async def broadcast(self, job_id: str, data_message: dict):
        for websocket in list(self._connections.get(job_id, [])):
            try:
                await websocket.send_json(data_message)
            except Exception:
                logger.warning("WebSocket send failed for job %s, removing connection", job_id, exc_info=True)
                self.disconnect(job_id, websocket)

ws_manager = WebSocketManager()