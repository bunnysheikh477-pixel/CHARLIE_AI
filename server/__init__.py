"""Vision backend package (FastAPI + WebSocket bridge)."""

from .app import app, create_app

__all__ = ["app", "create_app"]
