"""Locate the exported Next.js frontend, if one has been built."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from backend.Engine.paths import get_resource_path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def frontend_dist_dir() -> Optional[Path]:
    """Return the directory containing the exported Next.js build.

    Resolution order:
    1. ``VISIONQUEST_FRONTEND_DIST`` environment override.
    2. ``frontend/out`` bundled by PyInstaller (``sys._MEIPASS``).
    3. ``frontend/out`` next to the repository root.

    Returns ``None`` when no build is available (for example during frontend
    development, where the UI is served by the Next.js dev server).
    """
    candidates: list[Path] = []

    override = os.environ.get("VISIONQUEST_FRONTEND_DIST", "").strip()
    if override:
        candidates.append(Path(override).expanduser())

    candidates.append(Path(get_resource_path("frontend", "out")))
    candidates.append(PROJECT_ROOT / "frontend" / "out")

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if (resolved / "index.html").is_file():
            return resolved

    return None
