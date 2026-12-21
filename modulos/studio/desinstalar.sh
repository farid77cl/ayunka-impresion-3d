#!/usr/bin/env bash
# Desinstala Studio. Deja su config.js (si hay) salvo con --todo. Nunca toca calculadora.
# Uso: bash desinstalar.sh [destino] [--todo]     por defecto: $RAIZ/srv/portada
# _comun se borra solo si ningún otro módulo del destino la sigue usando.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/instalar_navegador.sh
source "$AQUI/../_comun/instalar_navegador.sh"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
TODO=0; DESTINO=""
for a in "$@"; do
  if [ "$a" = "--todo" ]; then TODO=1; else DESTINO="$a"; fi
done
quitar_trozo_nginx studio
desinstalar_navegador studio "${DESTINO:-${RAIZ:-}/srv/portada}" "$TODO"
