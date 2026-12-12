<?php
declare(strict_types=1);
require __DIR__ . '/inc/comune.php';
testa('Informativa privacy');
$t = h($CONFIG['titolare']); $e = h($CONFIG['email']);
?>
<div class="card testo">
<h1>Informativa sulla privacy</h1>
<p class="nota">Ai sensi degli articoli 13 e 14 del Regolamento (UE) 2016/679 (GDPR). Ultimo aggiornamento: 11 dicembre 2026.</p>

<h2>Titolare del trattamento</h2>
<p><?= $t ?> – e-mail <a href="mailto:<?= $e ?>"><?= $e ?></a>.</p>

<h2>In breve</h2>
<ul>
  <li>Questo sito non usa cookie di profilazione né strumenti di tracciamento di terze parti.</li>
  <li>I programmi scaricati da qui <b>non inviano mai</b> i dati che vi inserisci (dispositivi, dipendenti, verbali, nomi, e-mail…).</li>
  <li>Contiamo in modo anonimo download e installazioni per sapere quante copie sono in uso, su quali sistemi e in quali paesi.</li>
  <li>Non conserviamo il tuo indirizzo IP.</li>
</ul>

<h2 id="download">Download dal sito</h2>
<p>Quando scarichi un programma registriamo: giorno, programma, versione, piattaforma scelta (Windows, macOS, Linux, Docker) e paese, ricavato dall'indirizzo IP con il database DB-IP Lite installato sul nostro server (nessun servizio esterno viene interpellato). L'indirizzo IP non viene salvato.</p>

<h2 id="programmi">Conteggio anonimo delle installazioni</h2>
<p>Dopo l'accettazione della licenza, e una sola volta per ogni nuova versione, il programma invia al nostro server:</p>
<ul>
  <li>nome e versione del programma;</li>
  <li>tipo di evento: installazione o aggiornamento;</li>
  <li>sistema operativo (Windows, macOS, Linux), sua versione principale e architettura (per esempio x86_64);</li>
  <li>modalità di installazione: installer Windows, Docker o script.</li>
</ul>
<p>Non viene inviato alcun identificativo del computer o dell'installazione, nome utente, nome dell'ente o dell'azienda, né alcun dato inserito nel programma. Il server ricava dall'indirizzo IP soltanto il paese e registra il giorno di ricezione (non l'ora).</p>
<p>Questi dati, così registrati, non permettono di identificare persone, enti o computer e vengono usati solo in forma aggregata (ad esempio «120 installazioni su Windows in Italia»).</p>

<h2>Indirizzo IP e protezione da abusi</h2>
<p>L'indirizzo IP è usato solo nel momento della richiesta, per ricavare il paese e per limitare gli invii ripetuti dallo stesso indirizzo (massimo <?= (int)$CONFIG['limite_giornaliero'] ?> al giorno). Per questo limite conserviamo per al massimo 24 ore un'impronta cifrata dell'indirizzo, calcolata con una chiave casuale che viene cancellata ogni giorno: dopo la cancellazione non è più possibile risalire all'indirizzo.</p>
<p>Come per qualunque sito, il fornitore dell'hosting può registrare nei propri log tecnici gli indirizzi IP delle richieste, per sicurezza e per il funzionamento del servizio, per il tempo previsto dalle proprie condizioni.</p>

<h2>Finalità e base giuridica</h2>
<p>I dati servono a capire quanto e dove sono usati i programmi gratuiti, per decidere su quali sistemi concentrare sviluppo e assistenza. La base giuridica è il legittimo interesse del titolare (art. 6, par. 1, lett. f del GDPR), con dati ridotti al minimo e senza identificativi persistenti.</p>

<h2>Conservazione e destinatari</h2>
<p>I conteggi anonimi sono conservati finché il servizio è attivo. L'impronta per il limite giornaliero è cancellata entro 24 ore. I dati sono ospitati presso il fornitore di hosting del sito, in Italia, e non vengono ceduti a terzi.</p>

<h2>I tuoi diritti</h2>
<p>Puoi chiedere informazioni, accesso, rettifica, cancellazione, limitazione od opporti al trattamento scrivendo a <a href="mailto:<?= $e ?>"><?= $e ?></a>. Poiché i conteggi non contengono dati che ti identificano, potremmo non essere in grado di collegarne alcuno a te (art. 11 del GDPR). Puoi anche presentare reclamo al <a href="https://www.garanteprivacy.it">Garante per la protezione dei dati personali</a>.</p>

<h2>Cookie</h2>
<p>Le pagine pubbliche non usano cookie. L'area riservata alle statistiche, accessibile solo al titolare, usa un cookie tecnico di sessione.</p>
</div>
<?php piede();
