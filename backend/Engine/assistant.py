"""Assistant bridge used by the HTTP API.

This module contains the logic that used to live inside the Eel-exposed
functions in ``backend/main.py``. Both the REST endpoints and the wake-word service go
through here so text and voice commands behave identically.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
import uuid
from typing import Any, Optional

from backend.Engine.events import emit, emit_message
from backend.Engine.paths import get_app_data_dir, get_temp_dir

logger = logging.getLogger(__name__)

SESSION_ID = uuid.uuid4().hex[:12]
_session_id = SESSION_ID

# A monotonically increasing token identifies the command that is allowed to
# publish its result. "vision stop" bumps the token, so any reply that is still
# being generated is discarded instead of appearing after the user stopped it.
_command_lock = threading.Lock()
_command_token = 0

SLEEP_COMMANDS = {
    "vision go to sleep",
    "vision, go to sleep",
    "go to sleep vision",
    "go to sleep",
    "sleep mode",
    "go to standby",
    "standby",
}

# Saying any of these stops the current reply immediately and puts Wanda back
# to sleep. The list includes English and common Urdu/Hindi phrases because
# users often speak Hinglish to the assistant.
STOP_COMMANDS = {
    # The canonical command.
    "wanda stop",
    "wanda stop it",
    "wanda stop now",
    "wanda stop talking",
    "wanda stop speaking",
    "wanda stop listening",
    "stop wanda",
    "wanda enough",
    "wanda bas",
    "wanda cancel",
    # The old name still works so existing habits are not broken.
    "vision stop",
    "vision stop it",
    "vision stop now",
    "vision stop talking",
    "vision stop speaking",
    "vision stop listening",
    "stop vision",
    "vision enough",
    "vision bas",
    "vision cancel",
    # Shorter variants are still accepted.
    "enough",
    "enough now",
    "ok enough",
    "okay enough",
    "that's enough",
    "thats enough",
    "stop",
    "stop it",
    "stop now",
    "stop talking",
    "stop speaking",
    "stop listening",
    "please stop",
    "quiet",
    "be quiet",
    "shut up",
    "silence",
    "cancel",
    "never mind",
    "nevermind",
    "bas",
    "bas karo",
    "ab bas",
    "chup",
    "chup karo",
    "chup raho",
    "ruko",
    "ruk jao",
}

_STOP_PUNCT = re.compile(r"[.!?,;:\"'`]+")

DEFAULT_WAKE_PHRASE = "Wanda, wake up!"


def _clean_phrase(text: str) -> str:
    cleaned = (text or "").lower().strip()
    cleaned = _STOP_PUNCT.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def is_stop_command(text: str) -> bool:
    """Return ``True`` when the user wants Wanda to stop immediately."""
    cleaned = _clean_phrase(text)
    if cleaned in STOP_COMMANDS:
        return True
    # Accept natural variants such as "Wanda, please stop" or
    # "okay vision stop now" without matching unrelated words.
    return bool(
        re.match(
            r"^(ok |okay |hey |please )*(wanda|vision) (please )*stop\b", cleaned
        )
        or re.match(r"^(please )*stop (it |now )*(wanda|vision)\b", cleaned)
    )


def begin_command() -> int:
    """Mark a new command as the only one allowed to publish a result."""
    global _command_token
    with _command_lock:
        _command_token += 1
        return _command_token


def is_command_current(token: int) -> bool:
    """Return ``False`` when a stop (or newer command) cancelled ``token``."""
    with _command_lock:
        return token == _command_token


def cancel_commands() -> int:
    """Cancel every command that is currently running and return the new token."""
    global _command_token
    with _command_lock:
        _command_token += 1
        return _command_token


def is_sleep_command(text: str) -> bool:
    cleaned = _clean_phrase(text)
    return cleaned in SLEEP_COMMANDS


def current_session_id() -> str:
    return _session_id


def start_new_session() -> str:
    """Start a fresh conversation and forget the rolling Grok context."""
    global _session_id
    _session_id = uuid.uuid4().hex[:12]
    try:
        from backend.Engine import llm

        llm.reset()
    except Exception:
        logger.debug("Could not reset the conversation context", exc_info=True)
    return _session_id


def _save_chat(role: str, text: str, meta: Optional[dict[str, Any]] = None) -> None:
    try:
        from backend.Engine.chat_history import save_chat_message

        save_chat_message(role, text, session_id=_session_id, meta=meta or {})
    except Exception:
        logger.exception("Chat history save failed")



def _profile_name() -> str:
    try:
        from backend.Engine import db

        return (db.get_profile().get("name") or "").strip()
    except Exception:
        logger.debug("Could not read the profile name", exc_info=True)
        return ""


def _speak(text: str) -> None:
    """Best-effort TTS; a missing desktop voice engine is never fatal."""
    if not text:
        return
    try:
        from backend.Engine.voice import speak

        speak(text)
    except Exception:
        logger.debug("Could not speak reply", exc_info=True)


def compose_reply(text: str, *, speak_result: bool = True) -> tuple[str, str]:
    """Return ``(reply, source)`` for a local command or a Grok conversation.

    ``source`` is ``"command"`` for local actions and ``"chat"`` for
    conversational replies, so the UI and history can label them correctly.
    Set ``speak_result`` to ``False`` when the browser speaks the reply.
    """
    from backend.Engine.commands import match_command

    try:
        result = match_command(text, speak_result=speak_result)
    except Exception:
        logger.exception("Command execution failed")
        result = None

    if result is not None:
        return str(result), "command"

    from backend.Engine import llm

    answer = llm.reply(text, name=_profile_name())
    if answer:
        if speak_result:
            _speak(answer)
        return answer, "chat"

    from backend.Engine import privacy

    if privacy.is_enabled():
        fallback = (
            "Privacy Mode is on. External chat is paused, but local commands "
            "are still available."
        )
        if speak_result:
            _speak(fallback)
        return fallback, "chat"

    if not llm.is_configured():
        fallback = (
            "I can handle local commands, but my Grok chat isn't connected yet. "
            "Add XAI_API_KEY to talk freely."
        )
    else:
        fallback = "Sorry, I couldn't reach Grok just now. Please try again in a moment."
    if speak_result:
        _speak(fallback)
    return fallback, "chat"


def greeting_reply(*, speak_result: bool = False) -> dict[str, Any]:
    """Build the opening greeting shown when the UI enters the main screen."""
    from backend.Engine import llm

    name = _profile_name()
    text = llm.greeting(name)
    if text and speak_result:
        _speak(text)
    if text:
        _save_chat("assistant", text, {"source": "greeting"})
    return {"text": text, "name": name}


def new_conversation(*, speak_result: bool = False) -> dict[str, Any]:
    """Start a clean session and return a fresh greeting."""
    start_new_session()
    return greeting_reply(speak_result=speak_result)


def stop_assistant(reason: str = "enough") -> dict[str, Any]:
    """Stop speech, cancel the active command, and go back to sleep."""
    # Invalidate any command that is still generating a reply. Its result is
    # discarded when it returns instead of talking over the stop command.
    cancel_commands()
    try:
        from backend.Engine.voice import stop_speaking

        stop_speaking()
    except Exception:
        logger.debug("Could not stop desktop speech", exc_info=True)

    service = get_wakeword_service_safe()
    if service is not None:
        try:
            service.sleep_manually()
        except Exception:
            logger.debug("Could not put the wake-word service to sleep", exc_info=True)

    # The frontend listens for this and cancels browser speech immediately.
    emit("stop_speaking", {"reason": reason})
    emit("show_hood", {})
    return {"status": "stopped", "reason": reason}


# ---------------------------------------------------------------------------
# Wake-word service helpers
# ---------------------------------------------------------------------------

def get_wakeword_service_safe():
    try:
        from backend.Engine.wakeword_service import get_wakeword_service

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

    # "Enough" / "stop" must win over everything else so the user can cut off a
    # long reply immediately, whether it was typed or spoken.
    if is_stop_command(text):
        _save_chat("user", text, {"source": source, "type": "stop_command"})
        emit_message("user", text, source=source)
        stop_assistant(reason=text)
        reply = "Stopped."
        emit("display_message", {"text": reply})
        # Silent: the UI shows the confirmation but does not speak it, otherwise
        # the assistant would keep talking right after being told to stop.
        emit_message("assistant", reply, source="stop", silent=True)
        return {
            "userMessage": text,
            "reply": reply,
            "sleeping": True,
            "stopped": True,
        }

    if is_sleep_command(text):
        _save_chat("user", text, {"source": source, "type": "sleep_command"})
        emit_message("user", text, source=source)
        wake_service = get_wakeword_service_safe()
        if wake_service:
            wake_service.sleep_manually()
        reply = "Going to sleep."
        emit("display_message", {"text": reply})
        emit_message("assistant", reply, source="sleep")
        return {"userMessage": text, "reply": reply, "sleeping": True}

    from backend.Engine import privacy

    privacy_request = privacy.command_mode(text)
    if privacy_request is True:
        privacy.set_enabled(True)

    # Claim the command before any blocking work (history save, LLM call).
    token = begin_command()
    if privacy_request is None:
        _save_chat("user", text, {"source": source})
    emit_message("user", text, source=source)

    try:
        reply, reply_source = compose_reply(text, speak_result=False)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Command execution failed")
        reply, reply_source = (
            f"Sorry, I couldn't complete that command: {exc}",
            "command",
        )

    # "vision stop" was said while this command was running. Discard the
    # in-flight result so it cannot appear or speak after the stop.
    if not is_command_current(token):
        emit("show_hood", {})
        return {
            "userMessage": text,
            "reply": "",
            "sleeping": True,
            "stopped": True,
        }

    reply = str(reply or "")
    if reply:
        emit("display_message", {"text": reply})
        emit_message("assistant", reply, source=reply_source)
        if privacy_request is None:
            _save_chat("assistant", reply, {"source": reply_source})
    emit("show_hood", {})
    return {"userMessage": text, "reply": reply, "sleeping": False, "stopped": False}


# ---------------------------------------------------------------------------
# Voice commands
# ---------------------------------------------------------------------------

def handle_voice_command() -> dict[str, Any]:
    """Record one spoken command (blocking) and run it.

    The wake-word detector is paused while the microphone is in use so the two
    capture streams never fight over the device.
    """
    from backend.Engine import privacy
    from backend.Engine.voice import offline_speech_recognition_available, talk

    if privacy.is_enabled() and not offline_speech_recognition_available():
        return {
            "userMessage": "",
            "reply": (
                "Privacy Mode needs offline speech recognition, but PocketSphinx "
                "isn't installed. You can type local commands instead."
            ),
            "sleeping": False,
        }

    wake_service = get_wakeword_service_safe()
    pause_flag = os.path.join(get_temp_dir(), "hotword_pause")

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
