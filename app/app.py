"""Inventario Interno - gestione dispositivi e verbali di consegna.

Avvio:  python app.py   (poi apri http://localhost:8080)
Variabili d'ambiente opzionali:
  DATA_DIR      cartella dei dati (database, logo, modelli). Default: ./dati
  PORT          porta HTTP. Default: 8080
  HOST          indirizzo di ascolto. Default: 0.0.0.0 (raggiungibile dalla rete locale)
  SECRET_KEY    chiave per i cookie di sessione (generata automaticamente se assente)
"""
import csv
import io
import os
import secrets
import sqlite3
import sys
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, send_file, session, url_for)

import odt
import statistiche

VERSIONE = "3.2.0"
VERSIONE_LICENZA = "1"

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
RISORSE = getattr(sys, "_MEIPASS", BASE)
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE, "dati"))
os.makedirs(DATA_DIR, exist_ok=True)
DB = os.path.join(DATA_DIR, "inventario.db")
ARCHIVIO = os.path.join(DATA_DIR, "verbali_firmati")
MODELLI = {  # tipo verbale -> (modello predefinito, modello personalizzato caricato dall'utente)
    "consegna": (os.path.join(RISORSE, "modello", "verbale_consegna.odt"), os.path.join(DATA_DIR, "modello_personalizzato.odt")),
    "restituzione": (os.path.join(RISORSE, "modello", "verbale_restituzione.odt"),
                     os.path.join(DATA_DIR, "modello_restituzione_personalizzato.odt")),
}
ESTENSIONI_FIRMATI = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def _secret_key():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    p = os.path.join(DATA_DIR, ".secret_key")
    if not os.path.exists(p):
        with open(p, "w") as f:
            f.write(secrets.token_hex(32))
    return open(p).read().strip()


app = Flask(__name__, template_folder=os.path.join(RISORSE, "templates"),
            static_folder=os.path.join(RISORSE, "static"))
app.secret_key = _secret_key()
app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.permanent_session_lifetime = timedelta(hours=12)

RUOLI = {"admin": "Amministratore", "operatore": "Operatore", "lettura": "Sola lettura"}
DESCRIZIONE_RUOLI = {
    "admin": "fa tutto, compresi utenti, impostazioni, registro attività e backup",
    "operatore": "gestisce dispositivi, dipendenti, gruppi, consegne, restituzioni e verbali firmati",
    "lettura": "consulta elenchi, report e scarica i verbali, ma non modifica nulla",
}
ACQUISIZIONE = {"acquisto": "Acquisto", "noleggio": "Noleggio", "leasing": "Leasing", "comodato": "Comodato d'uso"}

STATI = {"magazzino": "In magazzino", "assegnato": "Assegnato", "guasto": "Guasto / in riparazione", "dismesso": "Dismesso"}
TIPOLOGIE_SUGGERITE = ["PC portatile", "PC fisso", "Monitor", "Smartphone", "Tablet", "Stampante",
                       "Tastiera", "Mouse", "Docking station", "Cuffie", "Router", "SIM"]
