from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.Engine import events, privacy

router = APIRouter(prefix="/api/privacy", tags=["privacy"])


class PrivacyModeUpdate(BaseModel):
    enabled: bool


@router.get("")
def get_privacy_mode() -> dict[str, bool]:
    return {"enabled": privacy.is_enabled()}


@router.put("")
def set_privacy_mode(payload: PrivacyModeUpdate) -> dict[str, bool]:
    enabled = privacy.set_enabled(payload.enabled)
    events.emit("privacy_mode", {"enabled": enabled})
    return {"enabled": enabled}
