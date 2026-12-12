#!/usr/bin/env bash
# Avvio su Linux e macOS: la prima volta crea l'ambiente e installa le dipendenze.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv || { echo "Serve Python 3: installalo da https://www.python.org"; read -r; exit 1; }
  .venv/bin/pip install -q -r requirements.txt
fi
exec .venv/bin/python app.py
