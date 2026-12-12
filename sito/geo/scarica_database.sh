#!/bin/sh
# Scarica il database gratuito DB-IP Lite (paese dall'IP) in questa cartella.
# Il file non è nel repository perché pesa circa 8 MB e va aggiornato ogni tanto.
# Serve curl e tar (presenti su Linux, macOS e Windows 10/11).
set -e
QUI="$(cd "$(dirname "$0")" && pwd)"
URL="$(curl -fsSL https://registry.npmjs.org/@ip-location-db/dbip-country-mmdb/latest | sed -n 's/.*"tarball":"\([^"]*\)".*/\1/p')"
[ -n "$URL" ] || { echo "Impossibile trovare l'ultima versione del database"; exit 1; }
TMP="$(mktemp -d)"
curl -fsSL "$URL" -o "$TMP/db.tgz"
tar xzf "$TMP/db.tgz" -C "$TMP"
cp "$TMP/package/dbip-country.mmdb" "$QUI/dbip-country.mmdb"
cp "$TMP/package/DBIP-LICENSE" "$QUI/DBIP-LICENSE"
rm -rf "$TMP"
echo "Database aggiornato: $QUI/dbip-country.mmdb"
