import sqlite3
from contextlib import closing
from pathlib import Path

from Engine.paths import get_app_data_dir


def get_database_path():
    return get_app_data_dir() / "charlie.db"


def initialize_database(database_path=None):
    path = Path(database_path) if database_path else get_database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(str(path))) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS sys_command "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS contacts "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL)"
        )
        connection.commit()


def add_contact(name, phone, database_path=None):
    name = name.strip()
    phone = phone.strip()
    if not name or not phone or not any(character.isdigit() for character in phone):
        raise ValueError("Enter a contact name and a valid phone number.")

    path = Path(database_path) if database_path else get_database_path()
    initialize_database(path)
    with closing(sqlite3.connect(str(path))) as connection:
        connection.execute(
            "INSERT INTO contacts (name, phone) VALUES (?, ?)",
            (name, phone),
        )
        connection.commit()


def find_contact(name, database_path=None):
    name = name.strip()
    if not name:
        return None

    path = Path(database_path) if database_path else get_database_path()
    initialize_database(path)
    with closing(sqlite3.connect(str(path))) as connection:
        return connection.execute(
            "SELECT name, phone FROM contacts WHERE name LIKE ? LIMIT 1",
            (f"%{name}%",),
        ).fetchone()


def get_contacts(database_path=None):
    path = Path(database_path) if database_path else get_database_path()
    initialize_database(path)
    with closing(sqlite3.connect(str(path))) as connection:
        return connection.execute(
            "SELECT name, phone FROM contacts"
        ).fetchall()
