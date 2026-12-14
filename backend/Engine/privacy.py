"""Persistent app-scoped privacy mode for optional network integrations."""

from __future__ import annotations

import re
import threading

from backend.Engine.paths import get_app_data_dir

_lock = threading.RLock()
_enabled: bool | None = None


def command_mode(text: str) -> bool | None:
    clean = re.sub(r"[.!?,;:]+$", "", (text or "").lower().strip())
    clean = re.sub(r"^please\s+", "", clean).strip()
    if re.fullmatch(
        r"(?:(?:wanda|vision)\s+)?(?:hide|conceal)\s+(?:(?:your|ur|my|the)\s+)?identity",
        clean,
    ) or clean in {"enable privacy mode", "turn on privacy mode"}:
        return True
    if re.fullmatch(
        r"(?:(?:wanda|vision)\s+)?(?:show|reveal)\s+(?:(?:your|ur|my|the)\s+)?identity",
        clean,
    ) or clean in {"disable privacy mode", "turn off privacy mode"}:
        return False
    return None


def _state_path():
    settings_dir = get_app_data_dir() / "settings"
    settings_dir.mkdir(parents=True, exist_ok=True)
    return settings_dir / "privacy_mode.txt"


def is_enabled() -> bool:
    global _enabled
    with _lock:
        if _enabled is None:
            path = _state_path()
            try:
                value = path.read_text(encoding="utf-8").strip().lower()
            except FileNotFoundError:
                value = "off"
            if value not in {"on", "off"}:
                raise ValueError(f"Invalid privacy mode setting in {path}")
            _enabled = value == "on"
        return _enabled


def assistant_name() -> str:
    """Return the persona name selected by the current privacy mode."""
    return "Wanda" if is_enabled() else "Vision"


def set_enabled(enabled: bool) -> bool:
    global _enabled
    with _lock:
        path = _state_path()
        path.write_text("on" if enabled else "off", encoding="utf-8")
        _enabled = enabled
        if enabled:
            from backend.Engine import chat_history

            chat_history.close_connection()
        return _enabled
