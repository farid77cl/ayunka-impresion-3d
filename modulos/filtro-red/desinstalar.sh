#!/usr/bin/env bash
# Desinstala el módulo filtro-red: quita las reglas, la unidad y el programa. Deja filtro-red.env.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también /etc/ayunka/filtro-red)
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1, que no toca ningún cortafuegos.
set -euo pipefail
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/filtro-red"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  # Las reglas se quitan antes de borrar el programa que las conoce.
  "$RAIZ/usr/local/sbin/filtro-red.sh" baja 2>/dev/null || true
  systemctl disable --now pi-filtro-lan.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/pi-filtro-lan.service" "$RAIZ/usr/local/sbin/filtro-red.sh"
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "filtro-red quitado, con su configuración"
else
  echo "filtro-red quitado; la configuración sigue en $CONF (--todo la borra)"
fi
