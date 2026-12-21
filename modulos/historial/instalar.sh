#!/usr/bin/env bash
# Instala el módulo historial:
#   $RAIZ/opt/ayunka/historial/enviar_historial.sh        el programa
#   $RAIZ/etc/ayunka/historial/historial.env              tu configuración; se crea desde config.example.env solo si no existe
#   $RAIZ/etc/systemd/system/historial-k2.{service,timer} la unidad y su temporizador (cada hora)
# El servicio corre con un usuario temporal de systemd (DynamicUser): no guarda nada. Respeta RAIZ (prefijo, por defecto
# vacío) y SIN_SYSTEMCTL=1. Nunca pisa un historial.env que ya exista; sirve para reinstalar. El timer se activa solo
# cuando WEBHOOK ya no es la dirección de ejemplo.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/historial"
DEST="$RAIZ/opt/ayunka/historial"
UNIDAD="$RAIZ/etc/systemd/system"

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
install -m 755 "$AQUI/enviar_historial.sh" "$DEST/"
install -m 644 "$AQUI/systemd/historial-k2.service" "$AQUI/systemd/historial-k2.timer" "$UNIDAD/"

install -d -m 755 "$CONF"
if [ -e "$CONF/historial.env" ]; then
  echo "Ya existe $CONF/historial.env: no se toca."
else
  install -m 600 "$AQUI/config.example.env" "$CONF/historial.env"
  echo "Creado $CONF/historial.env con valores de ejemplo: pon K2 y WEBHOOK."
fi

# Con la dirección de ejemplo no hay adónde enviar: el timer se activa al completarla.
LISTO=0
if ! grep -q '^WEBHOOK=.*tu-n8n\.ejemplo' "$CONF/historial.env" && grep -q '^WEBHOOK=.\+' "$CONF/historial.env"; then
  LISTO=1
fi

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  if [ "$LISTO" = 1 ]; then
    systemctl enable --now historial-k2.timer
  fi
fi

if [ "$LISTO" = 0 ]; then
  echo "Siguiente paso: edita $CONF/historial.env y después corre: sudo systemctl enable --now historial-k2.timer"
fi
