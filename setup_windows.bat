@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python with the py launcher. & exit /b 1)
where node >nul 2>nul || (echo Install Node.js 22 or newer. & exit /b 1)
py -3 -c "import sys; assert sys.version_info >= (3,10)" || exit /b 1
py -3 -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -r requirements.txt || exit /b 1
call npm --prefix web ci || exit /b 1
.venv\Scripts\python scripts\local.py setup
exit /b %errorlevel%
