#!/usr/bin/env bash
# Desinstala el módulo timelapse: quita el servicio y el programa. Deja timelapse.env y los videos.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también /etc/ayunka/timelapse; los videos y fotos no se tocan nunca)
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/timelapse"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now k2-timelapse.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/k2-timelapse.service"
quitar_trozo_nginx timelapse
rm -rf "${RAIZ:?}/opt/ayunka/timelapse"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "timelapse quitado, con su configuración (tus videos siguen en /srv/portada/timelapse)"
else
  echo "timelapse quitado; la configuración sigue en $CONF y tus videos en /srv/portada/timelapse (--todo borra la configuración)"
fi
