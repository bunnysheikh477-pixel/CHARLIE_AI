import base64
import json
import logging
import os
import random
import re
import struct
import subprocess
import time
import urllib.parse
import urllib.request
import webbrowser

try:
    import pvporcupine
except ImportError:
    pvporcupine = None

try:
    import pyaudio
except ImportError:
    pyaudio = None

from backend.Engine.db import find_contact, get_contacts
from backend.Engine.paths import get_app_data_dir, get_resource_path, get_temp_dir
from backend.Engine.voice import speak


def openwebsites(query):
    from backend.Engine import privacy

    if privacy.is_enabled():
        return "Privacy Mode is on. Opening external websites is disabled."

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
        r"^\s*(?:please\s+)?(?:call|dial|phone)(?:\s+to)?\s*",
        "",
        query.strip(),
        count=1,
        flags=re.IGNORECASE,
    ).strip()


def _load_call_settings() -> dict:
    try:
        from backend.Engine import db

        return db.get_call_settings()
    except Exception:
        logging.debug("Could not read call settings", exc_info=True)
        return {}


def normalize_phone(number, country_code="") -> str:
    """Return an E.164-ish phone number using the configured country code."""
    raw = re.sub(r"[^\d+]", "", str(number or ""))
    if not raw:
        return ""
    if raw.startswith("+"):
        return "+" + re.sub(r"\D", "", raw)
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    code = re.sub(r"\D", "", str(country_code or ""))
    if not code:
        return "+" + digits
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith(code) and len(digits) > len(code):
        return "+" + digits
    if digits.startswith("0"):
        digits = digits[1:]
    elif len(digits) == 10:
        pass
    return "+" + code + digits


def _twilio_credentials(settings: dict) -> tuple[str, str, str]:
    sid = (settings.get("twilio_sid") or os.environ.get("TWILIO_ACCOUNT_SID", "")).strip()
    token = (settings.get("twilio_token") or os.environ.get("TWILIO_AUTH_TOKEN", "")).strip()
    from_number = (settings.get("twilio_from") or os.environ.get("TWILIO_FROM_NUMBER", "")).strip()
    return sid, token, from_number


def call_number(number, name: str = "", settings: dict | None = None) -> str:
    """Place a voice call with the configured provider.

    Providers:
      * ``phone_link`` - opens the Windows phone/dialer handler (``tel:`` URL).
      * ``whatsapp``   - opens WhatsApp for the number (voice call button).
      * ``twilio``     - places a real call through the Twilio REST API.

    The function never raises; it returns a human-friendly status message.
    """
    from backend.Engine import privacy

    if privacy.is_enabled():
        message = "Privacy Mode is on. Outbound calls are disabled."
        speak(message)
        return message

    settings = settings or _load_call_settings()
    provider = (settings.get("provider") or "phone_link").strip().lower()
    normalized = normalize_phone(number, settings.get("country_code", "+92"))
    if not normalized:
        message = "Please provide a phone number to call."
        speak(message)
        return message

    label = name or normalized
    spoken = (settings.get("message") or "Hello from Wanda.").strip()

    if provider == "twilio":
        sid, token, from_number = _twilio_credentials(settings)
        if not (sid and token and from_number):
            message = (
                "Twilio calling is not configured yet. Add the Account SID, Auth "
                "Token, and From number in Settings → Calls, or use Phone Link."
            )
            speak(message)
            return message
        try:
            twiml = (
                "<Response><Say voice=\"man\">"
                f"{spoken.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}"
                "</Say></Response>"
            )
            payload = urllib.parse.urlencode(
                {"To": normalized, "From": from_number, "Twiml": twiml}
            ).encode("utf-8")
            request = urllib.request.Request(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                data=payload,
                headers={
                    "Authorization": "Basic "
                    + base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii"),
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                json.loads(response.read().decode("utf-8") or "{}")
        except Exception:
            logging.exception("Twilio call failed for %s", normalized)
            message = f"Unable to call {label} through Twilio. Check the credentials."
            speak(message)
            return message
        message = f"Calling {label} at {normalized}."
        speak(message)
        return message

    if provider == "whatsapp":
        digits = normalized.lstrip("+")
        try:
            # The whatsapp://call scheme starts a voice call in WhatsApp Desktop.
            if os.name == "nt":
                os.startfile(f"whatsapp://call?phone={digits}")  # type: ignore[attr-defined]
            else:
                webbrowser.open(f"https://wa.me/{digits}")
        except Exception:
            logging.exception("Could not open WhatsApp for %s", normalized)
            message = f"Unable to open WhatsApp for {label}."
            speak(message)
            return message
        message = f"Calling {label} on WhatsApp at {normalized}."
        speak(message)
        return message

    # Default: hand the number to the OS phone handler (Phone Link on Windows).
    try:
        if os.name == "nt":
            os.startfile(f"tel:{normalized}")  # type: ignore[attr-defined]
        else:
            webbrowser.open(f"tel:{normalized}")
    except Exception:
        logging.exception("Could not open the dialer for %s", normalized)
        message = (
            f"Unable to open the dialer for {label}. Set the call provider to "
            "WhatsApp or Twilio in Settings → Calls."
        )
        speak(message)
        return message

    message = f"Dialing {label} at {normalized}."
    speak(message)
    return message


def call_contact(contact_name):
    if not contact_name:
        message = "Tell me which contact to call."
        speak(message)
        return message

    contact = find_contact(contact_name)
    if not contact:
        # If the user gave a number instead of a saved contact, dial it directly.
        digit_count = len(re.sub(r"\D", "", contact_name))
        if digit_count >= 6:
            return call_number(contact_name)
        message = (
            f"{contact_name} is not in your phone book. Add them in Settings → "
            "Phone Book, or say: call followed by the number."
        )
        speak(message)
        return message

    name, phone = contact
    return call_number(phone, name)


def call_random_contact():
    contacts = get_contacts()
    if not contacts:
        message = (
            "Your phone book is empty. Add contacts in Settings → Phone Book, or "
            "say: call followed by a number."
        )
        speak(message)
        return message

    name, phone = random.choice(contacts)
    return call_number(phone, name)


def performingtasks(query):
    normalized = re.sub(r"^please\s+", "", query.lower().strip())
    if normalized in (
        "call random person",
        "call to random person",
        "call anyone",
        "call any person",
        "random call",
        "call someone",
    ):
        return call_random_contact()
    # "call +92 300 1234567" or "dial 03001234567".
    number_match = re.search(r"(\+?\d[\d\s\-().]{5,})", query)
    if number_match and len(re.sub(r"\D", "", number_match.group(1))) >= 6:
        return call_number(number_match.group(1))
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
    pause_flag = os.path.join(get_temp_dir(), "hotword_pause")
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
    from backend.Engine import privacy

    if privacy.is_enabled():
        message = "Privacy Mode is on. Online music playback is disabled."
        speak(message)
        return message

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
    sound_file = get_resource_path("frontend", "public", "start_sound.mp3")
    if not os.path.isfile(sound_file):
        sound_file = get_resource_path("frontend", "out", "start_sound.mp3")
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
