"""Thread-safe event bus shared by the assistant core and the web API.

The desktop UI used to be driven by Eel's JavaScript bridge.  The Next.js
frontend is driven by WebSocket events instead, so the core publishes plain
dictionaries here and :mod:`backend.server.events` forwards them to clients.

Keeping this module dependency-free means :mod:`backend.Engine` can still be imported
in environments without FastAPI (for example the standalone wake-word process).
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

Listener = Callable[[dict[str, Any]], None]

_listeners: set[Listener] = set()
_lock = threading.RLock()


def subscribe(listener: Listener) -> Listener:
    """Register a listener and return it (convenient for decorators)."""
    with _lock:
        _listeners.add(listener)
    return listener


def unsubscribe(listener: Listener) -> None:
    with _lock:
        _listeners.discard(listener)


def emit(event_type: str, data: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Publish an event to every listener. Listener errors never propagate."""
    payload: dict[str, Any] = {"type": event_type, "data": data or {}}
    with _lock:
        listeners = list(_listeners)

    for listener in listeners:
        try:
            listener(payload)
        except Exception:
            logger.exception("Event listener failed for %s", event_type)
    return payload


def emit_message(role: str, text: str, **extra: Any) -> dict[str, Any]:
    """Convenience helper for chat messages shown in the UI."""
    data: dict[str, Any] = {"role": role, "text": text}
    data.update(extra)
    return emit("message", data)
