import re
from typing import Optional

from backend.Engine.features import (
    openapps,
    openwebsites,
    performingtasks,
    playmusic,
    systemcommands,
)
from backend.Engine.voice import speak

# Results that mean "I recognised an intent but could not carry it out". They
# fall through to conversational replies so Grok can still be helpful.
_NOT_FOUND = {
    "website not found.",
    "app not found.",
    "system command not found.",
}

_NOTEPAD_ESSAY_PATTERNS = (
    (
        r"^(?:please\s+)?(?:write|create|make|prepare)\s+(?:me\s+)?"
        r"(?:an?\s+)?essay\s+(?:in|on)\s+notepad\s+(?:the\s+)?"
        r"essay\s+(?:about|on)\s+(.+)$"
    ),
    (
        r"^(?:please\s+)?(?:write|create|make|prepare)\s+(?:me\s+)?"
        r"(?:an?\s+)?essay\s+(?:in|on)\s+notepad\s+"
        r"(?:about|on|regarding)\s+(.+)$"
    ),
    (
        r"^(?:please\s+)?(?:write|create|make|prepare)\s+(?:me\s+)?"
        r"(?:an?\s+)?essay\s+(?:about|on|regarding)\s+(.+?)\s+"
        r"(?:in|on)\s+notepad$"
    ),
)


def match_command(query: str, *, speak_result: bool = True) -> Optional[str]:
    """Return the result of a local command, or ``None`` if nothing matched.

    ``None`` tells the caller to fall back to a conversational reply. Set
    ``speak_result`` to ``False`` when the client handles speech itself.
    """
    if not query or not query.strip():
        return None

    normalized = query.lower().strip()
    words = set(re.findall(r"[\w.-]+", normalized))
    command_text = re.sub(r"^please\s+", "", normalized)
    from backend.Engine import events, privacy

    privacy_request = privacy.command_mode(normalized)
    if privacy_request is not None:
        privacy.set_enabled(privacy_request)
        events.emit("privacy_mode", {"enabled": privacy_request})
        if privacy_request:
            return (
                "Privacy Mode is on. Optional external integrations are paused; "
                "your device and system network settings are unchanged."
            )
        return "Privacy Mode is off. Optional external integrations are available again."

    if re.match(r"^call\b", command_text):
        return performingtasks(normalized)

    if normalized.startswith("play "):
        return playmusic(query.strip()[5:].strip())

    essay_topic = next(
        (
            match.group(1).strip().rstrip(".!?;:,")
            for pattern in _NOTEPAD_ESSAY_PATTERNS
            if (
                match := re.match(
                    pattern,
                    command_text,
                    flags=re.IGNORECASE | re.DOTALL,
                )
            )
        ),
        None,
    )
    if essay_topic:
        from backend.Engine import llm
        from backend.Engine.pc_control import pc_access_enabled, write_notepad_note

        if not pc_access_enabled():
            return "PC access is disabled. Enable it in Settings → PC Access."
        if privacy.is_enabled():
            return "I can't generate an essay while Privacy Mode is on."

        essay = llm.generate_essay(essay_topic)
        if not essay:
            return "I couldn't generate the essay. Check the chat connection and try again."
        note = write_notepad_note(essay)
        if note.get("error"):
            return str(note["error"])
        return f"Wrote your essay and opened it in Notepad: {note['path']}."

    if (
        "news" in words
        or "headlines" in words
        or "briefing" in words
    ):
        from backend.Engine.news import get_daily_news

        topic = "world"
        for candidate in ("pakistan", "india", "tech", "business", "sports"):
            if candidate in normalized:
                topic = candidate
                break
        if "ai" in words or "artificial intelligence" in normalized:
            topic = "ai"
        data = get_daily_news(topic, 5)
        items = data.get("items") or []
        if items:
            lines = [f"{index + 1}. {item['title']}" for index, item in enumerate(items[:4])]
            label = topic if topic != "world" else "top"
            result = "Here are today's " + label + " headlines: " + " ".join(lines)
            if speak_result:
                speak(result)
            return result
        return None

    # Local PC control: files, folders, shell, screenshots, processes, etc.
    from backend.Engine.pc_control import handle_pc_command

    pc_result = handle_pc_command(query)
    if pc_result is not None:
        if speak_result:
            speak(pc_result)
        return pc_result

    command_words = command_text.split()
    if command_words and command_words[0] in ("shutdown", "restart", "sleep"):
        result = systemcommands(command_text)
        if result.lower() in _NOT_FOUND:
            return None
        if speak_result:
            speak(result)
        return result

    if words.intersection({"notepad", "calculator", "calc", "cmd", "paint"}):
        from backend.Engine.pc_control import pc_access_enabled

        if not pc_access_enabled():
            return "PC access is disabled. Enable it in Settings → PC Access."
        result = openapps(normalized)
        if result.lower() in _NOT_FOUND:
            return None
        if speak_result:
            speak(result)
        return result

    if "open" in words:
        result = openwebsites(normalized)
        if result.lower() in _NOT_FOUND:
            return None
        if speak_result:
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
