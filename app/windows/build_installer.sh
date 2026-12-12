#!/usr/bin/env bash
# Crea l'installer Windows (serve Linux o macOS con: python3, pip, makensis).
# Uso: ./build_installer.sh [versione]
set -euo pipefail
VERSIONE="${1:-3.1.0}"
EDITORE="${EDITORE:-Inventario Interno}"
QUI="$(cd "$(dirname "$0")" && pwd)"
SRC="$(dirname "$QUI")"
BUILD="$QUI/build"
PY_VER=3.12.10
PY_ZIP="python-$PY_VER-embed-amd64.zip"
PY_SHA256=4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3
rm -rf "$BUILD" && mkdir -p "$BUILD"/{app,strumenti,wheels,python/Lib/site-packages}
# Python ufficiale "embeddable" (firmato dalla Python Software Foundation), incluso nell'installer
CACHE="$QUI/.cache" && mkdir -p "$CACHE"
[ -f "$CACHE/$PY_ZIP" ] || curl -sSfL -o "$CACHE/$PY_ZIP" "https://www.python.org/ftp/python/$PY_VER/$PY_ZIP"
echo "$PY_SHA256  $CACHE/$PY_ZIP" | sha256sum -c --quiet
python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$CACHE/$PY_ZIP" "$BUILD/python"
printf 'python312.zip\r\n.\r\nLib\\site-packages\r\n..\\app\r\nimport site\r\n' > "$BUILD/python/python312._pth"

# programma
cp "$SRC"/{app.py,odt.py,statistiche.py,requirements.txt,README.md,LICENZA.txt} "$BUILD/app/"
# licenza per la pagina dell'installer: UTF-16 con BOM e fine riga Windows
python3 -c "import sys; t=open(sys.argv[1],encoding='utf-8').read().replace('\n','\r\n'); open(sys.argv[2],'w',encoding='utf-16',newline='').write(t)" "$SRC/LICENZA.txt" "$BUILD/LICENZA.txt"
cp -r "$SRC"/{modello,templates,static} "$BUILD/app/"
cp "$QUI"/{avvio_servizio.py,reimposta_password.py} "$BUILD/app/"
# strumenti (fine riga Windows)
for f in "$QUI"/*.cmd "$QUI"/servizio.ps1; do sed 's/\r\?$/\r/' "$f" > "$BUILD/strumenti/$(basename "$f")"; done
cp "$QUI/Istruzioni.html" "$BUILD/"
# librerie Python per Windows 64 bit / Python 3.12
python3 -m pip download -q -d "$BUILD/wheels" --only-binary=:all: --platform win_amd64 --python-version 3.12 \
  --implementation cp --abi cp312 -r "$SRC/requirements.txt" colorama
for w in "$BUILD"/wheels/*.whl; do python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$w" "$BUILD/python/Lib/site-packages"; done
rm -rf "$BUILD"/python/Lib/site-packages/*.data
makensis -V2 -DBUILD="$BUILD" -DVERSIONE="$VERSIONE" -DEDITORE="$EDITORE" "$QUI/installer.nsi"
ls -la "$BUILD"/InventarioInterno-Setup-*.exe
