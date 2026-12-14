"""Wake-word service integration for Wanda.

Bridges the local WakeWordDetector with the Next.js/WebSocket frontend and the
existing voice command pipeline. This module owns the assistant wake/sleep
state machine and ensures the wake-word detector and STT do not fight over
the microphone.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from enum import Enum
from typing import Optional

from backend.Engine import events

from backend.Engine.paths import (
    get_app_data_dir,
    get_resource_path,
    get_temp_dir,
    resolve_wakeword_model_path,
)
from backend.Engine.voice import talk

from .wakeword import WakeWordConfig, WakeWordDetector, WakeWordState

logger = logging.getLogger(__name__)


class AssistantState(str, Enum):
    SLEEPING = "SLEEPING"
    ACTIVATING = "ACTIVATING"
    LISTENING = "LISTENING"
    ACTIVE = "ACTIVE"


def _save_chat(role: str, text: str, meta: dict | None = None) -> None:
    try:
        from backend.Engine.chat_history import save_chat_message
        save_chat_message(role, text, session_id="wakeword", meta=meta or {})
    except Exception:
        logger.exception("Chat history save failed")


class WakeWordService:
    def __init__(self):
        self._lock = threading.RLock()
        self._assistant_state = AssistantState.SLEEPING
        self._detector: Optional[WakeWordDetector] = None
        self._enabled = False
        self._running = False
        self._activation_thread: Optional[threading.Thread] = None
        self._command_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._manual_mute = False
        self._last_error = ""
        self._wake_phrase = "Wanda, wake up!"
        self._pause_flag = os.path.join(get_temp_dir(), "hotword_pause")

    @property
    def assistant_state(self) -> AssistantState:
        with self._lock:
            return self._assistant_state

    def status(self) -> dict:
        with self._lock:
            detector_state = self._detector.state.value if self._detector else WakeWordState.STOPPED.value
            return {
                "assistantState": self._assistant_state.value,
                "wakeWordState": detector_state,
                "enabled": self._enabled,
                "muted": self._manual_mute,
                "running": self._running,
                "wakePhrase": self._wake_phrase,
                "lastError": self._last_error or (self._detector.last_error if self._detector else ""),
            }

    def _emit_state(self, message: str = "") -> None:
        status = self.status()
        if message:
            status["message"] = message
        events.emit("assistant_state", status)

    def _set_state(self, state: AssistantState, message: str = "") -> None:
        with self._lock:
            self._assistant_state = state
        logger.info("Assistant state: %s%s", state.value, f" ({message})" if message else "")
        self._emit_state(message)

    def _ensure_detector(self) -> WakeWordDetector:
        if self._detector is not None:
            return self._detector

        model_path = os.environ.get("VISIONQUEST_WAKEWORD_MODEL", "").strip()
        if not model_path:
            # Default expected locations for the custom "Wanda, wake up" model.
            candidates = [
                get_resource_path("backend", "models", "vision_wake_up.onnx"),
                os.path.join(str(get_app_data_dir()), "models", "vision_wake_up.onnx"),
            ]
            # Keep order, de-dupe, and prefer existing files.
            seen = set()
            uniq = []
            for c in candidates:
                if c not in seen:
                    seen.add(c)
                    uniq.append(c)
            existing = [c for c in uniq if os.path.exists(c)]
            model_paths = existing if existing else [uniq[0]]
        else:
            model_paths = [
                resolve_wakeword_model_path(path.strip())
                for path in model_path.split(os.pathsep)
                if path.strip()
            ]

        threshold = float(os.environ.get("VISIONQUEST_WAKEWORD_THRESHOLD", "0.5"))
        vad_enabled = os.environ.get("VISIONQUEST_WAKEWORD_VAD", "1").strip().lower() not in {"0", "false", "no", "off"}
        framework = os.environ.get("VISIONQUEST_WAKEWORD_FRAMEWORK", "onnx").strip() or "onnx"
        device_env = os.environ.get("VISIONQUEST_WAKEWORD_DEVICE", "").strip()
        device = int(device_env) if device_env.isdigit() else (device_env or None)

        config = WakeWordConfig(
            model_paths=model_paths,
            inference_framework=framework,
            threshold=threshold,
            enable_vad=vad_enabled,
            device=device,
        )
        self._detector = WakeWordDetector(
            config=config,
            on_detect=self._on_wake_detected,
            on_state_change=self._on_detector_state_change,
        )
        return self._detector

    def _on_detector_state_change(self, state: WakeWordState, message: str) -> None:
        if message:
            self._last_error = message
        # Reflect detector state to frontend without overriding assistant active states.
        self._emit_state(message)

    def start(self) -> dict:
        with self._lock:
            if self._running:
                return self.status()
            self._running = True
            self._enabled = True
            self._stop_event.clear()
        try:
            detector = self._ensure_detector()
            if self._manual_mute:
                detector.mute()
            detector.start()
            self._set_state(AssistantState.SLEEPING, "Waiting for wake phrase")
        except Exception as exc:
            logger.exception("Failed to start wake-word service")
            self._last_error = str(exc)
            self._set_state(AssistantState.SLEEPING, f"Wake-word service error: {exc}")
        return self.status()

    def stop(self) -> dict:
        with self._lock:
            self._running = False
            self._enabled = False
            self._stop_event.set()
            detector = self._detector
        if detector:
            try:
                detector.stop()
            except Exception:
                logger.exception("Error stopping wake-word detector")
        self._set_state(AssistantState.SLEEPING, "Wake-word service stopped")
        return self.status()

    def mute(self) -> dict:
        with self._lock:
            self._manual_mute = True
            detector = self._detector
        if detector:
            detector.mute()
        self._emit_state("Microphone muted")
        return self.status()

    def unmute(self) -> dict:
        with self._lock:
            self._manual_mute = False
            detector = self._detector
            running = self._running
        if detector and running:
            detector.unmute()
        self._emit_state("Microphone unmuted")
        return self.status()

    def toggle_mute(self) -> dict:
        if self._manual_mute:
            return self.unmute()
        return self.mute()

    def _pause_detector_for_stt(self) -> None:
        """Release mic so the existing STT (speech_recognition/PyAudio) can use it."""
        detector = self._detector
        if detector:
            detector.mute()  # stops capture; state becomes MUTED internally
        # Also create pause flag for legacy hotword process compatibility.
        try:
            os.makedirs(os.path.dirname(self._pause_flag), exist_ok=True)
            with open(self._pause_flag, "w", encoding="utf-8"):
                pass
        except Exception:
            logger.exception("Could not create hotword pause flag")
        time.sleep(0.3)

    def _resume_detector_after_stt(self) -> None:
        try:
            if os.path.exists(self._pause_flag):
                os.remove(self._pause_flag)
        except Exception:
            logger.exception("Could not remove hotword pause flag")
        with self._lock:
            should_resume = self._running and self._enabled and not self._manual_mute
            detector = self._detector
        if detector and should_resume:
            detector.unmute()

    def _on_wake_detected(self, model_name: str, score: float) -> None:
        with self._lock:
            if not self._running or not self._enabled or self._manual_mute:
                return
            if self._assistant_state in (AssistantState.ACTIVATING, AssistantState.LISTENING, AssistantState.ACTIVE):
                logger.info("Wake phrase ignored; assistant already %s", self._assistant_state.value)
                return
            # Mark as activating to block duplicate triggers.
            self._assistant_state = AssistantState.ACTIVATING
            t = threading.Thread(target=self._activation_flow, name="vision-activation", daemon=True)
            self._activation_thread = t
            t.start()
        self._emit_state("Wake phrase detected")

    def _activation_flow(self) -> None:
        """Handle wake phrase: greet, then listen for a command."""
        try:
            # Pause wake-word mic capture before using TTS/STT.
            self._pause_detector_for_stt()

            self._set_state(AssistantState.ACTIVATING, "Wake phrase detected")
            events.emit("wake_detected", {"wakePhrase": self._wake_phrase})

            # Play existing assistant sound and show listening UI.
            events.emit("play_sound", {})

            greeting = "Hello! I'm online and ready. How can I help you?"
            try:
                from backend.Engine import db, llm

                name = (db.get_profile().get("name") or "").strip()
                greeting = llm.fast_greeting(name)
            except Exception:
                logger.debug("Could not build the wake greeting", exc_info=True)
            self._set_state(AssistantState.ACTIVATING, greeting)
            events.emit("display_message", {"text": greeting})
            events.emit_message("assistant", greeting, source="wake_greeting")
            _save_chat("assistant", greeting, {"source": "wake_greeting"})

            # Listen for the next command.
            self._listen_for_command()
        except Exception:
            logger.exception("Activation flow failed")
            self._set_state(AssistantState.SLEEPING, "Activation failed")
            self._resume_detector_after_stt()
            self._emit_state()

    def _listen_for_command(self) -> None:
        """Listen for one voice command after wake or when already awake."""
        with self._lock:
            if self._assistant_state == AssistantState.SLEEPING:
                return
            self._assistant_state = AssistantState.LISTENING

        self._emit_state("Listening for your command")
        events.emit("listening_started", {})

        try:
            # Mic is already paused (wake flow) or we pause here.
            # Ensure paused.
            self._pause_detector_for_stt()
            command = talk()
        except Exception:
            logger.exception("Listening failed")
            command = ""

        if not command or not str(command).strip():
            # No command heard; go back to sleeping so wake word is required again.
            # This avoids an always-open mic.
            events.emit("show_hood", {})
            self._set_state(AssistantState.SLEEPING, "No command heard. Waiting for wake phrase.")
            self._resume_detector_after_stt()
            return

        if self._is_stop_command(str(command)):
            self._handle_stop_command(str(command))
            return

        # Process the command.
        self._process_command(str(command).strip())

    def _process_command(self, command: str) -> None:
        from backend.Engine.assistant import (
            begin_command,
            compose_reply,
            is_command_current,
        )

        normalized = command.lower().strip()
        # "Enough" / "stop" cuts the assistant off immediately.
        if self._is_stop_command(normalized):
            self._handle_stop_command(command)
            return
        # Sleep command handling.
        if self._is_sleep_command(normalized):
            self._handle_sleep_command()
            return

        with self._lock:
            self._assistant_state = AssistantState.ACTIVE
        self._emit_state("Processing command")

        token = begin_command()
        _save_chat("user", command, {"source": "wakeword_voice"})
        events.emit_message("user", command, source="wakeword_voice")

        result = ""
        reply_source = "wakeword_command"
        try:
            result, reply_source = compose_reply(command, speak_result=False)
        except Exception as exc:
            logger.exception("Command execution failed")
            result = f"Sorry, I couldn't complete that command: {exc}"
            reply_source = "wakeword_command"

        # A stop command (or a newer request) cancelled this command while it
        # was running. Drop the result and let the stop handler own the UI.
        if not is_command_current(token):
            return

        try:
            if result:
                events.emit("display_message", {"text": str(result)})
                events.emit_message("assistant", str(result), source=reply_source)
                _save_chat("assistant", str(result), {"source": reply_source})
        except Exception:
            logger.debug("Could not publish command result", exc_info=True)

        events.emit("show_hood", {})

        # After handling a command, return to sleeping and resume wake-word detection.
        # This honors "resume local wake-word detection" and keeps privacy (no always-on STT).
        self._set_state(AssistantState.SLEEPING, "Command completed. Waiting for wake phrase.")
        self._resume_detector_after_stt()

    def _is_sleep_command(self, normalized: str) -> bool:
        # Accept natural variants.
        phrases = [
            "vision go to sleep",
            "vision, go to sleep",
            "go to sleep vision",
            "go to sleep",
            "sleep mode",
            "go to standby",
            "standby",
        ]
        cleaned = normalized.replace(".", "").replace("!", "").replace("?", "").strip()
        return cleaned in phrases

    def _is_stop_command(self, normalized: str) -> bool:
        from backend.Engine.assistant import is_stop_command

        return is_stop_command(normalized)

    def _handle_stop_command(self, command: str = "enough") -> None:
        """Cut off speech and return to sleep without talking back."""
        from backend.Engine.assistant import cancel_commands

        cancel_commands()
        _save_chat("user", command, {"source": "voice", "type": "stop_command"})
        events.emit_message("user", command, source="wakeword_voice")
        events.emit("stop_speaking", {"reason": command})
        events.emit("display_message", {"text": "Stopped."})
        events.emit("show_hood", {})
        self._set_state(AssistantState.SLEEPING, "Stopped")
        self._resume_detector_after_stt()

    def _handle_sleep_command(self) -> None:
        _save_chat("user", "go to sleep", {"source": "voice", "type": "sleep_command"})
        msg = "Going to sleep. Say 'Wanda, wake up' when you need me."
        events.emit("display_message", {"text": msg})
        events.emit_message("assistant", msg, source="sleep")
        _save_chat("assistant", msg, {"source": "sleep"})
        events.emit("show_hood", {})
        self._set_state(AssistantState.SLEEPING, "Sleeping")
        self._resume_detector_after_stt()

    def wake_manually(self) -> dict:
        """Manual/UI-triggered wake (same as voice wake)."""
        with self._lock:
            if self._assistant_state != AssistantState.SLEEPING:
                return self.status()
            self._assistant_state = AssistantState.ACTIVATING
            t = threading.Thread(target=self._activation_flow, name="vision-manual-activation", daemon=True)
            self._activation_thread = t
            t.start()
        self._emit_state("Manual wake")
        return self.status()

    def sleep_manually(self) -> dict:
        """Manual/UI-triggered sleep."""
        with self._lock:
            # Don't interrupt mid-STT in a dangerous way; just set state and resume detector.
            self._assistant_state = AssistantState.SLEEPING
        events.emit("show_hood", {})
        self._resume_detector_after_stt()
        self._emit_state("Sleeping")
        return self.status()


_service: Optional[WakeWordService] = None
_service_lock = threading.Lock()


def get_wakeword_service() -> WakeWordService:
    global _service
    with _service_lock:
        if _service is None:
            _service = WakeWordService()
        return _service
