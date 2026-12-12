<?php
// Funzioni comuni: configurazione, database, paese dall'IP, pagina HTML
declare(strict_types=1);

const RADICE = __DIR__ . '/..';
$CONFIG = require RADICE . '/config.php';
$CATALOGO = require RADICE . '/catalogo.php';
const SISTEMI = ['windows' => 'Windows', 'mac' => 'macOS', 'linux' => 'Linux', 'docker' => 'Docker', 'altro' => 'Altro'];

function db(): PDO {
    static $pdo = null;
    global $CONFIG;
    if ($pdo) return $pdo;
    $dir = $CONFIG['cartella_dati'];
    if (!is_dir($dir)) mkdir($dir, 0750, true);
    $pdo = new PDO('sqlite:' . $dir . '/statistiche.sqlite', null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
    $pdo->exec('PRAGMA busy_timeout = 5000');
    $pdo->exec("CREATE TABLE IF NOT EXISTS eventi (
        id INTEGER PRIMARY KEY, giorno TEXT NOT NULL, programma TEXT NOT NULL, versione TEXT, evento TEXT,
        os TEXT, os_versione TEXT, arch TEXT, modo TEXT, paese TEXT)");
    $pdo->exec("CREATE TABLE IF NOT EXISTS download (
        id INTEGER PRIMARY KEY, giorno TEXT NOT NULL, programma TEXT NOT NULL, versione TEXT, piattaforma TEXT, paese TEXT)");
    // protezione da abusi: impronta dell'IP con un "sale" casuale che cambia ogni giorno e viene cancellato
    $pdo->exec("CREATE TABLE IF NOT EXISTS limiti (impronta TEXT PRIMARY KEY, n INTEGER NOT NULL)");
    $pdo->exec("CREATE TABLE IF NOT EXISTS sale (giorno TEXT PRIMARY KEY, valore TEXT NOT NULL)");
    $pdo->exec("CREATE INDEX IF NOT EXISTS ix_eventi ON eventi (programma, giorno)");
    $pdo->exec("CREATE INDEX IF NOT EXISTS ix_download ON download (programma, giorno)");
    return $pdo;
}

function oggi(): string { return gmdate('Y-m-d'); }

/** true se questo indirizzo non ha superato il limite di oggi. L'IP non viene salvato. */
function entro_limite(string $ip): bool {
    global $CONFIG;
    $d = db();
    $g = oggi();
    $sale = $d->query("SELECT valore FROM sale WHERE giorno = " . $d->quote($g))->fetchColumn();
    if ($sale === false) {
        // nuovo giorno: si cancellano sale e impronte di ieri, così nessuno può più ricalcolarle
        $d->exec('DELETE FROM sale');
        $d->exec('DELETE FROM limiti');
        $sale = bin2hex(random_bytes(32));
        $d->prepare('INSERT OR IGNORE INTO sale (giorno, valore) VALUES (?, ?)')->execute([$g, $sale]);
        $sale = $d->query("SELECT valore FROM sale WHERE giorno = " . $d->quote($g))->fetchColumn();
    }
    $impronta = hash_hmac('sha256', $ip, $sale);
    $d->prepare('INSERT INTO limiti (impronta, n) VALUES (?, 1) ON CONFLICT(impronta) DO UPDATE SET n = n + 1')->execute([$impronta]);
    $n = (int)$d->query('SELECT n FROM limiti WHERE impronta = ' . $d->quote($impronta))->fetchColumn();
    return $n <= (int)$CONFIG['limite_giornaliero'];
}

/** Paese (codice ISO a 2 lettere) dall'IP, con il database gratuito DB-IP Lite. */
function paese(string $ip): string {
    static $lettore = null;
    try {
        if ($lettore === null) {
            require_once RADICE . '/geo/MaxMind/Db/Reader/Decoder.php';
            require_once RADICE . '/geo/MaxMind/Db/Reader/InvalidDatabaseException.php';
            require_once RADICE . '/geo/MaxMind/Db/Reader/Metadata.php';
            require_once RADICE . '/geo/MaxMind/Db/Reader/Util.php';
            require_once RADICE . '/geo/MaxMind/Db/Reader.php';
            $lettore = new MaxMind\Db\Reader(RADICE . '/geo/dbip-country.mmdb');
        }
        $r = $lettore->get($ip);
        $c = is_array($r) ? strtoupper((string)($r['country_code'] ?? '')) : '';
        return preg_match('/^[A-Z]{2}$/', $c) ? $c : 'ZZ';
    } catch (Throwable $e) {
        return 'ZZ';
    }
}

function ip_client(): string { return (string)($_SERVER['REMOTE_ADDR'] ?? ''); }

function nome_paese(string $codice): string {
    if ($codice === 'ZZ' || $codice === '') return 'Sconosciuto';
    if (class_exists('Locale')) {
        $n = Locale::getDisplayRegion('-' . $codice, 'it');
        if ($n && $n !== $codice) return $n;
    }
    return $codice;
}

function bandiera(string $codice): string {
    if (!preg_match('/^[A-Z]{2}$/', $codice) || $codice === 'ZZ') return '🌐';
    return mb_chr(0x1F1E6 + ord($codice[0]) - 65) . mb_chr(0x1F1E6 + ord($codice[1]) - 65);
}

function h($s): string { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); }

function testa(string $titolo, string $base = ''): void {
    global $CONFIG;
    header('Content-Type: text/html; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    header('Referrer-Policy: same-origin');
    echo '<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">';
    echo '<title>' . h($titolo) . ' · ' . h($CONFIG['nome_sito']) . '</title>';
    echo '<link rel="stylesheet" href="' . $base . 'stile.css"></head><body>';
    echo '<header><a class="marchio" href="' . ($base ?: './') . '">' . h($CONFIG['nome_sito']) . '</a>';
    echo '<nav><a href="' . $base . 'index.php">Programmi</a><a href="' . $base . 'privacy.php">Privacy</a></nav></header><main>';
}

function piede(string $base = ''): void {
    global $CONFIG;
    echo '</main><footer>© ' . gmdate('Y') . ' ' . h($CONFIG['titolare']) . ' · <a href="mailto:' . h($CONFIG['email']) . '">' . h($CONFIG['email']) . '</a>'
       . ' · <a href="' . $base . 'privacy.php">Privacy</a> · Nessun cookie di profilazione'
       . ' · <a href="https://db-ip.com">IP Geolocation by DB-IP</a></footer></body></html>';
}
