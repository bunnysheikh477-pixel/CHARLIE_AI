"""WebSocket fan-out for assistant events."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional, Set

from fastapi import WebSocket

from backend.Engine import events
from backend.Engine.assistant import wakeword_status

logger = logging.getLogger(__name__)


class EventManager:
    """Tracks connected clients and broadcasts event-bus payloads."""

    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._send_lock = asyncio.Lock()
        self._subscribed = False

    def start(self) -> None:
        if not self._subscribed:
            events.subscribe(self._on_event)
            self._subscribed = True

    def stop(self) -> None:
        if self._subscribed:
            events.unsubscribe(self._on_event)
            self._subscribed = False

    def _on_event(self, payload: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or not loop.is_running():
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(payload), loop)

    async def connect(self, websocket: WebSocket) -> None:
        self._loop = asyncio.get_running_loop()
        await websocket.accept()
        self._clients.add(websocket)
        try:
            await websocket.send_json(
                {"type": "assistant_state", "data": wakeword_status()}
            )
        except Exception:
            logger.debug("Could not send initial assistant state", exc_info=True)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        if not self._clients:
            return
        async with self._send_lock:
            for websocket in list(self._clients):
                try:
                    await websocket.send_json(payload)
                except Exception:
                    self._clients.discard(websocket)


manager = EventManager()
