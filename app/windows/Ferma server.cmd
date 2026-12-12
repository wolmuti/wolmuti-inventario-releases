@echo off
REM Ferma server di Inventario Interno (chiede i permessi di amministratore)
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"%~dp0servizio.ps1\"','-Azione','ferma','-Cartella','\"%~dp0..\"'"
