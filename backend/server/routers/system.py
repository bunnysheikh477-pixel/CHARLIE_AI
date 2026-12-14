from __future__ import annotations

import sys

from fastapi import APIRouter

from backend.server.schemas import AuthResult, AuthStatus, HealthResponse
from backend.server.services.auth import face_auth_status, run_face_authentication

router = APIRouter(tags=["system"])


@router.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        name="Wanda",
        desktopFeatures=sys.platform == "win32",
    )


@router.get("/api/auth/status", response_model=AuthStatus)
def auth_status() -> AuthStatus:
    return AuthStatus(**face_auth_status())


@router.post("/api/auth/face", response_model=AuthResult)
def auth_face() -> AuthResult:
    return AuthResult(**run_face_authentication())


@router.post("/api/sound/assistant")
def assistant_sound() -> dict:
    from backend.Engine.features import playassistantsound

    return {"success": bool(playassistantsound())}
