"""Conteggio anonimo delle installazioni.

Dopo l'accettazione della licenza, l'app invia UNA sola volta per versione un messaggio con:
  evento (installazione/aggiornamento), nome del programma, versione, sistema operativo,
  versione del sistema, architettura e modalità (installer Windows, Docker, script).
Nessun identificativo del computer, nessun dato dell'inventario, nessun dato personale.
Il paese viene ricavato dal server, che non conserva l'indirizzo IP.
Se il server non risponde, riprova al successivo avvio. Gli errori non bloccano mai l'app.
"""
import json
import os
import platform
import threading
import urllib.request

PROGRAMMA = "inventario-interno"
URL = os.environ.get("STATISTICHE_URL", "https://www.example.com/api/ping.php")


def _sistema():
    s = platform.system().lower()
    if s == "darwin":
        return "mac", platform.mac_ver()[0].split(".")[0] or ""
    if s == "windows":
        return "windows", platform.release()
    if s == "linux":
        return "linux", ""
    return "altro", ""


def _modalita(data_dir):
    if os.environ.get("IN_DOCKER") or os.path.exists("/.dockerenv"):
        return "docker"
    if os.path.exists(os.path.join(os.path.dirname(data_dir), "avvio.cfg")):
        return "installer"
    return "script"


def dati(versione, evento, data_dir):
    os_nome, os_ver = _sistema()
    arch = platform.machine().lower()
    arch = {"amd64": "x86_64", "x64": "x86_64", "aarch64": "arm64"}.get(arch, arch)
    return {"programma": PROGRAMMA, "versione": versione, "evento": evento, "os": os_nome,
            "os_versione": os_ver[:10], "arch": arch[:12], "modo": _modalita(data_dir)}


def _contesto_ssl():
    import ssl
    try:  # certificati aggiornati anche su macOS con Python di python.org
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _invia(versione, data_dir, segno):
    prec = open(segno).read().strip() if os.path.exists(segno) else ""
    if prec == versione:
        return
    corpo = json.dumps(dati(versione, "aggiornamento" if prec else "installazione", data_dir)).encode()
    try:
        req = urllib.request.Request(URL, data=corpo, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "User-Agent": f"{PROGRAMMA}/{versione}"})
        with urllib.request.urlopen(req, timeout=10, context=_contesto_ssl()) as r:
            if r.status != 200:
                return
        with open(segno, "w") as f:
            f.write(versione)
    except Exception:
        pass  # nessuna connessione o rete bloccata: si riprova al prossimo avvio


def invia_in_background(versione, data_dir):
    segno = os.path.join(data_dir, ".statistiche_inviate")
    threading.Thread(target=_invia, args=(versione, data_dir, segno), daemon=True).start()
