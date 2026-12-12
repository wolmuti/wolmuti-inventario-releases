"""Avvio dell'app su Windows (usato dall'installer).

Legge le impostazioni da ..\\avvio.cfg (PORT=8080, ...), salva i messaggi in ..\\dati\\log\\server.log
e avvia il server. Funziona sia con pythonw.exe (in background) sia con python.exe (finestra).
"""
import logging
import os
import runpy
import sys
from logging.handlers import RotatingFileHandler

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)

cfg = os.path.join(RADICE, "avvio.cfg")
if os.path.exists(cfg):
    with open(cfg, encoding="utf-8-sig") as f:
        for riga in f:
            if "=" in riga and not riga.strip().startswith("#"):
                k, v = riga.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
os.environ.setdefault("DATA_DIR", os.path.join(RADICE, "dati"))
os.environ.setdefault("PORT", "8080")
os.environ["APRI_BROWSER"] = "0"

cartella_log = os.path.join(os.environ["DATA_DIR"], "log")
os.makedirs(cartella_log, exist_ok=True)
gestore = RotatingFileHandler(os.path.join(cartella_log, "server.log"), maxBytes=2_000_000, backupCount=3, encoding="utf-8")
gestore.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[gestore] + ([logging.StreamHandler()] if sys.stdout else []))

if sys.stdout is None:  # pythonw: niente console, scrive nel log
    flusso = open(os.path.join(cartella_log, "console.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = flusso

sys.path.insert(0, QUI)
os.chdir(QUI)
logging.getLogger("inventario").info("Avvio su porta %s, dati in %s", os.environ["PORT"], os.environ["DATA_DIR"])
runpy.run_path(os.path.join(QUI, "app.py"), run_name="__main__")
