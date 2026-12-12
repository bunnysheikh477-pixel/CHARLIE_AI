import re
from typing import Optional

from Engine.features import (
    openapps,
    openwebsites,
    performingtasks,
    playmusic,
    systemcommands,
)
from Engine.voice import speak

# Results that mean "I recognised an intent but could not carry it out". They
# fall through to conversational replies so Grok can still be helpful.
_NOT_FOUND = {
    "website not found.",
    "app not found.",
    "system command not found.",
}


def match_command(query: str) -> Optional[str]:
    """Return the result of a local command, or ``None`` if nothing matched.

    ``None`` tells the caller to fall back to a conversational reply.
    """
    if not query or not query.strip():
        return None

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
        if result.lower() in _NOT_FOUND:
            return None
        speak(result)
        return result

    if words.intersection({"notepad", "calculator", "calc", "cmd", "paint"}):
        result = openapps(normalized)
        if result.lower() in _NOT_FOUND:
            return None
        speak(result)
        return result

    if "open" in words:
        result = openwebsites(normalized)
        if result.lower() in _NOT_FOUND:
            return None
        speak(result)
        return result

    return None


def run_command(query: str) -> str:
    """Run a local command, returning a friendly fallback when nothing matched."""
    result = match_command(query)
    if result is None:
        message = "Sorry, I didn't understand that command."
        speak(message)
        return message
    return result
