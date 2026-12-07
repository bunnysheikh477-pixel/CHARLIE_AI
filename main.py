import eel
import os
import logging
import sqlite3
import sys
import time
from Engine.commands import run_command
from Engine.db import add_contact, initialize_database
from Engine.features import playassistantsound
from Engine.paths import get_app_data_dir, get_resource_path
from Engine.voice import speak, talk

AUTH_USERNAME = "owner"


def _authentication_database_path():
    """Keep the existing dev database, but store user data in a writable
    location once the app is packaged."""
    if getattr(sys, "frozen", False):
        return os.path.join(
            get_app_data_dir(),
            "security",
            "database",
            "authentication.db",
        )

    return get_resource_path(
        "settings",
        "security",
        "database",
        "authentication.db",
    )


def run_face_authentication():
    """Run liveness + face verification and return True when access is granted."""
    # Imported lazily so a missing camera/model dependency cannot prevent the
    # rest of the app from loading.
    from settings.security.authentication import AuthenticationSystem

    authenticator = AuthenticationSystem(
        database_path=_authentication_database_path()
    )

    try:
        if not authenticator.has_registered_face(AUTH_USERNAME):
            print("No registered face found. Starting registration...")
            return authenticator.register_face(AUTH_USERNAME)

        return authenticator.authenticate(AUTH_USERNAME)
    finally:
        authenticator.close()


@eel.expose
def allcommands(message=None):
    """Bridge called from frontend.
    If `message` is provided, route to `run_command`.
    Otherwise perform voice listening via `talk()` and route the result.
    Pushes assistant response to the frontend via `eel.DisplayMessage`.
    """
    try:
        if message:
            eel.senderText(message)
            result = run_command(message)
            if result:
                eel.DisplayMessage(result)
                eel.receiverText(result)
            eel.ShowHood()
            return result

        # Pause hotword listener to free microphone for one-shot listening
        pause_flag = os.path.join(get_app_data_dir(), "temp", "hotword_pause")
        try:
            os.makedirs(os.path.dirname(pause_flag), exist_ok=True)
            with open(pause_flag, "w"):
                pass
            time.sleep(0.3)
            cmd = talk()
        finally:
            if os.path.exists(pause_flag):
                os.remove(pause_flag)
        if not cmd:
            return ""
        eel.senderText(cmd)
        result = run_command(cmd)
        if result:
            eel.DisplayMessage(result)
            eel.receiverText(result)
        eel.ShowHood()
        return result
    except Exception as exc:
        logging.exception("Command execution failed")
        message = f"Sorry, I couldn't complete that command: {exc}"
        try:
            eel.DisplayMessage(message)
            eel.receiverText(message)
            eel.ShowHood()
        except Exception:
            logging.exception("Could not display command error")
        return message


@eel.expose
def save_contact(name, phone):
    try:
        add_contact(name, phone)
    except (ValueError, sqlite3.Error) as exc:
        logging.exception("Could not save contact")
        return {"success": False, "message": str(exc)}
    return {"success": True, "message": f"Contact {name.strip()} saved."}


@eel.expose
def start():
    initialize_database()
    eel.init(get_resource_path("www"))
    playassistantsound()

    @eel.expose
    def init():
        time.sleep(2)
        # Hide the loader and show the face-auth animation.
        eel.hideLoader()

        try:
            authenticated = run_face_authentication()
        except Exception:
            logging.exception("Face authentication failed to start")
            authenticated = False

        if not authenticated:
            message = "Access denied. Face verification failed."
            eel.DisplayMessage(message)
            speak(message)
            return

        eel.hideFaceAuth()
        time.sleep(1)
        eel.hideFaceAuthSuccess()
        eel.DisplayMessage("Hello, Welcome Sir.\nI am Charlie.\nHow can I help you")
        speak("Hello, Welcome Sir.\nI am Charlie.\nHow can I help you")
        eel.hideStart()
        playassistantsound()

    os.system('start msedge.exe --app="http://localhost:8000/index.html"')
    eel.start("index.html", mode=None, host="localhost", block=True)
