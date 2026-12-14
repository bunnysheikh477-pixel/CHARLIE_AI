"""FastAPI application that exposes the Wanda assistant over HTTP/WebSocket."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.Engine.db import initialize_database
from backend.Engine.env import load_env
from backend.server.events import manager
from backend.server.frontend import frontend_dist_dir
from backend.server.routers import (
    call,
    chat,
    commands,
    contacts,
    history,
    news,
    pc,
    profile,
    privacy,
    system,
    wakeword,
)

logger = logging.getLogger(__name__)

# Load backend/.env before the app reads CORS, auth, or xAI settings.
load_env()

DEFAULT_ORIGINS = ",".join(
    [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
)


def _cors_settings() -> tuple[list[str], str | None, bool]:
    raw = os.environ.get("VISIONQUEST_CORS_ORIGINS", "").strip()
    if raw:
        origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
        if "*" in origins:
            return [], ".*", False
        return origins, None, True
    # Default: allow local origins on any port so dev/same-machine setups work
    # even when the UI is opened as localhost vs 127.0.0.1.
    return [], r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$", True


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    manager.start()
    logger.info("Wanda API started")
    try:
        yield
    finally:
        manager.stop()
        logger.info("Wanda API stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Wanda Assistant API",
        description="HTTP and WebSocket bridge for the Wanda desktop assistant.",
        version="2.0.0",
        lifespan=lifespan,
    )

    origins, origin_regex, allow_credentials = _cors_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_origin_regex=origin_regex,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for module in (
        system,
        chat,
        wakeword,
        history,
        contacts,
        commands,
        profile,
        news,
        call,
        pc,
        privacy,
    ):
        app.include_router(module.router)

    @app.get("/api", include_in_schema=False)
    def root() -> dict:
        return {
            "name": "Wanda Assistant API",
            "version": "2.0.0",
            "docs": "/docs",
            "health": "/api/health",
        }

    @app.websocket("/ws/events")
    async def events_socket(websocket: WebSocket) -> None:
        await manager.connect(websocket)
        try:
            while True:
                # The client does not need to send anything; reading keeps the
                # connection alive and lets us detect disconnects promptly.
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        except Exception:
            logger.debug("WebSocket connection closed", exc_info=True)
        finally:
            manager.disconnect(websocket)

    # Serve the exported Next.js build when available. API and WebSocket routes
    # are registered first, so they take precedence over the static mount.
    frontend_dir = frontend_dist_dir()
    if frontend_dir is not None:
        logger.info("Serving frontend from %s", frontend_dir)
        app.mount(
            "/",
            StaticFiles(directory=str(frontend_dir), html=True),
            name="frontend",
        )

    return app


app = create_app()
