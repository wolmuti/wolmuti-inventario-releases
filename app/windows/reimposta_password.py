"""Reimposta la password di un utente (da usare se l'unico amministratore l'ha dimenticata)."""
import getpass
import os
import sqlite3
import sys

from werkzeug.security import generate_password_hash

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(os.environ.get("DATA_DIR", os.path.join(RADICE, "dati")), "inventario.db")
if not os.path.exists(DB):
    sys.exit(f"Database non trovato: {DB}")
con = sqlite3.connect(DB)
utenti = con.execute("SELECT username, ruolo, attivo FROM utenti ORDER BY username").fetchall()
print("\nUtenti presenti:")
for u, r, a in utenti:
    print(f"  {u}  ({r}{'' if a else ', disattivato'})")
nome = input("\nNome utente da reimpostare: ").strip()
if not con.execute("SELECT 1 FROM utenti WHERE username=?", (nome,)).fetchone():
    sys.exit("Utente non trovato.")
pw = getpass.getpass("Nuova password (almeno 8 caratteri, non viene mostrata): ")
if len(pw) < 8 or pw != getpass.getpass("Ripeti la password: "):
    sys.exit("Password troppo corta o diversa nei due campi.")
con.execute("UPDATE utenti SET password=?, attivo=1 WHERE username=?", (generate_password_hash(pw), nome))
con.execute("INSERT INTO registro (quando, utente, azione, dettaglio) VALUES (datetime('now','localtime'), ?, ?, ?)",
            ("(da PC server)", "Password reimpostata", nome))
con.commit()
print(f"\nFatto: ora {nome} puo' entrare con la nuova password.")
