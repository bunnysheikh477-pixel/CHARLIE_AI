"""Assistant bridge used by the HTTP API.

This module contains the logic that used to live inside the Eel-exposed
functions in ``main.py``.  Both the REST endpoints and the wake-word service go
through here so text and voice commands behave identically.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any, Optional

from Engine.events import emit, emit_message
from Engine.paths import get_app_data_dir

logger = logging.getLogger(__name__)

SESSION_ID = uuid.uuid4().hex[:12]

SLEEP_COMMANDS = {
    "vision go to sleep",
    "vision, go to sleep",
    "go to sleep vision",
    "go to sleep",
    "sleep mode",
    "go to standby",
    "standby",
}

DEFAULT_WAKE_PHRASE = "Vision, wake up!"


def is_sleep_command(text: str) -> bool:
    cleaned = (
        (text or "")
        .lower()
        .strip()
        .replace(".", "")
        .replace("!", "")
        .replace("?", "")
    )
    return cleaned in SLEEP_COMMANDS


def _save_chat(role: str, text: str, meta: Optional[dict[str, Any]] = None) -> None:
    try:
        from Engine.chat_history import save_chat_message

        save_chat_message(role, text, session_id=SESSION_ID, meta=meta or {})
    except Exception:
        logger.exception("Chat history save failed")


def _profile_name() -> str:
    try:
        from Engine import db

        return (db.get_profile().get("name") or "").strip()
    except Exception:
        logger.debug("Could not read the profile name", exc_info=True)
        return ""


def _speak(text: str) -> None:
    """Best-effort TTS; a missing desktop voice engine is never fatal."""
    if not text:
        return
    try:
        from Engine.voice import speak

        speak(text)
    except Exception:
        logger.debug("Could not speak reply", exc_info=True)


def compose_reply(text: str) -> tuple[str, str]:
    """Return ``(reply, source)`` for a local command or a Grok conversation.

    ``source`` is ``"command"`` for local actions and ``"chat"`` for
    conversational replies, so the UI and history can label them correctly.
    """
    from Engine.commands import match_command

    try:
        result = match_command(text)
    except Exception:
        logger.exception("Command execution failed")
        result = None

    if result is not None:
        return str(result), "command"

    from Engine import llm

    answer = llm.reply(text, name=_profile_name())
    if answer:
        _speak(answer)
        return answer, "chat"

    if not llm.is_configured():
        fallback = (
            "I can handle local commands, but my Grok chat isn't connected yet. "
            "Add XAI_API_KEY to talk freely."
        )
    else:
        fallback = "Sorry, I couldn't reach Grok just now. Please try again in a moment."
    _speak(fallback)
    return fallback, "chat"


def greeting_reply() -> dict[str, Any]:
    """Build the opening greeting shown when the UI enters the main screen."""
    from Engine import llm

    name = _profile_name()
    text = llm.greeting(name)
    if text:
        _save_chat("assistant", text, {"source": "greeting"})
    return {"text": text, "name": name}


# ---------------------------------------------------------------------------
# Wake-word service helpers
# ---------------------------------------------------------------------------

def get_wakeword_service_safe():
    try:
        from Engine.wakeword_service import get_wakeword_service

        return get_wakeword_service()
    except Exception:
        logger.exception("Wake-word service is unavailable")
        return None


def wakeword_status() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {
            "assistantState": "SLEEPING",
            "wakeWordState": "stopped",
            "enabled": False,
            "muted": False,
            "running": False,
            "wakePhrase": DEFAULT_WAKE_PHRASE,
            "lastError": "Wake-word service unavailable",
        }
    return service.status()


def set_wakeword_mute(muted: bool = True) -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.mute() if muted else service.unmute()


def toggle_wakeword_mute() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.toggle_mute()


def wake_vision_manual() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.wake_manually()


def sleep_vision_manual() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.sleep_manually()


def start_wakeword_service() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.start()


def stop_wakeword_service() -> dict[str, Any]:
    service = get_wakeword_service_safe()
    if not service:
        return {"success": False, "message": "Wake-word service unavailable"}
    return service.stop()


# ---------------------------------------------------------------------------
# Text commands
# ---------------------------------------------------------------------------

def handle_text_command(message: str, source: str = "text") -> dict[str, Any]:
    """Run a typed/spoken command and publish the resulting UI events."""
    text = (message or "").strip()
    if not text:
        return {"userMessage": "", "reply": "No command received.", "sleeping": False}

    wake_service = get_wakeword_service_safe()

    if is_sleep_command(text):
        _save_chat("user", text, {"source": source, "type": "sleep_command"})
        emit_message("user", text, source=source)
        if wake_service:
            wake_service.sleep_manually()
        reply = "Going to sleep."
        emit("display_message", {"text": reply})
        emit_message("assistant", reply, source="sleep")
        return {"userMessage": text, "reply": reply, "sleeping": True}

    _save_chat("user", text, {"source": source})
    emit_message("user", text, source=source)

    try:
        reply, reply_source = compose_reply(text)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Command execution failed")
        reply, reply_source = (
            f"Sorry, I couldn't complete that command: {exc}",
            "command",
        )

    reply = str(reply or "")
    if reply:
        emit("display_message", {"text": reply})
        emit_message("assistant", reply, source=reply_source)
        _save_chat("assistant", reply, {"source": reply_source})
    emit("show_hood", {})
    return {"userMessage": text, "reply": reply, "sleeping": False}


# ---------------------------------------------------------------------------
# Voice commands
# ---------------------------------------------------------------------------

def handle_voice_command() -> dict[str, Any]:
    """Record one spoken command (blocking) and run it.

    The wake-word detector is paused while the microphone is in use so the two
    capture streams never fight over the device.
    """
    from Engine.voice import talk

    wake_service = get_wakeword_service_safe()
    pause_flag = os.path.join(get_app_data_dir(), "temp", "hotword_pause")

    try:
        os.makedirs(os.path.dirname(pause_flag), exist_ok=True)
        with open(pause_flag, "w", encoding="utf-8"):
            pass
        if wake_service:
            try:
                wake_service._pause_detector_for_stt()
            except Exception:
                logger.exception("Could not pause wake-word detector")
        time.sleep(0.3)
        command = talk()
    finally:
        if os.path.exists(pause_flag):
            try:
                os.remove(pause_flag)
            except OSError:
                logger.exception("Could not remove hotword pause flag")
        if wake_service:
            try:
                wake_service._resume_detector_after_stt()
            except Exception:
                logger.exception("Could not resume wake-word detector")

    if not command or not str(command).strip():
        return {"userMessage": "", "reply": "", "sleeping": False}

    return handle_text_command(str(command).strip(), source="voice")
