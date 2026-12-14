from __future__ import annotations

import os

from fastapi import APIRouter

from backend.Engine import db
from backend.server.schemas import (
    CallRequest,
    CallResponse,
    CallSettings,
    CallSettingsUpdate,
)

router = APIRouter(prefix="/api/call", tags=["call"])


def _settings_payload() -> CallSettings:
    values = db.get_call_settings()
    twilio_configured = bool(
        (values.get("twilio_sid") or os.environ.get("TWILIO_ACCOUNT_SID", "")).strip()
        and (values.get("twilio_token") or os.environ.get("TWILIO_AUTH_TOKEN", "")).strip()
        and (values.get("twilio_from") or os.environ.get("TWILIO_FROM_NUMBER", "")).strip()
    )
    return CallSettings(**values, twilio_configured=twilio_configured)


@router.get("/settings", response_model=CallSettings)
def get_settings() -> CallSettings:
    return _settings_payload()


@router.put("/settings", response_model=CallSettings)
def update_settings(payload: CallSettingsUpdate) -> CallSettings:
    db.save_call_settings(payload.model_dump())
    return _settings_payload()


@router.post("", response_model=CallResponse)
def place_call(payload: CallRequest) -> CallResponse:
    from backend.Engine import privacy

    if privacy.is_enabled():
        return CallResponse(
            success=False,
            message="Privacy Mode is on. Outbound calls are disabled.",
        )

    from backend.Engine.features import call_number, call_random_contact
    from backend.Engine.db import find_contact, get_contacts

    target = (payload.target or "").strip()
    if not target:
        return CallResponse(success=False, message="Enter a name or phone number to call.")

    def message_succeeded(message: str) -> bool:
        lowered_message = message.lower()
        return not lowered_message.startswith(
            ("unable", "please provide", "twilio calling is not configured")
        )

    lowered = target.lower()
    if lowered in {
        "random",
        "random person",
        "anyone",
        "any person",
        "someone",
    }:
        contacts = get_contacts()
        if not contacts:
            return CallResponse(
                success=False,
                message=(
                    "Your phone book is empty. Add contacts in Settings → Phone "
                    "Book, or enter a phone number to dial directly."
                ),
            )
        message = call_random_contact()
        return CallResponse(success=message_succeeded(message), message=message)

    import re

    digits = re.sub(r"\D", "", target)
    if len(digits) >= 6 and not re.search(r"[a-zA-Z]", target):
        message = call_number(target)
        return CallResponse(
            success=message_succeeded(message), message=message, number=target
        )

    contact = find_contact(target)
    if contact:
        name, phone = contact
        message = call_number(phone, name)
        return CallResponse(
            success=message_succeeded(message),
            message=message,
            number=phone,
            contact=name,
        )

    message = (
        f"{target} is not in your phone book. Add the contact, or enter a phone "
        "number to dial directly."
    )
    return CallResponse(success=False, message=message)
