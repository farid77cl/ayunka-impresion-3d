#!/usr/bin/env bash
# Spoolman (inventario de filamento) en Docker, en esta máquina.
#
#   bash instalar.sh            instala (o actualiza a la etiqueta fijada) y deja el contenedor corriendo
#   bash instalar.sh --quitar   borra el contenedor; los datos se quedan
#   bash instalar.sh --quitar --todo   borra también los datos
#
# Imagen ghcr.io/donkie/spoolman, etiqueta fija (nunca latest).
# Etiqueta 0.27.1 tomada de la lista de etiquetas del registro ghcr.io/donkie/spoolman (la más alta sin sufijo) el 20/12/2026.
# Variables: SPOOLMAN_PUERTO (por defecto 7912), SPOOLMAN_DATOS (por defecto $RAIZ/var/lib/spoolman)
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_DOCKER=1 (imprime los comandos de docker y no los corre).
# Se puede repetir: vuelve a crear el contenedor con lo mismo y no toca los datos.
set -euo pipefail

RAIZ="${RAIZ:-}"
NOMBRE="spoolman"
IMAGEN="ghcr.io/donkie/spoolman:0.27.1"
PUERTO="${SPOOLMAN_PUERTO:-7912}"
USUARIO_IMAGEN="app"   # usuario con el que corre la imagen; su carpeta de datos está en su HOME
DATOS="${SPOOLMAN_DATOS:-$RAIZ/var/lib/spoolman}"

docker_() {
  if [ "${SIN_DOCKER:-0}" = "1" ]; then echo "(SIN_DOCKER=1) docker $*"; else docker "$@"; fi
}

if [ "${1:-}" = "--quitar" ]; then
  docker_ rm -f "$NOMBRE" >/dev/null 2>&1 || true
  if [ "${2:-}" = "--todo" ]; then
    rm -rf "${DATOS:?}"
    echo "$NOMBRE quitado, con sus datos"
  else
    echo "$NOMBRE quitado; los datos siguen en $DATOS (usa --quitar --todo para borrarlos)"
  fi
  exit 0
fi

if [ "${SIN_DOCKER:-0}" != "1" ] && ! command -v docker >/dev/null 2>&1; then
  echo "Falta docker. Instálalo con: sudo python3 herramientas/requisitos.py --docker" >&2
  exit 1
fi

mkdir -p "$DATOS"
# la imagen corre como el usuario 1000; si somos root le damos la carpeta
[ "$(id -u)" != "0" ] || chown 1000:1000 "$DATOS"
docker_ pull "$IMAGEN"
docker_ rm -f "$NOMBRE" >/dev/null 2>&1 || true
docker_ run -d --name "$NOMBRE" --restart unless-stopped \
  -p "$PUERTO:8000" \
  -v "$DATOS:/home/$USUARIO_IMAGEN/.local/share/spoolman" \
  -e SPOOLMAN_DB_TYPE=sqlite \
  "$IMAGEN"
echo "$NOMBRE corriendo en el puerto $PUERTO"
echo "Ábrelo en http://mi-pi.local:$PUERTO"
