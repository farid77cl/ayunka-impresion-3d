#!/usr/bin/env bash
# Instala el módulo vigilante:
#   $RAIZ/opt/ayunka/vigilante/                      vigilante.py y el paquete k2asist (lo comparte el asistente)
#   $RAIZ/etc/ayunka/vigilante/printers.json         tu configuración; se crea solo si no existe
#   $RAIZ/etc/systemd/system/k2-vigilante.service    el servicio
# Si venías de una instalación anterior, el printers.json de /etc/k2-asistente se copia a la ruta nueva (una sola vez).
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1. Con RAIZ no crea el usuario ni cambia dueños.
# Nunca pisa un printers.json que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/vigilante"
DEST="$RAIZ/opt/ayunka/vigilante"
UNIDAD="$RAIZ/etc/systemd/system"
VIEJA="$RAIZ/etc/k2-asistente/printers.json"
ESTADO="$RAIZ/var/lib/k2-vigilante"

if [ -z "$RAIZ" ] && ! id k2asist >/dev/null 2>&1; then
  useradd --system --no-create-home --shell /usr/sbin/nologin k2asist
fi

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
cp -r "$AQUI/k2asist" "$DEST/k2asist"
find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
install -m 644 "$AQUI/vigilante.py" "$DEST/"
chmod -R a+rX "$DEST"

install -d -m 750 "$CONF"
CREADA=0
if [ -e "$CONF/printers.json" ]; then
  echo "Ya existe $CONF/printers.json: no se toca."
elif [ -e "$VIEJA" ]; then
  install -m 640 "$VIEJA" "$CONF/printers.json"
  echo "Copiado $VIEJA a $CONF/printers.json (la instalación anterior sigue ahí, sin usarse)."
else
  install -m 640 "$AQUI/printers.example.json" "$CONF/printers.json"
  CREADA=1
  echo "Creado $CONF/printers.json con valores de ejemplo: completa la dirección de tu impresora."
fi
install -m 644 "$AQUI/systemd/k2-vigilante.service" "$UNIDAD/k2-vigilante.service"

if [ -z "$RAIZ" ]; then
  chown -R k2asist:k2asist "$CONF"
  # El estado venía de un servicio con usuario dinámico: queda de k2asist para que el historial se conserve.
  if [ -d "$ESTADO" ] && [ "$(stat -c %U "$ESTADO")" != "k2asist" ]; then
    [ "${SIN_SYSTEMCTL:-}" = "1" ] || systemctl stop k2-vigilante.service 2>/dev/null || true
    chown -R k2asist:k2asist "$ESTADO"
  fi
fi

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable k2-vigilante.service
  # Con la configuración de ejemplo no hay impresora que vigilar: se arranca al completarla.
  [ "$CREADA" = 1 ] || systemctl restart k2-vigilante.service
fi

if [ "$CREADA" = 1 ]; then
  echo "Siguiente paso: edita $CONF/printers.json y después corre: sudo systemctl start k2-vigilante"
fi
