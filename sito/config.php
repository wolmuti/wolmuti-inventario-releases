<?php
// ======================================================================
//  CONFIGURAZIONE DEL SITO - modifica solo questo file
// ======================================================================
return [
    // Chi pubblica i programmi (compare nel sito, nella privacy e nelle licenze)
    'titolare'   => '[TITOLARE]',
    'email'      => '[EMAIL]',
    'nome_sito'  => 'Software gratuiti',
    'sottotitolo'=> 'Programmi semplici e gratuiti per uffici, aziende ed enti pubblici.',

    // Password per la pagina /statistiche/ (scegline una lunga; se vuota la pagina resta chiusa)
    'password_statistiche' => '',

    // Cartella del database: meglio FUORI dalla cartella pubblica del sito, se l'hosting lo consente
    // (es. __DIR__ . '/../dati_statistiche'). La cartella "dati" qui è comunque protetta da .htaccess.
    'cartella_dati' => __DIR__ . '/dati',

    // Massimo di conteggi accettati in un giorno dallo stesso indirizzo (protezione da abusi)
    'limite_giornaliero' => 30,
];
