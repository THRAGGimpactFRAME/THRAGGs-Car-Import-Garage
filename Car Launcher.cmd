@echo off
cd /d "%~dp0"
set "P=tools\python\pythonw.exe"
if not exist "%P%" set "P=tools\venv\Scripts\pythonw.exe"
start "" "%P%" -B "launcher\app.py"
