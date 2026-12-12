<?php
declare(strict_types=1);
require __DIR__ . '/inc/comune.php';
testa('Programmi');
?>
<section class="intro">
  <h1><?= h($CONFIG['nome_sito']) ?></h1>
  <p><?= h($CONFIG['sottotitolo']) ?> Tutti i programmi sono <b>gratuiti</b>, anche per uso professionale e negli enti pubblici.</p>
</section>
<?php foreach ($CATALOGO as $id => $p):
    $sistemi = [];
    foreach ($p['piattaforme'] as $chiave => $v) if (is_file(__DIR__ . '/file/' . basename($v['file']))) $sistemi[$chiave] = $v;
?>
<article class="programma" id="<?= h($id) ?>">
  <div class="titolo"><span class="icona"><?= h($p['icona']) ?></span>
    <div><h2><?= h($p['nome']) ?></h2><small>Versione <?= h($p['versione']) ?> · <?= h(date('d/m/Y', strtotime($p['data']))) ?></small></div></div>
  <p><?= h($p['descrizione']) ?></p>
  <p class="nota"><?= h($p['requisiti']) ?></p>
  <?php if (!$sistemi): ?><p class="nota">Download in preparazione.</p><?php endif; ?>
  <div class="scarica">
  <?php foreach ($sistemi as $chiave => $v): ?>
    <a class="bottone" data-os="<?= h($chiave) ?>" href="download.php?p=<?= rawurlencode($id) ?>&amp;f=<?= rawurlencode($chiave) ?>">
      <b>Scarica per <?= h($v['etichetta']) ?></b><span><?= h($v['nota']) ?></span></a>
  <?php endforeach; ?>
  </div>
  <p class="nota">Scaricando e installando accetti la <a href="<?= h($p['licenza']) ?>">licenza d'uso</a>.
  Il programma invia un <a href="privacy.php#programmi">conteggio anonimo</a> dell'installazione (sistema operativo, versione e paese): nessun dato personale né dell'inventario.</p>
</article>
<?php endforeach; ?>
<script>
// evidenzia il pulsante del sistema di chi visita
const ua = navigator.userAgent, os = /Windows/.test(ua) ? 'windows' : /Mac OS X/.test(ua) ? 'mac' : /Linux/.test(ua) ? 'linux' : '';
document.querySelectorAll('.bottone[data-os="' + os + '"]').forEach(b => b.classList.add('consigliato'));
</script>
<?php piede();
