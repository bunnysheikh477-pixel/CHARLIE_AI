# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

project_dir = Path(SPECPATH).parent
datas = []


def _add_data(path, destination):
    if path.exists():
        datas.append((str(path), destination))


# Static Next.js export served by FastAPI.
_add_data(project_dir / "frontend" / "out", "frontend/out")
# Optional wake-word models and face-auth assets.
_add_data(project_dir / "backend" / "models", "backend/models")
_add_data(
    project_dir / "backend" / "settings" / "visions" / "models",
    "backend/settings/visions/models",
)
binaries = []
hiddenimports = []

for package in (
    "fastapi",
    "uvicorn",
    "pvporcupine",
    "pyaudio",
    "pyttsx3",
    "speech_recognition",
    "mediapipe",
):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas.extend(package_datas)
    binaries.extend(package_binaries)
    hiddenimports.extend(package_hiddenimports)

a = Analysis(
    [str(project_dir / "backend" / "run.py")],
    pathex=[str(project_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VISIONQUEST",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="VISIONQUEST",
)
