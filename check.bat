@echo off
REM Lint + tests, the same checks CI and the pre-commit hook run.
cd /d "%~dp0"
.venv\Scripts\python -m ruff check src tests evals settings.py || goto fail
.venv\Scripts\python -m pytest -q tests || goto fail
echo.
echo All checks passed.
exit /b 0
:fail
echo.
echo Checks FAILED.
exit /b 1
