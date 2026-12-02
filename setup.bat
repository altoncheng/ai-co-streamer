@echo off
REM One-time setup on Windows. Needs Python 3.12: winget install Python.Python.3.12
cd /d "%~dp0"
py -3.12 -m venv .venv || (echo Python 3.12 not found. Run: winget install Python.Python.3.12 & pause & exit /b 1)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e ".[dev,cuda]"
if not exist .env copy .env.example .env
echo.
echo Done. Next: open .env in Notepad and paste your API key, then double-click run.bat
pause
