from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.Engine import db
from backend.server.schemas import ContactCreate

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("")
def list_contacts() -> dict:
    return {"success": True, "contacts": db.list_contacts()}


@router.post("")
def create_contact(payload: ContactCreate) -> dict:
    try:
        db.add_contact(payload.name, payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "success": True,
        "message": f"Contact {payload.name.strip()} saved.",
        "contacts": db.list_contacts(),
    }


@router.delete("/{contact_id}")
def delete_contact(contact_id: int) -> dict:
    deleted = db.delete_contact(contact_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Contact not found.")
    return {"success": True, "contacts": db.list_contacts()}
