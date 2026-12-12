@echo off
REM Avvia il server in una finestra visibile, utile per vedere eventuali errori.
REM Prima ferma il server in background (menu Start > Inventario Interno > Ferma server).
cd /d "%~dp0..\app"
"%~dp0..\python\python.exe" avvio_servizio.py
pause
