import os
import sys
from pathlib import Path


def get_app_data_dir():
    override = os.environ.get("VISIONQUEST_APP_DATA_DIR", "").strip()
    if override:
        app_dir = Path(override).expanduser()
    elif getattr(sys, "frozen", False):
        base_path = Path(
            os.environ.get("LOCALAPPDATA")
            or Path.home() / "AppData" / "Local"
        )
        app_dir = base_path / "VISIONQUEST"
    else:
        app_dir = Path(__file__).resolve().parents[2]

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_temp_dir():
    if getattr(sys, "frozen", False) or os.environ.get(
        "VISIONQUEST_APP_DATA_DIR", ""
    ).strip():
        temp_dir = get_app_data_dir() / "temp"
    else:
        temp_dir = Path(__file__).resolve().parents[1] / "temp"

    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


def get_env_file_path():
    if getattr(sys, "frozen", False) or os.environ.get(
        "VISIONQUEST_APP_DATA_DIR", ""
    ).strip():
        return get_app_data_dir() / ".env"

    return Path(__file__).resolve().parents[1] / ".env"


def resolve_wakeword_model_path(model_path):
    path = Path(model_path).expanduser()
    if path.is_absolute() or path.exists():
        return str(path)

    if path.parts and path.parts[0] == "models":
        relocated_path = Path(__file__).resolve().parents[1] / path
        if relocated_path.exists():
            return str(relocated_path)

    return model_path


def get_resource_path(*parts):
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return str(base_path.joinpath(*parts))
