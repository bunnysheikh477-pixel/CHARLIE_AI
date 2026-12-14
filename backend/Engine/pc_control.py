"""Wanda's local PC-control toolkit.

The assistant can inspect and operate the computer it is running on: browse
files, read/write documents, search the disk, run shell commands, take
screenshots, inspect processes and system information, open files/apps, and
close programs.

Safety rules baked into this module:

* PC access can be switched off from Settings (stored in SQLite).
* When ``confirm_dangerous`` is on, destructive actions (delete, overwrite,
  shell commands, closing processes) are parked and must be confirmed with
  "confirm"/"yes" within 90 seconds.
* Critical Windows folders and the filesystem root can never be deleted or
  overwritten, even when confirmations are enabled.
* Obviously catastrophic shell commands are rejected.

Everything returns plain strings for chat or dictionaries for the HTTP API.
"""

from __future__ import annotations

import fnmatch
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.Engine.db import get_pc_settings
from backend.Engine.paths import get_app_data_dir, get_temp_dir

try:  # Optional, used for richer process/system information.
    import psutil  # type: ignore
except Exception:  # pragma: no cover - psutil is optional
    psutil = None  # type: ignore

try:  # Optional, used for fast screenshots.
    from PIL import ImageGrab  # type: ignore
except Exception:  # pragma: no cover - Pillow is optional
    ImageGrab = None  # type: ignore


IS_WINDOWS = os.name == "nt"
_MAX_READ = 60_000
_MAX_OUTPUT = 20_000
_PENDING_TTL = 90.0
_PENDING_LOCK = threading.Lock()
_PENDING: dict[str, Any] = {}

_CONFIRM_WORDS = {
    "confirm",
    "confirmed",
    "yes",
    "yes please",
    "do it",
    "go ahead",
    "haan",
    "han",
    "haan ji",
    "theek hai",
    "ok",
    "okay",
}

_CANCELLED_WORDS = {"cancel", "no", "nahi", "na", "stop", "never mind"}

_CRITICAL_PATHS = [
    os.environ.get("SystemRoot", r"C:\Windows"),
    os.environ.get("ProgramFiles", r"C:\Program Files"),
    os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    r"C:\ProgramData",
]

_BLOCKED_SHELL_PATTERNS = [
    r"^\s*format\s+[a-z]:",
    r"^\s*diskpart\b",
    r"^\s*bcdedit\b",
    r"^\s*cipher\s+/w",
    r"rm\s+-rf\s+/(?:\s|$)",
    r"del\s+/[fsq].*[a-z]:\\\s*$",
    r"rd\s+/s\s+/q\s+[a-z]:\\\s*$",
]

_PROTECTED_PROCESSES = {
    "system",
    "system idle process",
    "idle",
    "winlogon.exe",
    "csrss.exe",
    "services.exe",
    "lsass.exe",
    "smss.exe",
    "wininit.exe",
    "svchost.exe",
    "dwm.exe",
    "explorer.exe",
    "sihost.exe",
    "ctfmon.exe",
    "fontdrvhost.exe",
    "registry",
    "memory compression",
}


# ---------------------------------------------------------------------------
# Settings and helpers
# ---------------------------------------------------------------------------

def _settings() -> dict[str, bool]:
    try:
        return get_pc_settings()
    except Exception:
        return {"enabled": True, "confirm_dangerous": True}


def pc_access_enabled() -> bool:
    return bool(_settings().get("enabled", True))


def get_pc_status() -> dict[str, Any]:
    settings = _settings()
    return {
        "enabled": bool(settings.get("enabled", True)),
        "confirmDangerous": bool(settings.get("confirm_dangerous", True)),
        "platform": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "hostname": socket.gethostname(),
        "user": os.environ.get("USERNAME") or os.environ.get("USER") or "",
        "home": str(Path.home()),
        "cwd": os.getcwd(),
        "python": sys.version.split()[0],
    }


def _expand(path: str) -> Path:
    raw = (path or "").strip().strip('"').strip("'")
    if not raw:
        raw = str(Path.home())
    raw = os.path.expandvars(os.path.expanduser(raw))
    return Path(raw).resolve()


def _is_critical(path: Path) -> bool:
    try:
        resolved = str(path.resolve()).lower().rstrip("\\/")
    except Exception:
        resolved = str(path).lower().rstrip("\\/")
    if resolved in {"c:", "c:\\", "/"}:
        return True
    for root in _CRITICAL_PATHS:
        if not root:
            continue
        root_norm = str(Path(root)).lower().rstrip("\\/")
        if resolved == root_norm or resolved.startswith(root_norm + "\\"):
            return True
    return False


