#!/usr/bin/env bash
# Instala el módulo timelapse:
#   $RAIZ/opt/ayunka/timelapse/timelapse.py             el programa
#   $RAIZ/etc/ayunka/timelapse/timelapse.env            tu configuración; se crea desde config.example.env solo si no existe
#   $RAIZ/etc/systemd/system/k2-timelapse.service       el servicio
#   $RAIZ/srv/portada/timelapse/                        donde quedan las fotos y los videos
#   $RAIZ/etc/ayunka/tablero.d/timelapse.conf          el trozo de nginx de la portada, si el módulo tablero está instalado
# El servicio corre con el usuario k2timelapse. Los archivos quedan legibles por todos (UMask 0022): los lee el nginx
# de la portada y el vigilante. Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1. Con RAIZ no crea el usuario
# ni cambia dueños (SIN_DOCKER=1: no recarga la portada). Nunca pisa un timelapse.env que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/timelapse"
DEST="$RAIZ/opt/ayunka/timelapse"
UNIDAD="$RAIZ/etc/systemd/system"
BASE="$RAIZ/srv/portada/timelapse"

if [ -z "$RAIZ" ] && ! id k2timelapse >/dev/null 2>&1; then
  useradd --system --no-create-home --shell /usr/sbin/nologin k2timelapse
fi

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD" "$BASE"
install -m 644 "$AQUI/timelapse.py" "$DEST/"
install -m 644 "$AQUI/systemd/k2-timelapse.service" "$UNIDAD/k2-timelapse.service"
instalar_trozo_nginx timelapse "$AQUI"

install -d -m 755 "$CONF"
CREADA=0
if [ -e "$CONF/timelapse.env" ]; then
  echo "Ya existe $CONF/timelapse.env: no se toca."
else
  install -m 644 "$AQUI/config.example.env" "$CONF/timelapse.env"
  CREADA=1
  echo "Creado $CONF/timelapse.env con valores de ejemplo: pon la dirección de tu impresora en MOONRAKER."
fi
[ -z "$RAIZ" ] && chown k2timelapse:k2timelapse "$BASE"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable k2-timelapse.service
  # Con la dirección de ejemplo no hay impresora que mirar: se arranca al completarla.
  [ "$CREADA" = 1 ] || systemctl restart k2-timelapse.service
fi

if [ "$CREADA" = 1 ]; then
  echo "Siguiente paso: edita $CONF/timelapse.env y después corre: sudo systemctl start k2-timelapse"
fi
