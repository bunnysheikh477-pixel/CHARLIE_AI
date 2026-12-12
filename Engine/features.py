import logging
import os
import random
import re
import struct
import subprocess
import time
import webbrowser

try:
    import pvporcupine
except ImportError:
    pvporcupine = None

try:
    import pyaudio
except ImportError:
    pyaudio = None

from Engine.db import find_contact, get_contacts
from Engine.paths import get_app_data_dir, get_resource_path
from Engine.voice import speak


def openwebsites(query):
    sites = {
        "youtube": "www.youtube.com",
        "google": "www.google.com",
        "facebook": "www.facebook.com",
        "instagram": "www.instagram.com",
        "whatsapp": "web.whatsapp.com",
        "github": "www.github.com",
        "chatgpt": "chatgpt.com",
        "canva": "www.canva.com",
        "twitter": "www.twitter.com",
        "linkedin": "www.linkedin.com",
        "gemini": "gemini.google.com",
        "claude": "claude.ai",
        "netlify": "www.netlify.com",
        "replit": "replit.com",
        "railway": "railway.app",
        "rills": "rills.io",
        "chrome":"www.chrome.com",
        "huggingface":"huggingface.co",
        "canvas":"canvas.apps.chrome",
        "reactbit":"reactbit.com",
        "chatgpt":"chat.openai.com",
        "gemini":"gemini.google.com",
        
        
    }

    words = set(re.findall(r"[\w.-]+", query.lower()))
    for name, domain in sites.items():
        if name in words:
            if webbrowser.open(f"https://{domain}"):
                return f"Opening {name}."
            return f"Could not open {name}."

    return "Website not found."


def openapps(query):
    apps = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "cmd": "cmd.exe",
        "paint": "mspaint.exe",
    }
    words = set(re.findall(r"[\w.-]+", query.lower()))

    for name, executable in apps.items():
        if name in words:
            subprocess.Popen([executable])
            return f"Opened {name}."

    return "App not found."


def extractcontact_name(query):
    return re.sub(
        r"^\s*(?:please\s+)?call(?:\s+to)?\s*",
        "",
        query.strip(),
        count=1,
        flags=re.IGNORECASE,
    ).strip()


def call_contact(contact_name):
    import pywhatkit

    if not contact_name:
        message = "Tell me which contact to call."
        speak(message)
        return message

    contact = find_contact(contact_name)
    if not contact:
        message = f"{contact_name} not found."
        speak(message)
        return message

    name, phone = contact
    phone = re.sub(r"[^\d+]", "", str(phone))

    try:
        pywhatkit.call(phone)
    except Exception:
        logging.exception("Could not call contact %s", name)
        message = f"Unable to call {name}."
        speak(message)
        return message

    message = f"Calling {name}."
    speak(message)
    return message


def call_random_contact():
    import pywhatkit

    contacts = get_contacts()
    if not contacts:
        message = "No contacts found."
        speak(message)
        return message

    name, phone = random.choice(contacts)
    phone = re.sub(r"[^\d+]", "", str(phone))

    try:
        pywhatkit.call(phone)
    except Exception:
        logging.exception("Could not call a random contact")
        message = f"Unable to call {name}."
        speak(message)
        return message

    message = f"Calling {name}."
    speak(message)
    return message


def performingtasks(query):
    normalized = re.sub(r"^please\s+", "", query.lower().strip())
    if normalized in ("call random person", "call to random person"):
        return call_random_contact()
    return call_contact(extractcontact_name(query))


def systemcommands(query):
    commands = {
        "shutdown": ["shutdown.exe", "/s", "/t", "1"],
        "restart": ["shutdown.exe", "/r", "/t", "1"],
        "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
    }
    words = set(re.findall(r"[\w.-]+", query.lower()))

    for name, command in commands.items():
        if name in words:
            subprocess.Popen(command)
            return f"Executing {name}."

    return "System command not found."


def hotword():
    if pvporcupine is None or pyaudio is None:
        logging.warning("Hotword detection is unavailable: audio dependencies are missing.")
        return

    porcupine = None
    audio = None
    audio_stream = None
    pause_flag = os.path.join(get_app_data_dir(), "temp", "hotword_pause")
    os.makedirs(os.path.dirname(pause_flag), exist_ok=True)

    try:
        porcupine = pvporcupine.create(keywords=["jarvis", "alexa"])
        audio = pyaudio.PyAudio()
        audio_stream = audio.open(
            rate=porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=porcupine.frame_length,
        )

        while True:
            if os.path.exists(pause_flag):
                if audio_stream is not None:
                    audio_stream.close()
                    audio_stream = None
                if audio is not None:
                    audio.terminate()
                    audio = None

                while os.path.exists(pause_flag):
                    time.sleep(0.3)

                audio = pyaudio.PyAudio()
                audio_stream = audio.open(
                    rate=porcupine.sample_rate,
                    channels=1,
                    format=pyaudio.paInt16,
                    input=True,
                    frames_per_buffer=porcupine.frame_length,
                )

            frame = audio_stream.read(
                porcupine.frame_length,
                exception_on_overflow=False,
            )
            pcm = struct.unpack_from("h" * porcupine.frame_length, frame)
            if porcupine.process(pcm) >= 0:
                import pyautogui

                pyautogui.keyDown("win")
                try:
                    pyautogui.press("j")
                    time.sleep(2)
                finally:
                    pyautogui.keyUp("win")
    except Exception:
        logging.exception("Hotword detection stopped")
    finally:
        for resource, method in (
            (audio_stream, "close"),
            (audio, "terminate"),
            (porcupine, "delete"),
        ):
            if resource is not None:
                try:
                    getattr(resource, method)()
                except Exception:
                    logging.exception("Could not release hotword resource")


def playmusic(query):
    import pywhatkit

    try:
        pywhatkit.playonyt(query)
    except Exception:
        logging.exception("Could not play music")
        message = f"Could not play {query}."
        speak(message)
        return message

    message = f"Playing {query} on YouTube."
    speak(message)
    return message


def playassistantsound():
    """Play the assistant start-up sound on the host machine.

    Returns ``True`` when playback started. The browser frontend also plays its
    own copy of the sound, so a missing desktop mixer is never fatal.
    """
    sound_file = get_resource_path("www", "assets", "start_sound.mp3")
    try:
        import pygame
        import pygame.mixer as sound
    except ImportError:
        return False

    try:
        if not sound.get_init():
            sound.init()
        sound.music.load(sound_file)
        sound.music.play()
        return True
    except pygame.error as exc:
        logging.warning("Could not play assistant sound: %s", exc)
        return False
