from Engine.features  import openwebsites,playmusic,openapps, performingtasks, playmusic, systemcommands
from Engine.voice import speak
# import get_ip,get_location

def run_command(query):
    if not query:
        return "No command received"

    query = query.lower().strip()

    # OPEN WEBSITES
    if "open" in query:
        openwebsites(query)
        speak(f"Opening {query}")
        return f"Opening: {query}"

    # OPEN APPS (notepad, calculator, cmd, paint)
    elif any(app in query for app in ["notepad", "calculator", "calc", "cmd", "paint"]):
        openapps(query)
        speak(f"Opening app")
        return f"Opened app"

    # SYSTEM COMMANDS (shutdown, restart, sleep)
    elif any(cmd in query for cmd in ["shutdown", "restart", "sleep"]):
        systemcommands(query)
        speak(f"Executing system command")
        return f"Executed: {query}"

    elif query.startswith("call ") or " call " in query:
        return performingtasks(query)
    
    elif query.startswith("play ") or " play " in query:
        return playmusic(query)

    elif query.startswith("call to random person") or " call random person" in query:
        return performingtasks("call random person")
     
    else:
        speak("Command not understood")
        return "Sorry, I didn't understand that command"