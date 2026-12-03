@echo off
REM Start the co-host.   run.bat            normal
REM                      run.bat --dry-run  canned lines, no API (test audio routing for free)
REM                      run.bat devices    list mics, outputs, monitors
REM                      run.bat eval       check when it talks (costs under a cent)
REM                      run.bat eval --no-character   same, without character.md (to compare)
REM After you quit (q), press R to start it again (picks up edits to settings / persona.md).
cd /d "%~dp0"
if exist .env for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"
set PYTHONPATH=src;.
set PYTHONUTF8=1
if "%1"=="devices" (
  .venv\Scripts\python -m cohost.devices
  pause
  exit /b
)
if "%1"=="eval" (
  .venv\Scripts\python evals\talk.py %2
  pause
  exit /b
)
:start
.venv\Scripts\python -m cohost.main %*
echo.
choice /c RQ /n /m "Press R to restart the co-host, or Q to close this window: "
if errorlevel 2 exit /b
cls
goto start
