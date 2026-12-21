#!/usr/bin/env bash
# Instala el módulo avisos: la configuración de ntfy compartida y el comando de prueba.
#   $RAIZ/etc/ayunka/avisos/avisos.env           se crea desde config.example.env solo si no existe
#   $RAIZ/usr/local/bin/ayunka-probar-aviso      manda «Prueba de avisos» al celular
# Respeta RAIZ (prefijo, por defecto vacío). Nunca pisa un avisos.env que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/avisos"
BIN="$RAIZ/usr/local/bin"

install -d -m 755 "$CONF" "$BIN"
if [ -e "$CONF/avisos.env" ]; then
  echo "Ya existe $CONF/avisos.env: no se toca."
else
  install -m 600 "$AQUI/config.example.env" "$CONF/avisos.env"
  echo "Creado $CONF/avisos.env con el tópico de ejemplo: cámbialo antes de probar."
fi
install -m 755 "$AQUI/probar-aviso.sh" "$BIN/ayunka-probar-aviso"

echo "Siguiente paso: edita $CONF/avisos.env y corre ayunka-probar-aviso."
echo "Cada vez que lo cambies, reinicia lo que tengas instalado: sudo systemctl restart k2-vigilante (y k2-asistente)."
