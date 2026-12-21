#!/usr/bin/env bash
# Comprueba que el instalador raíz dejó Node 22, el paquete pip y Docker con compose v2 o más nuevo.
set -euo pipefail
R="${RAIZ:-}"
"$R/usr/local/bin/node" --version | grep -q '^v22\.'
"$R/opt/ayunka/modulo_descargas/venv/bin/python" -c "import six; assert six.__version__ == '1.16.0'"
docker compose version | tee /dev/stderr | grep -Eq 'version v?[2-9]'
echo "modulo_descargas instalado"
