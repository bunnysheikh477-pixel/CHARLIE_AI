from __future__ import annotations

from fastapi import APIRouter

from backend.server.schemas import (
    ChatRequest,
    ChatResponse,
    GreetingResponse,
    StopRequest,
    StopResponse,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/greeting", response_model=GreetingResponse)
def greeting() -> GreetingResponse:
    from backend.Engine.assistant import greeting_reply

    return GreetingResponse(**greeting_reply())


@router.post("/new", response_model=GreetingResponse)
def new_chat() -> GreetingResponse:
    from backend.Engine.assistant import new_conversation

    return GreetingResponse(**new_conversation())


@router.post("/stop", response_model=StopResponse)
def stop(payload: StopRequest | None = None) -> StopResponse:
    from backend.Engine.assistant import stop_assistant

    reason = (payload.reason if payload else "") or "enough"
    return StopResponse(**stop_assistant(reason=reason))


@router.post("", response_model=ChatResponse)
def send_message(payload: ChatRequest) -> ChatResponse:
    from backend.Engine.assistant import handle_text_command

    return ChatResponse(**handle_text_command(payload.message, source="text"))


@router.post("/voice", response_model=ChatResponse)
def send_voice_command() -> ChatResponse:
    from backend.Engine.assistant import handle_voice_command

    return ChatResponse(**handle_voice_command())

