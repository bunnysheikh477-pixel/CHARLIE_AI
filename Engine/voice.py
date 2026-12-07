# Optional voice support. Missing packages will disable voice features but allow the app to run.
import logging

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
if pyttsx3 is not None:
    try:
        engine = pyttsx3.init()
        engine.setProperty('rate', 150)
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
            print(f"[Charlie] {text}")
    else:
        print(f"[Charlie] {text}")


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
