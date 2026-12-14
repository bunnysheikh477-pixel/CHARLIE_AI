import os
import multiprocessing
import logging
import socket
import sys
from pathlib import Path

from backend.Engine.paths import (
    get_app_data_dir,
    get_resource_path,
    get_temp_dir,
    resolve_wakeword_model_path,
)

APP_DATA_DIR = get_app_data_dir()
os.chdir(APP_DATA_DIR)
TEMP_DIR = get_temp_dir()
os.makedirs(os.path.join(APP_DATA_DIR, "logs"), exist_ok=True)

# Configure logging early.
LOG_PATH = os.path.join(APP_DATA_DIR, "logs", "visionquest.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

# Legacy pause flag used by the voice pipeline.
HOTWORD_PAUSE_FLAG = os.path.join(TEMP_DIR, "hotword_pause")
WAKEWORD_LOCK_PORT = int(os.environ.get("VISIONQUEST_WAKEWORD_LOCK_PORT", "52891"))


def _acquire_single_instance_lock():
    """Prevent duplicate Wanda/wake-word service instances.

    Uses a localhost TCP socket bind which is released automatically by the OS
    when the process exits (including crashes).
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # On Windows, SO_REUSEADDR can allow rebind; avoid it for uniqueness.
        sock.bind(("127.0.0.1", WAKEWORD_LOCK_PORT))
        sock.listen(1)
        return sock
    except OSError:
        sock.close()
        return None


def start_jarvis():
    print("Wanda is ON")
    logging.info("Starting Wanda GUI process")
    from backend.main import start

    start()


def start_wakeword_process():
    """Standalone wake-word process (used only when running wake-word separately).

    The normal desktop app starts wake-word detection inside the API process so
    it can publish state to the Next.js frontend. This entry point is kept for
    Windows startup/background service use.
    """
    logging.info("Starting standalone wake-word process")
    from backend.Engine.wakeword import WakeWordConfig, WakeWordDetector

    model_path = os.environ.get("VISIONQUEST_WAKEWORD_MODEL", "").strip()
    if not model_path:
        candidates = [
            get_resource_path("backend", "models", "vision_wake_up.onnx"),
            os.path.join(str(APP_DATA_DIR), "models", "vision_wake_up.onnx"),
        ]
        existing = [c for c in candidates if os.path.exists(c)]
        model_paths = existing if existing else [candidates[0]]
    else:
        model_paths = [
            resolve_wakeword_model_path(path.strip())
            for path in model_path.split(os.pathsep)
            if path.strip()
        ]
    threshold = float(os.environ.get("VISIONQUEST_WAKEWORD_THRESHOLD", "0.5"))
    vad_enabled = os.environ.get("VISIONQUEST_WAKEWORD_VAD", "1").strip().lower() not in {"0", "false", "no", "off"}
    framework = os.environ.get("VISIONQUEST_WAKEWORD_FRAMEWORK", "onnx").strip() or "onnx"

    def on_detect(name, score):
        logging.info("Wake phrase detected in standalone process: %s score=%.3f", name, score)
        # Create a signal file the GUI can observe if needed.
        signal = Path(TEMP_DIR) / "wake_detected"
        try:
            signal.write_text(f"{name}:{score}:{os.getpid()}", encoding="utf-8")
        except Exception:
            logging.exception("Could not write wake signal")

    detector = WakeWordDetector(
        config=WakeWordConfig(
            model_paths=model_paths,
            inference_framework=framework,
            threshold=threshold,
            enable_vad=vad_enabled,
        ),
        on_detect=on_detect,
    )
    detector.start()
    try:
        while detector.is_running:
            import time

            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        detector.stop()


if __name__ == "__main__":
    multiprocessing.freeze_support()

    lock = _acquire_single_instance_lock()
    if lock is None:
        logging.warning("Wanda is already running (instance lock held). Exiting.")
        print("Wanda is already running.")
        sys.exit(0)

    # Clean stale pause flag from a previous crash.
    try:
        if os.path.exists(HOTWORD_PAUSE_FLAG):
            os.remove(HOTWORD_PAUSE_FLAG)
    except Exception:
        logging.exception("Could not remove stale hotword pause flag")

    mode = (os.environ.get("VISIONQUEST_MODE") or "").strip().lower()
    if mode == "wakeword":
        # Standalone wake-word-only mode (for background startup).
        start_wakeword_process()
        sys.exit(0)

    gui_process = multiprocessing.Process(target=start_jarvis)
    gui_process.start()
    gui_process.join()

    print("System is shutting down...")