def _looks_like_path(value: str) -> bool:
    text = (value or "").strip().strip('"').strip("'")
    if not text:
        return False
    return bool(
        re.match(r"^[a-zA-Z]:[\\/]", text)
        or text.startswith(("\\\\", "~/", ".\\", "./", "/"))
        or "\\" in text
        or "/" in text
        or re.search(r"\.[a-zA-Z0-9]{1,6}$", text)
    )


def _human_size(size: int) -> str:
    value = float(max(0, size))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def _clip(text: str, limit: int = _MAX_OUTPUT) -> tuple[str, bool]:
    text = text or ""
    if len(text) <= limit:
        return text, False
    return text[:limit] + "\n... (output truncated)", True


# ---------------------------------------------------------------------------
# Confirmation queue
# ---------------------------------------------------------------------------

def _set_pending(action: str, label: str, func, *args, **kwargs) -> str:
    with _PENDING_LOCK:
        _PENDING.clear()
        _PENDING.update(
            {
                "action": action,
                "label": label,
                "func": func,
                "args": args,
                "kwargs": kwargs,
                "created": time.time(),
            }
        )
    return (
        f"This will {label}. Say or type \"confirm\" to proceed, "
        f"or \"cancel\" to discard it."
    )


def _clear_pending() -> None:
    with _PENDING_LOCK:
        _PENDING.clear()


def _get_pending() -> Optional[dict[str, Any]]:
    with _PENDING_LOCK:
        if not _PENDING:
            return None
        if time.time() - float(_PENDING.get("created", 0)) > _PENDING_TTL:
            _PENDING.clear()
            return None
        return dict(_PENDING)


def _wants_confirmation() -> bool:
    return bool(_settings().get("confirm_dangerous", True))


def _dangerous_or_run(label: str, func, *args, **kwargs) -> str:
    if _wants_confirmation():
        return _set_pending(label, label, func, *args, **kwargs)
    return _format_result(func(*args, **kwargs))


def _format_result(data: Any) -> str:
    if not isinstance(data, dict):
        return str(data)
    if data.get("error"):
        return str(data["error"])
    if "stdout" in data or "returncode" in data:
        return _format_shell(data)
    if data.get("deleted"):
        return f"Deleted the {data.get('type', 'item')} {data.get('path')}."
    if data.get("closed") is not None:
        return f"Closed {data.get('name')} ({data.get('closed')} process(es))."
    if data.get("bytes") is not None and data.get("path"):
        return f"Saved {data.get('bytes', 0)} bytes to {data.get('path')}."
    if data.get("moved"):
        return f"Moved {data.get('source')} to {data.get('destination')}."
    if data.get("copied"):
        return f"Copied {data.get('source')} to {data.get('destination')}."
    if data.get("opened"):
        return f"Opened {data.get('target')}."
    return str(data)


