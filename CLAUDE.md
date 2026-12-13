# Inventario Interno – note per chi ci lavora (persone e Claude)

## Per chi è
- Pensato soprattutto per la **Pubblica Amministrazione**: ufficio acquisti, CED e segreteria
  gestiscono insieme acquisti, consegne e inventario della strumentazione.
- I dati si inseriscono **a mano** partendo dai documenti: arriva una fornitura, si carica la
  fattura con le macchine e i numeri di serie, si consegnano i beni ai dipendenti con il verbale
  (facsimile dell'ente, ODT/PDF), si registrano restituzioni, scadenze di garanzia e leasing.
- **Non è una versione ridotta di Rilevio** e non va fatto confluire in Rilevio: Rilevio scopre i
  dispositivi in rete in automatico, Inventario Interno gestisce il ciclo amministrativo dei beni.
  Un eventuale collegamento futuro è solo opzionale (es. importare i dati tecnici da Rilevio).

## Come è fatto
- `app/`: Python, Flask, SQLite (istruzioni in `app/README.md`); installer Windows NSIS in
  `app/windows/`; modelli ODT dei verbali in `app/modello/`; Docker per NAS e VM.
- `sito/`: sito PHP per il download e il conteggio anonimo delle installazioni.

## Regole
- Interfaccia e documentazione in italiano, comprensibili anche a chi non è tecnico.
- La password delle statistiche sta solo sul server (`sito/config.php`), mai nel repository.
- Prima della pubblicazione vanno sostituiti i segnaposto `[TITOLARE]`, `[EMAIL]`, `[SITO]`.
