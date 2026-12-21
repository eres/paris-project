#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
old="$HOME/dev/paris-project-watchdog"
python="$old/.venv/bin/python"
vault="$HOME/Documents/Obsidian Vault/Notre-Paris"
parent="3ccf9bd4-a7ae-8157-b497-fb287db20c8a"
support="$HOME/Library/Application Support/NotreParis"
[[ -x "$python" && -d "$vault/.obsidian" ]] || { echo 'Revisa la ruta de Python o de la bóveda.'; exit 1; }
"$python" -m unittest discover -s tests -q >/dev/null
echo "Comprobando el modelo local con una nota temporal…"
"$python" preflight.py
mkdir -p "$support" "$HOME/Library/Logs/NotreParis"
if ! security find-generic-password -a "$parent" -s NotreParis.Notion &>/dev/null; then
  echo 'Para publicar desde Python, conecta una integración de Notion con la página Notes (leer, insertar y actualizar).'
  read -r -p '¿Guardar la clave en el Llavero ahora? [s/N] ' answer
  if [[ "$answer" == [sS]* ]]; then
    security add-generic-password -U -a "$parent" -s NotreParis.Notion -w
  fi
fi
if security find-generic-password -a "$parent" -s NotreParis.Notion &>/dev/null; then
  "$python" -c 'from publish import Notion; import sys; print("Páginas accesibles:",len(list(Notion(sys.argv[1]).children())))' "$parent" || echo 'Sin acceso a Notion. Las publicaciones quedarán en espera.'
else
  echo 'Notion quedará en espera. Vuelve a abrir Activar.command para conectar.'
fi
dest=$(mktemp -d "$support/release.XXXXXXXX")
cp ./*.py "$dest/"
if [[ -f "$old/.env" ]]; then install -m 600 "$old/.env" "$dest/.env"; fi
export NOTRE_PARIS_PARENT="$parent"
"$python" activate.py "$dest" "$vault"
if [[ -f .verified-variants.json ]]; then
  "$python" variants.py "$vault" --archive-verified
fi
