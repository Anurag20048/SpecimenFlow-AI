@echo off
cd /d "%~dp0"
set SPECIMENFLOW_SECRET=local-test-process-only
.venv\Scripts\python manage.py test logistics || exit /b 1
call npm --prefix web run build || exit /b 1
.venv\Scripts\python scripts\browser_test.py
exit /b %errorlevel%
