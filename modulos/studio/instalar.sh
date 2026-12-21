#!/usr/bin/env bash
# Instala Studio, y con él calculadora y _comun, como carpetas hermanas en un directorio que sirva archivos.
# Uso: bash instalar.sh [destino]     por defecto: $RAIZ/srv/portada
# Si el módulo tablero está instalado, deja también su trozo de nginx (/studio/) en $RAIZ/etc/ayunka/tablero.d.
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_DOCKER=1 (no recarga la portada). Nunca pisa un config.js que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/instalar_navegador.sh
source "$AQUI/../_comun/instalar_navegador.sh"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
DESTINO="${1:-${RAIZ:-}/srv/portada}"
ORIGEN="$(dirname "$AQUI")"
instalar_navegador studio "$ORIGEN" "$DESTINO"
# Studio carga ../calculadora/costos.js y ../calculadora/lector3mf.js
instalar_navegador calculadora "$ORIGEN" "$DESTINO"
instalar_trozo_nginx studio "$AQUI"