IMPOSTAZIONI_DEFAULT = {
    "ente": "Ente/Società",
    "luogo": "",
    "settore": "SETTORE TECNICO",
    "unita": "Unità Ced",
    "consegnatario": "",
    "logo_testo": "LOGO",
    "giorni_preavviso": "60",
    "indirizzo_app": "",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS dipendenti (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL, reparto TEXT, email TEXT, note TEXT,
  attivo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS dispositivi (
  id INTEGER PRIMARY KEY, tipologia TEXT NOT NULL, marca_modello TEXT, inventario TEXT,
  seriale TEXT, fornitore TEXT, fattura TEXT, data_acquisto TEXT, note TEXT,
  stato TEXT NOT NULL DEFAULT 'magazzino', dipendente_id INTEGER REFERENCES dipendenti(id));
CREATE TABLE IF NOT EXISTS verbali (
  id INTEGER PRIMARY KEY, numero TEXT NOT NULL, tipo TEXT NOT NULL, dipendente_id INTEGER NOT NULL
  REFERENCES dipendenti(id), data TEXT NOT NULL, note TEXT, creato_il TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS verbale_righe (
  verbale_id INTEGER NOT NULL REFERENCES verbali(id), dispositivo_id INTEGER NOT NULL REFERENCES dispositivi(id),
  tipologia TEXT, marca_modello TEXT, inventario TEXT, seriale TEXT, fornitore TEXT, fattura TEXT);
CREATE TABLE IF NOT EXISTS impostazioni (chiave TEXT PRIMARY KEY, valore TEXT);
CREATE TABLE IF NOT EXISTS gruppi (
  id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, nome TEXT NOT NULL, piva TEXT, referente TEXT, email TEXT,
  telefono TEXT, indirizzo TEXT, note TEXT, UNIQUE(tipo, nome));
CREATE TABLE IF NOT EXISTS utenti (
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, nome TEXT, password TEXT NOT NULL,
  ruolo TEXT NOT NULL DEFAULT 'operatore', attivo INTEGER NOT NULL DEFAULT 1, ultimo_accesso TEXT);
CREATE TABLE IF NOT EXISTS registro (
  id INTEGER PRIMARY KEY, quando TEXT NOT NULL, utente TEXT, azione TEXT NOT NULL, dettaglio TEXT, ip TEXT);
CREATE TABLE IF NOT EXISTS allegati (
  id INTEGER PRIMARY KEY, verbale_id INTEGER NOT NULL REFERENCES verbali(id), nome_originale TEXT NOT NULL,
  file TEXT NOT NULL, caricato_il TEXT NOT NULL, utente TEXT);
"""

# Tipi di gruppo: dove sono usati (tabella.colonna) e quali campi extra hanno
GRUPPI = {
    "reparto": {"titolo": "Reparti", "singolare": "Reparto", "tabella": "dipendenti", "colonna": "reparto",
                "campi": [("referente", "Responsabile"), ("email", "Email"), ("telefono", "Telefono")]},
    "fornitore": {"titolo": "Fornitori", "singolare": "Fornitore", "tabella": "dispositivi", "colonna": "fornitore",
                  "campi": [("piva", "P. IVA / C.F."), ("referente", "Referente"), ("email", "Email"),
                            ("telefono", "Telefono"), ("indirizzo", "Indirizzo")]},
    "categoria": {"titolo": "Categorie", "singolare": "Categoria (tipologia)", "tabella": "dispositivi", "colonna": "tipologia",
                  "campi": []},
    "sede": {"titolo": "Sedi / ubicazioni", "singolare": "Sede", "tabella": "dispositivi", "colonna": "sede",
             "campi": [("indirizzo", "Indirizzo"), ("referente", "Referente")]},
}
CAMPI_GRUPPO = ["piva", "referente", "email", "telefono", "indirizzo", "note"]


# ---------------------------------------------------------------- database
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def chiudi_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


CARTELLA_BACKUP_AUTO = os.path.join(DATA_DIR, "backup_automatici")


def backup_automatico(motivo):
    """Copia di sicurezza del database (le ultime 20 restano in dati/backup_automatici)."""
    if not os.path.exists(DB) or os.path.getsize(DB) == 0:
        return None
    os.makedirs(CARTELLA_BACKUP_AUTO, exist_ok=True)
    nome = f"inventario_{datetime.now().strftime('%Y-%m-%d_%H%M%S')}_{secure_filename(motivo)}.db"
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(os.path.join(CARTELLA_BACKUP_AUTO, nome))
    src.backup(dst)
    dst.close()
    src.close()
    copie = sorted(f for f in os.listdir(CARTELLA_BACKUP_AUTO) if f.startswith("inventario_") and f.endswith(".db"))
    for vecchia in copie[:-20]:
        os.remove(os.path.join(CARTELLA_BACKUP_AUTO, vecchia))
    return nome


def init_db():
    con = sqlite3.connect(DB)
    # prima di aggiornare il database a una nuova versione ne salva una copia
    try:
        r = con.execute("SELECT valore FROM impostazioni WHERE chiave='versione_db'").fetchone()
        ha_dati = True
    except sqlite3.OperationalError:
        r, ha_dati = None, False
    if ha_dati and (not r or r[0] != VERSIONE):
        con.close()
        backup_automatico(f"prima_di_{VERSIONE}")
        con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    # migrazione dalla v1: colonna sede e gruppi ricavati dai dati già presenti
    colonne = [r[1] for r in con.execute("PRAGMA table_info(dispositivi)")]
    for col in ("sede", "acquisizione", "garanzia_scadenza", "noleggio_scadenza"):  # migrazioni v1/v2 -> v3
        if col not in colonne:
            con.execute(f"ALTER TABLE dispositivi ADD COLUMN {col} TEXT")
    for tipo, g_ in GRUPPI.items():
        con.execute(f"""INSERT OR IGNORE INTO gruppi (tipo, nome) SELECT DISTINCT ?, TRIM({g_['colonna']})
                        FROM {g_['tabella']} WHERE TRIM(COALESCE({g_['colonna']}, '')) <> ''""", (tipo,))
    if not con.execute("SELECT 1 FROM impostazioni WHERE chiave='_categorie_iniziali'").fetchone():
        for t in TIPOLOGIE_SUGGERITE:
            con.execute("INSERT OR IGNORE INTO gruppi (tipo, nome) VALUES ('categoria', ?)", (t,))
        con.execute("INSERT INTO impostazioni (chiave, valore) VALUES ('_categorie_iniziali', '1')")
    con.execute("INSERT OR REPLACE INTO impostazioni (chiave, valore) VALUES ('versione_db', ?)", (VERSIONE,))
    con.commit()
    con.close()


def imp(chiave):
    r = db().execute("SELECT valore FROM impostazioni WHERE chiave=?", (chiave,)).fetchone()
    return r["valore"] if r else IMPOSTAZIONI_DEFAULT.get(chiave, "")


def nomi_gruppo(tipo):
    return [r[0] for r in db().execute("SELECT nome FROM gruppi WHERE tipo=? ORDER BY nome COLLATE NOCASE", (tipo,))]


def assicura_gruppo(tipo, nome):
    """Se si scrive un reparto/fornitore/... nuovo in un modulo, viene aggiunto automaticamente."""
    if nome:
        db().execute("INSERT OR IGNORE INTO gruppi (tipo, nome) VALUES (?, ?)", (tipo, nome))


def logo_path():
    for ext in (".png", ".jpg", ".jpeg"):
        p = os.path.join(DATA_DIR, "logo" + ext)
        if os.path.exists(p):
            return p
    return None


def data_it(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return iso or ""


app.jinja_env.filters["data_it"] = data_it


def utente():
    return g.get("utente")


def puo_scrivere():
    u = utente()
    return bool(u and u["ruolo"] in ("admin", "operatore"))


def e_admin():
    u = utente()
    return bool(u and u["ruolo"] == "admin")


def log(azione, dettaglio=""):
    """Scrive una riga nel registro attività (il commit lo fa chi chiama)."""
    u = utente()
    db().execute("INSERT INTO registro (quando, utente, azione, dettaglio, ip) VALUES (?,?,?,?,?)",
                 (datetime.now().isoformat(timespec="seconds"), u["username"] if u else None, azione, dettaglio,
                  request.remote_addr if request else None))


def descr_disp(r):
    return " ".join(x for x in (r["tipologia"], r["marca_modello"] or "", f"inv. {r['inventario']}" if r["inventario"] else "") if x)


def scadenze(giorni=None):
    """Dispositivi (non dismessi) con garanzia o noleggio scaduti o in scadenza entro N giorni."""
    if giorni is None:
        try:
            giorni = int(imp("giorni_preavviso") or 60)
        except ValueError:
            giorni = 60
    limite = (date.today() + timedelta(days=giorni)).isoformat()
    out = []
    for col, etichetta in (("garanzia_scadenza", "Garanzia"), ("noleggio_scadenza", "Noleggio / leasing")):
        for r in db().execute(f"""SELECT d.*, p.nome AS assegnatario FROM dispositivi d LEFT JOIN dipendenti p ON p.id=d.dipendente_id
                                  WHERE d.stato<>'dismesso' AND COALESCE(d.{col},'')<>'' AND d.{col}<=?""", (limite,)):
            try:
                mancano = (date.fromisoformat(r[col]) - date.today()).days
            except ValueError:
                continue
            out.append({"d": r, "tipo": etichetta, "data": r[col], "giorni": mancano})
    return sorted(out, key=lambda x: x["giorni"])


@app.context_processor
def globali():
    n_scad = 0
    if utente():
        n_scad = len(scadenze())
    return {"STATI": STATI, "GRUPPI": GRUPPI, "RUOLI": RUOLI, "ACQUISIZIONE": ACQUISIZIONE, "nome_ente": imp("ente"),
            "utente": utente(), "puo_scrivere": puo_scrivere(), "e_admin": e_admin(), "n_scadenze": n_scad,
            "oggi_iso": date.today().isoformat(), "VERSIONE": VERSIONE}


# ---------------------------------------------------------------- accesso, utenti e ruoli
LIBERI = {"login", "static", "primo_accesso", "licenza"}
SOLO_ADMIN = {"utenti", "utente_scheda", "registro", "impostazioni", "backup", "esporta_registro"}
SEMPRE_PERMESSI = {"logout", "profilo"}  # anche per chi è in sola lettura


@app.before_request
def controlla_accesso():
    if request.endpoint == "static":
        return
    # protezione base contro richieste da altri siti
    if request.method == "POST":
        origine = request.headers.get("Origin") or request.headers.get("Referer")
        if origine and urlparse(origine).netloc != request.host:
            abort(403)
    d = db()
    if not licenza_accettata() and request.endpoint not in ("licenza", "login", "logout"):
        return redirect(url_for("licenza"))
    if not d.execute("SELECT 1 FROM utenti LIMIT 1").fetchone():
        if request.endpoint not in ("primo_accesso", "licenza"):
            return redirect(url_for("primo_accesso"))
        return
    uid = session.get("uid")
    if uid:
        u = d.execute("SELECT * FROM utenti WHERE id=? AND attivo=1", (uid,)).fetchone()
        if u and session.get("ver") == u["password"][-12:]:
            g.utente = u
        else:
            session.clear()
    if request.endpoint in LIBERI:
        return
    if not utente():
        return redirect(url_for("login", next=request.full_path if request.query_string else request.path))
    if request.endpoint in SOLO_ADMIN and not e_admin():
        flash("Questa sezione è riservata agli amministratori", "errore")
        return redirect(url_for("home"))
    if request.method == "POST" and not puo_scrivere() and request.endpoint not in SEMPRE_PERMESSI:
        flash("Il tuo utente è in sola lettura: non puoi modificare i dati", "errore")
        return redirect(request.referrer or url_for("home"))


# ---------------------------------------------------------------- licenza e statistiche anonime
SEGNO_LICENZA = os.path.join(DATA_DIR, ".licenza_accettata")  # scritto anche dall'installer Windows


def licenza_accettata():
    if os.path.exists(SEGNO_LICENZA) and open(SEGNO_LICENZA).read().strip() == VERSIONE_LICENZA:
        return True
    r = db().execute("SELECT valore FROM impostazioni WHERE chiave='licenza_accettata'").fetchone()
    return bool(r and r["valore"] == VERSIONE_LICENZA)


@app.route("/licenza", methods=["GET", "POST"])
def licenza():
    d = db()
    ci_sono_utenti = bool(d.execute("SELECT 1 FROM utenti LIMIT 1").fetchone())
    if licenza_accettata():
        return redirect(url_for("home"))
    puo_accettare = not ci_sono_utenti or e_admin()
    if request.method == "POST" and puo_accettare:
        if request.form.get("accetto") != "1":
            flash("Per usare il programma devi accettare la licenza e l'informativa", "errore")
        else:
            d.execute("INSERT OR REPLACE INTO impostazioni (chiave, valore) VALUES ('licenza_accettata', ?)",
                      (VERSIONE_LICENZA,))
            with open(SEGNO_LICENZA, "w") as f:
                f.write(VERSIONE_LICENZA)
            if ci_sono_utenti:
                log("Licenza accettata", f"versione {VERSIONE_LICENZA}")
            d.commit()
            statistiche.invia_in_background(VERSIONE, DATA_DIR)
            return redirect(url_for("home"))
    testo = open(os.path.join(RISORSE, "LICENZA.txt"), encoding="utf-8").read()
    return render_template("licenza.html", testo=testo, puo_accettare=puo_accettare,
                           ci_sono_utenti=ci_sono_utenti, versione=VERSIONE)


def _entra(u):
    session.clear()
    session["uid"] = u["id"]
    session["ver"] = u["password"][-12:]  # se la password cambia, le altre sessioni scadono
    session.permanent = True
    g.utente = u
    db().execute("UPDATE utenti SET ultimo_accesso=? WHERE id=?", (datetime.now().isoformat(timespec="seconds"), u["id"]))


def _password_valida(pw):
    return len(pw) >= 8


@app.route("/primo-accesso", methods=["GET", "POST"])
def primo_accesso():
    d = db()
    if d.execute("SELECT 1 FROM utenti LIMIT 1").fetchone():
        return redirect(url_for("login"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        pw = request.form.get("password", "")
        if not username or not _password_valida(pw):
            flash("Inserisci un nome utente e una password di almeno 8 caratteri", "errore")
        elif pw != request.form.get("password2"):
            flash("Le due password non coincidono", "errore")
        else:
            cur = d.execute("INSERT INTO utenti (username, nome, password, ruolo) VALUES (?,?,?, 'admin')",
                            (username, request.form.get("nome", "").strip(), generate_password_hash(pw)))
            u = d.execute("SELECT * FROM utenti WHERE id=?", (cur.lastrowid,)).fetchone()
            _entra(u)
            log("Utente creato", f"{username} (amministratore, primo accesso)")
            d.commit()
            flash("Benvenuto! Inizia dalle impostazioni: nome della società e logo.", "ok")
            return redirect(url_for("impostazioni"))
    return render_template("primo_accesso.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        d = db()
        username = request.form.get("username", "").strip()
        u = d.execute("SELECT * FROM utenti WHERE username=? AND attivo=1", (username,)).fetchone()
        if u and check_password_hash(u["password"], request.form.get("password", "")):
            _entra(u)
            log("Accesso")
            d.commit()
            nxt = request.args.get("next", "/")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "/")
        log("Accesso fallito", f"utente: {username}")
        d.commit()
        flash("Nome utente o password errati", "errore")
    return render_template("login.html")


@app.route("/logout")
def logout():
    if utente():
        log("Uscita")
        db().commit()
    session.clear()
    return redirect(url_for("login"))


@app.route("/profilo", methods=["GET", "POST"])
def profilo():
    if request.method == "POST":
        u = utente()
        nuova = request.form.get("nuova", "")
        if not check_password_hash(u["password"], request.form.get("attuale", "")):
            flash("La password attuale non è corretta", "errore")
        elif not _password_valida(nuova) or nuova != request.form.get("nuova2"):
            flash("La nuova password deve avere almeno 8 caratteri e coincidere nei due campi", "errore")
        else:
            d = db()
            d.execute("UPDATE utenti SET password=? WHERE id=?", (generate_password_hash(nuova), u["id"]))
            log("Password cambiata")
            d.commit()
            _entra(d.execute("SELECT * FROM utenti WHERE id=?", (u["id"],)).fetchone())
            d.commit()
            flash("Password aggiornata", "ok")
            return redirect(url_for("home"))
    return render_template("profilo.html")


@app.route("/utenti")
def utenti():
    righe = db().execute("SELECT * FROM utenti ORDER BY attivo DESC, username").fetchall()
    return render_template("utenti.html", righe=righe, descrizioni=DESCRIZIONE_RUOLI)


@app.route("/utenti/nuovo", methods=["GET", "POST"])
@app.route("/utenti/<int:id>", methods=["GET", "POST"])
def utente_scheda(id=None):
    d = db()
    riga = d.execute("SELECT * FROM utenti WHERE id=?", (id,)).fetchone() if id else None
    if id and not riga:
        abort(404)
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        nome = request.form.get("nome", "").strip()
        ruolo = request.form.get("ruolo", "operatore")
        attivo = 1 if request.form.get("attivo", "1") == "1" else 0
        pw = request.form.get("password", "")
        if ruolo not in RUOLI or not username:
            flash("Nome utente e ruolo sono obbligatori", "errore")
            return redirect(request.url)
        if d.execute("SELECT 1 FROM utenti WHERE username=? AND id IS NOT ?", (username, id)).fetchone():
            flash("Nome utente già in uso", "errore")
            return redirect(request.url)
        if (not id or pw) and not _password_valida(pw):
            flash("La password deve avere almeno 8 caratteri", "errore")
            return redirect(request.url)
        if id and riga["ruolo"] == "admin" and (ruolo != "admin" or not attivo):
            altri = d.execute("SELECT COUNT(*) FROM utenti WHERE ruolo='admin' AND attivo=1 AND id<>?", (id,)).fetchone()[0]
            if not altri:
                flash("Deve restare almeno un amministratore attivo", "errore")
                return redirect(request.url)
        if id:
            d.execute("UPDATE utenti SET username=?, nome=?, ruolo=?, attivo=? WHERE id=?", (username, nome, ruolo, attivo, id))
            if pw:
                d.execute("UPDATE utenti SET password=? WHERE id=?", (generate_password_hash(pw), id))
            log("Utente modificato", f"{username}: {RUOLI[ruolo]}{'' if attivo else ', disattivato'}{', password reimpostata' if pw else ''}")
        else:
            id = d.execute("INSERT INTO utenti (username, nome, password, ruolo) VALUES (?,?,?,?)",
                           (username, nome, generate_password_hash(pw), ruolo)).lastrowid
            log("Utente creato", f"{username}: {RUOLI[ruolo]}")
        d.commit()
        flash("Utente salvato", "ok")
        return redirect(url_for("utenti"))
    return render_template("utente.html", riga=riga, id=id, descrizioni=DESCRIZIONE_RUOLI)


@app.route("/registro")
def registro():
    q = request.args.get("q", "").strip()
    chi = request.args.get("utente", "")
    sql, par = "SELECT * FROM registro WHERE 1=1", []
    if q:
        sql += " AND (azione LIKE ? OR dettaglio LIKE ?)"
        par += [f"%{q}%"] * 2
    if chi:
        sql += " AND utente=?"
        par.append(chi)
    righe = db().execute(sql + " ORDER BY id DESC LIMIT 1000", par).fetchall()
    nomi = [r[0] for r in db().execute("SELECT DISTINCT utente FROM registro WHERE utente IS NOT NULL ORDER BY utente")]
    return render_template("registro.html", righe=righe, q=q, chi=chi, nomi=nomi)


@app.route("/registro/esporta.csv")
def esporta_registro():
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["quando", "utente", "azione", "dettaglio", "ip"])
    for r in db().execute("SELECT * FROM registro ORDER BY id"):
        w.writerow([r["quando"], r["utente"], r["azione"], r["dettaglio"], r["ip"]])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=registro_attivita.csv"})


# ---------------------------------------------------------------- home
@app.route("/")
def home():
    d = db()
    conteggi = {s: d.execute("SELECT COUNT(*) FROM dispositivi WHERE stato=?", (s,)).fetchone()[0] for s in STATI}
    ultimi = d.execute("""SELECT v.*, p.nome, (SELECT COUNT(*) FROM allegati a WHERE a.verbale_id=v.id) AS firmati
                          FROM verbali v JOIN dipendenti p ON p.id=v.dipendente_id ORDER BY v.id DESC LIMIT 8""").fetchall()
    da_firmare = d.execute("""SELECT COUNT(*) FROM verbali v WHERE NOT EXISTS (SELECT 1 FROM allegati a WHERE a.verbale_id=v.id)""").fetchone()[0]
    return render_template("home.html", conteggi=conteggi, ultimi=ultimi, scad=scadenze()[:10], da_firmare=da_firmare,
                           n_dipendenti=d.execute("SELECT COUNT(*) FROM dipendenti WHERE attivo=1").fetchone()[0])


# ---------------------------------------------------------------- dispositivi
CAMPI_DISP = ["tipologia", "marca_modello", "inventario", "seriale", "fornitore", "fattura", "sede", "data_acquisto", "note",
              "acquisizione", "garanzia_scadenza", "noleggio_scadenza"]


def opzioni_dispositivo():
    return {"categorie": nomi_gruppo("categoria"), "fornitori": nomi_gruppo("fornitore"), "sedi": nomi_gruppo("sede")}


@app.route("/dispositivi")
def dispositivi():
    q = request.args.get("q", "").strip()
    stato = request.args.get("stato", "")
    filtri = {k: request.args.get(k, "") for k in ("tipologia", "fornitore", "sede", "reparto")}
    sql = """SELECT d.*, p.nome AS assegnatario, p.reparto FROM dispositivi d
             LEFT JOIN dipendenti p ON p.id=d.dipendente_id WHERE 1=1"""
    par = []
    if q:
        sql += " AND (" + " OR ".join(f"d.{c} LIKE ?" for c in CAMPI_DISP[:7]) + " OR p.nome LIKE ?)"
        par += [f"%{q}%"] * 8
    if stato:
        sql += " AND d.stato=?"
        par.append(stato)
    for k, v in filtri.items():
        if v:
            sql += f" AND {'p' if k == 'reparto' else 'd'}.{k}=?"
            par.append(v)
    sql += " ORDER BY d.tipologia, d.inventario"
    return render_template("dispositivi.html", righe=db().execute(sql, par).fetchall(), q=q, stato=stato,
                           filtri=filtri, reparti=nomi_gruppo("reparto"), **opzioni_dispositivo())


@app.route("/dispositivi/nuovo", methods=["GET", "POST"])
@app.route("/dispositivi/<int:id>", methods=["GET", "POST"])
def dispositivo(id=None):
    d = db()
    riga = d.execute("SELECT * FROM dispositivi WHERE id=?", (id,)).fetchone() if id else None
    if id and not riga:
        abort(404)
    if request.method == "POST":
        val = {c: request.form.get(c, "").strip() for c in CAMPI_DISP}
        if val["acquisizione"] not in ACQUISIZIONE:
            val["acquisizione"] = "acquisto"
        if not val["tipologia"]:
            flash("La tipologia è obbligatoria", "errore")
            return render_template("dispositivo.html", riga=val, id=id, storico=[], **opzioni_dispositivo())
        if val["inventario"]:
            dup = d.execute("SELECT id FROM dispositivi WHERE inventario=? AND id IS NOT ?", (val["inventario"], id)).fetchone()
            if dup:
                flash(f"Attenzione: il numero di inventario {val['inventario']} è già usato da un altro dispositivo", "avviso")
        stato = request.form.get("stato")
        assicura_gruppo("categoria", val["tipologia"])
        assicura_gruppo("fornitore", val["fornitore"])
        assicura_gruppo("sede", val["sede"])
        if id:
            d.execute(f"UPDATE dispositivi SET {', '.join(c + '=?' for c in CAMPI_DISP)} WHERE id=?",
                      [*val.values(), id])
            modifiche = [c for c in CAMPI_DISP if (riga[c] or "") != val[c]]
            if stato in ("magazzino", "guasto", "dismesso") and riga["stato"] != "assegnato" and stato != riga["stato"]:
                d.execute("UPDATE dispositivi SET stato=? WHERE id=?", (stato, id))
                modifiche.append(f"stato: {STATI[riga['stato']]} → {STATI[stato]}")
            log("Dispositivo modificato", f"#{id} {descr_disp(val)}" + (f" ({', '.join(modifiche)})" if modifiche else ""))
        else:
            nid = d.execute(f"INSERT INTO dispositivi ({', '.join(CAMPI_DISP)}) VALUES ({', '.join('?' * len(CAMPI_DISP))})",
                            list(val.values())).lastrowid
            log("Dispositivo creato", f"#{nid} {descr_disp(val)}")
        d.commit()
        flash("Dispositivo salvato", "ok")
        if request.form.get("altro"):
            return redirect(url_for("dispositivo"))
        return redirect(url_for("dispositivi"))
    storico = []
    if id:
        storico = d.execute("""SELECT v.*, p.nome FROM verbale_righe r JOIN verbali v ON v.id=r.verbale_id
                               JOIN dipendenti p ON p.id=v.dipendente_id WHERE r.dispositivo_id=? ORDER BY v.data DESC, v.id DESC""",
                            (id,)).fetchall()
    return render_template("dispositivo.html", riga=riga, id=id, storico=storico, **opzioni_dispositivo())


@app.route("/dispositivi/<int:id>/elimina", methods=["POST"])
def elimina_dispositivo(id):
    d = db()
    if d.execute("SELECT 1 FROM verbale_righe WHERE dispositivo_id=?", (id,)).fetchone():
        flash("Il dispositivo compare in un verbale: non si può eliminare, impostalo come 'Dismesso'", "errore")
        return redirect(url_for("dispositivo", id=id))
    r = d.execute("SELECT * FROM dispositivi WHERE id=?", (id,)).fetchone()
    if r:
        log("Dispositivo eliminato", f"#{id} {descr_disp(r)}")
    d.execute("DELETE FROM dispositivi WHERE id=?", (id,))
    d.commit()
    flash("Dispositivo eliminato", "ok")
    return redirect(url_for("dispositivi"))


@app.route("/dispositivi/esporta.csv")
def esporta_dispositivi():
    righe = db().execute("""SELECT d.*, p.nome AS assegnatario FROM dispositivi d
                            LEFT JOIN dipendenti p ON p.id=d.dipendente_id ORDER BY d.id""").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(CAMPI_DISP + ["stato", "assegnatario"])
    for r in righe:
        w.writerow([r[c] for c in CAMPI_DISP] + [r["stato"], r["assegnatario"] or ""])
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=dispositivi.csv"})


@app.route("/dispositivi/importa", methods=["GET", "POST"])
def importa_dispositivi():
    if request.method == "POST":
        f = request.files.get("file")
        if not f:
            flash("Seleziona un file CSV", "errore")
            return redirect(request.url)
        testo = f.read().decode("utf-8-sig", errors="replace")
        sep = ";" if testo.count(";") >= testo.count(",") else ","
        reader = csv.DictReader(io.StringIO(testo), delimiter=sep)
        n = 0
        d = db()
        for r in reader:
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            if not r.get("tipologia"):
                continue
            if r.get("acquisizione") not in ACQUISIZIONE:
                r["acquisizione"] = "acquisto"
            d.execute(f"INSERT INTO dispositivi ({', '.join(CAMPI_DISP)}) VALUES ({', '.join('?' * len(CAMPI_DISP))})",
                      [r.get(c, "") for c in CAMPI_DISP])
            for tipo, col in (("categoria", "tipologia"), ("fornitore", "fornitore"), ("sede", "sede")):
                assicura_gruppo(tipo, r.get(col, ""))
            n += 1
        log("Importazione CSV", f"{n} dispositivi da {f.filename}")
        d.commit()
        flash(f"Importati {n} dispositivi", "ok")
        return redirect(url_for("dispositivi"))
    return render_template("importa.html", campi=CAMPI_DISP)


# ---------------------------------------------------------------- dipendenti
@app.route("/dipendenti")
def dipendenti():
    reparto = request.args.get("reparto", "")
    righe = db().execute("""SELECT p.*, (SELECT COUNT(*) FROM dispositivi d WHERE d.dipendente_id=p.id) AS n
                            FROM dipendenti p WHERE (?='' OR p.reparto=?) ORDER BY p.attivo DESC, p.nome""",
                         (reparto, reparto)).fetchall()
    return render_template("dipendenti.html", righe=righe, reparto=reparto, reparti=nomi_gruppo("reparto"))


@app.route("/dipendenti/nuovo", methods=["GET", "POST"])
@app.route("/dipendenti/<int:id>", methods=["GET", "POST"])
def dipendente(id=None):
    d = db()
    riga = d.execute("SELECT * FROM dipendenti WHERE id=?", (id,)).fetchone() if id else None
    if id and not riga:
        abort(404)
    if request.method == "POST":
        val = [request.form.get(c, "").strip() for c in ("nome", "reparto", "email", "note")]
        attivo = 1 if request.form.get("attivo", "1") == "1" else 0
        if not val[0]:
            flash("Il nome è obbligatorio", "errore")
            return redirect(request.url)
        assicura_gruppo("reparto", val[1])
        if id:
            d.execute("UPDATE dipendenti SET nome=?, reparto=?, email=?, note=?, attivo=? WHERE id=?", [*val, attivo, id])
            log("Dipendente modificato", f"{val[0]}" + ("" if attivo else " (non attivo)"))
        else:
            cur = d.execute("INSERT INTO dipendenti (nome, reparto, email, note) VALUES (?,?,?,?)", val)
            id = cur.lastrowid
            log("Dipendente creato", val[0])
        d.commit()
        flash("Dipendente salvato", "ok")
        return redirect(url_for("dipendente", id=id))
    assegnati = d.execute("SELECT * FROM dispositivi WHERE dipendente_id=? ORDER BY tipologia", (id,)).fetchall() if id else []
    verbali = d.execute("SELECT * FROM verbali WHERE dipendente_id=? ORDER BY data DESC, id DESC", (id,)).fetchall() if id else []
    return render_template("dipendente.html", riga=riga, id=id, assegnati=assegnati, verbali=verbali,
                           reparti=nomi_gruppo("reparto"))


# ---------------------------------------------------------------- verbali
def prossimo_numero(d, anno):
    n = d.execute("SELECT COUNT(*) FROM verbali WHERE substr(data,1,4)=?", (str(anno),)).fetchone()[0] + 1
    while d.execute("SELECT 1 FROM verbali WHERE numero=?", (f"{anno}/{n:03d}",)).fetchone():
        n += 1
    return f"{anno}/{n:03d}"


@app.route("/movimento/<tipo>", methods=["GET", "POST"])
def movimento(tipo):
    if tipo not in ("consegna", "restituzione"):
        abort(404)
    d = db()
    dip_id = request.values.get("dipendente_id", type=int)
    if request.method == "POST":
        ids = request.form.getlist("dispositivi", type=int)
        data = request.form.get("data") or date.today().isoformat()
        if not dip_id or not ids:
            flash("Scegli il dipendente e almeno un dispositivo", "errore")
            return redirect(url_for("movimento", tipo=tipo, dipendente_id=dip_id or ""))
        stato_atteso = "magazzino" if tipo == "consegna" else "assegnato"
        disp = d.execute(f"SELECT * FROM dispositivi WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
        for x in disp:
            if x["stato"] != stato_atteso or (tipo == "restituzione" and x["dipendente_id"] != dip_id):
                flash(f"Il dispositivo {x['tipologia']} {x['inventario'] or ''} non è disponibile per questa operazione", "errore")
                return redirect(url_for("movimento", tipo=tipo, dipendente_id=dip_id))
        numero = prossimo_numero(d, data[:4])
        cur = d.execute("INSERT INTO verbali (numero, tipo, dipendente_id, data, note, creato_il) VALUES (?,?,?,?,?,?)",
                        (numero, tipo, dip_id, data, request.form.get("note", ""), datetime.now().isoformat(timespec="seconds")))
        vid = cur.lastrowid
        for x in disp:
            d.execute("""INSERT INTO verbale_righe (verbale_id, dispositivo_id, tipologia, marca_modello, inventario, seriale,
                         fornitore, fattura) VALUES (?,?,?,?,?,?,?,?)""",
                      (vid, x["id"], x["tipologia"], x["marca_modello"], x["inventario"], x["seriale"], x["fornitore"], x["fattura"]))
            if tipo == "consegna":
                d.execute("UPDATE dispositivi SET stato='assegnato', dipendente_id=? WHERE id=?", (dip_id, x["id"]))
            else:
                d.execute("UPDATE dispositivi SET stato='magazzino', dipendente_id=NULL WHERE id=?", (x["id"],))
        nome = d.execute("SELECT nome FROM dipendenti WHERE id=?", (dip_id,)).fetchone()[0]
        log(f"Verbale di {tipo}", f"n. {numero} – {nome}: " + "; ".join(descr_disp(x) for x in disp))
        d.commit()
        flash(f"Verbale n. {numero} creato", "ok")
        return redirect(url_for("verbale", id=vid))

    persone = d.execute("SELECT * FROM dipendenti WHERE attivo=1 ORDER BY nome").fetchall()
    if tipo == "consegna":
        disponibili = d.execute("SELECT * FROM dispositivi WHERE stato='magazzino' ORDER BY tipologia, inventario").fetchall()
    else:
        disponibili = d.execute("SELECT * FROM dispositivi WHERE stato='assegnato' AND dipendente_id=? ORDER BY tipologia",
                                (dip_id or 0,)).fetchall()
    return render_template("movimento.html", tipo=tipo, persone=persone, disponibili=disponibili,
                           dip_id=dip_id, oggi=date.today().isoformat())


@app.route("/verbali")
def verbali():
    filtro = request.args.get("firmati", "")
    sql = """SELECT v.*, p.nome, (SELECT COUNT(*) FROM verbale_righe r WHERE r.verbale_id=v.id) AS n,
                    (SELECT COUNT(*) FROM allegati a WHERE a.verbale_id=v.id) AS firmati
             FROM verbali v JOIN dipendenti p ON p.id=v.dipendente_id"""
    if filtro == "no":
        sql += " WHERE NOT EXISTS (SELECT 1 FROM allegati a WHERE a.verbale_id=v.id)"
    elif filtro == "si":
        sql += " WHERE EXISTS (SELECT 1 FROM allegati a WHERE a.verbale_id=v.id)"
    righe = db().execute(sql + " ORDER BY v.data DESC, v.id DESC").fetchall()
    return render_template("verbali.html", righe=righe, filtro=filtro)


@app.route("/verbali/<int:id>")
def verbale(id):
    v = db().execute("SELECT v.*, p.nome FROM verbali v JOIN dipendenti p ON p.id=v.dipendente_id WHERE v.id=?", (id,)).fetchone()
    if not v:
        abort(404)
    righe = db().execute("SELECT * FROM verbale_righe WHERE verbale_id=?", (id,)).fetchall()
    allegati = db().execute("SELECT * FROM allegati WHERE verbale_id=? ORDER BY id", (id,)).fetchall()
    return render_template("verbale.html", v=v, righe=righe, allegati=allegati, pdf_ok=bool(odt.trova_libreoffice()))


def modello_per(tipo):
    predefinito, personalizzato = MODELLI[tipo]
    return personalizzato if os.path.exists(personalizzato) else predefinito


def crea_documento(id):
    d = db()
    v = d.execute("SELECT v.*, p.nome FROM verbali v JOIN dipendenti p ON p.id=v.dipendente_id WHERE v.id=?", (id,)).fetchone()
    if not v:
        abort(404)
    righe = d.execute("SELECT * FROM verbale_righe WHERE verbale_id=?", (id,)).fetchall()
    consegna = v["tipo"] == "consegna"
    valori = {
        "LOGO_TESTO": imp("logo_testo"),
        "SETTORE": imp("settore"),
        "UNITA": imp("unita"),
        "TITOLO": "VERBALE DI CONSEGNA STRUMENTAZIONE" if consegna else "VERBALE DI RESTITUZIONE STRUMENTAZIONE",
        "FRASE": "Le vengono consegnati in data",
        "NUMERO": v["numero"],
        "NOME": v["nome"],
        "DATA": data_it(v["data"]),
        "ENTE": imp("ente"),
        "LUOGO": imp("luogo"),
        "CONSEGNATARIO": imp("consegnatario"),
        "NOTE": v["note"] or ("" if consegna else "nessuna annotazione"),
    }
    dati = [{"TIPOLOGIA": r["tipologia"], "MODELLO": r["marca_modello"], "INVENTARIO": r["inventario"],
             "SERIALE": r["seriale"], "FORNITORE": r["fornitore"], "FATTURA": r["fattura"]} for r in righe]
    nome_file = secure_filename(f"verbale_{v['tipo']}_{v['numero'].replace('/', '-')}_{v['nome']}") or "verbale"
    return odt.genera_odt(modello_per(v["tipo"]), valori, dati, logo_path()), nome_file


@app.route("/verbali/<int:id>/odt")
def verbale_odt(id):
    dati, nome = crea_documento(id)
    return send_file(io.BytesIO(dati), mimetype="application/vnd.oasis.opendocument.text",
                     as_attachment=True, download_name=nome + ".odt")


@app.route("/verbali/<int:id>/pdf")
def verbale_pdf(id):
    dati, nome = crea_documento(id)
    pdf = odt.odt_a_pdf(dati)
    if not pdf:
        flash("Per il PDF serve LibreOffice installato su questo computer. Scarica l'ODT e salvalo in PDF.", "errore")
        return redirect(url_for("verbale", id=id))
    inline = request.args.get("stampa") == "1"
    return send_file(io.BytesIO(pdf), mimetype="application/pdf", as_attachment=not inline, download_name=nome + ".pdf")


@app.route("/verbali/<int:id>/firmato", methods=["POST"])
def carica_firmato(id):
    d = db()
    v = d.execute("SELECT * FROM verbali WHERE id=?", (id,)).fetchone()
    if not v:
        abort(404)
    caricati = 0
    for f in request.files.getlist("file"):
        if not f or not f.filename:
            continue
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in ESTENSIONI_FIRMATI:
            flash(f"{f.filename}: formato non ammesso (usa PDF, JPG, PNG o TIFF)", "errore")
            continue
        cartella = os.path.join(ARCHIVIO, v["data"][:4])
        os.makedirs(cartella, exist_ok=True)
        nome = f"{v['numero'].replace('/', '-')}_{v['tipo']}_{secrets.token_hex(4)}{ext}"
        f.save(os.path.join(cartella, nome))
        d.execute("INSERT INTO allegati (verbale_id, nome_originale, file, caricato_il, utente) VALUES (?,?,?,?,?)",
                  (id, f.filename, os.path.join(v["data"][:4], nome), datetime.now().isoformat(timespec="seconds"),
                   utente()["username"]))
        log("Verbale firmato caricato", f"n. {v['numero']}: {f.filename}")
        caricati += 1
    d.commit()
    if caricati:
        flash("Verbale firmato archiviato", "ok")
    return redirect(url_for("verbale", id=id))


@app.route("/allegati/<int:id>")
def allegato(id):
    a = db().execute("SELECT * FROM allegati WHERE id=?", (id,)).fetchone()
    if not a:
        abort(404)
    percorso = os.path.realpath(os.path.join(ARCHIVIO, a["file"]))
    if not percorso.startswith(os.path.realpath(ARCHIVIO)) or not os.path.exists(percorso):
        abort(404)
    return send_file(percorso, as_attachment=request.args.get("scarica") == "1", download_name=a["nome_originale"])


@app.route("/allegati/<int:id>/elimina", methods=["POST"])
def elimina_allegato(id):
    d = db()
    a = d.execute("SELECT a.*, v.numero FROM allegati a JOIN verbali v ON v.id=a.verbale_id WHERE a.id=?", (id,)).fetchone()
    if not a:
        abort(404)
    percorso = os.path.realpath(os.path.join(ARCHIVIO, a["file"]))
    if percorso.startswith(os.path.realpath(ARCHIVIO)) and os.path.exists(percorso):
        os.remove(percorso)
    d.execute("DELETE FROM allegati WHERE id=?", (id,))
    log("Verbale firmato eliminato", f"n. {a['numero']}: {a['nome_originale']}")
    d.commit()
    flash("Allegato eliminato", "ok")
    return redirect(url_for("verbale", id=a["verbale_id"]))


CAMPI_RIGA_VERBALE = ["tipologia", "marca_modello", "inventario", "seriale", "fornitore", "fattura"]


def ultimo_verbale_di(d, dispositivo_id):
    return d.execute("SELECT MAX(verbale_id) FROM verbale_righe WHERE dispositivo_id=?", (dispositivo_id,)).fetchone()[0]


@app.route("/verbali/<int:id>/modifica", methods=["GET", "POST"])
def modifica_verbale(id):
    d = db()
    v = d.execute("SELECT v.*, p.nome FROM verbali v JOIN dipendenti p ON p.id=v.dipendente_id WHERE v.id=?", (id,)).fetchone()
    if not v:
        abort(404)
    righe = d.execute("""SELECT r.rowid AS rid, r.*, x.stato, x.dipendente_id AS dip_attuale FROM verbale_righe r
                         JOIN dispositivi x ON x.id=r.dispositivo_id WHERE r.verbale_id=? ORDER BY r.rowid""", (id,)).fetchall()
    consegna = v["tipo"] == "consegna"
    firmato = d.execute("SELECT 1 FROM allegati WHERE verbale_id=?", (id,)).fetchone() is not None
    bloccati = {r["dispositivo_id"] for r in righe if ultimo_verbale_di(d, r["dispositivo_id"]) != id}

    if request.method == "POST":
        f = request.form
        numero = f.get("numero", "").strip() or v["numero"]
        data = f.get("data", "").strip() or v["data"]
        note = f.get("note", "").strip()
        nuovo_dip = f.get("dipendente_id", type=int) or v["dipendente_id"]
        da_togliere = set(f.getlist("togli", type=int))
        da_aggiungere = f.getlist("aggiungi", type=int)
        aggiorna_schede = f.get("aggiorna_schede") == "1"
        errori = []
        try:
            date.fromisoformat(data)
        except ValueError:
            errori.append("Data non valida")
        if numero != v["numero"] and d.execute("SELECT 1 FROM verbali WHERE numero=? AND id<>?", (numero, id)).fetchone():
            errori.append(f"Il numero {numero} è già usato da un altro verbale")
        if not consegna:
            nuovo_dip = v["dipendente_id"]
        rimasti = [r for r in righe if r["dispositivo_id"] not in da_togliere]
        if not rimasti and not da_aggiungere:
            errori.append("Il verbale deve contenere almeno un dispositivo (per eliminarlo usa «Annulla verbale»)")
        for r in righe:
            if r["dispositivo_id"] in da_togliere and r["dispositivo_id"] in bloccati:
                errori.append(f"{r['tipologia']} {r['inventario'] or ''}: ha movimenti successivi, non si può togliere")
        if nuovo_dip != v["dipendente_id"] and any(r["dispositivo_id"] in bloccati for r in rimasti):
            errori.append("Non si può cambiare dipendente: alcuni dispositivi hanno già movimenti successivi")
        nuovi = []
        if da_aggiungere:
            nuovi = d.execute(f"SELECT * FROM dispositivi WHERE id IN ({','.join('?' * len(da_aggiungere))})", da_aggiungere).fetchall()
            for x in nuovi:
                ok = x["stato"] == "magazzino" if consegna else (x["stato"] == "assegnato" and x["dipendente_id"] == v["dipendente_id"])
                if not ok or x["id"] in {r["dispositivo_id"] for r in righe}:
                    errori.append(f"{x['tipologia']} {x['inventario'] or ''} non è disponibile per questo verbale")
        if errori:
            for e in errori:
                flash(e, "errore")
            return redirect(url_for("modifica_verbale", id=id))

        modifiche = []
        if numero != v["numero"]:
            modifiche.append(f"numero {v['numero']} → {numero}")
        if data != v["data"]:
            modifiche.append(f"data {data_it(v['data'])} → {data_it(data)}")
        if note != (v["note"] or ""):
            modifiche.append("note")
        if nuovo_dip != v["dipendente_id"]:
            nome_nuovo = d.execute("SELECT nome FROM dipendenti WHERE id=?", (nuovo_dip,)).fetchone()
            if not nome_nuovo:
                abort(400)
            modifiche.append(f"dipendente {v['nome']} → {nome_nuovo[0]}")
            for r in rimasti:
                if r["stato"] == "assegnato" and r["dip_attuale"] == v["dipendente_id"]:
                    d.execute("UPDATE dispositivi SET dipendente_id=? WHERE id=?", (nuovo_dip, r["dispositivo_id"]))
        d.execute("UPDATE verbali SET numero=?, data=?, note=?, dipendente_id=? WHERE id=?", (numero, data, note, nuovo_dip, id))

        # righe: correzioni del testo stampato
        for r in rimasti:
            val = {c: f.get(f"{c}_{r['rid']}", "").strip() for c in CAMPI_RIGA_VERBALE}
            if not val["tipologia"]:
                val["tipologia"] = r["tipologia"]
            cambiati = [c for c in CAMPI_RIGA_VERBALE if (r[c] or "") != val[c]]
            if cambiati:
                d.execute(f"UPDATE verbale_righe SET {', '.join(c + '=?' for c in CAMPI_RIGA_VERBALE)} WHERE rowid=?",
                          [*val.values(), r["rid"]])
                modifiche.append(f"riga {val['tipologia']} {val['inventario']}: {', '.join(cambiati)}")
                if aggiorna_schede:
                    d.execute(f"UPDATE dispositivi SET {', '.join(c + '=?' for c in CAMPI_RIGA_VERBALE)} WHERE id=?",
                              [*val.values(), r["dispositivo_id"]])
                    assicura_gruppo("categoria", val["tipologia"])
                    assicura_gruppo("fornitore", val["fornitore"])
        # righe tolte: il dispositivo torna com'era prima di questo verbale
        for r in righe:
            if r["dispositivo_id"] in da_togliere:
                if consegna:
                    d.execute("UPDATE dispositivi SET stato='magazzino', dipendente_id=NULL WHERE id=?", (r["dispositivo_id"],))
                else:
                    d.execute("UPDATE dispositivi SET stato='assegnato', dipendente_id=? WHERE id=?", (v["dipendente_id"], r["dispositivo_id"]))
                d.execute("DELETE FROM verbale_righe WHERE rowid=?", (r["rid"],))
                modifiche.append(f"tolto {descr_disp(r)}")
        # dispositivi aggiunti
        for x in nuovi:
            d.execute("""INSERT INTO verbale_righe (verbale_id, dispositivo_id, tipologia, marca_modello, inventario, seriale,
                         fornitore, fattura) VALUES (?,?,?,?,?,?,?,?)""",
                      (id, x["id"], x["tipologia"], x["marca_modello"], x["inventario"], x["seriale"], x["fornitore"], x["fattura"]))
            if consegna:
                d.execute("UPDATE dispositivi SET stato='assegnato', dipendente_id=? WHERE id=?", (nuovo_dip, x["id"]))
            else:
                d.execute("UPDATE dispositivi SET stato='magazzino', dipendente_id=NULL WHERE id=?", (x["id"],))
            modifiche.append(f"aggiunto {descr_disp(x)}")
        if modifiche:
            log("Verbale modificato", f"n. {numero}: " + "; ".join(modifiche))
        d.commit()
        if not modifiche:
            flash("Nessuna modifica", "avviso")
        elif firmato:
            flash("Verbale modificato. Esiste già una copia firmata: ristampa il verbale, fallo firmare di nuovo e carica la nuova copia.", "avviso")
        else:
            flash("Verbale modificato", "ok")
        return redirect(url_for("verbale", id=id))

    persone = d.execute("SELECT * FROM dipendenti WHERE attivo=1 OR id=? ORDER BY nome", (v["dipendente_id"],)).fetchall()
    if consegna:
        disponibili = d.execute("SELECT * FROM dispositivi WHERE stato='magazzino' ORDER BY tipologia, inventario").fetchall()
    else:
        presenti = [r["dispositivo_id"] for r in righe]
        disponibili = [x for x in d.execute("SELECT * FROM dispositivi WHERE stato='assegnato' AND dipendente_id=? ORDER BY tipologia",
                                            (v["dipendente_id"],)).fetchall() if x["id"] not in presenti]
    return render_template("modifica_verbale.html", v=v, righe=righe, persone=persone, disponibili=disponibili,
                           bloccati=bloccati, firmato=firmato, consegna=consegna)


@app.route("/verbali/<int:id>/annulla", methods=["POST"])
def annulla_verbale(id):
    """Annulla l'ultimo verbale di un dispositivo (es. errore di inserimento) e ripristina lo stato."""
    d = db()
    v = d.execute("SELECT * FROM verbali WHERE id=?", (id,)).fetchone()
    if not v:
        abort(404)
    if d.execute("SELECT 1 FROM allegati WHERE verbale_id=?", (id,)).fetchone():
        flash("Il verbale ha già una copia firmata in archivio: non si può annullare. Registra invece una restituzione.", "errore")
        return redirect(url_for("verbale", id=id))
    righe = d.execute("SELECT dispositivo_id FROM verbale_righe WHERE verbale_id=?", (id,)).fetchall()
    for r in righe:
        ultimo = d.execute("SELECT MAX(verbale_id) FROM verbale_righe WHERE dispositivo_id=?", (r[0],)).fetchone()[0]
        if ultimo != id:
            flash("Si può annullare solo l'ultimo verbale dei dispositivi coinvolti", "errore")
            return redirect(url_for("verbale", id=id))
    for r in righe:
        if v["tipo"] == "consegna":
            d.execute("UPDATE dispositivi SET stato='magazzino', dipendente_id=NULL WHERE id=?", (r[0],))
        else:
            d.execute("UPDATE dispositivi SET stato='assegnato', dipendente_id=? WHERE id=?", (v["dipendente_id"], r[0]))
    d.execute("DELETE FROM verbale_righe WHERE verbale_id=?", (id,))
    d.execute("DELETE FROM verbali WHERE id=?", (id,))
    log("Verbale annullato", f"n. {v['numero']} ({v['tipo']})")
    d.commit()
    flash(f"Verbale n. {v['numero']} annullato", "ok")
    return redirect(url_for("verbali"))


# ---------------------------------------------------------------- scadenze
@app.route("/scadenze")
def pagina_scadenze():
    giorni = request.args.get("giorni", type=int)
    return render_template("scadenze.html", righe=scadenze(giorni), giorni=giorni or int(imp("giorni_preavviso") or 60))


# ---------------------------------------------------------------- etichette QR
FORMATI_ETICHETTE = {
    "a4_21": {"nome": "A4, 21 etichette 63,5 × 38,1 mm (tipo L7160)", "w": 63.5, "h": 38.1, "col": 3, "mt": 15.15, "ml": 7.2, "gap": 2.5},
    "a4_24": {"nome": "A4, 24 etichette 70 × 37 mm", "w": 70, "h": 37, "col": 3, "mt": 4.5, "ml": 0, "gap": 0},
    "a4_8": {"nome": "A4, 8 etichette 99,1 × 67,7 mm (tipo L7165)", "w": 99.1, "h": 67.7, "col": 2, "mt": 13.1, "ml": 4.65, "gap": 2.5},
    "rotolo_62": {"nome": "Rotolo 62 × 29 mm (stampanti per etichette)", "w": 62, "h": 29, "col": 1, "mt": 0, "ml": 0, "gap": 0},
}


@app.route("/etichette")
def etichette():
    import segno
    ids = request.args.getlist("ids", type=int)
    formato = request.args.get("formato", "a4_21")
    if formato not in FORMATI_ETICHETTE:
        formato = "a4_21"
    salta = max(0, request.args.get("salta", 0, type=int))
    if not ids:
        flash("Seleziona almeno un dispositivo", "errore")
        return redirect(url_for("dispositivi"))
    righe = db().execute(f"SELECT * FROM dispositivi WHERE id IN ({','.join('?' * len(ids))}) ORDER BY tipologia, inventario",
                         ids).fetchall()
    base = (imp("indirizzo_app") or request.host_url).rstrip("/")
    etich = []
    for r in righe:
        url = f"{base}/dispositivi/{r['id']}"
        etich.append({"d": r, "qr": segno.make(url, error="m").svg_inline(scale=4, border=0), "url": url})
    log("Etichette stampate", f"{len(etich)} dispositivi")
    db().commit()
    return render_template("etichette.html", etich=etich, f=FORMATI_ETICHETTE[formato], formato=formato,
                           formati=FORMATI_ETICHETTE, salta=salta, ids=ids)


# ---------------------------------------------------------------- report
RAGGRUPPAMENTI = {
    "reparto": ("Reparto", "COALESCE(NULLIF(p.reparto,''), '(non assegnati a un reparto)')"),
    "sede": ("Sede", "COALESCE(NULLIF(d.sede,''), '(sede non indicata)')"),
    "fornitore": ("Fornitore", "COALESCE(NULLIF(d.fornitore,''), '(fornitore non indicato)')"),
    "categoria": ("Categoria", "d.tipologia"),
    "stato": ("Stato", "d.stato"),
    "dipendente": ("Dipendente", "COALESCE(p.nome, '(in magazzino / non assegnati)')"),
}


def dati_report(per, includi_dismessi):
    etichetta, espr = RAGGRUPPAMENTI[per]
    sql = f"""SELECT {espr} AS gruppo, d.*, p.nome AS assegnatario, p.reparto FROM dispositivi d
              LEFT JOIN dipendenti p ON p.id=d.dipendente_id {'' if includi_dismessi else "WHERE d.stato<>'dismesso'"}
              ORDER BY gruppo COLLATE NOCASE, d.tipologia, d.inventario"""
    righe = db().execute(sql).fetchall()
    gruppi_ = {}
    for r in righe:
        gruppi_.setdefault(STATI.get(r["gruppo"], r["gruppo"]) if per == "stato" else r["gruppo"], []).append(r)
    return etichetta, gruppi_


@app.route("/report")
def report():
    per = request.args.get("per", "reparto")
    if per not in RAGGRUPPAMENTI:
        per = "reparto"
    dismessi = request.args.get("dismessi") == "1"
    etichetta, gruppi_ = dati_report(per, dismessi)
    return render_template("report.html", per=per, etichetta=etichetta, gruppi=gruppi_, dismessi=dismessi,
                           raggruppamenti=RAGGRUPPAMENTI, adesso=datetime.now())


@app.route("/report.xlsx")
def report_xlsx():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    per = request.args.get("per", "reparto")
    if per not in RAGGRUPPAMENTI:
        per = "reparto"
    dismessi = request.args.get("dismessi") == "1"
    etichetta, gruppi_ = dati_report(per, dismessi)
    wb = Workbook()
    intest = Font(bold=True, color="FFFFFF")
    sfondo = PatternFill("solid", fgColor="1F5FA8")

    def formatta(ws, larghezze):
        for i, w in enumerate(larghezze, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for c in ws[1]:
            c.font, c.fill = intest, sfondo
            c.alignment = Alignment(vertical="center")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    # foglio riepilogo
    ws = wb.active
    ws.title = "Riepilogo"
    stati_cols = list(STATI)
    ws.append([etichetta, "Totale"] + [STATI[s] for s in stati_cols])
    for nome, lista in gruppi_.items():
        ws.append([nome, len(lista)] + [sum(1 for r in lista if r["stato"] == s) for s in stati_cols])
    ws.append(["TOTALE", sum(len(v) for v in gruppi_.values())] +
              [sum(1 for v in gruppi_.values() for r in v if r["stato"] == s) for s in stati_cols])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    formatta(ws, [36, 10] + [16] * len(stati_cols))
    # foglio dettaglio
    ws2 = wb.create_sheet("Dettaglio")
    colonne = [(etichetta, None), ("Tipologia", "tipologia"), ("Marca e modello", "marca_modello"), ("N. inventario", "inventario"),
               ("Seriale", "seriale"), ("Stato", "stato"), ("Assegnato a", "assegnatario"), ("Reparto", "reparto"),
               ("Sede", "sede"), ("Fornitore", "fornitore"), ("Fattura", "fattura"), ("Data acquisto", "data_acquisto"),
               ("Acquisizione", "acquisizione"), ("Scadenza garanzia", "garanzia_scadenza"),
               ("Scadenza noleggio/leasing", "noleggio_scadenza"), ("Note", "note")]
    ws2.append([c[0] for c in colonne])
    for nome, lista in gruppi_.items():
        for r in lista:
            riga = [nome]
            for _, k in colonne[1:]:
                val = r[k] or ""
                if k == "stato":
                    val = STATI.get(val, val)
                elif k == "acquisizione":
                    val = ACQUISIZIONE.get(val, val)
                elif k in ("data_acquisto", "garanzia_scadenza", "noleggio_scadenza") and val:
                    try:
                        val = date.fromisoformat(val)
                    except ValueError:
                        pass
                riga.append(val)
            ws2.append(riga)
    for col in ("L", "N", "O"):
        for c in ws2[col][1:]:
            c.number_format = "DD/MM/YYYY"
    formatta(ws2, [28, 16, 26, 14, 18, 14, 22, 18, 18, 22, 16, 14, 14, 16, 18, 30])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    log("Report Excel", f"per {etichetta.lower()}")
    db().commit()
    return send_file(buf, as_attachment=True, download_name=f"report_per_{per}_{date.today().isoformat()}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ---------------------------------------------------------------- gruppi (reparti, fornitori, categorie, sedi)
@app.route("/gruppi")
@app.route("/gruppi/<tipo>")
def gruppi(tipo="reparto"):
    if tipo not in GRUPPI:
        abort(404)
    cfg = GRUPPI[tipo]
    righe = db().execute(f"""SELECT g.*, (SELECT COUNT(*) FROM {cfg['tabella']} x WHERE x.{cfg['colonna']}=g.nome) AS n
                             FROM gruppi g WHERE g.tipo=? ORDER BY g.nome COLLATE NOCASE""", (tipo,)).fetchall()
    return render_template("gruppi.html", tipo=tipo, cfg=cfg, righe=righe)


@app.route("/gruppi/<tipo>/nuovo", methods=["GET", "POST"])
@app.route("/gruppi/<tipo>/<int:id>", methods=["GET", "POST"])
def gruppo(tipo, id=None):
    if tipo not in GRUPPI:
        abort(404)
    cfg = GRUPPI[tipo]
    d = db()
    riga = d.execute("SELECT * FROM gruppi WHERE id=? AND tipo=?", (id, tipo)).fetchone() if id else None
    if id and not riga:
        abort(404)
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        val = {c: request.form.get(c, "").strip() for c in CAMPI_GRUPPO}
        if not nome:
            flash("Il nome è obbligatorio", "errore")
            return redirect(request.url)
        dup = d.execute("SELECT id FROM gruppi WHERE tipo=? AND nome=? AND id IS NOT ?", (tipo, nome, id)).fetchone()
        if dup:
            flash(f"Esiste già: {nome}", "errore")
            return redirect(request.url)
        if id:
            d.execute(f"UPDATE gruppi SET nome=?, {', '.join(c + '=?' for c in CAMPI_GRUPPO)} WHERE id=?", [nome, *val.values(), id])
            if nome != riga["nome"]:  # rinomina anche dove è usato
                d.execute(f"UPDATE {cfg['tabella']} SET {cfg['colonna']}=? WHERE {cfg['colonna']}=?", (nome, riga["nome"]))
            log(f"{cfg['singolare']} modificato", nome if nome == riga["nome"] else f"{riga['nome']} → {nome}")
        else:
            id = d.execute(f"INSERT INTO gruppi (tipo, nome, {', '.join(CAMPI_GRUPPO)}) VALUES (?, ?, {', '.join('?' * len(CAMPI_GRUPPO))})",
                           [tipo, nome, *val.values()]).lastrowid
            log(f"{cfg['singolare']} creato", nome)
        d.commit()
        flash("Salvato", "ok")
        return redirect(url_for("gruppo", tipo=tipo, id=id))
    persone, dispositivi_ = [], []
    if riga:
        if tipo == "reparto":
            persone = d.execute("""SELECT p.*, (SELECT COUNT(*) FROM dispositivi x WHERE x.dipendente_id=p.id) AS n
                                   FROM dipendenti p WHERE p.reparto=? ORDER BY p.nome""", (riga["nome"],)).fetchall()
            dispositivi_ = d.execute("""SELECT x.*, p.nome AS assegnatario FROM dispositivi x JOIN dipendenti p ON p.id=x.dipendente_id
                                        WHERE p.reparto=? ORDER BY x.tipologia""", (riga["nome"],)).fetchall()
        else:
            dispositivi_ = d.execute(f"""SELECT x.*, p.nome AS assegnatario FROM dispositivi x LEFT JOIN dipendenti p ON p.id=x.dipendente_id
                                         WHERE x.{cfg['colonna']}=? ORDER BY x.tipologia, x.inventario""", (riga["nome"],)).fetchall()
    return render_template("gruppo.html", tipo=tipo, cfg=cfg, riga=riga, id=id, persone=persone, dispositivi=dispositivi_)


@app.route("/gruppi/<tipo>/<int:id>/elimina", methods=["POST"])
def elimina_gruppo(tipo, id):
    if tipo not in GRUPPI:
        abort(404)
    cfg = GRUPPI[tipo]
    d = db()
    riga = d.execute("SELECT * FROM gruppi WHERE id=? AND tipo=?", (id, tipo)).fetchone()
    if not riga:
        abort(404)
    if d.execute(f"SELECT 1 FROM {cfg['tabella']} WHERE {cfg['colonna']}=?", (riga["nome"],)).fetchone():
        flash("È ancora usato: sposta prima dipendenti o dispositivi", "errore")
        return redirect(url_for("gruppo", tipo=tipo, id=id))
    d.execute("DELETE FROM gruppi WHERE id=?", (id,))
    log(f"{cfg['singolare']} eliminato", riga["nome"])
    d.commit()
    flash("Eliminato", "ok")
    return redirect(url_for("gruppi", tipo=tipo))


# ---------------------------------------------------------------- impostazioni
@app.route("/impostazioni", methods=["GET", "POST"])
def impostazioni():
    d = db()
    if request.method == "POST":
        for k in IMPOSTAZIONI_DEFAULT:
            d.execute("INSERT OR REPLACE INTO impostazioni (chiave, valore) VALUES (?,?)", (k, request.form.get(k, "").strip()))
        logo = request.files.get("logo")
        if logo and logo.filename:
            ext = os.path.splitext(logo.filename)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg"):
                flash("Il logo deve essere PNG o JPG", "errore")
            else:
                for vecchio in (".png", ".jpg", ".jpeg"):
                    p = os.path.join(DATA_DIR, "logo" + vecchio)
                    if os.path.exists(p):
                        os.remove(p)
                logo.save(os.path.join(DATA_DIR, "logo" + ext))
                log("Logo aggiornato")
        if request.form.get("rimuovi_logo") and logo_path():
            os.remove(logo_path())
            log("Logo rimosso")
        for tipo, (_, personalizzato) in MODELLI.items():
            mod = request.files.get("modello_" + tipo)
            if mod and mod.filename:
                if not mod.filename.lower().endswith(".odt"):
                    flash("Il modello deve essere un file .odt", "errore")
                else:
                    mod.save(personalizzato)
                    log("Modello verbale caricato", f"{tipo}: {mod.filename}")
            if request.form.get("ripristina_" + tipo) and os.path.exists(personalizzato):
                os.remove(personalizzato)
                log("Modello verbale ripristinato", tipo)
        log("Impostazioni salvate")
        d.commit()
        flash("Impostazioni salvate", "ok")
        return redirect(url_for("impostazioni"))
    valori = {k: imp(k) for k in IMPOSTAZIONI_DEFAULT}
    personalizzati = {t: os.path.exists(p) for t, (_, p) in MODELLI.items()}
    return render_template("impostazioni.html", v=valori, logo=logo_path(), personalizzati=personalizzati,
                           pdf_ok=bool(odt.trova_libreoffice()), data_dir=DATA_DIR, url_attuale=request.host_url)


@app.route("/impostazioni/logo")
def mostra_logo():
    p = logo_path()
    if not p:
        abort(404)
    return send_file(p)


@app.route("/impostazioni/modello-<tipo>.odt")
def scarica_modello(tipo):
    if tipo not in MODELLI:
        abort(404)
    return send_file(modello_per(tipo), as_attachment=True, download_name=f"modello_verbale_{tipo}.odt")


@app.route("/impostazioni/backup")
def backup():
    """Backup completo (database, verbali firmati, logo e modelli) in un file .zip."""
    import zipfile
    tmp = os.path.join(DATA_DIR, ".backup_tmp.db")
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(tmp)
    src.backup(dst)
    dst.close()
    src.close()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, "inventario.db")
        for radice, _, files in os.walk(DATA_DIR):
            for f in files:
                completo = os.path.join(radice, f)
                rel = os.path.relpath(completo, DATA_DIR)
                if rel in ("inventario.db", ".backup_tmp.db", ".secret_key") or rel.startswith("inventario.db-") \
                        or rel.startswith("backup_automatici" + os.sep) or rel.startswith("log" + os.sep):
                    continue
                z.write(completo, rel)
    os.remove(tmp)
    buf.seek(0)
    log("Backup scaricato")
    db().commit()
    return send_file(buf, as_attachment=True, download_name=f"inventario_backup_{date.today().isoformat()}.zip")


init_db()


def _statistiche_all_avvio():
    con = sqlite3.connect(DB)
    r = con.execute("SELECT valore FROM impostazioni WHERE chiave='licenza_accettata'").fetchone()
    con.close()
    file_ok = os.path.exists(SEGNO_LICENZA) and open(SEGNO_LICENZA).read().strip() == VERSIONE_LICENZA
    if file_ok or (r and r[0] == VERSIONE_LICENZA):
        statistiche.invia_in_background(VERSIONE, DATA_DIR)


_statistiche_all_avvio()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"\n  Inventario Interno {VERSIONE} avviato: apri http://localhost:{port} nel browser")
    print(f"  Dati salvati in: {DATA_DIR}\n  Per fermarlo chiudi questa finestra (o premi Ctrl+C).\n")
    if os.environ.get("APRI_BROWSER", "1") == "1" and not os.environ.get("IN_DOCKER"):
        import threading
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    try:
        from waitress import serve
        serve(app, host=host, port=port, threads=8)
    except ImportError:
        app.run(host=host, port=port)
