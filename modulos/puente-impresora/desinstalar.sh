#!/usr/bin/env bash
# Desinstala el módulo puente-impresora: quita el servicio y el código, y deja config.json (tu cuenta), salvo con --todo.
# Uso: bash desinstalar.sh [--todo]
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1.
set -euo pipefail
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/puente-impresora"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now k2-puente.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/k2-puente.service"
rm -rf "${RAIZ:?}/opt/ayunka/puente-impresora"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "puente-impresora quitado, con su configuración"
else
  echo "puente-impresora quitado; la configuración sigue en $CONF (usa --todo para borrarla)"
fi
