# Inventario Interno

Piccolo programma per gestire l'inventario dei dispositivi (PC, monitor, telefoni…) e creare
il **verbale di consegna strumentazione** partendo dal facsimile dell'ente, in ODT e PDF.

Si usa dal browser (Chrome, Edge, Firefox, Safari) e funziona su **Windows, macOS, Linux,
macchina virtuale o NAS**: è lo stesso programma, cambia solo come lo si avvia.

## Cosa fa

- Anagrafica **dispositivi** (tipologia, marca e modello, n. inventario, seriale, fornitore, fattura,
  data acquisto, note) con stato: in magazzino, assegnato, guasto, dismesso.
- Anagrafica **dipendenti** con i dispositivi che hanno in uso.
- **Gruppi**: reparti, fornitori (con P. IVA e contatti), categorie e sedi/ubicazioni. Ogni gruppo
  mostra i suoi dipendenti e dispositivi; gli elenchi si filtrano per gruppo. Se in un modulo scrivi
  un nome nuovo, il gruppo viene creato da solo; se rinomini un gruppo, il nome cambia ovunque.
- **Consegna**: scegli dipendente, data e dispositivi, il programma crea il verbale numerato
  (es. `2026/001`) e segna i dispositivi come assegnati.
- **Restituzione**: registra i dispositivi riconsegnati e crea il relativo verbale.
- Download del verbale in **ODT** (modificabile) e **PDF** (pronto da stampare e firmare).
- Storico dei movimenti di ogni dispositivo, ricerca, import/export **CSV** (Excel/Calc).
- Impostazioni: nome ente, luogo, settore, unità, consegnatario, **logo**, modello personalizzato.
- **Utenti con ruoli** (Amministratore, Operatore, Sola lettura) e **registro attività**: chi ha fatto
  cosa e quando, esportabile in CSV.
- **Etichette QR** da stampare (fogli A4 adesivi o rotolo per stampanti di etichette): il QR apre la
  scheda del dispositivo dal telefono.
- **Scadenze** di garanzia e noleggio/leasing con avviso in home e nel menu.
- **Archivio dei verbali firmati**: carichi la scansione (PDF o foto) e resta allegata al verbale.
- **Report** per reparto, sede, fornitore, categoria, stato o dipendente, stampabili e in **Excel**.
- **Verbale di restituzione** con un testo suo e le note sullo stato dei beni.
- Backup completo (database, verbali firmati, logo, modelli) con un clic.

## Avvio su un computer (Windows / macOS / Linux)

1. Installa **Python 3.10 o più recente** da <https://www.python.org/downloads/>
   (su Windows spunta "Add Python to PATH").
2. Per avere il PDF installa anche **LibreOffice** (gratuito): <https://www.libreoffice.org>.
   Senza LibreOffice il programma crea comunque l'ODT.
3. Avvia:
   - Windows: doppio clic su `avvia.bat`
   - macOS: doppio clic su `avvia.command` (la prima volta: tasto destro → Apri)
   - Linux: `./avvia.sh`

La prima volta scarica le librerie necessarie (serve internet), poi si apre il browser su
<http://localhost:8080>. I dati restano nella cartella `dati/`.

Al primo accesso il programma chiede di creare l'utente **amministratore**. Gli altri utenti si
aggiungono dal menu utente → Utenti.

Gli altri PC della stessa rete possono usarlo aprendo `http://IP-DEL-COMPUTER:8080`
(il computer deve restare acceso).

## Avvio su NAS o macchina virtuale (Docker)

Sul NAS (Synology Container Manager, QNAP Container Station, Unraid, TrueNAS…) o su una VM Linux
con Docker, copia questa cartella e lancia:

```bash
docker compose up -d --build
```

Poi apri `http://IP-DEL-NAS:8080`. L'immagine include già LibreOffice, quindi il PDF funziona
sempre. I dati sono nella sottocartella `dati/`: includila nei backup del NAS.
Se l'app deve essere raggiungibile da fuori ufficio, non aprire la porta su internet: usa la VPN
del NAS o un reverse proxy con HTTPS.

## Aggiornare da una versione precedente

Sostituisci i file del programma lasciando la cartella `dati/`: al primo avvio il database viene
aggiornato da solo. Dalla v3 al primo accesso viene chiesto di creare l'utente amministratore
(la vecchia `APP_PASSWORD` non è più usata).
Su Docker: `docker compose up -d --build`.

Dalla 3.2.0, quando parte una versione nuova il programma salva prima una copia del database in
`dati/backup_automatici/` (restano le ultime 20).

## Modello del verbale

I modelli sono `modello/verbale_consegna.odt` (ricavato dal facsimile) e
`modello/verbale_restituzione.odt`; da Impostazioni puoi sostituirli con versioni tue. Contiene segnaposto tra
doppie graffe:

| Segnaposto | Contenuto |
|---|---|
| `{{LOGO}}` | logo caricato (o il testo impostato) |
| `{{SETTORE}}`, `{{UNITA}}` | intestazione |
| `{{TITOLO}}`, `{{NUMERO}}` | titolo e numero del verbale |
| `{{NOME}}`, `{{DATA}}`, `{{FRASE}}` | dipendente, data, "Le vengono consegnati in data" |
| `{{NOTE}}` | note sullo stato dei beni (restituzione) |
| `{{ENTE}}`, `{{CONSEGNATARIO}}` | dalle impostazioni |
| `{{LUOGO}}` | dalle impostazioni (non usato nei modelli predefiniti) |
| `{{TIPOLOGIA}}`, `{{MODELLO}}`, `{{INVENTARIO}}`, `{{SERIALE}}`, `{{FORNITORE}}`, `{{FATTURA}}` | riga della tabella, ripetuta per ogni dispositivo: ogni pagina ha 10 righe (intestazione + 9 dispositivi) seguite dal testo e dalle firme; ogni 9 dispositivi si aggiunge una pagina |

Per cambiare testi o impaginazione: Impostazioni → scarica il modello → modificalo con
LibreOffice → ricaricalo.

## Variabili d'ambiente

`DATA_DIR` (cartella dati), `PORT` (default 8080), `HOST` (default 0.0.0.0),
`APRI_BROWSER=0` (non aprire il browser all'avvio).
