@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv .venv
if not errorlevel 1 goto install
:fallback
python -m venv .venv
if errorlevel 1 goto fail
:install
if exist ".venv\papertrail.ready" goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo ready>".venv\papertrail.ready"
:run
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, your internet connection and the error above.
pause
exit /b 1
