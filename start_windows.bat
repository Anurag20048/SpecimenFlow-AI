@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup_windows.bat first. & exit /b 1)
.venv\Scripts\python scripts\local.py start
exit /b %errorlevel%
