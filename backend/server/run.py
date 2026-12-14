"""Uvicorn entry point.

Usage:
    python -m backend.server.run

Environment:
    VISIONQUEST_API_HOST  bind address (default 127.0.0.1, or 0.0.0.0 when PORT is set)
    VISIONQUEST_API_PORT  port (default 8000)
    PORT                  platform-provided port (takes precedence)
"""

from __future__ import annotations

import os


def run() -> None:
    import uvicorn

    from backend.server.app import app

    platform_port = os.environ.get("PORT", "").strip()
    host = os.environ.get(
        "VISIONQUEST_API_HOST",
        "0.0.0.0" if platform_port else "127.0.0.1",
    )
    port = int(platform_port or os.environ.get("VISIONQUEST_API_PORT", "8000"))
    log_level = os.environ.get("VISIONQUEST_LOG_LEVEL", "info")

    uvicorn.run(app, host=host, port=port, log_level=log_level)


if __name__ == "__main__":
    run()
