"""Chat history persistence for Wanda (MongoDB).

Stores chat messages in MongoDB when enabled. Designed to be fail-safe:
if MongoDB is unavailable, the assistant continues to work normally.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

_client = None
_collection = None
_enabled_cache: Optional[bool] = None
_last_auto_check = 0.0
AUTO_CHECK_INTERVAL_SECONDS = 60 * 60
FORMAT_MODES = {"off", "archive", "clear"}



def _load_env_file():
    """Minimal .env loader (no dependency on python-dotenv)."""
    from backend.Engine.paths import get_env_file_path

    env_path = get_env_file_path()
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception:
        logger.debug("Could not load .env file", exc_info=True)


def _get_setting_path():
    # Store local preference alongside app data.
    try:
        from backend.Engine.paths import get_app_data_dir
        base = get_app_data_dir()
    except Exception:
        base = os.getcwd()
    path = os.path.join(str(base), "settings")
    os.makedirs(path, exist_ok=True)
    return os.path.join(path, "chat_history_setting.txt")


def is_history_enabled() -> bool:
    """Return whether chat history saving is enabled.

    Default: enabled when MONGODB_URI is configured.
    Can be overridden by local setting file ('1' or '0').
    """
    from backend.Engine import privacy

    if privacy.is_enabled():
        return False

    _load_env_file()
    setting_path = _get_setting_path()
    if os.path.exists(setting_path):
        try:
            value = open(setting_path, "r", encoding="utf-8").read().strip()
            if value in {"0", "false", "off", "no"}:
                return False
            if value in {"1", "true", "on", "yes"}:
                return bool(os.environ.get("MONGODB_URI", "").strip())
        except Exception:
            pass
    return bool(os.environ.get("MONGODB_URI", "").strip())


def set_history_enabled(enabled: bool) -> bool:
    setting_path = _get_setting_path()
    with open(setting_path, "w", encoding="utf-8") as f:
        f.write("1" if enabled else "0")
    return is_history_enabled()


# ---------------------------------------------------------------------------
# Weekly formatting
# ---------------------------------------------------------------------------

def _get_format_path() -> str:
    # Live next to chat_history_setting.txt inside <app-data>/settings.
    return os.path.join(os.path.dirname(_get_setting_path()), "history_format_setting.json")


def _week_key(value: datetime) -> str:
    iso = value.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _as_utc(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return None


def get_format_settings() -> dict[str, str]:
    """Return the weekly history formatting preference."""
    defaults = {"mode": "off", "lastRun": "", "lastWeek": ""}
    path = _get_format_path()
    if not os.path.exists(path):
        return dict(defaults)
    try:
        data = json.loads(open(path, "r", encoding="utf-8").read() or "{}")
    except Exception:
        logger.debug("Could not read history format settings", exc_info=True)
        return dict(defaults)
    settings = dict(defaults)
    if data.get("mode") in FORMAT_MODES:
        settings["mode"] = data["mode"]
    settings["lastRun"] = str(data.get("lastRun") or "")
    settings["lastWeek"] = str(data.get("lastWeek") or "")
    return settings


def set_format_settings(mode: str = "off") -> dict[str, str]:
    if mode not in FORMAT_MODES:
        mode = "off"
    settings = get_format_settings()
    settings["mode"] = mode
    path = _get_format_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(settings, handle)
    return settings


def _format_previous_weeks() -> dict[str, Any]:
    """Archive every completed week into ``chat_history_weeks`` and remove the
    raw messages for those weeks."""
    col = _get_collection()
    now = datetime.now(timezone.utc)
    current_week = _week_key(now)

    groups: dict[str, list[dict[str, Any]]] = {}
    for doc in col.find({}):
        created = _as_utc(doc.get("created_at"))
        if created is None:
            continue
        key = _week_key(created)
        if key >= current_week:
            continue
        groups.setdefault(key, []).append(doc)

    if not groups:
        return {"formattedWeeks": 0, "archivedMessages": 0}

    weeks = col.database["chat_history_weeks"]
    archived = 0
    for key, docs in groups.items():
        docs.sort(key=lambda item: _as_utc(item.get("created_at")) or now)
        user_count = sum(1 for item in docs if item.get("role") == "user")
        assistant_count = sum(1 for item in docs if item.get("role") == "assistant")
        transcript_lines = [
            f"{item.get('role', 'system')}: {str(item.get('text', '')).strip()}"
            for item in docs
        ]
        transcript = "\n".join(transcript_lines)
        if len(transcript) > 6000:
            transcript = transcript[-6000:]
        first_at = _as_utc(docs[0].get("created_at")) or now
        last_at = _as_utc(docs[-1].get("created_at")) or now
        weeks.update_one(
            {"week": key},
            {
                "$set": {
                    "week": key,
                    "message_count": len(docs),
                    "user_messages": user_count,
                    "assistant_messages": assistant_count,
                    "first_at": first_at,
                    "last_at": last_at,
                    "transcript": transcript,
                    "formatted_at": now,
                }
            },
            upsert=True,
        )
        col.delete_many({"_id": {"$in": [item["_id"] for item in docs]}})
        archived += len(docs)

    return {"formattedWeeks": len(groups), "archivedMessages": archived}


def format_history(mode: Optional[str] = None, *, force: bool = False) -> dict[str, Any]:
    """Format completed weeks of chat history.

    ``archive`` writes a weekly digest and deletes the raw messages for those
    weeks. ``clear`` simply removes them. ``off`` does nothing unless ``force``
    is set (the manual "Format now" button archives).
    """
    settings = get_format_settings()
    selected = mode or settings.get("mode", "off")
    if selected not in FORMAT_MODES:
        selected = "off"
    if selected == "off" and not force:
        return {
            "success": True,
            "mode": selected,
            "formattedWeeks": 0,
            "archivedMessages": 0,
            "message": "Weekly formatting is off.",
        }
    if not is_history_enabled():
        return {
            "success": False,
            "mode": selected,
            "formattedWeeks": 0,
            "archivedMessages": 0,
            "message": "Chat history is disabled. Enable it before formatting.",
        }

    effective = "archive" if selected == "off" and force else selected
    try:
        col = _get_collection()
        if effective == "clear":
            now = datetime.now(timezone.utc)
            current_week = _week_key(now)
            removed = 0
            for doc in list(col.find({})):
                created = _as_utc(doc.get("created_at"))
                if created is not None and _week_key(created) < current_week:
                    col.delete_one({"_id": doc["_id"]})
                    removed += 1
            result = {"formattedWeeks": 0, "archivedMessages": removed}
        else:
            result = _format_previous_weeks()
        now_iso = datetime.now(timezone.utc).isoformat()
        settings["lastRun"] = now_iso
        settings["lastWeek"] = _week_key(datetime.now(timezone.utc))
        path = _get_format_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(settings, handle)
        return {
            "success": True,
            "mode": effective,
            "formattedWeeks": result["formattedWeeks"],
            "archivedMessages": result["archivedMessages"],
            "message": (
                f"Formatted {result['formattedWeeks']} week(s) and processed "
                f"{result['archivedMessages']} message(s)."
            ),
            "lastRun": now_iso,
        }
    except Exception as exc:
        logger.warning("Could not format chat history: %s", exc)
        return {
            "success": False,
            "mode": effective,
            "formattedWeeks": 0,
            "archivedMessages": 0,
            "message": f"Could not format chat history: {exc}",
        }


def maybe_auto_format() -> None:
    """Run the weekly formatter when enabled and the ISO week has changed."""
    global _last_auto_check
    now_ts = time.time()
    if now_ts - _last_auto_check < AUTO_CHECK_INTERVAL_SECONDS:
        return
    _last_auto_check = now_ts
    try:
        settings = get_format_settings()
        if settings.get("mode") not in {"archive", "clear"}:
            return
        if not is_history_enabled():
            return
        current_week = _week_key(datetime.now(timezone.utc))
        if settings.get("lastWeek") == current_week:
            return
        format_history(settings["mode"])
    except Exception:
        logger.debug("Automatic history formatting failed", exc_info=True)


def get_week_summaries(limit: int = 20) -> list[dict[str, Any]]:
    """Return archived weekly digests, newest first."""
    if not is_history_enabled():
        return []
    try:
        col = _get_collection()
        weeks = col.database["chat_history_weeks"]
        cursor = weeks.find({}, {"_id": 0, "transcript": 0}).sort("week", -1).limit(
            max(1, min(limit, 100))
        )
        items = list(cursor)
        for item in items:
            for field in ("first_at", "last_at", "formatted_at"):
                value = item.get(field)
                if hasattr(value, "isoformat"):
                    item[field] = value.isoformat()
        return items
    except Exception:
        logger.debug("Could not read weekly summaries", exc_info=True)
        return []



def _get_collection():
    global _client, _collection
    from backend.Engine import privacy

    if privacy.is_enabled():
        raise RuntimeError("Privacy Mode is on; cloud chat history is disabled.")

    if _collection is not None:
        return _collection

    _load_env_file()
    uri = os.environ.get("MONGODB_URI", "").strip()
    if not uri:
        raise RuntimeError("MONGODB_URI is not configured")

    try:
        from pymongo import MongoClient
    except Exception as exc:
        raise RuntimeError("pymongo is not installed") from exc

    db_name = os.environ.get("MONGODB_DB_NAME", "visionquest").strip() or "visionquest"
    collection_name = os.environ.get("MONGODB_CHAT_COLLECTION", "chat_history").strip() or "chat_history"

    _client = MongoClient(uri, serverSelectionTimeoutMS=2000, connectTimeoutMS=2000)
    # Force a quick connection check.
    _client.admin.command("ping")
    db = _client[db_name]
    _collection = db[collection_name]
    # Helpful indexes (idempotent).
    try:
        _collection.create_index("created_at")
        _collection.create_index([("session_id", 1), ("created_at", 1)])
    except Exception:
        pass
    logger.info("MongoDB chat history connected (db=%s, collection=%s)", db_name, collection_name)
    return _collection


def close_connection() -> None:
    """Close the MongoDB client when privacy mode pauses cloud history."""
    global _client, _collection
    client = _client
    _client = None
    _collection = None
    if client is not None:
        client.close()


def _is_connection_error(exc: Exception) -> bool:
    name = type(exc).__name__
    return "ServerSelectionTimeout" in name or "Connection" in name or "NetworkTimeout" in name or "AutoReconnect" in name


def save_chat_message(role: str, text: str, session_id: str = "", meta: Optional[dict[str, Any]] = None) -> bool:
    """Save a chat message to MongoDB. Returns True on success."""
    text = (text or "").strip()
    role = (role or "").strip().lower()
    if not text or role not in {"user", "assistant", "system"}:
        return False
    if not is_history_enabled():
        return False

    # Once an hour, check whether a new week started and archive the previous one
    # if the user enabled weekly formatting.
    maybe_auto_format()

    doc = {
        "role": role,
        "text": text,
        "session_id": session_id or "default",
        "meta": meta or {},
        "created_at": datetime.now(timezone.utc),
    }
    try:
        col = _get_collection()
        col.insert_one(doc)
        return True
    except Exception as exc:
        # Reset client so next attempt can reconnect.
        global _client, _collection
        _client = None
        _collection = None
        if _is_connection_error(exc):
            logger.warning("Chat history unavailable: %s", exc)
        else:
            logger.exception("Failed to save chat history message")
        return False


def get_recent_messages(limit: int = 50, session_id: str = "") -> list[dict[str, Any]]:
    if not is_history_enabled():
        return []
    try:
        col = _get_collection()
        query = {"session_id": session_id} if session_id else {}
        cursor = col.find(query, {"_id": 0}).sort("created_at", -1).limit(max(1, min(limit, 200)))
        items = list(cursor)
        items.reverse()
        # Make datetime JSON-friendly for eel.
        for item in items:
            dt = item.get("created_at")
            if hasattr(dt, "isoformat"):
                item["created_at"] = dt.isoformat()
        return items
    except Exception as exc:
        if _is_connection_error(exc):
            logger.warning("Chat history unavailable: %s", exc)
        else:
            logger.exception("Failed to fetch chat history")
        return []


def clear_history(session_id: str = "") -> bool:
    if not is_history_enabled():
        return False
    try:
        col = _get_collection()
        query = {"session_id": session_id} if session_id else {}
        col.delete_many(query)
        if not session_id:
            # "Clean history" in the UI clears both the raw log and the weekly
            # digests so nothing stale remains.
            try:
                col.database["chat_history_weeks"].delete_many({})
            except Exception:
                logger.debug("Could not clear weekly summaries", exc_info=True)
        return True
    except Exception as exc:
        if _is_connection_error(exc):
            logger.warning("Chat history unavailable: %s", exc)
        else:
            logger.exception("Failed to clear chat history")
        return False


def get_history_status() -> dict[str, Any]:
    _load_env_file()
    uri_configured = bool(os.environ.get("MONGODB_URI", "").strip())
    enabled = is_history_enabled()
    status = {
        "enabled": enabled,
        "uriConfigured": uri_configured,
        "dbName": os.environ.get("MONGODB_DB_NAME", "visionquest"),
        "collection": os.environ.get("MONGODB_CHAT_COLLECTION", "chat_history"),
    }
    if enabled:
        try:
            _get_collection()
            status["connected"] = True
        except Exception as exc:
            status["connected"] = False
            status["error"] = str(exc)
    else:
        status["connected"] = False
    return status
