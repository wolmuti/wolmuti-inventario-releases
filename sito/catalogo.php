<?php
// ======================================================================
//  ELENCO DEI PROGRAMMI PUBBLICATI
//  Per aggiungere un programma copia un blocco. I file vanno nella cartella /file/.
//  'piattaforme': windows, mac, linux, docker (le chiavi sono usate anche nelle statistiche)
// ======================================================================
return [
    'inventario-interno' => [
        'nome'        => 'Inventario Interno',
        'versione'    => '3.1.0',
        'data'        => '2026-12-11',
        'icona'       => '📦',
        'descrizione' => 'Inventario di PC, monitor, telefoni e altri dispositivi assegnati ai dipendenti. '
                       . 'Genera il verbale di consegna e di restituzione in ODT e PDF, gestisce gruppi, '
                       . 'scadenze di garanzia e noleggio, etichette QR, report Excel e più utenti con ruoli.',
        'requisiti'   => 'Funziona nel browser. Si installa su un PC (Windows, macOS, Linux), su una VM o su un NAS con Docker; '
                       . 'gli altri PC della rete lo usano dal browser.',
        'licenza'     => 'file/inventario-interno-LICENZA.txt',
        'piattaforme' => [
            'windows' => ['etichetta' => 'Windows 10 / 11', 'file' => 'InventarioInterno-Setup-3.1.0.exe',
                          'nota' => 'Installer con Python incluso. Avvio automatico come servizio.'],
            'mac'     => ['etichetta' => 'macOS', 'file' => 'InventarioInterno-3.1.0-Mac-Linux.zip',
                          'nota' => 'Serve Python 3 (python.org). Avvio con avvia.command.'],
            'linux'   => ['etichetta' => 'Linux', 'file' => 'InventarioInterno-3.1.0-Mac-Linux.zip',
                          'nota' => 'Serve Python 3. Avvio con avvia.sh.'],
            'docker'  => ['etichetta' => 'NAS / VM con Docker', 'file' => 'InventarioInterno-3.1.0-Mac-Linux.zip',
                          'nota' => 'Stesso pacchetto: docker compose up -d (include LibreOffice per i PDF).'],
        ],
    ],
];
