"""Generazione dei verbali in formato ODT (e PDF tramite LibreOffice, se installato).

Il modello è un normale file .odt con segnaposto del tipo {{NOME}}.
La riga della tabella che contiene {{TIPOLOGIA}} viene ripetuta per ogni dispositivo.
"""
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from xml.sax.saxutils import escape

RIGHE_PER_PAGINA = 9  # 10 righe per pagina compresa l'intestazione; sotto, su ogni pagina, testo e firme
CAMPI_RIGA = ["TIPOLOGIA", "MODELLO", "INVENTARIO", "SERIALE", "FORNITORE", "FATTURA"]


def _normalizza_segnaposto(xml: str) -> str:
    """Se LibreOffice ha spezzato un segnaposto in più <text:span>, lo ricompone."""
    def fix(m):
        return "{{" + re.sub(r"<[^>]+>", "", m.group(1)) + "}}"
    return re.sub(r"\{\{((?:[A-Z_]|<[^>]+>)+?)\}\}", fix, xml)


def _logo_xml(nome_file: str, larghezza_cm: float, altezza_cm: float) -> str:
    return (
        '<draw:frame draw:name="Logo" text:anchor-type="as-char" '
        f'svg:width="{larghezza_cm:.3f}cm" svg:height="{altezza_cm:.3f}cm" draw:z-index="5">'
        f'<draw:image xlink:href="Pictures/{nome_file}" xlink:type="simple" '
        'xlink:show="embed" xlink:actuate="onLoad"/></draw:frame>'
    )


def _compila_riga(riga_modello: str, riga: dict) -> str:
    x = riga_modello
    for k in CAMPI_RIGA:
        x = x.replace("{{%s}}" % k, escape(str(riga.get(k) or "")))
    return x


def _intestazione(content: str) -> str:
    """Parte iniziale del modello da ripetere su ogni pagina: dal primo paragrafo (che apre la pagina)
    fino al paragrafo con {{UNITA}} compreso. Vuota se il modello non ha questa struttura."""
    corpo = content.find("<office:text")
    if corpo < 0 or "{{UNITA}}" not in content:
        return ""
    primo = content.find("<text:p ", corpo)
    pos_unita = content.find("{{UNITA}}")
    fine = content.find("</text:p>", pos_unita)
    if primo < 0 or fine < 0 or not (primo < pos_unita < content.find("<table:table ", corpo)):
        return ""
    stile = re.match(r'<text:p text:style-name="([^"]+)"', content[primo:])
    # il primo paragrafo deve avere il salto pagina nel suo stile, altrimenti non si ripete
    if not stile or not re.search(r'<style:style style:name="%s"[^>]*>\s*<style:paragraph-properties[^>]*fo:break-before="page"'
                                  % re.escape(stile.group(1)), content):
        return ""
    return content[primo:fine + len("</text:p>")]


def _righe_tabella(content: str, righe: list[dict]) -> str:
    """Ripete la riga con {{TIPOLOGIA}}: ogni pagina ha l'intestazione e 9 righe (vuote se servono),
    seguite dal testo e dalle firme. Con più di 9 dispositivi la parte da tabella a firme si ripete
    su una nuova pagina per ogni gruppo di 9."""
    m = None
    for r in re.finditer(r"<table:table-row\b.*?</table:table-row>", content, re.S):
        if "{{TIPOLOGIA}}" in r.group(0):
            m = r
            break
    if not m:
        return content
    inizio = content.rfind("<table:table ", 0, m.start())
    if inizio < 0:
        return content
    fine_blocco = content.rfind("</office:text>")
    apertura = content[inizio:m.start()]  # tag della tabella, colonne e riga di intestazione
    resto_blocco = content[m.end():fine_blocco]  # fine tabella, testo «I beni…», data e firme
    riga_modello = m.group(0)

    gruppi = [righe[k:k + RIGHE_PER_PAGINA] for k in range(0, len(righe), RIGHE_PER_PAGINA)] or [[]]
    intestazione = _intestazione(content)
    tag = re.match(r"<table:table [^>]*>", apertura).group(0)
    stile = re.search(r'table:style-name="([^"]+)"', tag)
    nome_stile = stile.group(1) if stile else ""
    blocchi = []
    for n, gruppo in enumerate(gruppi):
        gruppo = list(gruppo) + [{}] * (RIGHE_PER_PAGINA - len(gruppo))
        blocco = apertura + "".join(_compila_riga(riga_modello, r) for r in gruppo) + resto_blocco
        if n:
            if intestazione:
                # nuova pagina che inizia con la stessa intestazione (logo, settore, unità)
                blocco = intestazione + blocco
            elif nome_stile:
                blocco = blocco.replace(f'table:style-name="{nome_stile}"', f'table:style-name="{nome_stile}_seguito"', 1)
            # nomi di tabelle e oggetti univoci
            blocco = re.sub(r'(table|draw):name="([^"]+)"', lambda x: f'{x.group(1)}:name="{x.group(2)}_p{n + 1}"', blocco)
        blocchi.append(blocco)
    content = content[:inizio] + "".join(blocchi) + content[fine_blocco:]
    if len(gruppi) > 1 and nome_stile and not intestazione:
        props = re.search(r'<style:style style:name="%s" style:family="table">\s*<style:table-properties([^>]*?)/?>'
                          % re.escape(nome_stile), content)
        attr = re.sub(r'\s*fo:break-before="[^"]*"', "", props.group(1) if props else "")
        nuovo_stile = (f'<style:style style:name="{nome_stile}_seguito" style:family="table">'
                       f'<style:table-properties{attr} fo:break-before="page"/></style:style>')
        content = content.replace("</office:automatic-styles>", nuovo_stile + "</office:automatic-styles>", 1)
    return content


