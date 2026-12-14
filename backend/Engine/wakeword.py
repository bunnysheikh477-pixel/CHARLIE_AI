"""Independent wake-word detection module for Wanda.

Uses openWakeWord for local inference and sounddevice for microphone capture.
Optionally gates detection with Silero VAD to reduce false positives.

The target phrase is "Wanda, wake up" (custom model). No audio is uploaded
or stored; frames are processed in memory and discarded immediately.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class WakeWordState(str, Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    LISTENING = "listening"  # waiting for wake phrase
    MUTED = "muted"
    ERROR = "error"


@dataclass
class WakeWordConfig:
    """Configuration for the wake-word detector.

    model_paths: paths to custom openWakeWord model files (.onnx or .tflite)
        that detect the phrase "Wanda, wake up". At least one must be
        provided unless a built-in model name is explicitly configured.
    inference_framework: "onnx" or "tflite".
    threshold: detection score threshold (0-1).
    cooldown_seconds: minimum seconds between activations.
    sample_rate: microphone sample rate (openWakeWord expects 16000).
    chunk_size: samples per frame (1280 = 80ms at 16kHz, openWakeWord default).
    device: sounddevice input device index/name, or None for default.
    enable_vad: use Silero VAD as a gate before/with wake-word scoring.
    vad_threshold: Silero VAD speech probability threshold.
    vad_window_seconds: how long speech must be present before wake scoring.
    mic_retry_seconds: delay before retrying after microphone failure.
    mic_retry_max_seconds: max backoff delay for mic retries.
    """

    model_paths: list[str] = field(default_factory=list)
    inference_framework: str = "onnx"
    threshold: float = 0.5
    cooldown_seconds: float = 2.0
    sample_rate: int = 16000
    chunk_size: int = 1280
    device: Optional[int | str] = None
    enable_vad: bool = True
    vad_threshold: float = 0.35
    vad_window_seconds: float = 0.0
    mic_retry_seconds: float = 2.0
    mic_retry_max_seconds: float = 30.0


class WakeWordDetector:
    """Local wake-word detector.

    Call `start()` to begin listening in a background thread and `stop()` to
    shut down. The `on_detect` callback is invoked when the wake phrase is
    detected. The `on_state_change` callback receives WakeWordState values.
    """

    def __init__(
        self,
        config: WakeWordConfig,
        on_detect: Optional[Callable[[str, float], None]] = None,
        on_state_change: Optional[Callable[[WakeWordState, str], None]] = None,
    ):
        self.config = config
        self.on_detect = on_detect
        self.on_state_change = on_state_change
        self._state = WakeWordState.STOPPED
        self._state_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._mute_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._model = None
        self._vad_model = None
        self._last_detection = 0.0
        self._last_error = ""

    @property
    def state(self) -> WakeWordState:
        with self._state_lock:
            return self._state

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _set_state(self, state: WakeWordState, message: str = "") -> None:
        with self._state_lock:
            self._state = state
            if message:
                self._last_error = message
        logger.info("Wake-word state: %s%s", state.value, f" ({message})" if message else "")
        if self.on_state_change:
            try:
                self.on_state_change(state, message)
            except Exception:
                logger.exception("Wake-word state callback failed")

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="vision-wakeword", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        self._thread = None
        self._set_state(WakeWordState.STOPPED)

    def mute(self) -> None:
        self._mute_event.set()
        if self.is_running:
            self._set_state(WakeWordState.MUTED)

    def unmute(self) -> None:
        self._mute_event.clear()
        if self.is_running and self.state == WakeWordState.MUTED:
            self._set_state(WakeWordState.LISTENING)

    def toggle_mute(self) -> bool:
        if self._mute_event.is_set():
            self.unmute()
            return False
        self.mute()
        return True

    @property
    def is_muted(self) -> bool:
        return self._mute_event.is_set()

    def _load_model(self):
        try:
            from openwakeword.model import Model as OWWModel
        except ImportError as exc:
            raise RuntimeError(
                "openWakeWord is not installed. Install it with: pip install openwakeword"
            ) from exc

        model_paths = [str(Path(p)) for p in self.config.model_paths if str(p).strip()]
        missing = [p for p in model_paths if not Path(p).exists()]
        if missing:
            raise FileNotFoundError(
                "Wake-word model file(s) not found: "
                + ", ".join(missing)
                + ". Place a custom 'Wanda, wake up' openWakeWord model in the configured path. "
                "See docs/wakeword.md for training instructions."
            )
        if not model_paths:
            raise FileNotFoundError(
                "No wake-word model configured. The exact phrase 'Wanda, wake up' "
                "is not available as a stock openWakeWord model. Provide a custom "
                "model path (e.g. backend/models/vision_wake_up.onnx). "
                "See docs/wakeword.md."
            )

        logger.info("Loading openWakeWord model(s): %s", model_paths)
        kwargs = {
            "wakeword_models": model_paths,
            "inference_framework": self.config.inference_framework,
        }
        # openwakeword >=0.6 uses inference_framework; older versions may differ.
        try:
            self._model = OWWModel(**kwargs)
        except TypeError:
            # Fallback for API variations
            kwargs.pop("inference_framework", None)
            self._model = OWWModel(**kwargs)
        return self._model

    def _load_vad(self):
        if not self.config.enable_vad:
            return None
        try:
            import torch  # noqa: F401
        except Exception:
            logger.warning("Silero VAD unavailable (torch not installed); continuing without VAD.")
            return None
        try:
            # Silero VAD via torch hub; cached locally after first download.
            # This is loaded once at startup, not per-audio-frame upload.
            model, utils = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                trust_repo=True,
                verbose=False,
            )
            self._vad_model = {"model": model, "utils": utils}
            logger.info("Silero VAD loaded.")
            return self._vad_model
        except Exception:
            logger.warning("Could not load Silero VAD; continuing without VAD.", exc_info=True)
            return None

    def _vad_is_speech(self, audio_int16) -> bool:
        """Return True if VAD detects speech or VAD is disabled/unavailable."""
        if not self._vad_model:
            return True
        try:
            import numpy as np
            import torch

            vad = self._vad_model["model"]
            # Silero expects float32 tensor normalized to [-1, 1], 16kHz.
            audio_float = np.frombuffer(audio_int16, dtype=np.int16).astype(np.float32) / 32768.0
            tensor = torch.from_numpy(audio_float)
            # Silero VAD expects specific chunk sizes (512 for 16k, 256 for 8k).
            # Our chunk is 1280; process in 512-sample windows and take max prob.
            window = 512 if self.config.sample_rate == 16000 else 256
            max_prob = 0.0
            for i in range(0, len(tensor), window):
                chunk = tensor[i:i + window]
                if len(chunk) < window:
                    break
                prob = vad(chunk, self.config.sample_rate).item()
                if prob > max_prob:
                    max_prob = prob
            return max_prob >= self.config.vad_threshold
        except Exception:
            # Fail open: don't block wake detection because of VAD errors.
            logger.debug("VAD check failed; treating frame as speech.", exc_info=True)
            return True

    def _run(self) -> None:
        self._set_state(WakeWordState.STARTING)
        try:
            self._load_model()
        except Exception as exc:
            logger.exception("Failed to load wake-word model")
            self._set_state(WakeWordState.ERROR, str(exc))
            return

        self._load_vad()

        try:
            import numpy as np
            import sounddevice as sd
        except ImportError as exc:
            msg = f"Missing dependency: {exc}. Install with: pip install sounddevice numpy"
            logger.error(msg)
            self._set_state(WakeWordState.ERROR, msg)
            return

        retry_delay = self.config.mic_retry_seconds
        while not self._stop_event.is_set():
            if self._mute_event.is_set():
                self._set_state(WakeWordState.MUTED)
                self._stop_event.wait(0.2)
                continue

            stream = None
            try:
                self._set_state(WakeWordState.LISTENING)
                logger.info(
                    "Wake-word listening (device=%s, rate=%s, chunk=%s)",
                    self.config.device,
                    self.config.sample_rate,
                    self.config.chunk_size,
                )
                stream = sd.InputStream(
                    samplerate=self.config.sample_rate,
                    channels=1,
                    dtype="int16",
                    blocksize=self.config.chunk_size,
                    device=self.config.device,
                )
                stream.start()
                retry_delay = self.config.mic_retry_seconds  # reset on success

                while not self._stop_event.is_set():
                    if self._mute_event.is_set():
                        self._set_state(WakeWordState.MUTED)
                        # Keep stream open? Better close to release mic when muted.
                        break

                    try:
                        audio_chunk, overflowed = stream.read(self.config.chunk_size)
                    except Exception as read_exc:
                        # Device disconnect or read failure.
                        raise read_exc

                    if overflowed:
                        logger.debug("Audio buffer overflowed; skipping frame.")

                    # audio_chunk is numpy int16 shape (chunk_size, 1)
                    frame = np.asarray(audio_chunk, dtype=np.int16).reshape(-1)

                    # Optional VAD gate: skip expensive/false-positive scoring on silence.
                    if not self._vad_is_speech(frame.tobytes()):
                        continue

                    # Feed frame to openWakeWord. It expects 16-bit PCM samples.
                    try:
                        prediction = self._model.predict(frame)
                    except Exception:
                        logger.exception("Wake-word prediction failed")
                        continue

                    if not prediction:
                        continue

                    # prediction is a dict of {model_name: score}
                    for name, score in prediction.items():
                        try:
                            score_val = float(score)
                        except Exception:
                            continue
                        if score_val >= self.config.threshold:
                            now = time.monotonic()
                            if now - self._last_detection < self.config.cooldown_seconds:
                                continue
                            self._last_detection = now
                            logger.info("Wake phrase detected (model=%s, score=%.3f)", name, score_val)
                            # Reset model internal state to avoid repeated triggers.
                            try:
                                if hasattr(self._model, "reset"):
                                    self._model.reset()
                            except Exception:
                                pass
                            if self.on_detect:
                                try:
                                    self.on_detect(name, score_val)
                                except Exception:
                                    logger.exception("Wake-word detect callback failed")

            except Exception as exc:
                if self._stop_event.is_set():
                    break
                # Microphone disconnected / unavailable / other error.
                msg = f"Microphone/wake-word error: {exc}"
                logger.warning(msg)
                self._set_state(WakeWordState.ERROR, msg)
                # Wait before retrying, with backoff.
                logger.info("Retrying microphone in %.1fs...", retry_delay)
                waited = 0.0
                while waited < retry_delay and not self._stop_event.is_set():
                    time.sleep(min(0.5, retry_delay - waited))
                    waited += 0.5
                retry_delay = min(retry_delay * 2, self.config.mic_retry_max_seconds)
            finally:
                if stream is not None:
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass

            # If muted, loop back and wait.
            if self._mute_event.is_set() and not self._stop_event.is_set():
                continue

        self._set_state(WakeWordState.STOPPED)
