from __future__ import annotations

from fastapi import APIRouter, Query

from backend.server.schemas import HistoryFormatUpdate, HistoryToggleRequest

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/status")
def status() -> dict:
    from backend.Engine import chat_history

    return chat_history.get_history_status()


@router.post("/enabled")
def set_enabled(payload: HistoryToggleRequest) -> dict:
    from backend.Engine import chat_history

    chat_history.set_history_enabled(bool(payload.enabled))
    return chat_history.get_history_status()


@router.get("")
def messages(limit: int = Query(50, ge=1, le=200)) -> dict:
    from backend.Engine import chat_history

    try:
        return {
            "success": True,
            "messages": chat_history.get_recent_messages(limit=int(limit)),
        }
    except Exception as exc:
        return {"success": False, "messages": [], "error": str(exc)}


@router.delete("")
def clear() -> dict:
    from backend.Engine import chat_history

    return {"success": bool(chat_history.clear_history())}


@router.get("/format")
def get_format() -> dict:
    from backend.Engine import chat_history

    return {
        "success": True,
        "settings": chat_history.get_format_settings(),
        "availableModes": sorted(chat_history.FORMAT_MODES),
    }


@router.put("/format")
def set_format(payload: HistoryFormatUpdate) -> dict:
    from backend.Engine import chat_history

    return {
        "success": True,
        "settings": chat_history.set_format_settings(payload.mode),
    }


@router.post("/format/run")
def run_format(payload: HistoryFormatUpdate | None = None) -> dict:
    from backend.Engine import chat_history

    mode = payload.mode if payload else None
    return chat_history.format_history(mode, force=True)


@router.get("/weeks")
def weeks(limit: int = Query(20, ge=1, le=100)) -> dict:
    from backend.Engine import chat_history

    return {"success": True, "weeks": chat_history.get_week_summaries(limit=limit)}

