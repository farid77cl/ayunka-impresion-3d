#!/usr/bin/env bash
# Instala el módulo puente-impresora:
#   $RAIZ/opt/ayunka/puente-impresora/                      el puente y sus dependencias de Node
#   $RAIZ/etc/ayunka/puente-impresora/config.json           se crea desde config.example.json solo si no existe
#   $RAIZ/etc/systemd/system/k2-puente.service              el servicio
# Respeta RAIZ (prefijo, por defecto vacío) y SIN_SYSTEMCTL=1 (no llama a systemctl).
# Nunca pisa un config.json que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/puente-impresora"
DEST="$RAIZ/opt/ayunka/puente-impresora"
UNIDAD="$RAIZ/etc/systemd/system"

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
install -d -m 700 "$CONF"
install -m 644 "$AQUI/k2-puente.js" "$AQUI/package.json" "$AQUI/package-lock.json" "$DEST/"
if [ -d "$AQUI/node_modules" ]; then
  cp -a "$AQUI/node_modules" "$DEST/node_modules"
elif command -v npm >/dev/null 2>&1; then
  (cd "$DEST" && npm ci --omit=dev)
else
  echo "Falta Node con npm: corre 'bash instalar.sh puente-impresora' desde la raíz del repo, que lo instala." >&2
  exit 1
fi

CREADA=0
if [ -e "$CONF/config.json" ]; then
  echo "Ya existe $CONF/config.json: no se toca."
else
  install -m 600 "$AQUI/config.example.json" "$CONF/config.json"
  CREADA=1
  echo "Creado $CONF/config.json con valores de ejemplo: completa la IP de la impresora y la cuenta del taller."
fi
install -m 644 "$AQUI/systemd/k2-puente.service" "$UNIDAD/k2-puente.service"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable k2-puente.service
  # Con la configuración recién creada el servicio no tiene con qué entrar: se arranca al completarla.
  [ "$CREADA" = 1 ] || systemctl restart k2-puente.service
fi

if [ "$CREADA" = 1 ]; then
  echo "Siguiente paso: edita $CONF/config.json y después corre: sudo systemctl restart k2-puente"
fi
