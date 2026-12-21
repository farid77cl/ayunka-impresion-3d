#!/usr/bin/env bash
# Ollama (modelos de lenguaje locales) en Docker, en esta máquina.
#
#   bash instalar.sh            instala (o actualiza a la etiqueta fijada) y deja el contenedor corriendo
#   bash instalar.sh --quitar   borra el contenedor; los datos se quedan
#   bash instalar.sh --quitar --todo   borra también los datos
#
# Imagen ollama/ollama, etiqueta fija (nunca latest).
# Etiqueta 0.40.25 tomada de la lista de etiquetas de Docker Hub ollama/ollama (la más reciente sin sufijo ni rc) el 20/12/2026.
# Variables: OLLAMA_PUERTO (por defecto 11434), OLLAMA_DATOS (por defecto $RAIZ/var/lib/ollama)
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_DOCKER=1 (imprime los comandos de docker y no los corre).
# Se puede repetir: vuelve a crear el contenedor con lo mismo y no toca los datos.
set -euo pipefail

RAIZ="${RAIZ:-}"
NOMBRE="ollama"
IMAGEN="ollama/ollama:0.40.25"
PUERTO="${OLLAMA_PUERTO:-11434}"
DATOS="${OLLAMA_DATOS:-$RAIZ/var/lib/ollama}"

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
docker_ pull "$IMAGEN"
docker_ rm -f "$NOMBRE" >/dev/null 2>&1 || true
docker_ run -d --name "$NOMBRE" --restart unless-stopped \
  -p "127.0.0.1:$PUERTO:11434" \
  -v "$DATOS:/root/.ollama" \
  "$IMAGEN"
echo "$NOMBRE corriendo en el puerto $PUERTO (solo en esta máquina: 127.0.0.1)"
echo "Baja un modelo con: docker exec ollama ollama pull <modelo>"
