import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Optional

from backend.Engine.paths import get_app_data_dir


def get_database_path() -> Path:
    return get_app_data_dir() / "visionquest.db"


def initialize_database(database_path=None):
    path = Path(database_path) if database_path else get_database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(str(path))) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS sys_command "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS web_command "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS contacts "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS profile ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), "
            "name TEXT NOT NULL DEFAULT '', "
            "designation TEXT NOT NULL DEFAULT '', "
            "mobile TEXT NOT NULL DEFAULT '', "
            "email TEXT NOT NULL DEFAULT '', "
            "city TEXT NOT NULL DEFAULT '', "
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS call_settings ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), "
            "provider TEXT NOT NULL DEFAULT 'phone_link', "
            "country_code TEXT NOT NULL DEFAULT '+92', "
            "message TEXT NOT NULL DEFAULT 'Hello from Wanda. This is an automated assistant call.', "
            "twilio_sid TEXT NOT NULL DEFAULT '', "
            "twilio_token TEXT NOT NULL DEFAULT '', "
            "twilio_from TEXT NOT NULL DEFAULT '', "
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS pc_settings ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), "
            "enabled INTEGER NOT NULL DEFAULT 1, "
            "confirm_dangerous INTEGER NOT NULL DEFAULT 1, "
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.commit()


def _connect(database_path=None) -> sqlite3.Connection:
    path = Path(database_path) if database_path else get_database_path()
    initialize_database(path)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    return connection


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------

def add_contact(name, phone, database_path=None):
    name = name.strip()
    phone = phone.strip()
    if not name or not phone or not any(character.isdigit() for character in phone):
        raise ValueError("Enter a contact name and a valid phone number.")

    with closing(_connect(database_path)) as connection:
        connection.execute(
            "INSERT INTO contacts (name, phone) VALUES (?, ?)",
            (name, phone),
        )
        connection.commit()


def find_contact(name, database_path=None):
    name = name.strip()
    if not name:
        return None

    with closing(_connect(database_path)) as connection:
        return connection.execute(
            "SELECT name, phone FROM contacts WHERE name LIKE ? LIMIT 1",
            (f"%{name}%",),
        ).fetchone()


def get_contacts(database_path=None):
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT name, phone FROM contacts ORDER BY name"
        ).fetchall()
    return [(row["name"], row["phone"]) for row in rows]


def list_contacts(database_path=None) -> list[dict[str, Any]]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT id, name, phone FROM contacts ORDER BY name"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_contact(contact_id: int, database_path=None) -> bool:
    with closing(_connect(database_path)) as connection:
        cursor = connection.execute(
            "DELETE FROM contacts WHERE id = ?", (int(contact_id),)
        )
        connection.commit()
    return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# System commands (keyword -> executable path)
# ---------------------------------------------------------------------------

def list_system_commands(database_path=None) -> list[dict[str, Any]]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT id, name, path FROM sys_command ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def add_system_command(name: str, path: str, database_path=None) -> dict[str, Any]:
    name = (name or "").strip()
    path = (path or "").strip()
    if not name or not path:
        raise ValueError("Enter a command keyword and a path.")
    with closing(_connect(database_path)) as connection:
        cursor = connection.execute(
            "INSERT INTO sys_command (name, path) VALUES (?, ?)", (name, path)
        )
        connection.commit()
    return {"id": cursor.lastrowid, "name": name, "path": path}


def delete_system_command(command_id: int, database_path=None) -> bool:
    with closing(_connect(database_path)) as connection:
        cursor = connection.execute(
            "DELETE FROM sys_command WHERE id = ?", (int(command_id),)
        )
        connection.commit()
    return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Web commands (keyword -> URL)
# ---------------------------------------------------------------------------

def list_web_commands(database_path=None) -> list[dict[str, Any]]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT id, name, url FROM web_command ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def add_web_command(name: str, url: str, database_path=None) -> dict[str, Any]:
    name = (name or "").strip()
    url = (url or "").strip()
    if not name or not url:
        raise ValueError("Enter a command keyword and a URL.")
    with closing(_connect(database_path)) as connection:
        cursor = connection.execute(
            "INSERT INTO web_command (name, url) VALUES (?, ?)", (name, url)
        )
        connection.commit()
    return {"id": cursor.lastrowid, "name": name, "url": url}


def delete_web_command(command_id: int, database_path=None) -> bool:
    with closing(_connect(database_path)) as connection:
        cursor = connection.execute(
            "DELETE FROM web_command WHERE id = ?", (int(command_id),)
        )
        connection.commit()
    return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

PROFILE_FIELDS = ("name", "designation", "mobile", "email", "city")


