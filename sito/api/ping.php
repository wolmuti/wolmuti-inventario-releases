<?php
// Riceve il conteggio anonimo inviato dai programmi (una volta per installazione o aggiornamento).
// Salva solo: giorno, programma, versione, evento, sistema, versione del sistema, architettura,
// modalità e paese. L'indirizzo IP serve solo a ricavare il paese e il limite giornaliero e non viene salvato.
declare(strict_types=1);
require __DIR__ . '/../inc/comune.php';
header('Content-Type: application/json');
header('Cache-Control: no-store');

function rispondi(int $codice, string $esito): void {
    http_response_code($codice);
    echo json_encode(['esito' => $esito]);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') rispondi(405, 'usa POST');
$corpo = file_get_contents('php://input', false, null, 0, 2048);
$d = json_decode((string)$corpo, true);
if (!is_array($d)) rispondi(400, 'dati non validi');

$campo = function (string $nome, string $regola, int $max) use ($d): string {
    $v = isset($d[$nome]) && is_scalar($d[$nome]) ? trim((string)$d[$nome]) : '';
    return preg_match($regola, $v) ? substr($v, 0, $max) : '';
};
$programma = $campo('programma', '/^[a-z0-9-]{1,40}$/', 40);
$versione  = $campo('versione', '/^[0-9][0-9a-z.\-]{0,19}$/i', 20);
$evento    = $campo('evento', '/^(installazione|aggiornamento)$/', 20);
$os        = $campo('os', '/^(windows|mac|linux|altro)$/', 10);
$osv       = $campo('os_versione', '/^[0-9A-Za-z.\-]{0,10}$/', 10);
$arch      = $campo('arch', '/^[a-z0-9_]{0,12}$/', 12);
$modo      = $campo('modo', '/^(installer|docker|script)$/', 10);

if (!isset($CATALOGO[$programma]) || $versione === '' || $evento === '' || $os === '') rispondi(400, 'dati non validi');

$ip = ip_client();
if (!entro_limite($ip)) rispondi(200, 'ok');  // oltre il limite: risponde ok ma non conta
$paese = paese($ip);
unset($ip);

db()->prepare('INSERT INTO eventi (giorno, programma, versione, evento, os, os_versione, arch, modo, paese) VALUES (?,?,?,?,?,?,?,?,?)')
    ->execute([oggi(), $programma, $versione, $evento, $os, $osv, $arch, $modo, $paese]);
rispondi(200, 'ok');
