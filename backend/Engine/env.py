"""Minimal ``.env`` loader.

The desktop app used to rely on the voice module to read ``.env`` from the
current working directory. After the code moved into the ``backend`` package
that is no longer reliable, so load the file explicitly from the backend
directory (and the current directory) once at startup.

Existing environment variables always win, so values supplied by Render or a
shell override the file.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

_loaded = False


def _candidates() -> list[Path]:
    candidates: list[Path] = []
    try:
        from backend.Engine.paths import get_env_file_path

        candidates.append(Path(get_env_file_path()))
    except Exception:
        logger.debug("Could not resolve the backend .env path", exc_info=True)

    candidates.append(Path.cwd() / ".env")
    candidates.append(Path(__file__).resolve().parents[1] / ".env")
    return candidates


def load_env() -> None:
    """Populate ``os.environ`` from the first readable ``.env`` file found."""
    global _loaded
    if _loaded:
        return
    _loaded = True

    seen: set[Path] = set()
    for path in _candidates():
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        try:
            _load_file(resolved)
            logger.info("Loaded environment from %s", resolved)
        except Exception:
            logger.exception("Could not read %s", resolved)
        return


def _load_file(path: Path) -> None:
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
