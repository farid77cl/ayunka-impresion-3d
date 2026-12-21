#!/usr/bin/env bash
# Instalador de módulos. Sirve en una Debian 13 recién instalada.
#
#   bash instalar.sh                  menú de módulos
#   bash instalar.sh <módulo>…        instala esos módulos y lo que obligatoriamente necesitan
#   bash instalar.sh --plan <módulo>… imprime cada comando sin cambiar nada (la instalación a mano)
#   bash instalar.sh --si <módulo>…   no pregunta
#
# Si falta python3 lo instala con apt y entrega el resto a herramientas/requisitos.py.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
cd "$AQUI"
if ! command -v python3 >/dev/null 2>&1; then
  SUDO=""
  [ "$(id -u)" = "0" ] || SUDO="sudo "
  CMD="${SUDO}apt-get update && ${SUDO}apt-get install -y --no-install-recommends python3"
  for a in "$@"; do
    if [ "$a" = "--plan" ]; then
      echo "# falta python3; primero se instala:"
      echo "$CMD"
      exit 0
    fi
  done
  if [ -n "$SUDO" ] && ! command -v sudo >/dev/null 2>&1; then
    echo "Esto necesita permisos de administrador y no encuentro \`sudo\` (una Debian instalada con clave de root no lo trae)." >&2
    echo "  a) entra como root con \`su -\` y repite el comando desde ahí, o" >&2
    echo "  b) instala sudo: \`su -c 'apt-get install -y sudo'\`, agrega tu usuario con \`su -c 'usermod -aG sudo <tu-usuario>'\`," >&2
    echo "     cierra la sesión, vuelve a entrar y repite el comando." >&2
    exit 1
  fi
  echo "Falta python3; lo instalo con apt."
  bash -c "$CMD"
fi
exec python3 herramientas/requisitos.py --instalar "$@"
