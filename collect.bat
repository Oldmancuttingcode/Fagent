@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" -m app.pipeline --hours 168 --limit 20
