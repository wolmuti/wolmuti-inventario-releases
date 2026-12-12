<?php
// Area riservata: statistiche di download e installazioni
declare(strict_types=1);
require __DIR__ . '/../inc/comune.php';
session_set_cookie_params(['httponly' => true, 'samesite' => 'Strict', 'secure' => !empty($_SERVER['HTTPS'])]);
session_name('statistiche');
session_start();
header('X-Frame-Options: DENY');

$pw = (string)$CONFIG['password_statistiche'];
if (isset($_GET['esci'])) { $_SESSION = []; session_destroy(); header('Location: ./'); exit; }
if (empty($_SESSION['ok'])) {
    $errore = '';
    if ($pw === '') $errore = 'Imposta la password in config.php (password_statistiche) per aprire questa pagina.';
    elseif ($_SERVER['REQUEST_METHOD'] === 'POST') {
        if (hash_equals($pw, (string)($_POST['password'] ?? ''))) {
            session_regenerate_id(true);
            $_SESSION['ok'] = 1;
            header('Location: ./'); exit;
        }
        sleep(2);
        $errore = 'Password errata.';
    }
    testa('Statistiche', '../');
    echo '<div class="card login"><h1>Statistiche</h1>' . ($errore ? '<p class="errore">' . h($errore) . '</p>' : '');
    if ($pw !== '') echo '<form method="post"><label>Password <input type="password" name="password" autofocus required></label><button>Entra</button></form>';
    echo '</div>';
    piede('../');
    exit;
}

// ----- filtri
$programma = (string)($_GET['p'] ?? array_key_first($CATALOGO));
if (!isset($CATALOGO[$programma])) $programma = array_key_first($CATALOGO);
$periodi = ['tutto' => 'Da sempre', '365' => 'Ultimi 12 mesi', '90' => 'Ultimi 90 giorni', '30' => 'Ultimi 30 giorni', '7' => 'Ultimi 7 giorni'];
$periodo = (string)($_GET['periodo'] ?? 'tutto');
if (!isset($periodi[$periodo])) $periodo = 'tutto';
$dal = $periodo === 'tutto' ? '0000-00-00' : gmdate('Y-m-d', time() - 86400 * ((int)$periodo - 1));
$d = db();

function conta(string $sql, array $par): array {
    $s = db()->prepare($sql); $s->execute($par);
    return $s->fetchAll(PDO::FETCH_NUM);
}
function totale(string $sql, array $par): int { return (int)(conta($sql, $par)[0][0] ?? 0); }

$par = [$programma, $dal];
$inst = totale("SELECT COUNT(*) FROM eventi WHERE programma=? AND giorno>=? AND evento='installazione'", $par);
$agg  = totale("SELECT COUNT(*) FROM eventi WHERE programma=? AND giorno>=? AND evento='aggiornamento'", $par);
$dl   = totale("SELECT COUNT(*) FROM download WHERE programma=? AND giorno>=?", $par);
$paesi_n = totale("SELECT COUNT(DISTINCT paese) FROM eventi WHERE programma=? AND giorno>=? AND evento='installazione'", $par);

$I = "FROM eventi WHERE programma=? AND giorno>=? AND evento='installazione'";
$per_os     = conta("SELECT os, COUNT(*) $I GROUP BY os ORDER BY 2 DESC", $par);
$per_osver  = conta("SELECT os || ' ' || COALESCE(NULLIF(os_versione,''),'?'), COUNT(*) $I GROUP BY 1 ORDER BY 2 DESC", $par);
$per_paese  = conta("SELECT paese, COUNT(*) $I GROUP BY paese ORDER BY 2 DESC", $par);
$per_modo   = conta("SELECT modo, COUNT(*) $I GROUP BY modo ORDER BY 2 DESC", $par);
$per_arch   = conta("SELECT arch, COUNT(*) $I GROUP BY arch ORDER BY 2 DESC", $par);
$per_ver    = conta("SELECT versione, SUM(evento='installazione'), SUM(evento='aggiornamento') FROM eventi WHERE programma=? AND giorno>=? GROUP BY versione ORDER BY versione DESC", $par);
$per_mese   = conta("SELECT substr(giorno,1,7), SUM(evento='installazione'), SUM(evento='aggiornamento') FROM eventi WHERE programma=? AND giorno>=? GROUP BY 1 ORDER BY 1 DESC LIMIT 24", $par);
$dl_piatt   = conta("SELECT piattaforma, COUNT(*) FROM download WHERE programma=? AND giorno>=? GROUP BY 1 ORDER BY 2 DESC", $par);
$dl_mese    = [];
foreach (conta("SELECT substr(giorno,1,7), COUNT(*) FROM download WHERE programma=? AND giorno>=? GROUP BY 1", $par) as [$m, $n]) $dl_mese[$m] = $n;

if (($_GET['csv'] ?? '') === '1') {
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="installazioni-' . $programma . '.csv"');
    $out = fopen('php://output', 'w');
    fputcsv($out, ['giorno', 'versione', 'evento', 'os', 'os_versione', 'arch', 'modo', 'paese'], ';');
    $s = $d->prepare('SELECT giorno, versione, evento, os, os_versione, arch, modo, paese FROM eventi WHERE programma=? AND giorno>=? ORDER BY giorno');
    $s->execute($par);
    while ($r = $s->fetch(PDO::FETCH_NUM)) fputcsv($out, $r, ';');
    exit;
}

