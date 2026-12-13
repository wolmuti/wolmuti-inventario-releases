# Inventario Interno

Programma gratuito e semplice pensato soprattutto per la **Pubblica Amministrazione**, dove
**ufficio acquisti, CED e segreteria** devono gestire insieme acquisti, consegne e inventario
della strumentazione (PC, monitor, telefoni…), inserendo i dati **a mano**.

Il flusso tipico: arriva una fornitura, si carica la **fattura** con le macchine e i loro
**numeri di serie**, poi si assegnano i dispositivi ai dipendenti con il **verbale di consegna**
(e più avanti di **restituzione**), in ODT e PDF.

> Inventario Interno è un prodotto a sé: non è una versione ridotta di Rilevio. Rilevio scopre e
> legge in automatico i dispositivi collegati alla rete; Inventario Interno registra i beni
> acquistati e consegnati, partendo dai documenti amministrativi.

Si usa dal browser e funziona su **Windows, macOS, Linux, macchina virtuale o NAS** (Docker).

Versione attuale: **3.1.0**

## Contenuto del repository

| Cartella | Cosa contiene |
|---|---|
| [`app/`](app/) | L'applicazione (Python, Flask, SQLite). Istruzioni d'uso in [`app/README.md`](app/README.md). |
| [`app/windows/`](app/windows/) | Script per creare l'installer Windows (NSIS) con Python incluso. |
| [`app/modello/`](app/modello/) | Modelli ODT del verbale di consegna e di restituzione. |
| [`sito/`](sito/) | Sito PHP per il download gratuito e il conteggio anonimo delle installazioni. Istruzioni in [`sito/LEGGIMI.txt`](sito/LEGGIMI.txt). |

## Avvio rapido

- **Windows / macOS / Linux**: installa Python 3.10 o più recente, poi avvia `app/avvia.bat`,
  `app/avvia.command` o `app/avvia.sh`, e apri <http://localhost:8080>.
- **NAS o VM con Docker**: dalla cartella `app/` esegui `docker compose up -d`.
- **Installer Windows**: su Linux, con `makensis` installato, esegui `app/windows/build_installer.sh`.

Al primo accesso il programma chiede di creare l'utente amministratore e di accettare la licenza.

## Cosa non è nel repository

- I **dati** (database, verbali firmati, log): restano nella cartella `dati` di ogni installazione.
- Gli **installer** già pronti (`.exe`, `.zip`): si creano con gli script.
- Il database dei paesi **DB-IP Lite** per il sito (circa 8 MB): si scarica con
  `sito/geo/scarica_database.sh`.

## Da completare prima della pubblicazione

Nel sito e nella licenza ci sono ancora dei segnaposto da sostituire: `[TITOLARE]`, `[EMAIL]`,
`[SITO]` e l'indirizzo `www.example.com` usato per il conteggio delle installazioni
(`app/statistiche.py`). La password delle statistiche va scritta solo sul server, in
`sito/config.php`, e non va mai salvata nel repository.

## Licenza

Vedi [`app/LICENZA.txt`](app/LICENZA.txt). Il database DB-IP Lite è distribuito con licenza
CC BY 4.0 (<https://db-ip.com>).
