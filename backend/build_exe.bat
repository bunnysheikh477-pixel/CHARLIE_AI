@echo off
setlocal
cd /d "%~dp0.."

if not exist "venv\Scripts\python.exe" (
    echo Project virtual environment not found. Create it and install backend\requirements.txt first.
    exit /b 1
)

"venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 exit /b 1

"venv\Scripts\python.exe" -m pip uninstall -y enum34
if errorlevel 1 exit /b 1

"venv\Scripts\python.exe" backend\build_exe.py
if errorlevel 1 exit /b 1

echo.
echo Build complete: dist\VISIONQUEST\VISIONQUEST.exe
