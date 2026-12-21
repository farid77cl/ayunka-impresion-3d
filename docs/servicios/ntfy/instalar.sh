#!/usr/bin/env bash
# ntfy (servidor propio de avisos al celular) en Docker, en esta máquina.
#
#   bash instalar.sh            instala (o actualiza a la etiqueta fijada) y deja el contenedor corriendo
#   bash instalar.sh --quitar   borra el contenedor; los datos se quedan
#   bash instalar.sh --quitar --todo   borra también los datos
#
# Imagen binwiederhier/ntfy, etiqueta fija (nunca latest).
# Etiqueta v2.38.4 tomada de la lista de etiquetas de Docker Hub binwiederhier/ntfy (la imagen oficial del proyecto) el 20/12/2026.
# Variables: NTFY_PUERTO (por defecto 2586), NTFY_CACHE (por defecto $RAIZ/var/cache/ntfy), NTFY_CONFIG (por defecto $RAIZ/etc/ayunka/ntfy), NTFY_URL (dirección pública; por defecto http://mi-pi.local:<puerto>)
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_DOCKER=1 (imprime los comandos de docker y no los corre).
# Se puede repetir: vuelve a crear el contenedor con lo mismo y no toca los datos.
set -euo pipefail

RAIZ="${RAIZ:-}"
NOMBRE="ntfy"
IMAGEN="binwiederhier/ntfy:v2.38.4"
PUERTO="${NTFY_PUERTO:-2586}"
CACHE="${NTFY_CACHE:-$RAIZ/var/cache/ntfy}"
CONFIG="${NTFY_CONFIG:-$RAIZ/etc/ayunka/ntfy}"
URL="${NTFY_URL:-http://mi-pi.local:$PUERTO}"

docker_() {
  if [ "${SIN_DOCKER:-0}" = "1" ]; then echo "(SIN_DOCKER=1) docker $*"; else docker "$@"; fi
}

if [ "${1:-}" = "--quitar" ]; then
  docker_ rm -f "$NOMBRE" >/dev/null 2>&1 || true
  if [ "${2:-}" = "--todo" ]; then
    rm -rf "${CACHE:?}" "${CONFIG:?}"
    echo "$NOMBRE quitado, con sus datos"
  else
    echo "$NOMBRE quitado; los datos siguen en $CACHE y $CONFIG (usa --quitar --todo para borrarlos)"
  fi
  exit 0
fi

if [ "${SIN_DOCKER:-0}" != "1" ] && ! command -v docker >/dev/null 2>&1; then
  echo "Falta docker. Instálalo con: sudo python3 herramientas/requisitos.py --docker" >&2
  exit 1
fi

mkdir -p "$CACHE" "$CONFIG"
docker_ pull "$IMAGEN"
docker_ rm -f "$NOMBRE" >/dev/null 2>&1 || true
docker_ run -d --name "$NOMBRE" --restart unless-stopped \
  -p "$PUERTO:80" \
  -v "$CACHE:/var/cache/ntfy" \
  -v "$CONFIG:/etc/ntfy" \
  -e NTFY_BASE_URL="$URL" \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  "$IMAGEN" serve
echo "$NOMBRE corriendo en el puerto $PUERTO"
echo "Pruébalo: curl -d 'hola' $URL/tu-topico-secreto"
