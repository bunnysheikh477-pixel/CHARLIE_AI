from __future__ import annotations

from fastapi import APIRouter, Query

from server.schemas import HistoryToggleRequest

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/status")
def status() -> dict:
    from Engine import chat_history

    return chat_history.get_history_status()


@router.post("/enabled")
def set_enabled(payload: HistoryToggleRequest) -> dict:
    from Engine import chat_history

    chat_history.set_history_enabled(bool(payload.enabled))
    return chat_history.get_history_status()


@router.get("")
def messages(limit: int = Query(50, ge=1, le=200)) -> dict:
    from Engine import chat_history

    try:
        return {
            "success": True,
            "messages": chat_history.get_recent_messages(limit=int(limit)),
        }
    except Exception as exc:
        return {"success": False, "messages": [], "error": str(exc)}


@router.delete("")
def clear() -> dict:
    from Engine import chat_history

    return {"success": bool(chat_history.clear_history())}
