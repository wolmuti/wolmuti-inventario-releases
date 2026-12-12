@echo off
REM Reimposta la password di un utente direttamente sul PC server (serve se l'amministratore l'ha dimenticata)
"%~dp0..\python\python.exe" "%~dp0..\app\reimposta_password.py"
pause
