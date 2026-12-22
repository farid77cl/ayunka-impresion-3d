#!/usr/bin/env bash
# Desinstala el módulo stock-tiendas: quita el temporizador, el servicio y el programa.
# Deja vigilar.json y el historial. Uso: bash desinstalar.sh [--todo]
# (--todo borra también /etc/ayunka/stock-tiendas, /var/lib/stock-tiendas y el usuario ayunka-tiendas).
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/stock-tiendas"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now stock-tiendas.timer 2>/dev/null || true
  systemctl stop stock-tiendas.service 2>/dev/null || true
  systemctl disable --now stock-tiendas-vigilar.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/stock-tiendas.service" "$RAIZ/etc/systemd/system/stock-tiendas.timer" \
  "$RAIZ/etc/systemd/system/stock-tiendas-vigilar.service"
quitar_trozo_nginx tiendas
# el servicio copia estos dos archivos a la portada después de cada corrida
rm -f "${RAIZ:?}/srv/portada/tiendas/stock.json" "${RAIZ:?}/srv/portada/tiendas/vigilar.json"
rm -rf "${RAIZ:?}/opt/ayunka/stock-tiendas"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}" "${RAIZ:?}/var/lib/stock-tiendas" "${RAIZ:?}/var/lib/private/stock-tiendas"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  # el usuario del servicio de los botones lo creó instalar.sh; con RAIZ (pruebas) no se tocan usuarios reales
  if [ -z "$RAIZ" ] && id ayunka-tiendas >/dev/null 2>&1; then
    userdel ayunka-tiendas || true
  fi
  echo "stock-tiendas quitado, con su configuración, su historial y su usuario"
else
  echo "stock-tiendas quitado; vigilar.json sigue en $CONF y el historial en /var/lib/stock-tiendas (--todo los borra)"
fi
