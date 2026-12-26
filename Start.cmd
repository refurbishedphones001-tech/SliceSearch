@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto end
echo Open http://127.0.0.1:8000 once startup completes
.venv\Scripts\python.exe app.py
:end
pause
