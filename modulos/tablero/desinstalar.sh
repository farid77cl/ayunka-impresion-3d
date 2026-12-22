#!/usr/bin/env bash
# Desinstala el módulo tablero: baja el contenedor `portada` y quita la página, la configuración de nginx y los trozos
# que generó. Los trozos de otros módulos y lo que ellos dejaron en /srv/portada (studio, timelapse…) no se tocan.
# Uso: bash desinstalar.sh [--todo]   (--todo borra también /etc/ayunka/tablero)
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1.
set -euo pipefail
RAIZ="${RAIZ:-}"
PORTADA="$RAIZ/srv/portada"
TROZOS="$RAIZ/etc/ayunka/tablero.d"

if [ "${SIN_DOCKER:-}" != "1" ]; then
  docker rm -f portada >/dev/null 2>&1 || true
fi
rm -f "$PORTADA/index.html" "$PORTADA/favicon.svg" "$PORTADA/favicon-32.png" "$PORTADA/apple-touch-icon.png" \
      "$PORTADA/fuentes/outfit.woff2" "$PORTADA/fuentes/sacramento.woff2" "$PORTADA/fuentes/OFL.txt" \
      "$PORTADA/tiendas/index.html" "$PORTADA/tiendas/vigilar.js"
rmdir "$PORTADA/fuentes" "$PORTADA/tiendas" "$PORTADA" 2>/dev/null || true
rm -f "$TROZOS/k2.conf" "$TROZOS/spoolman.conf"
rmdir "$TROZOS/servidores" "$TROZOS" 2>/dev/null || true
rm -rf "${RAIZ:?}/opt/ayunka/tablero"
rmdir "$RAIZ/opt/ayunka" 2>/dev/null || true
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${RAIZ:?}/etc/ayunka/tablero"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "tablero quitado, con su configuración"
else
  echo "tablero quitado; la configuración sigue en $RAIZ/etc/ayunka/tablero (usa --todo para borrarla)"
fi
