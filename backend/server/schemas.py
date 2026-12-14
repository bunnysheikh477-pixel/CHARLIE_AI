"""Pydantic request/response models for the Wanda API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = ""


class ChatResponse(BaseModel):
    userMessage: str = ""
    reply: str = ""
    sleeping: bool = False
    stopped: bool = False


class GreetingResponse(BaseModel):
    text: str = ""
    name: str = ""


class StopRequest(BaseModel):
    reason: str = "enough"


class StopResponse(BaseModel):
    status: str = "stopped"
    reason: str = "enough"


class NewsItem(BaseModel):
    title: str = ""
    source: str = ""
    link: str = ""
    published: str = ""


class NewsResponse(BaseModel):
    success: bool = True
    topic: str = "world"
    updatedAt: str = ""
    items: list[NewsItem] = Field(default_factory=list)
    error: str = ""


class CallSettingsUpdate(BaseModel):
    provider: Literal["phone_link", "whatsapp", "twilio"] = "phone_link"
    country_code: str = "+92"
    message: str = "Hello from Wanda. This is an automated assistant call."
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_from: str = ""


class CallSettings(CallSettingsUpdate):
    twilio_configured: bool = False


class CallRequest(BaseModel):
    target: str = ""


class CallResponse(BaseModel):
    success: bool = False
    message: str = ""
    number: str = ""
    contact: str = ""


class PcSettings(BaseModel):
    enabled: bool = True
    confirmDangerous: bool = True


class PcSettingsUpdate(BaseModel):
    enabled: bool | None = None
    confirmDangerous: bool | None = None


class PcStatus(PcSettings):
    platform: str = ""
    release: str = ""
    machine: str = ""
    hostname: str = ""
    user: str = ""
    home: str = ""
    cwd: str = ""
    python: str = ""


class PcPathRequest(BaseModel):
    path: str = ""


class PcWriteRequest(BaseModel):
    path: str = ""
    content: str = ""
    append: bool = False


class PcCopyRequest(BaseModel):
    source: str = ""
    destination: str = ""


class PcRunRequest(BaseModel):
    command: str = ""
    shell: Literal["cmd", "powershell"] = "cmd"
    cwd: str = ""
    timeout: int = 30


class PcCloseRequest(BaseModel):
    name: str = ""


class PcActionResponse(BaseModel):
    success: bool = False
    message: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


class HistoryFormatUpdate(BaseModel):
    mode: Literal["off", "archive", "clear"] = "off"


class HistoryFormatSettings(BaseModel):
    mode: Literal["off", "archive", "clear"] = "off"
    lastRun: str = ""
    lastWeek: str = ""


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
    name: str = "Wanda"
    version: str = "2.0.0"
    desktopFeatures: bool = False


class EventMessage(BaseModel):
    type: str
    data: dict[str, Any] = Field(default_factory=dict)
