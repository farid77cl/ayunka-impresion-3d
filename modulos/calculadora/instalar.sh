#!/usr/bin/env bash
# Instala la calculadora (y _comun, hermana suya) en un directorio que sirva archivos.
# Uso: bash instalar.sh [destino]     por defecto: $RAIZ/srv/portada
# Respeta RAIZ (prefijo, por defecto vacío). Nunca pisa un config.js que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/instalar_navegador.sh
source "$AQUI/../_comun/instalar_navegador.sh"
instalar_navegador calculadora "$(dirname "$AQUI")" "${1:-${RAIZ:-}/srv/portada}"
