from __future__ import annotations

from fastapi import APIRouter

from server.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def send_message(payload: ChatRequest) -> ChatResponse:
    from Engine.assistant import handle_text_command

    return ChatResponse(**handle_text_command(payload.message, source="text"))


@router.post("/voice", response_model=ChatResponse)
def send_voice_command() -> ChatResponse:
    from Engine.assistant import handle_voice_command

    return ChatResponse(**handle_voice_command())
