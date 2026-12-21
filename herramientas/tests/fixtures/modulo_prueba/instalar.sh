#!/usr/bin/env bash
# Instala modulo_prueba. Respeta RAIZ y SIN_SYSTEMCTL=1. No pisa una configuración existente.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/modulo_prueba"
DEST="$RAIZ/opt/ayunka/modulo_prueba"
mkdir -p "$CONF" "$DEST" "$RAIZ/etc/systemd/system"
cp "$AQUI/prueba.py" "$DEST/prueba.py"
[ -e "$CONF/config.env" ] || cp "$AQUI/config.example" "$CONF/config.env"
printf '[Service]\nExecStart=/usr/bin/python3 /opt/ayunka/modulo_prueba/prueba.py\n' > "$RAIZ/etc/systemd/system/modulo-prueba.service"
if [ "${SIN_SYSTEMCTL:-0}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable --now modulo-prueba.service
fi
echo "modulo_prueba instalado"
