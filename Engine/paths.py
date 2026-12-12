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
        app_dir = Path(__file__).resolve().parents[1]

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_resource_path(*parts):
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return str(base_path.joinpath(*parts))
