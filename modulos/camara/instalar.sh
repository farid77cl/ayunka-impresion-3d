#!/usr/bin/env bash
# Instala el módulo camara:
#   $RAIZ/opt/ayunka/camara/docker-compose.yml            go2rtc en un contenedor (red host, nombre fijo «go2rtc»)
#   $RAIZ/etc/ayunka/camara/go2rtc.yaml                   la fuente de la cámara; se crea desde go2rtc.example.yaml solo si no existe
#   $RAIZ/etc/ayunka/camara/camara.env                    K2_IP y FOTO del vigía; se crea desde config.example.env solo si no existe
#   $RAIZ/usr/local/bin/vigia_camara.sh                   el vigía, que corre cada 2 minutos con vigia-camara.timer
#   $RAIZ/etc/ayunka/tablero.d/camara.conf                el trozo de nginx de la portada, si el módulo tablero está instalado
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1 (no levanta el contenedor).
# Nunca pisa una configuración que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/camara"
DEST="$RAIZ/opt/ayunka/camara"
BIN="$RAIZ/usr/local/bin"
UNIDAD="$RAIZ/etc/systemd/system"

install -d -m 755 "$DEST" "$CONF" "$BIN" "$UNIDAD"
install -m 644 "$AQUI/docker-compose.yml" "$DEST/docker-compose.yml"
install -m 755 "$AQUI/vigia_camara.sh" "$BIN/vigia_camara.sh"
install -m 644 "$AQUI/systemd/vigia-camara.service" "$AQUI/systemd/vigia-camara.timer" "$UNIDAD/"
instalar_trozo_nginx camara "$AQUI"

CREADA=0
if [ -e "$CONF/go2rtc.yaml" ]; then
  echo "Ya existe $CONF/go2rtc.yaml: no se toca."
else
  install -m 644 "$AQUI/go2rtc.example.yaml" "$CONF/go2rtc.yaml"
  CREADA=1
  echo "Creado $CONF/go2rtc.yaml con la dirección de ejemplo: pon la de tu impresora (o una fuente rtsp://)."
fi
if [ -e "$CONF/camara.env" ]; then
  echo "Ya existe $CONF/camara.env: no se toca."
else
  install -m 644 "$AQUI/config.example.env" "$CONF/camara.env"
  echo "Creado $CONF/camara.env con K2_IP de ejemplo."
fi

if [ "${SIN_DOCKER:-}" != "1" ] && [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  VIEJO="$(docker ps -a --filter 'name=^go2rtc-go2rtc-1$' --format '{{.Names}}' 2>/dev/null || true)"
  if [ -n "$VIEJO" ]; then
    echo "Hay un contenedor de una instalación anterior (go2rtc-go2rtc-1) que usa los mismos puertos." >&2
    echo "Quítalo una sola vez y vuelve a correr este instalador:  docker rm -f go2rtc-go2rtc-1" >&2
    echo "No se levantó el go2rtc nuevo." >&2
    exit 0
  fi
fi
if [ "${SIN_DOCKER:-}" != "1" ] && [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  docker compose -f "$DEST/docker-compose.yml" up -d
fi
if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable --now vigia-camara.timer
fi

echo "Siguiente paso: abre http://localhost:1984/ en la Pi y revisa que la cámara muestre imagen."
[ "$CREADA" = 0 ] || echo "Antes, edita $CONF/go2rtc.yaml con la dirección de tu impresora."
