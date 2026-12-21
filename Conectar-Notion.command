#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
parent="3ccf9bd4-a7ae-8157-b497-fb287db20c8a"
python="$HOME/dev/paris-project-watchdog/.venv/bin/python"
if [[ ! -x "$python" ]]; then python="$HOME/dev/notre-paris-agent/.venv/bin/python"; fi
[[ -x "$python" ]] || exit 1
echo 'Conecta primero la integración interna con Notes. Introduce el secreto solo cuando lo pida el Llavero.'
if ! security find-generic-password -a "$parent" -s NotreParis.Notion &>/dev/null; then
    security add-generic-password -a "$parent" -s NotreParis.Notion -w
fi
unset NOTRE_PARIS_TOKEN
"$python" - "$parent" <<'PY'
import sys
from publish import Notion
try:
    api = Notion(sys.argv[1])
    pages = list(api.children())
    if not pages:
        raise ValueError()
    print('Lectura confirmada. Páginas accesibles:',len(pages))
except Exception:
    sys.exit('No se confirmó la lectura. Revisa el acceso a Notes y NotreParis.Notion en el Llavero.')
PY
echo 'El servicio reintentará los trabajos pendientes en cinco minutos. Esta comprobación solo valida la lectura.'
