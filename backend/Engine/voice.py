import importlib.util
import logging
import os

try:
    import pyaudio
except ImportError:
    pyaudio = None

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

engine = None

# The browser frontend speaks every assistant message with its own
# speechSynthesis voice. When the desktop engine speaks the same reply at the
# same time the user hears two overlapping voices (typically one male and one
# female). Server-side TTS therefore defaults to OFF and can be re-enabled with
# VISIONQUEST_SERVER_TTS=1 for headless/desktop-only setups.
_SERVER_TTS_ENV = "VISIONQUEST_SERVER_TTS"

# Persona voice hints are used only when the operating system does not expose
# a gender attribute for its installed voices.
_VOICE_HINTS = {
    "Vision": (
        "david",
        "mark",
        "george",
        "james",
        "daniel",
        "alex",
        "fred",
        "ryan",
        "guy",
        "andrew",
        "brian",
    ),
    "Wanda": (
        "zira",
        "aria",
        "jenny",
        "samantha",
        "susan",
        "hazel",
        "eva",
        "helena",
        "emma",
        "ava",
        "allison",
        "serena",
        "karen",
        "moira",
        "tessa",
        "victoria",
    ),
}

_OPPOSITE_VOICE_HINTS = {
    "Vision": _VOICE_HINTS["Wanda"],
    "Wanda": _VOICE_HINTS["Vision"],
}


def _choose_voice(voices, persona: str, preferred_name: str = ""):
    """Select an installed voice for the active persona."""
    if not voices:
        return None

    if persona == "Vision" and preferred_name:
        preferred = next(
            (
                voice
                for voice in voices
                if preferred_name.lower() in (voice.name or "").lower()
                or preferred_name.lower() in (voice.id or "").lower()
            ),
            None,
        )
        if preferred is not None:
            return preferred

    gender = "male" if persona == "Vision" else "female"
    opposite_gender = "female" if persona == "Vision" else "male"
    hints = _VOICE_HINTS[persona]
    opposite_hints = _OPPOSITE_VOICE_HINTS[persona]

    def label(voice) -> str:
        return f"{voice.name or ''} {voice.id or ''}".lower()

    matched = [
        voice
        for voice in voices
        if str(getattr(voice, "gender", "")).lower() == gender
        or any(hint in label(voice) for hint in hints)
    ]
    if matched:
        return matched[0]

    neutral = [
        voice
        for voice in voices
        if str(getattr(voice, "gender", "")).lower() != opposite_gender
        and not any(hint in label(voice) for hint in opposite_hints)
    ]
    return neutral[0] if neutral else voices[0]


def _active_persona() -> str:
    try:
        from backend.Engine.privacy import assistant_name

        return assistant_name()
    except Exception:
        logging.exception("Could not read the active assistant persona")
        return "Vision"


def server_tts_enabled() -> bool:
    """Return whether the desktop TTS engine may speak."""
    value = os.environ.get(_SERVER_TTS_ENV, "0").strip().lower()
    return value in {"1", "true", "yes", "on"}


def set_server_tts(enabled: bool) -> bool:
    """Enable or disable desktop TTS at runtime (used by settings/API)."""
    os.environ[_SERVER_TTS_ENV] = "1" if enabled else "0"
    return server_tts_enabled()


def _load_env_file():
    from backend.Engine.paths import get_env_file_path

    env_path = get_env_file_path()
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8", errors="ignore") as env_file:
            for line in env_file:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception:
        logging.exception("Could not load voice settings from .env")


if pyttsx3 is not None:
    try:
        _load_env_file()
        engine = pyttsx3.init()
        engine.setProperty(
            "rate",
            int(os.environ.get("VISIONQUEST_VOICE_RATE", "150")),
        )
        engine.setProperty(
            "volume",
            float(os.environ.get("VISIONQUEST_VOICE_VOLUME", "1.0")),
        )

    except Exception as exc:
        print(f"Warning: pyttsx3 failed to initialize: {exc}")
        engine = None


def speak(text, *, force: bool = False):
    """Speak ``text`` on the desktop, if server-side TTS is enabled.

    The browser is the primary speaker, so this is a no-op by default. Pass
    ``force=True`` for diagnostics or the standalone CLI.
    """
    clean = str(text or "").strip()
    if not clean:
        return
    persona = _active_persona()
    if not force and not server_tts_enabled():
        print(f"[{persona}] {clean}")
        return
    if engine is not None:
        try:
            voice = _choose_voice(
                engine.getProperty("voices") or [],
                persona,
                os.environ.get("VISIONQUEST_VOICE_NAME", "David").strip(),
            )
            if voice is not None:
                engine.setProperty("voice", voice.id)
            engine.say(clean)
            engine.runAndWait()
        except Exception:
            logging.exception("Voice output failed")
            print(f"[{persona}] {clean}")
    else:
        print(f"[{persona}] {clean}")


def stop_speaking():
    """Stop any desktop speech that is currently playing (best effort)."""
    if engine is not None:
        try:
            engine.stop()
        except Exception:
            logging.debug("Could not stop desktop speech", exc_info=True)


def offline_speech_recognition_available() -> bool:
    return sr is not None and importlib.util.find_spec("pocketsphinx") is not None


def talk():
    if sr is None:
        speak("Speech recognition is unavailable.")
        return ""
    if pyaudio is None:
        speak("Audio input is unavailable because PyAudio is not installed.")
        return ""

    r = sr.Recognizer()
    try:
        # show available microphones for diagnostics
        # try:
        #     mics = sr.Microphone.list_microphone_names()
        #     print(f"[voice] Available microphones ({len(mics)}): {mics}")
        # except Exception:
        #     pass


        with sr.Microphone() as source:
            print("Listening...")
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
    except sr.WaitTimeoutError:
        speak("No speech detected.")
        return ""
    except Exception as exc:
        logging.exception("Microphone error")
        speak("Unable to access the microphone. Please check your audio device.")
        return ""

    try:
        from backend.Engine import privacy

        if privacy.is_enabled():
            command = r.recognize_sphinx(audio)
        else:
            command = r.recognize_google(audio, language="en-in")
        print(f"User said: {command}")
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that. Please try again.")
        return ""
    except sr.RequestError:
        if privacy.is_enabled():
            logging.exception("Offline speech recognition is unavailable")
            speak(
                "Offline speech recognition is unavailable. Type your command "
                "or install PocketSphinx."
            )
        else:
            logging.exception("Speech recognition service is unavailable")
            speak("Speech recognition is temporarily unavailable.")
        return ""
    return command


if __name__ == '__main__':
    speak("Hello, how can I assist you today?")
    # talk("open chrome")
