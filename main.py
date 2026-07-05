import eel
import os
from Engine.commands import run_command
import subprocess, time
from Engine.features import playassistantsound
from Engine.voice import speak, talk

@eel.expose
def allcommands(message=None):
    """Bridge called from frontend.
    If `message` is provided, route to `run_command`.
    Otherwise perform voice listening via `talk()` and route the result.
    Pushes assistant response to the frontend via `eel.DisplayMessage`.
    """
    try:
        if message:
            result = run_command(message)
            if result:
                eel.DisplayMessage(result)
            try:
                eel.ShowHood()
            except Exception:
                pass
            return result

        # Pause hotword listener to free microphone for one-shot listening
        pause_flag = os.path.join(os.path.dirname(__file__), 'temp', 'hotword_pause')
        try:
            try:
                open(pause_flag, 'w').close()
            except Exception:
                pass
            # give hotword process a moment to release the device
            time.sleep(0.3)
            cmd = talk()
        finally:
            try:
                if os.path.exists(pause_flag):
                    os.remove(pause_flag)
            except Exception:
                pass
        if not cmd:
            return ""
        result = run_command(cmd)
        if result:
            eel.DisplayMessage(result)
        try:
            eel.ShowHood()
        except Exception:
            pass
        return result
    except Exception as exc:
        print(f"Error in allcommands: {exc}")
        return ""


@eel.expose
def start():
    eel.init('www')
    playassistantsound()

    @eel.expose
    def init():
        time.sleep(5)
        eel.hideLoader()
        eel.DisplayMessage("Hello, Welcome Sir.\nI am Charlie.\nHow can I help you")
        speak("Hello, Welcome Sir.\nI am Charlie.\nHow can I help you")
        eel.hideStart()
        playassistantsound()

    os.system('start msedge.exe --app="http://localhost:8000/index.html"')
    eel.start('index.html', mode=None, host='localhost', block=True)
