#!/usr/bin/env bash
# Desinstala el módulo historial: quita el timer, el servicio y el programa. Deja historial.env.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también /etc/ayunka/historial)
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1.
set -euo pipefail
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/historial"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now historial-k2.timer 2>/dev/null || true
  systemctl stop historial-k2.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/historial-k2.service" "$RAIZ/etc/systemd/system/historial-k2.timer"
rm -rf "${RAIZ:?}/opt/ayunka/historial"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "historial quitado, con su configuración"
else
  echo "historial quitado; la configuración sigue en $CONF (--todo la borra)"
fi
