from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.Engine import db
from backend.Engine.paths import get_temp_dir
from backend.server.schemas import (
    PcActionResponse,
    PcCloseRequest,
    PcCopyRequest,
    PcPathRequest,
    PcRunRequest,
    PcSettings,
    PcSettingsUpdate,
    PcStatus,
    PcWriteRequest,
)

router = APIRouter(prefix="/api/pc", tags=["pc"])


def _status() -> PcStatus:
    from backend.Engine.pc_control import get_pc_status

    return PcStatus(**get_pc_status())


def _require_enabled() -> None:
    from backend.Engine.pc_control import pc_access_enabled

    if not pc_access_enabled():
        raise HTTPException(
            status_code=403,
            detail="PC access is disabled. Enable it in Settings → PC Access.",
        )


def _action(result: dict, success: bool | None = None) -> PcActionResponse:
    from backend.Engine.pc_control import _format_result

    if success is None:
        success = not bool(result.get("error"))
    return PcActionResponse(
        success=success,
        message=_format_result(result),
        data=result,
    )


@router.get("/status", response_model=PcStatus)
def get_status() -> PcStatus:
    return _status()


@router.put("/settings", response_model=PcStatus)
def update_settings(payload: PcSettingsUpdate) -> PcStatus:
    values = {
        "enabled": payload.enabled,
        "confirm_dangerous": payload.confirmDangerous,
    }
    values = {key: value for key, value in values.items() if value is not None}
    db.save_pc_settings(values)
    return _status()


@router.get("/files")
def list_files(path: str = "") -> dict:
    from backend.Engine.pc_control import list_directory

    _require_enabled()
    return list_directory(path)


@router.get("/read")
def read_file(path: str = "") -> dict:
    from backend.Engine.pc_control import read_file as read

    _require_enabled()
    return read(path)


@router.get("/search")
def search_files(q: str = "", root: str = "") -> dict:
    from backend.Engine.pc_control import search_files as search

    _require_enabled()
    return search(q, root)


@router.post("/write", response_model=PcActionResponse)
def write_file(payload: PcWriteRequest) -> PcActionResponse:
    from backend.Engine.pc_control import write_file as write

    _require_enabled()
    return _action(write(payload.path, payload.content, payload.append))


@router.post("/delete", response_model=PcActionResponse)
def delete_file(payload: PcPathRequest) -> PcActionResponse:
    from backend.Engine.pc_control import delete_path

    _require_enabled()
    return _action(delete_path(payload.path))


@router.post("/copy", response_model=PcActionResponse)
def copy_file(payload: PcCopyRequest) -> PcActionResponse:
    from backend.Engine.pc_control import copy_path

    _require_enabled()
    return _action(copy_path(payload.source, payload.destination))


@router.post("/move", response_model=PcActionResponse)
def move_file(payload: PcCopyRequest) -> PcActionResponse:
    from backend.Engine.pc_control import move_path

    _require_enabled()
    return _action(move_path(payload.source, payload.destination))


@router.post("/run", response_model=PcActionResponse)
def run_command(payload: PcRunRequest) -> PcActionResponse:
    from backend.Engine.pc_control import run_shell

    _require_enabled()
    result = run_shell(
        payload.command, shell=payload.shell, cwd=payload.cwd, timeout=payload.timeout
    )
    return _action(result, success=result.get("returncode") == 0)


@router.get("/processes")
def processes(limit: int = 60) -> dict:
    from backend.Engine.pc_control import list_processes

    _require_enabled()
    rows = list_processes(limit)
    return {"processes": rows, "count": len(rows)}


@router.post("/close-process", response_model=PcActionResponse)
def close_process(payload: PcCloseRequest) -> PcActionResponse:
    from backend.Engine.pc_control import close_process as close

    _require_enabled()
    return _action(close(payload.name))


@router.post("/open", response_model=PcActionResponse)
def open_target(payload: PcPathRequest) -> PcActionResponse:
    from backend.Engine.pc_control import open_target as open_item

    _require_enabled()
    return _action(open_item(payload.path))


@router.post("/screenshot", response_model=PcActionResponse)
def take_screenshot() -> PcActionResponse:
    from backend.Engine.pc_control import screenshot

    _require_enabled()
    result = screenshot(include_data=True)
    response = _action(result)
    if result.get("filename"):
        response.data["url"] = f"/api/pc/screenshot/file?name={result['filename']}"
    return response


@router.get("/screenshot/file")
def screenshot_file(name: str = "") -> FileResponse:
    _require_enabled()
    safe_name = Path(name or "").name
    folder = get_temp_dir() / "wanda-screenshots"
    target = (folder / safe_name).resolve()
    if not safe_name or folder.resolve() not in target.parents:
        raise HTTPException(status_code=400, detail="Invalid screenshot name.")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    return FileResponse(target, media_type="image/png", filename=safe_name)


@router.get("/system-info")
def system_info() -> dict:
    from backend.Engine.pc_control import system_info as info

    _require_enabled()
    return info()


@router.get("/network")
def network_info() -> dict:
    from backend.Engine.pc_control import network_info as info

    _require_enabled()
    return info()


@router.post("/lock", response_model=PcActionResponse)
def lock_pc() -> PcActionResponse:
    from backend.Engine.pc_control import lock_pc as lock

    _require_enabled()
    return _action(lock())


@router.get("/settings", response_model=PcSettings)
def settings() -> PcSettings:
    values = db.get_pc_settings()
    return PcSettings(
        enabled=bool(values.get("enabled", True)),
        confirmDangerous=bool(values.get("confirm_dangerous", True)),
    )
