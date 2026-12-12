"""Chat history persistence for Vision (MongoDB).

Stores chat messages in MongoDB when enabled. Designed to be fail-safe:
if MongoDB is unavailable, the assistant continues to work normally.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

_client = None
_collection = None
_enabled_cache: Optional[bool] = None


def _load_env_file():
    """Minimal .env loader (no dependency on python-dotenv)."""
    env_path = os.path.join(os.getcwd(), ".env")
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
        from Engine.paths import get_app_data_dir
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


def _get_collection():
    global _client, _collection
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
