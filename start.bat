@echo off
rem Starts the pet without a console window. Requires uv: https://docs.astral.sh/uv/
cd /d "%~dp0"
where uv >nul 2>nul || (echo uv not found. Install it first: winget install astral-sh.uv & pause & exit /b 1)
start "" uv run --extra pet pythonw -m benbird
