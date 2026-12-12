# Optional voice support. Missing packages will disable voice features but allow the app to run.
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


def _load_env_file():
    env_path = os.path.join(os.getcwd(), ".env")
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

        voice_name = os.environ.get("VISIONQUEST_VOICE_NAME", "Zira").strip()
        if voice_name:
            matched_voice = next(
                (
                    voice
                    for voice in engine.getProperty("voices")
                    if voice_name.lower() in (voice.name or "").lower()
                    or voice_name.lower() in (voice.id or "").lower()
                ),
                None,
            )
            if matched_voice is not None:
                engine.setProperty("voice", matched_voice.id)
    except Exception as exc:
        print(f"Warning: pyttsx3 failed to initialize: {exc}")
        engine = None


def speak(text):
    if engine is not None:
        try:
            engine.say(text)
            engine.runAndWait()
        except Exception:
            logging.exception("Voice output failed")
            print(f"[Vision] {text}")
    else:
        print(f"[Vision] {text}")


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
        command = r.recognize_google(audio, language='en-in')
        print(f"User said: {command}")
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that. Please try again.")
        return ""
    except sr.RequestError:
        logging.exception("Speech recognition service is unavailable")
        speak("Speech recognition is temporarily unavailable.")
        return ""
    return command


if __name__ == '__main__':
    speak("Hello, how can I assist you today?")
    # talk("open chrome")
