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

RIGHE_PRIMA_PAGINA = 10  # la prima pagina ha sempre 10 righe; le altre vanno nelle pagine seguenti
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


def _righe_tabella(content: str, righe: list[dict]) -> str:
    """Ripete la riga con {{TIPOLOGIA}}: 10 righe nella prima pagina (vuote se servono);
    se i dispositivi sono di più, la tabella prosegue in una nuova pagina con l'intestazione ripetuta."""
    m = None
    for r in re.finditer(r"<table:table-row\b.*?</table:table-row>", content, re.S):
        if "{{TIPOLOGIA}}" in r.group(0):
            m = r
            break
    if not m:
        return content
    inizio = content.rfind("<table:table ", 0, m.start())
    fine = content.index("</table:table>", m.end()) + len("</table:table>")
    if inizio < 0:
        return content
    apertura = content[inizio:m.start()]  # tag della tabella, colonne e riga di intestazione
    chiusura = content[m.end():fine]
    riga_modello = m.group(0)

    # l'intestazione si ripete in cima a ogni pagina
    tag = re.match(r"<table:table [^>]*>", apertura).group(0)
    corpo = apertura[len(tag):]
    if "<table:table-header-rows>" not in corpo:
        p = corpo.find("<table:table-row")
        if p >= 0:
            corpo = corpo[:p] + "<table:table-header-rows>" + corpo[p:] + "</table:table-header-rows>"

    prima = list(righe[:RIGHE_PRIMA_PAGINA])
    prima += [{}] * (RIGHE_PRIMA_PAGINA - len(prima))
    tabelle = tag + corpo + "".join(_compila_riga(riga_modello, r) for r in prima) + chiusura

    resto = list(righe[RIGHE_PRIMA_PAGINA:])
    if resto:
        # seconda tabella con salto pagina prima: stessa larghezza e stile della prima
        stile = re.search(r'table:style-name="([^"]+)"', tag)
        nome_stile = stile.group(1) if stile else ""
        props = re.search(r'<style:style style:name="%s" style:family="table">\s*<style:table-properties([^>]*?)/?>'
                          % re.escape(nome_stile), content)
        attr = props.group(1) if props else ""
        attr = re.sub(r'\s*fo:break-before="[^"]*"', "", attr)
        nuovo_stile = (f'<style:style style:name="{nome_stile}_seguito" style:family="table">'
                       f'<style:table-properties{attr} fo:break-before="page"/></style:style>')
        tag2 = re.sub(r'table:name="([^"]+)"', r'table:name="\1_seguito"', tag)
        tag2 = tag2.replace(f'table:style-name="{nome_stile}"', f'table:style-name="{nome_stile}_seguito"') if nome_stile \
            else tag2
        tabelle += tag2 + corpo + "".join(_compila_riga(riga_modello, r) for r in resto) + chiusura
        content = content[:inizio] + tabelle + content[fine:]
        return content.replace("</office:automatic-styles>", nuovo_stile + "</office:automatic-styles>", 1)
    return content[:inizio] + tabelle + content[fine:]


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
        content = content.replace("{{LOGO}}", _logo_xml(nome, larg, alt))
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
