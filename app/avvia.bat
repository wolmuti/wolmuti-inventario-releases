@echo off
REM Avvio su Windows: la prima volta crea l'ambiente e installa le dipendenze.
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv || (echo Serve Python 3: installalo da https://www.python.org & pause & exit /b 1)
  .venv\Scripts\pip install -q -r requirements.txt
)
.venv\Scripts\python app.py
pause