def get_profile(database_path=None) -> dict[str, str]:
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            "SELECT name, designation, mobile, email, city FROM profile WHERE id = 1"
        ).fetchone()
    if row is None:
        return {field: "" for field in PROFILE_FIELDS}
    return {field: row[field] or "" for field in PROFILE_FIELDS}


def save_profile(values: dict[str, Any], database_path=None) -> dict[str, str]:
    data = {
        field: str(values.get(field, "") or "").strip() for field in PROFILE_FIELDS
    }
    with closing(_connect(database_path)) as connection:
        connection.execute(
            "INSERT INTO profile (id, name, designation, mobile, email, city) "
            "VALUES (1, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET "
            "name = excluded.name, designation = excluded.designation, "
            "mobile = excluded.mobile, email = excluded.email, city = excluded.city, "
            "updated_at = CURRENT_TIMESTAMP",
            (
                data["name"],
                data["designation"],
                data["mobile"],
                data["email"],
                data["city"],
            ),
        )
        connection.commit()
    return data


# ---------------------------------------------------------------------------
# Calling preferences
# ---------------------------------------------------------------------------

CALL_SETTINGS_FIELDS = (
    "provider",
    "country_code",
    "message",
    "twilio_sid",
    "twilio_token",
    "twilio_from",
)

CALL_SETTINGS_DEFAULTS = {
    "provider": "phone_link",
    "country_code": "+92",
    "message": "Hello from Wanda. This is an automated assistant call.",
    "twilio_sid": "",
    "twilio_token": "",
    "twilio_from": "",
}


def get_call_settings(database_path=None) -> dict[str, str]:
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            "SELECT provider, country_code, message, twilio_sid, twilio_token, "
            "twilio_from FROM call_settings WHERE id = 1"
        ).fetchone()
    if row is None:
        return dict(CALL_SETTINGS_DEFAULTS)
    return {
        field: (row[field] if row[field] is not None else CALL_SETTINGS_DEFAULTS[field])
        or ""
        for field in CALL_SETTINGS_FIELDS
    }


def save_call_settings(values: dict[str, Any], database_path=None) -> dict[str, str]:
    data = {
        field: str(values.get(field, CALL_SETTINGS_DEFAULTS[field]) or "").strip()
        for field in CALL_SETTINGS_FIELDS
    }
    if data["provider"] not in {"phone_link", "whatsapp", "twilio"}:
        data["provider"] = "phone_link"
    if not data["country_code"]:
        data["country_code"] = CALL_SETTINGS_DEFAULTS["country_code"]
    if not data["message"]:
        data["message"] = CALL_SETTINGS_DEFAULTS["message"]
    with closing(_connect(database_path)) as connection:
        connection.execute(
            "INSERT INTO call_settings "
            "(id, provider, country_code, message, twilio_sid, twilio_token, twilio_from) "
            "VALUES (1, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET "
            "provider = excluded.provider, country_code = excluded.country_code, "
            "message = excluded.message, twilio_sid = excluded.twilio_sid, "
            "twilio_token = excluded.twilio_token, twilio_from = excluded.twilio_from, "
            "updated_at = CURRENT_TIMESTAMP",
            (
                data["provider"],
                data["country_code"],
                data["message"],
                data["twilio_sid"],
                data["twilio_token"],
                data["twilio_from"],
            ),
        )
        connection.commit()
    return data


# ---------------------------------------------------------------------------
# PC access settings
# ---------------------------------------------------------------------------

PC_SETTINGS_DEFAULTS = {
    "enabled": True,
    "confirm_dangerous": True,
}


def get_pc_settings(database_path=None) -> dict[str, bool]:
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            "SELECT enabled, confirm_dangerous FROM pc_settings WHERE id = 1"
        ).fetchone()
    if row is None:
        return dict(PC_SETTINGS_DEFAULTS)
    return {
        "enabled": bool(row["enabled"]),
        "confirm_dangerous": bool(row["confirm_dangerous"]),
    }


def save_pc_settings(values: dict[str, Any], database_path=None) -> dict[str, bool]:
    data = {
        "enabled": bool(values.get("enabled", PC_SETTINGS_DEFAULTS["enabled"])),
        "confirm_dangerous": bool(
            values.get(
                "confirm_dangerous", PC_SETTINGS_DEFAULTS["confirm_dangerous"]
            )
        ),
    }
    with closing(_connect(database_path)) as connection:
        connection.execute(
            "INSERT INTO pc_settings (id, enabled, confirm_dangerous) "
            "VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET "
            "enabled = excluded.enabled, "
            "confirm_dangerous = excluded.confirm_dangerous, "
            "updated_at = CURRENT_TIMESTAMP",
            (1 if data["enabled"] else 0, 1 if data["confirm_dangerous"] else 0),
        )
        connection.commit()
    return data

