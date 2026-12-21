#!/usr/bin/env bash
# Desinstala el módulo vigilante: quita el servicio y el código, y deja printers.json y el historial, salvo con --todo.
# Uso: bash desinstalar.sh [--todo]
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1.
set -euo pipefail
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/vigilante"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now k2-vigilante.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/k2-vigilante.service"
rm -rf "${RAIZ:?}/opt/ayunka/vigilante"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}" "${RAIZ:?}/var/lib/k2-vigilante" "${RAIZ:?}/var/lib/private/k2-vigilante"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "vigilante quitado, con su configuración y su historial"
else
  echo "vigilante quitado; la configuración sigue en $CONF y el historial en /var/lib/k2-vigilante (usa --todo para borrarlos)"
fi
