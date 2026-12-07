import re

from Engine.features import (
    openapps,
    openwebsites,
    performingtasks,
    playmusic,
    systemcommands,
)
from Engine.voice import speak


def run_command(query):
    if not query or not query.strip():
        return "No command received."

    normalized = query.lower().strip()
    words = set(re.findall(r"[\w.-]+", normalized))

    command_text = re.sub(r"^please\s+", "", normalized)
    if re.match(r"^call\b", command_text):
        return performingtasks(normalized)
    if normalized.startswith("play "):
        return playmusic(query.strip()[5:].strip())
    command_words = command_text.split()
    if command_words and command_words[0] in ("shutdown", "restart", "sleep"):
        result = systemcommands(command_text)
        speak(result)
        return result
    if words.intersection({"notepad", "calculator", "calc", "cmd", "paint"}):
        result = openapps(normalized)
        speak(result)
        return result
    if "open" in words:
        result = openwebsites(normalized)
        speak(result)
        return result

    message = "Sorry, I didn't understand that command."
    speak(message)
    return message
