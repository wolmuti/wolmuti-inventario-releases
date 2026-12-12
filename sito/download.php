<?php
// Conta il download (programma, piattaforma, paese) e passa al file. L'IP non viene salvato.
declare(strict_types=1);
require __DIR__ . '/inc/comune.php';

$p = (string)($_GET['p'] ?? '');
$f = (string)($_GET['f'] ?? '');
$prog = $CATALOGO[$p] ?? null;
$voce = $prog['piattaforme'][$f] ?? null;
if (!$voce || !is_file(__DIR__ . '/file/' . basename($voce['file']))) {
    http_response_code(404);
    testa('File non trovato');
    echo '<h1>File non trovato</h1><p><a href="index.php">Torna ai programmi</a></p>';
    piede();
    exit;
}
$ua = (string)($_SERVER['HTTP_USER_AGENT'] ?? '');
$bot = preg_match('/bot|crawl|spider|slurp|preview/i', $ua);
if (!$bot && entro_limite(ip_client())) {
    db()->prepare('INSERT INTO download (giorno, programma, versione, piattaforma, paese) VALUES (?,?,?,?,?)')
        ->execute([oggi(), $p, $prog['versione'], $f, paese(ip_client())]);
}
header('Cache-Control: no-store');
header('Location: file/' . rawurlencode(basename($voce['file'])), true, 302);
