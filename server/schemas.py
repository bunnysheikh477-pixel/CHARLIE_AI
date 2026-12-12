"""Pydantic request/response models for the Vision API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = ""


class ChatResponse(BaseModel):
    userMessage: str = ""
    reply: str = ""
    sleeping: bool = False


class GreetingResponse(BaseModel):
    text: str = ""
    name: str = ""


class MuteRequest(BaseModel):
    muted: bool = True


class HistoryToggleRequest(BaseModel):
    enabled: bool = True


class ContactCreate(BaseModel):
    name: str = Field(min_length=1)
    phone: str = Field(min_length=1)


class Contact(BaseModel):
    id: int
    name: str
    phone: str


class ContactListResponse(BaseModel):
    success: bool = True
    contacts: list[Contact] = Field(default_factory=list)


class ActionResponse(BaseModel):
    success: bool = True
    message: str = ""


class SystemCommandCreate(BaseModel):
    name: str = Field(min_length=1)
    path: str = Field(min_length=1)


class SystemCommand(BaseModel):
    id: int
    name: str
    path: str


class WebCommandCreate(BaseModel):
    name: str = Field(min_length=1)
    url: str = Field(min_length=1)


class WebCommand(BaseModel):
    id: int
    name: str
    url: str


class ProfileUpdate(BaseModel):
    name: str = ""
    designation: str = ""
    mobile: str = ""
    email: str = ""
    city: str = ""


class Profile(ProfileUpdate):
    pass


class AuthStatus(BaseModel):
    available: bool = False
    registered: bool = False
    username: str = "owner"
    platform: str = ""
    error: str = ""


class AuthResult(BaseModel):
    authenticated: bool = False
    available: bool = True
    registrationAttempted: bool = False
    message: str = ""
    attempts: int = 0


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    name: str = "Vision"
    version: str = "2.0.0"
    desktopFeatures: bool = False


class EventMessage(BaseModel):
    type: str
    data: dict[str, Any] = Field(default_factory=dict)
