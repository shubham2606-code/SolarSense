@echo off
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt || (pause & exit /b 1)
start "" cmd /c "timeout /t 8 >nul & start http://localhost:5000"
python app.py
pause
