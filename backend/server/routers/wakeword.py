from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.server.schemas import MuteRequest

router = APIRouter(prefix="/api/wakeword", tags=["wakeword"])


@router.get("/status")
def status() -> dict[str, Any]:
    from backend.Engine.assistant import wakeword_status

    return wakeword_status()


@router.post("/start")
def start() -> dict[str, Any]:
    from backend.Engine.assistant import start_wakeword_service

    return start_wakeword_service()


@router.post("/stop")
def stop() -> dict[str, Any]:
    from backend.Engine.assistant import stop_wakeword_service

    return stop_wakeword_service()


@router.post("/mute")
def mute(payload: MuteRequest) -> dict[str, Any]:
    from backend.Engine.assistant import set_wakeword_mute

    return set_wakeword_mute(payload.muted)


@router.post("/toggle-mute")
def toggle_mute() -> dict[str, Any]:
    from backend.Engine.assistant import toggle_wakeword_mute

    return toggle_wakeword_mute()


@router.post("/wake")
def wake() -> dict[str, Any]:
    from backend.Engine.assistant import wake_vision_manual

    return wake_vision_manual()


@router.post("/sleep")
def sleep() -> dict[str, Any]:
    from backend.Engine.assistant import sleep_vision_manual

    return sleep_vision_manual()
