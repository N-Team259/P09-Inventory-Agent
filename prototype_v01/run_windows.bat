@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "ROOT=%~dp0.."

if not exist "%ROOT%\.venv\Scripts\python.exe" (
    echo creating virtual environment...
    py -3 -m venv "%ROOT%\.venv"
)

"%ROOT%\.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
"%ROOT%\.venv\Scripts\python.exe" "%~dp0main.py"

pause