function tabella(string $titolo, array $righe, callable $etichetta, string $intestazione): void {
    $max = max(array_merge([1], array_map(fn($r) => (int)$r[1], $righe)));
    $tot = array_sum(array_map(fn($r) => (int)$r[1], $righe)) ?: 1;
    echo '<div class="card"><h2>' . h($titolo) . '</h2>';
    if (!$righe) { echo '<p class="nota">Ancora nessun dato.</p></div>'; return; }
    echo '<table><tr><th>' . h($intestazione) . '</th><th></th><th class="n">Totale</th><th class="n">%</th></tr>';
    foreach ($righe as $r) {
        echo '<tr><td>' . $etichetta((string)$r[0]) . '</td><td class="barra"><i style="width:' . round(100 * $r[1] / $max) . '%"></i></td>'
           . '<td class="n">' . number_format((int)$r[1], 0, ',', '.') . '</td><td class="n">' . round(100 * $r[1] / $tot) . '%</td></tr>';
    }
    echo '</table></div>';
}
$nome_os = fn($c) => h(SISTEMI[$c] ?? $c);
$testo = fn($c) => h($c === '' ? '?' : $c);
$modi = ['installer' => 'Installer Windows', 'docker' => 'Docker (NAS/VM)', 'script' => 'Script (avvia.sh/.command/.bat)'];

testa('Statistiche', '../');
?>
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
  <h1>Statistiche</h1><a href="?esci=1">Esci</a></div>
<form class="filtri" method="get">
  <label>Programma <select name="p"><?php foreach ($CATALOGO as $id => $p) echo '<option value="' . h($id) . '"' . ($id === $programma ? ' selected' : '') . '>' . h($p['nome']) . '</option>'; ?></select></label>
  <label>Periodo <select name="periodo"><?php foreach ($periodi as $k => $v) echo '<option value="' . $k . '"' . ($k === $periodo ? ' selected' : '') . '>' . h($v) . '</option>'; ?></select></label>
  <button>Mostra</button>
  <a href="?p=<?= rawurlencode($programma) ?>&amp;periodo=<?= h($periodo) ?>&amp;csv=1">Scarica CSV</a>
</form>
<div class="numeri">
  <div class="numero"><b><?= number_format($inst, 0, ',', '.') ?></b><span>installazioni</span></div>
  <div class="numero"><b><?= number_format($agg, 0, ',', '.') ?></b><span>aggiornamenti</span></div>
  <div class="numero"><b><?= number_format($dl, 0, ',', '.') ?></b><span>download dal sito</span></div>
  <div class="numero"><b><?= $paesi_n ?></b><span>paesi</span></div>
</div>
<p class="nota">Un'installazione è contata quando il programma viene avviato la prima volta dopo l'accettazione della licenza ed è collegato a internet. Le reti che bloccano le connessioni in uscita (frequenti negli enti pubblici) non vengono contate, quindi i numeri reali sono un po' più alti.</p>
<div class="griglia">
<?php
tabella('Installazioni per sistema', $per_os, $nome_os, 'Sistema');
tabella('Installazioni per paese', $per_paese, fn($c) => bandiera($c) . ' ' . h(nome_paese($c)), 'Paese');
tabella('Download per piattaforma', $dl_piatt, $nome_os, 'Piattaforma');
tabella('Modalità di installazione', $per_modo, fn($c) => h($modi[$c] ?? $c), 'Modalità');
tabella('Versione del sistema', $per_osver, $testo, 'Sistema e versione');
tabella('Architettura', $per_arch, $testo, 'Architettura');
?>
</div>
<div class="griglia">
<div class="card"><h2>Per versione del programma</h2><?php if (!$per_ver): ?><p class="nota">Ancora nessun dato.</p><?php else: ?>
<table><tr><th>Versione</th><th class="n">Installazioni</th><th class="n">Aggiornamenti</th></tr>
<?php foreach ($per_ver as [$v, $i, $a]) echo '<tr><td>' . h($v) . '</td><td class="n">' . (int)$i . '</td><td class="n">' . (int)$a . '</td></tr>'; ?></table><?php endif; ?></div>
<div class="card"><h2>Per mese</h2><?php if (!$per_mese && !$dl_mese): ?><p class="nota">Ancora nessun dato.</p><?php else:
$mesi = array_unique(array_merge(array_column($per_mese, 0), array_keys($dl_mese))); rsort($mesi);
$pm = []; foreach ($per_mese as [$m, $i, $a]) $pm[$m] = [$i, $a]; ?>
<table><tr><th>Mese</th><th class="n">Download</th><th class="n">Installazioni</th><th class="n">Aggiornamenti</th></tr>
<?php foreach ($mesi as $m) echo '<tr><td>' . h($m) . '</td><td class="n">' . (int)($dl_mese[$m] ?? 0) . '</td><td class="n">' . (int)($pm[$m][0] ?? 0) . '</td><td class="n">' . (int)($pm[$m][1] ?? 0) . '</td></tr>'; ?></table><?php endif; ?></div>
</div>
<?php piede('../');
