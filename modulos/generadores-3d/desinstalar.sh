#!/usr/bin/env bash
# Desinstala los generadores 3D. Deja su config.js (si hay) salvo con --todo.
# Uso: bash desinstalar.sh [destino] [--todo]     por defecto: $RAIZ/srv/portada
# _comun se borra solo si ningún otro módulo del destino la sigue usando.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/instalar_navegador.sh
source "$AQUI/../_comun/instalar_navegador.sh"
TODO=0; DESTINO=""
for a in "$@"; do
  if [ "$a" = "--todo" ]; then TODO=1; else DESTINO="$a"; fi
done
desinstalar_navegador generadores-3d "${DESTINO:-${RAIZ:-}/srv/portada}" "$TODO"
