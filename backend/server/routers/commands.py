from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.Engine import db
from backend.server.schemas import SystemCommandCreate, WebCommandCreate

router = APIRouter(prefix="/api/commands", tags=["commands"])


@router.get("/system")
def list_system() -> dict:
    return {"success": True, "commands": db.list_system_commands()}


@router.post("/system")
def create_system(payload: SystemCommandCreate) -> dict:
    try:
        command = db.add_system_command(payload.name, payload.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "command": command, "commands": db.list_system_commands()}


@router.delete("/system/{command_id}")
def delete_system(command_id: int) -> dict:
    if not db.delete_system_command(command_id):
        raise HTTPException(status_code=404, detail="Command not found.")
    return {"success": True, "commands": db.list_system_commands()}


@router.get("/web")
def list_web() -> dict:
    return {"success": True, "commands": db.list_web_commands()}


@router.post("/web")
def create_web(payload: WebCommandCreate) -> dict:
    try:
        command = db.add_web_command(payload.name, payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "command": command, "commands": db.list_web_commands()}


@router.delete("/web/{command_id}")
def delete_web(command_id: int) -> dict:
    if not db.delete_web_command(command_id):
        raise HTTPException(status_code=404, detail="Command not found.")
    return {"success": True, "commands": db.list_web_commands()}
