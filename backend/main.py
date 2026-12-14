"""Wanda entry point.

Starts the FastAPI backend that powers the Next.js UI.

Development (two terminals):
    cd frontend && npm run dev
    python -m backend.main

Single process (after building the UI):
    npm --prefix frontend run build
    python -m backend.main

When ``frontend/out`` exists, FastAPI serves the exported UI at the API origin.
Otherwise the browser opens the Next.js dev server at http://localhost:3000.
"""

from __future__ import annotations

import logging
import os
import threading
import time
import webbrowser

FRONTEND_URL = os.environ.get("VISIONQUEST_FRONTEND_URL", "").strip()

_NO_BROWSER_VALUES = {"1", "true", "yes", "on"}


def resolve_frontend_url() -> str:
    """Return the UI URL, preferring the UI served by this backend.

    When ``frontend/out`` exists, FastAPI serves the exported Next.js app, so a
    single process is enough. Otherwise the user is expected to run the Next.js
    dev server on port 3000.
    """
    if FRONTEND_URL:
        return FRONTEND_URL

    try:
        from backend.server.frontend import frontend_dist_dir

        if frontend_dist_dir() is not None:
            port = (
                os.environ.get("PORT", "").strip()
                or os.environ.get("VISIONQUEST_API_PORT", "8000").strip()
                or "8000"
            )
            return f"http://127.0.0.1:{port}"
    except Exception:
        logging.exception("Could not detect the exported frontend")

    return "http://localhost:3000"


def _browser_disabled() -> bool:
    return (
        os.environ.get("VISIONQUEST_NO_BROWSER", "").strip().lower()
        in _NO_BROWSER_VALUES
    )


def _open_frontend(delay: float = 2.5) -> None:
    """Open the web UI once the API has had a moment to boot."""

    if _browser_disabled():
        logging.info("VISIONQUEST_NO_BROWSER is set; skipping browser launch.")
        return

    frontend_url = resolve_frontend_url()

    def worker() -> None:
        time.sleep(delay)
        try:
            if os.name == "nt" and os.environ.get(
                "VISIONQUEST_APP_WINDOW", "1"
            ).strip().lower() not in {"0", "false", "no", "off"}:
                os.system(f'start msedge.exe --app="{frontend_url}"')
            else:
                webbrowser.open(frontend_url)
        except Exception:
            logging.exception("Could not open the Wanda frontend")

    threading.Thread(
        target=worker, name="vision-open-frontend", daemon=True
    ).start()


def start() -> None:
    from backend.Engine.env import load_env

    load_env()

    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )

    logging.info("Starting Wanda API; UI is expected at %s", resolve_frontend_url())
    _open_frontend()

    from backend.server.run import run

    run()


if __name__ == "__main__":
    start()
