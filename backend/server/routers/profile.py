from __future__ import annotations

from fastapi import APIRouter

from backend.Engine import db
from backend.server.schemas import Profile, ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Profile)
def get_profile() -> Profile:
    return Profile(**db.get_profile())


@router.put("", response_model=Profile)
def update_profile(payload: ProfileUpdate) -> Profile:
    return Profile(**db.save_profile(payload.model_dump()))
