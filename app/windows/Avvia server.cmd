@echo off
REM Avvia server di Inventario Interno (chiede i permessi di amministratore)
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"%~dp0servizio.ps1\"','-Azione','avvia','-Cartella','\"%~dp0..\"'"
