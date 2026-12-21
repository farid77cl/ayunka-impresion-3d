#!/usr/bin/env bash
# Desinstala el módulo asistente: quita el servicio y el código. No toca el vigilante ni su configuración.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también lo que el asistente guarda en /var/lib/k2-asistente)
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl disable --now k2-asistente.service 2>/dev/null || true
fi
rm -f "$RAIZ/etc/systemd/system/k2-asistente.service"
quitar_trozo_nginx asistente
rm -rf "${RAIZ:?}/opt/ayunka/asistente"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload 2>/dev/null || true
fi
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${RAIZ:?}/var/lib/k2-asistente" "${RAIZ:?}/var/lib/private/k2-asistente"
  echo "asistente quitado, con lo que guardaba"
else
  echo "asistente quitado (usa --todo para borrar también /var/lib/k2-asistente)"
fi
