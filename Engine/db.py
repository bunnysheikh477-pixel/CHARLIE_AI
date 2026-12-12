import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Optional

from Engine.paths import get_app_data_dir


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