def _consume_confirmation(query: str) -> Optional[str]:
    cleaned = re.sub(r"[^a-z ]+", " ", (query or "").lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return None
    if cleaned in _CANCELLED_WORDS:
        if _get_pending() is not None:
            _clear_pending()
            return "Cancelled."
        return None
    if cleaned not in _CONFIRM_WORDS:
        return None
    pending = _get_pending()
    if pending is None:
        # Let the normal assistant answer a stray "yes"/"ok".
        return None
    _clear_pending()
    func = pending["func"]
    try:
        return _format_result(func(*pending["args"], **pending["kwargs"]))
    except Exception as exc:
        return f"I couldn't finish that action: {exc}"


# ---------------------------------------------------------------------------
# Files and folders
# ---------------------------------------------------------------------------

def list_directory(path: str = "", limit: int = 40) -> dict[str, Any]:
    target = _expand(path)
    if not target.exists():
        return {"error": f"I couldn't find {target}."}
    if not target.is_dir():
        return {"error": f"{target} is a file, not a folder."}
    entries: list[dict[str, Any]] = []
    try:
        children = sorted(
            target.iterdir(),
            key=lambda item: (not item.is_dir(), item.name.lower()),
        )
    except PermissionError:
        return {"error": f"I don't have permission to read {target}."}
    for child in children[: max(1, int(limit))]:
        try:
            stat = child.stat()
            entries.append(
                {
                    "name": child.name,
                    "type": "folder" if child.is_dir() else "file",
                    "size": stat.st_size,
                    "sizeText": "—" if child.is_dir() else _human_size(stat.st_size),
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime(
                        "%Y-%m-%d %H:%M"
                    ),
                }
            )
        except OSError:
            continue
    return {
        "path": str(target),
        "entries": entries,
        "count": len(entries),
        "truncated": len(children) > len(entries),
    }


def read_file(path: str) -> dict[str, Any]:
    target = _expand(path)
    if not target.exists():
        return {"error": f"I couldn't find {target}."}
    if target.is_dir():
        return {"error": f"{target} is a folder. Try listing it instead."}
    try:
        raw = target.read_bytes()
    except PermissionError:
        return {"error": f"I don't have permission to read {target}."}
    except OSError as exc:
        return {"error": f"I couldn't read {target}: {exc}"}
    binary = b"\x00" in raw[:2048]
    if binary:
        return {
            "path": str(target),
            "binary": True,
            "bytes": len(raw),
            "content": "(binary file — open it with its default app instead)",
        }
    text = raw.decode("utf-8", errors="replace")
    clipped, truncated = _clip(text, _MAX_READ)
    return {
        "path": str(target),
        "binary": False,
        "bytes": len(raw),
        "content": clipped,
        "truncated": truncated,
    }


def write_file(path: str, content: str, append: bool = False) -> dict[str, Any]:
    target = _expand(path)
    if _is_critical(target):
        return {"error": "I won't write inside a protected system folder."}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with target.open(mode, encoding="utf-8", newline="") as handle:
            handle.write(content or "")
    except OSError as exc:
        return {"error": f"I couldn't write {target}: {exc}"}
    return {
        "path": str(target),
        "bytes": target.stat().st_size,
        "append": bool(append),
    }


def write_notepad_note(content: str) -> dict[str, Any]:
    """Save a new local note and open it in Notepad (or the default text app)."""
    text = (content or "").strip()
    if not text:
        return {"error": "Tell me what you want me to write in Notepad."}

    note_dir = get_app_data_dir() / "notes"
    if _is_critical(note_dir):
        return {"error": "I won't write notes inside a protected system folder."}

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    note_path = note_dir / f"note-{stamp}-{uuid.uuid4().hex[:8]}.txt"
    try:
        note_dir.mkdir(parents=True, exist_ok=True)
        with note_path.open("x", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError as exc:
        return {"error": f"I couldn't save your Notepad note: {exc}"}

    try:
        if IS_WINDOWS:
            subprocess.Popen(["notepad.exe", str(note_path)])
        else:
            opened = open_target(str(note_path))
            if opened.get("error"):
                return {
                    "path": str(note_path),
                    "error": f"Saved the note to {note_path}, but couldn't open it: {opened['error']}",
                }
    except OSError as exc:
        return {
            "path": str(note_path),
            "error": f"Saved the note to {note_path}, but couldn't open Notepad: {exc}",
        }

    return {"path": str(note_path), "bytes": len(text.encode("utf-8"))}


def delete_path(path: str) -> dict[str, Any]:
    target = _expand(path)
    if not target.exists():
        return {"error": f"I couldn't find {target}."}
    if _is_critical(target) or target == Path.home():
        return {"error": "I won't delete a protected folder or your home folder."}
    try:
        if target.is_dir():
            shutil.rmtree(target)
            kind = "folder"
        else:
            target.unlink()
            kind = "file"
    except OSError as exc:
        return {"error": f"I couldn't delete {target}: {exc}"}
    return {"path": str(target), "deleted": True, "type": kind}


def copy_path(source: str, destination: str) -> dict[str, Any]:
    src = _expand(source)
    dst = _expand(destination)
    if not src.exists():
        return {"error": f"I couldn't find {src}."}
    if _is_critical(dst):
        return {"error": "I won't copy into a protected system folder."}
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
    except OSError as exc:
        return {"error": f"I couldn't copy that: {exc}"}
    return {"source": str(src), "destination": str(dst), "copied": True}


def move_path(source: str, destination: str) -> dict[str, Any]:
    src = _expand(source)
    dst = _expand(destination)
    if not src.exists():
        return {"error": f"I couldn't find {src}."}
    if _is_critical(src) or _is_critical(dst):
        return {"error": "I won't move files into or out of a protected folder."}
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    except OSError as exc:
        return {"error": f"I couldn't move that: {exc}"}
    return {"source": str(src), "destination": str(dst), "moved": True}


def search_files(query: str, root: str = "", limit: int = 60) -> dict[str, Any]:
    pattern = (query or "").strip().strip('"').strip("'")
    if not pattern:
        return {"error": "Tell me what name to search for."}
    base = _expand(root or str(Path.home()))
    if not base.exists() or not base.is_dir():
        return {"error": f"I couldn't search {base}."}
    skip = {".git", "node_modules", ".next", "__pycache__", "venv", ".venv"}
    matches: list[str] = []
    lowered = pattern.lower()
    try:
        for current, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d.lower() not in skip]
            for name in files + dirs:
                if fnmatch.fnmatch(name.lower(), lowered) or lowered in name.lower():
                    matches.append(str(Path(current) / name))
                    if len(matches) >= max(1, int(limit)):
                        break
            if len(matches) >= max(1, int(limit)):
                break
    except OSError as exc:
        return {"error": f"I couldn't search that folder: {exc}"}
    return {
        "root": str(base),
        "query": pattern,
        "matches": matches,
        "count": len(matches),
        "truncated": len(matches) >= max(1, int(limit)),
    }


# ---------------------------------------------------------------------------
# Shell and processes
# ---------------------------------------------------------------------------

def run_shell(command: str, shell: str = "cmd", cwd: str = "", timeout: int = 30) -> dict[str, Any]:
    text = (command or "").strip()
    if not text:
        return {"error": "Tell me which command to run."}
    lowered = text.lower()
    for blocked in _BLOCKED_SHELL_PATTERNS:
        if re.search(blocked, lowered):
            return {"error": "That command is blocked because it can destroy the system."}
    if cwd:
        target_cwd = str(_expand(cwd))
        if not Path(target_cwd).is_dir():
            return {"error": f"I couldn't find the working folder {target_cwd}."}
    else:
        target_cwd = str(Path.home())
    if shell == "powershell" and IS_WINDOWS:
        args = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            text,
        ]
        use_shell = False
    else:
        args = text
        use_shell = True
    try:
        completed = subprocess.run(
            args,
            cwd=target_cwd,
            shell=use_shell,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1, min(int(timeout), 300)),
        )
    except subprocess.TimeoutExpired:
        return {
            "command": text,
            "timedOut": True,
            "stdout": "",
            "stderr": f"The command did not finish within {timeout} seconds.",
            "returncode": -1,
        }
    except OSError as exc:
        return {"error": f"I couldn't run that command: {exc}"}
    stdout, out_truncated = _clip(completed.stdout)
    stderr, err_truncated = _clip(completed.stderr)
    return {
        "command": text,
        "shell": "powershell" if shell == "powershell" else "cmd",
        "cwd": target_cwd,
        "returncode": completed.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "truncated": out_truncated or err_truncated,
    }


