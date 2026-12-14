import dis
import shutil
import subprocess
import sys
from pathlib import Path


def _build_frontend():
    """Build the Next.js static export that FastAPI serves."""
    root = Path(__file__).resolve().parents[1]
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit(
            "Node.js/npm is required to build the frontend. Install it from "
            "https://nodejs.org/ and run this script again."
        )

    print("Building Next.js frontend...")
    subprocess.run(
        [npm, "--prefix", "frontend", "install", "--no-audit", "--no-fund"],
        cwd=root,
        check=True,
    )
    subprocess.run(
        [npm, "--prefix", "frontend", "run", "build"],
        cwd=root,
        check=True,
    )


def _patch_python_310_disassembler():
    if sys.version_info[:3] != (3, 10, 0):
        return

    original_get_const_info = dis._get_const_info

    def get_const_info(argument, constants):
        try:
            return original_get_const_info(argument, constants)
        except IndexError:
            return None, "invalid constant index"

    dis._get_const_info = get_const_info


if __name__ == "__main__":
    _patch_python_310_disassembler()
    _build_frontend()
    sys.argv = [
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(root / "backend" / "VisionQuest.spec"),
    ]

    from PyInstaller.__main__ import run

    run()