def genera_odt(modello: str, valori: dict, righe: list[dict], logo: str | None = None) -> bytes:
    zin = zipfile.ZipFile(modello)
    content = _normalizza_segnaposto(zin.read("content.xml").decode("utf-8"))

    # --- righe della tabella dispositivi
    content = _righe_tabella(content, righe)

    # --- logo
    extra_files = {}
    if logo and os.path.exists(logo):
        from PIL import Image
        with Image.open(logo) as im:
            w, h = im.size
        alt = 2.2
        larg = min(alt * w / h, 12.0)
        alt = larg * h / w
        ext = os.path.splitext(logo)[1].lower() or ".png"
        nome = "logo_inventario" + ext
        with open(logo, "rb") as f:
            extra_files["Pictures/" + nome] = f.read()
        parti = content.split("{{LOGO}}")
        content = parti[0] + "".join(_logo_xml(nome, larg, alt).replace('draw:name="Logo"', f'draw:name="Logo{i}"') + parte
                                     for i, parte in enumerate(parti[1:], 1))
    else:
        content = content.replace("{{LOGO}}", escape(valori.get("LOGO_TESTO", "") or ""))

    # --- segnaposto semplici
    def sost(mt):
        k = mt.group(1)
        return escape(str(valori.get(k, "")))
    content = re.sub(r"\{\{([A-Z_]+)\}\}", sost, content)

    buf = io.BytesIO()
    zout = zipfile.ZipFile(buf, "w")
    for it in zin.infolist():
        if it.filename == "content.xml":
            data = content.encode("utf-8")
        elif it.filename == "META-INF/manifest.xml" and extra_files:
            data = zin.read(it.filename).decode("utf-8")
            for p in extra_files:
                mime = "image/png" if p.endswith(".png") else "image/jpeg"
                data = data.replace(
                    "</manifest:manifest>",
                    f' <manifest:file-entry manifest:full-path="{p}" manifest:media-type="{mime}"/>\n</manifest:manifest>')
            data = data.encode("utf-8")
        else:
            data = zin.read(it.filename)
        zout.writestr(it, data, compress_type=zipfile.ZIP_STORED if it.filename == "mimetype" else zipfile.ZIP_DEFLATED)
    for p, data in extra_files.items():
        zout.writestr(p, data, compress_type=zipfile.ZIP_DEFLATED)
    zout.close()
    return buf.getvalue()


def trova_libreoffice() -> str | None:
    for nome in ("soffice", "libreoffice"):
        p = shutil.which(nome)
        if p:
            return p
    for p in (
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ):
        if os.path.exists(p):
            return p
    return None


def odt_a_pdf(odt: bytes) -> bytes | None:
    soffice = trova_libreoffice()
    if not soffice:
        return None
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "verbale.odt")
        with open(src, "wb") as f:
            f.write(odt)
        profilo = "file:///" + os.path.join(d, "profilo").replace("\\", "/").lstrip("/")
        subprocess.run(
            [soffice, f"-env:UserInstallation={profilo}", "--headless", "--convert-to", "pdf", "--outdir", d, src],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=False)
        pdf = os.path.join(d, "verbale.pdf")
        if os.path.exists(pdf):
            with open(pdf, "rb") as f:
                return f.read()
    return None