def list_processes(limit: int = 60) -> list[dict[str, Any]]:
    if psutil is not None:
        rows: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
            try:
                info = proc.info
                memory = info.get("memory_info")
                rows.append(
                    {
                        "pid": info.get("pid"),
                        "name": info.get("name") or "unknown",
                        "memory": int(getattr(memory, "rss", 0) or 0),
                        "memoryText": _human_size(int(getattr(memory, "rss", 0) or 0)),
                        "cpu": float(info.get("cpu_percent") or 0.0),
                    }
                )
            except Exception:
                continue
        rows.sort(key=lambda item: item["memory"], reverse=True)
        return rows[: max(1, int(limit))]
    try:
        if IS_WINDOWS:
            completed = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                encoding="cp1252",
                errors="replace",
                timeout=20,
            )
            rows = []
            for line in completed.stdout.splitlines():
                parts = [part.strip('"') for part in line.split('","')]
                if len(parts) >= 2:
                    rows.append(
                        {
                            "pid": parts[1].strip('"'),
                            "name": parts[0].strip('"'),
                            "memory": 0,
                            "memoryText": parts[-1].strip('"') if parts else "—",
                            "cpu": 0.0,
                        }
                    )
            return rows[: max(1, int(limit))]
        completed = subprocess.run(
            ["ps", "-eo", "pid,comm,rss"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        rows = []
        for line in completed.stdout.splitlines()[1:]:
            parts = line.split(None, 2)
            if len(parts) == 3:
                rows.append(
                    {
                        "pid": parts[0],
                        "name": parts[1],
                        "memory": int(parts[2]) * 1024 if parts[2].isdigit() else 0,
                        "memoryText": _human_size(int(parts[2]) * 1024)
                        if parts[2].isdigit()
                        else "—",
                        "cpu": 0.0,
                    }
                )
        return rows[: max(1, int(limit))]
    except Exception as exc:
        return [{"pid": 0, "name": f"Process list unavailable: {exc}", "memory": 0, "memoryText": "—", "cpu": 0.0}]


def close_process(name: str) -> dict[str, Any]:
    target = (name or "").strip().strip('"').strip("'")
    if not target:
        return {"error": "Tell me the process name to close."}
    key = target.lower()
    if key in _PROTECTED_PROCESSES or key + ".exe" in _PROTECTED_PROCESSES:
        return {"error": f"{target} is a protected system process."}
    killed = 0
    if psutil is not None:
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                proc_name = (proc.info.get("name") or "").lower()
                if proc_name == key or proc_name == key + ".exe" or key in proc_name:
                    proc.terminate()
                    killed += 1
            except Exception:
                continue
    elif IS_WINDOWS:
        completed = subprocess.run(
            ["taskkill", "/IM", target, "/F"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        killed = 1 if completed.returncode == 0 else 0
        if not killed:
            return {"error": completed.stderr.strip() or f"I couldn't close {target}."}
    return {"name": target, "closed": killed}


# ---------------------------------------------------------------------------
# Opening things and system information
# ---------------------------------------------------------------------------

def open_target(target: str) -> dict[str, Any]:
    value = (target or "").strip().strip('"').strip("'")
    if not value:
        return {"error": "Tell me what file, app or URL to open."}
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        from backend.Engine import privacy

        if privacy.is_enabled():
            return {"error": "Privacy Mode is on. Opening external websites is disabled."}
        try:
            webbrowser.open(value)
            return {"target": value, "opened": True}
        except Exception as exc:
            return {"error": f"I couldn't open that URL: {exc}"}
    path = _expand(value)
    try:
        if path.exists():
            if IS_WINDOWS:
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
            return {"target": str(path), "opened": True}
        if IS_WINDOWS:
            os.startfile(value)  # type: ignore[attr-defined]
            return {"target": value, "opened": True}
        return {"error": f"I couldn't find {path}."}
    except OSError as exc:
        return {"error": f"I couldn't open {value}: {exc}"}


def open_known_folder(name: str) -> dict[str, Any]:
    key = (name or "").strip().lower()
    home = Path.home()
    mapping = {
        "home": home,
        "desktop": home / "Desktop",
        "downloads": home / "Downloads",
        "documents": home / "Documents",
        "pictures": home / "Pictures",
        "music": home / "Music",
        "videos": home / "Videos",
    }
    target = mapping.get(key)
    if target is None:
        return {"error": f"I don't know the {name} folder."}
    if not target.exists():
        return {"error": f"The {name} folder does not exist."}
    return open_target(str(target))


def system_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "platform": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "hostname": socket.gethostname(),
        "user": os.environ.get("USERNAME") or os.environ.get("USER") or "",
        "home": str(Path.home()),
        "cwd": os.getcwd(),
        "python": sys.version.split()[0],
        "cpuCount": os.cpu_count(),
    }
    if psutil is not None:
        try:
            info["cpuPercent"] = psutil.cpu_percent(interval=0.2)
            memory = psutil.virtual_memory()
            info["memory"] = {
                "total": memory.total,
                "available": memory.available,
                "percent": memory.percent,
                "totalText": _human_size(memory.total),
                "availableText": _human_size(memory.available),
            }
            disks = []
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    disks.append(
                        {
                            "device": part.device,
                            "mountpoint": part.mountpoint,
                            "total": usage.total,
                            "free": usage.free,
                            "percent": usage.percent,
                            "totalText": _human_size(usage.total),
                            "freeText": _human_size(usage.free),
                        }
                    )
                except Exception:
                    continue
            info["disks"] = disks
            battery = getattr(psutil, "sensors_battery", lambda: None)()
            if battery is not None:
                info["battery"] = {
                    "percent": battery.percent,
                    "plugged": battery.power_plugged,
                }
            info["uptimeSeconds"] = int(time.time() - psutil.boot_time())
        except Exception:
            pass
    return info


def network_info() -> dict[str, Any]:
    address = "127.0.0.1"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            address = sock.getsockname()[0]
    except Exception:
        try:
            address = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass
    return {
        "hostname": socket.gethostname(),
        "ip": address,
        "platform": platform.system(),
    }


def screenshot(include_data: bool = False) -> dict[str, Any]:
    folder = get_temp_dir() / "wanda-screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = folder / f"wanda-{stamp}.png"
    width = height = 0
    try:
        if ImageGrab is not None:
            image = ImageGrab.grab(all_screens=True)
            width, height = image.size
            image.save(path, "PNG")
        elif IS_WINDOWS:
            script = (
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
                "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
                "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
                "$g=[System.Drawing.Graphics]::FromImage($bmp);"
                "$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size);"
                f"$bmp.Save('{str(path).replace(chr(39), chr(39) * 2)}',"
                "[System.Drawing.Imaging.ImageFormat]::Png);"
                f"Write-Output '{width}x{height}'"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                capture_output=True,
                text=True,
                timeout=30,
            )
        else:
            return {"error": "Screenshots are only supported on Windows right now."}
    except Exception as exc:
        return {"error": f"I couldn't take a screenshot: {exc}"}
    if not path.exists():
        return {"error": "I couldn't save the screenshot."}
    result: dict[str, Any] = {
        "path": str(path),
        "filename": path.name,
        "width": width,
        "height": height,
        "bytes": path.stat().st_size,
    }
    if include_data:
        try:
            import base64

            result["dataUrl"] = "data:image/png;base64," + base64.b64encode(
                path.read_bytes()
            ).decode("ascii")
        except Exception:
            pass
    return result


def lock_pc() -> dict[str, Any]:
    try:
        if IS_WINDOWS:
            subprocess.run(
                ["rundll32.exe", "user32.dll,LockWorkStation"],
                check=False,
                timeout=10,
            )
        elif sys.platform == "darwin":
            subprocess.run(
                ["/System/Library/CoreServices/Menu Extras/User.menu/Contents/Resources/CGSession", "-suspend"],
                check=False,
                timeout=10,
            )
        else:
            subprocess.run(["loginctl", "lock-session"], check=False, timeout=10)
        return {"locked": True}
    except Exception as exc:
        return {"error": f"I couldn't lock the PC: {exc}"}


def _run_power_action(action: str) -> str:
    commands = {
        "shutdown": ["shutdown.exe", "/s", "/t", "1"],
        "restart": ["shutdown.exe", "/r", "/t", "1"],
        "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
    }
    command = commands.get(action)
    if command is None:
        return f"I don't know how to {action} the PC."
    try:
        subprocess.Popen(command)
    except OSError as exc:
        return f"I couldn't {action} the PC: {exc}"
    return f"Executing {action}."


# ---------------------------------------------------------------------------
# Chat command parser
# ---------------------------------------------------------------------------

def _format_listing(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    entries = data.get("entries") or []
    if not entries:
        return f"{data.get('path')} is empty."
    lines = [f"Contents of {data['path']}:"]
    for entry in entries:
        marker = "[folder]" if entry["type"] == "folder" else "[file]"
        lines.append(f"{marker} {entry['name']} ({entry['sizeText']})")
    if data.get("truncated"):
        lines.append("... more items are hidden. Ask me to list a specific folder.")
    return "\n".join(lines)


def _format_read(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    content = data.get("content") or ""
    notice = " (truncated)" if data.get("truncated") else ""
    return f"{data['path']}{notice}:\n{content}"


def _format_search(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    matches = data.get("matches") or []
    if not matches:
        return f"I couldn't find any file matching “{data.get('query')}” in {data.get('root')}."
    lines = [f"I found {len(matches)} match(es):"]
    lines.extend(matches[:20])
    if len(matches) > 20:
        lines.append(f"... and {len(matches) - 20} more.")
    return "\n".join(lines)


def _format_shell(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    lines = [f"$ {data.get('command')}"]
    if data.get("stdout"):
        lines.append(str(data["stdout"]).rstrip())
    if data.get("stderr"):
        lines.append("Error output:\n" + str(data["stderr"]).rstrip())
    if data.get("timedOut"):
        lines.append(f"(timed out after {data.get('timeout', 30)} seconds)")
    if not data.get("stdout") and not data.get("stderr"):
        lines.append(f"(finished with exit code {data.get('returncode')})")
    return "\n".join(lines)


def _format_processes(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "I couldn't read the process list."
    lines = ["Running processes (top by memory):"]
    for row in rows[:15]:
        lines.append(f"{row.get('name')} — PID {row.get('pid')} — {row.get('memoryText')}")
    return "\n".join(lines)


def _format_system(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    lines = [
        f"System: {data.get('platform')} {data.get('release')} ({data.get('machine')})",
        f"User: {data.get('user')} on {data.get('hostname')}",
        f"Processor: {data.get('processor') or 'unknown'} ({data.get('cpuCount')} cores)",
        f"Home: {data.get('home')}",
    ]
    memory = data.get("memory") or {}
    if memory:
        lines.append(
            f"RAM: {memory.get('availableText')} free of {memory.get('totalText')} "
            f"({memory.get('percent')}% used)"
        )
    disks = data.get("disks") or []
    for disk in disks[:4]:
        lines.append(
            f"Disk {disk.get('mountpoint')}: {disk.get('freeText')} free "
            f"of {disk.get('totalText')} ({disk.get('percent')}% used)"
        )
    battery = data.get("battery")
    if battery:
        lines.append(
            f"Battery: {battery.get('percent')}% "
            f"({'plugged in' if battery.get('plugged') else 'on battery'})"
        )
    return "\n".join(lines)


def handle_pc_command(query: str) -> Optional[str]:
    """Parse natural-language PC commands. Returns ``None`` when nothing matches."""
    raw = (query or "").strip()
    if not raw:
        return None
    text = re.sub(r"^please\s+", "", raw, flags=re.IGNORECASE).strip()
    lowered = text.lower().rstrip(".!?;:,")

    if re.fullmatch(
        r"(?:what(?:'s| is)\s+(?:the\s+)?time(?:\s+now)?|"
        r"what\s+time\s+is\s+it(?:\s+now)?|"
        r"(?:tell|give)\s+me\s+(?:the\s+)?time(?:\s+now)?|"
        r"current\s+time|time\s+now|time|time\s+batao|waqt\s+batao|"
        r"time\s+kya\s+hua\s+hai|abhi\s+kitne\s+baj(?:e|ay)\s+hain)",
        lowered,
    ):
        return f"The current local time is {datetime.now().astimezone():%I:%M %p}."

    if not pc_access_enabled():
        # Only answer PC-specific intents; otherwise let the normal assistant
        # handle the message.
        if re.search(
            r"\b(screenshot|process|shell|powershell|folder|file|directory|"
            r"system info|lock|notepad|shutdown|restart|sleep)\b",
            lowered,
        ):
            return "PC access is disabled. Enable it in Settings → PC Access."
        return None

    confirmed = _consume_confirmation(lowered)
    if confirmed is not None:
        return confirmed

    match = re.match(r"^(shutdown|restart|sleep)\b", lowered)
    if match:
        action = match.group(1)
        return _dangerous_or_run(
            f"{action} the PC",
            _run_power_action,
            action,
        )

    note_patterns = (
        r"^(?:write|type|put|save)\s+(?:this\s+)?(.+?)\s+(?:in|on|to)\s+notepad$",
        r"^(?:write|type|put|save)\s+(?:this\s+)?(?:in|on|to)\s+notepad\s*[:,\-]?\s*(.+)$",
        r"^notepad\s+(?:par|pe|mein|me)\s+(?:kuch\s+)?(?:likho|likhna|write|type)\s+(.+)$",
        r"^notepad\s+(?:par|pe|mein|me)\s+(?:(?:likho|likhna|write|type)\s+)?(.+)$",
    )
    for pattern in note_patterns:
        match = re.match(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            data = write_notepad_note(match.group(1))
            if data.get("error"):
                return str(data["error"])
            return f"Wrote your note and opened it in Notepad: {data['path']}."

    if re.match(r"^(?:take\s+)?(?:a\s+)?screenshot(?:\s+of\s+(?:the\s+)?screen)?$", lowered):
        data = screenshot()
        if data.get("error"):
            return str(data["error"])
        return f"Screenshot saved to {data['path']}."

    if re.match(r"^(?:show|get|tell me|what(?:'s| is))\s+(?:my\s+)?(?:system\s+info(?:rmation)?|pc\s+info(?:rmation)?|specs)$", lowered) or lowered in {
        "system info",
        "system information",
        "pc info",
        "pc information",
        "specs",
    }:
        return _format_system(system_info())

    if re.match(r"^(?:show|list|get)\s+(?:the\s+)?(?:running\s+)?processes$", lowered) or lowered in {
        "processes",
        "running processes",
    }:
        return _format_processes(list_processes())

    if re.match(r"^(?:what(?:'s| is)\s+my\s+ip(?:\s+address)?|network info(?:rmation)?)$", lowered):
        data = network_info()
        return f"Your local IP is {data['ip']} (host: {data['hostname']})."

    if re.match(r"^(?:where am i|current (?:directory|folder)|pwd)$", lowered):
        return f"You are in {os.getcwd()}."

    match = re.match(
        r"^(?:open|show)\s+(?:the\s+)?(home|desktop|downloads|documents|pictures|music|videos)\s+(?:folder|directory)?$",
        lowered,
    )
    if match:
        data = open_known_folder(match.group(1))
        if data.get("error"):
            return str(data["error"])
        return f"Opened your {match.group(1)} folder."

    match = re.match(r"^(?:lock|lock the)\s+(?:pc|computer|screen|workstation)$", lowered)
    if match:
        data = lock_pc()
        return "PC locked." if data.get("locked") else str(data.get("error") or "I couldn't lock the PC.")

    match = re.match(
        r"^(?:list|show)\s+(?:the\s+|my\s+)?(?:files|folder|directory|dir)(?:\s+(?:in|of|at|inside))?\s*(.*)$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return _format_listing(list_directory(match.group(1).strip()))

    match = re.match(r"^read\s+(?:the\s+)?file\s+(.+)$", text, flags=re.IGNORECASE)
    if match:
        return _format_read(read_file(match.group(1).strip()))
    match = re.match(r"^read\s+(.+)$", text, flags=re.IGNORECASE)
    if match and _looks_like_path(match.group(1)):
        return _format_read(read_file(match.group(1).strip()))

    match = re.match(
        r"^(?:create|write|save)\s+(?:a\s+)?file\s+(.+?)\s+(?:with|containing|saying)\s+(.+)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        path = match.group(1).strip()
        content = match.group(2)
        target = _expand(path)
        if target.exists() and _wants_confirmation():
            return _set_pending(
                "overwrite",
                f"overwrite the existing file {target}",
                write_file,
                path,
                content,
                False,
            )
        return _format_write(write_file(path, content))

    match = re.match(
        r"^(?:delete|remove)\s+(?:the\s+)?(?:file|folder|directory)\s+(.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        target = _expand(match.group(1).strip())
        return _dangerous_or_run(f"delete {target}", delete_path, str(target))
    match = re.match(r"^(?:delete|remove)\s+(.+)$", text, flags=re.IGNORECASE)
    if match and _looks_like_path(match.group(1)):
        target = _expand(match.group(1).strip())
        return _dangerous_or_run(f"delete {target}", delete_path, str(target))

    match = re.match(
        r"^(?:search|find)\s+(?:for\s+)?files?\s+(.+?)(?:\s+in\s+(.+))?$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return _format_search(search_files(match.group(1).strip(), (match.group(2) or "").strip()))

    match = re.match(
        r"^(?:run|execute)\s+(?:a\s+)?(?:shell\s+command|command|cmd|powershell|terminal)\s*:?\s*(.+)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        match = re.match(r"^(cmd|powershell|terminal)\s+(.+)$", text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        if match.lastindex and match.lastindex >= 2:
            shell_name = match.group(1).lower() if match.group(1).lower() in {"cmd", "powershell", "terminal"} else "cmd"
            command = match.group(2).strip()
        else:
            shell_name = "powershell" if "powershell" in lowered else "cmd"
            command = match.group(1).strip()
        return _dangerous_or_run(f"run `{command}`", run_shell, command, shell_name)

    match = re.match(r"^open\s+(?:the\s+)?file\s+(.+)$", text, flags=re.IGNORECASE)
    if match:
        data = open_target(match.group(1).strip())
        if data.get("error"):
            return str(data["error"])
        return f"Opened {data.get('target')}."

    match = re.match(
        r"^(?:close|kill|terminate)\s+(?:the\s+)?(?:app|application|program|process)\s+(.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return _dangerous_or_run(
            f"close {match.group(1).strip()}", close_process, match.group(1).strip()
        )
    match = re.match(r"^(?:kill|terminate)\s+(?:process\s+)?(.+)$", text, flags=re.IGNORECASE)
    if match:
        return _dangerous_or_run(
            f"close {match.group(1).strip()}", close_process, match.group(1).strip()
        )

    return None


def _format_write(data: dict[str, Any]) -> str:
    if data.get("error"):
        return str(data["error"])
    return f"Saved {data.get('bytes', 0)} bytes to {data.get('path')}."
