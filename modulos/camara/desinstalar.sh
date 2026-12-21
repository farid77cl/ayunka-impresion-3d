#!/usr/bin/env bash
# Desinstala el módulo camara: baja el contenedor, quita el vigía y el compose. Deja go2rtc.yaml y camara.env.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también /etc/ayunka/camara)
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/camara"
DEST="$RAIZ/opt/ayunka/camara"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now vigia-camara.timer 2>/dev/null || true
fi
if [ "${SIN_DOCKER:-}" != "1" ] && [ "${SIN_SYSTEMCTL:-}" != "1" ] && [ -f "$DEST/docker-compose.yml" ]; then
  docker compose -f "$DEST/docker-compose.yml" down 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/vigia-camara.service" "$RAIZ/etc/systemd/system/vigia-camara.timer" \
      "$RAIZ/usr/local/bin/vigia_camara.sh"
rm -rf "${DEST:?}"
quitar_trozo_nginx camara
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "camara quitada, con su configuración"
else
  echo "camara quitada; la configuración sigue en $CONF (usa --todo para borrarla)"
fi
