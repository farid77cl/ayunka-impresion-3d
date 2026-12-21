#!/usr/bin/env bash
# Instala los generadores 3D (y _comun, hermana suya) en un directorio que sirva archivos.
# Uso: bash instalar.sh [destino]     por defecto: $RAIZ/srv/portada
# Respeta RAIZ (prefijo, por defecto vacío). Nunca pisa un config.js que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/instalar_navegador.sh
source "$AQUI/../_comun/instalar_navegador.sh"
instalar_navegador generadores-3d "$(dirname "$AQUI")" "${1:-${RAIZ:-}/srv/portada}"
