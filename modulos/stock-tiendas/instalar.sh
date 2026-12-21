#!/usr/bin/env bash
# Instala el módulo stock-tiendas:
#   $RAIZ/opt/ayunka/stock-tiendas/stock_tiendas.py        el programa
#   $RAIZ/etc/ayunka/stock-tiendas/vigilar.json            lo que quieres vigilar; se crea desde vigilar.example.json solo si no existe
#   $RAIZ/etc/systemd/system/stock-tiendas.{service,timer} la unidad y su temporizador (cada día a las 09:00)
#   $RAIZ/etc/ayunka/tablero.d/tiendas.conf                el trozo de nginx de la portada, si el módulo tablero está instalado
# El servicio corre con un usuario temporal de systemd (DynamicUser) y guarda su historial en /var/lib/stock-tiendas.
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1 (no recarga la portada).
# Nunca pisa un vigilar.json que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/stock-tiendas"
DEST="$RAIZ/opt/ayunka/stock-tiendas"
UNIDAD="$RAIZ/etc/systemd/system"

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
install -m 644 "$AQUI/stock_tiendas.py" "$DEST/"
install -m 644 "$AQUI/systemd/stock-tiendas.service" "$AQUI/systemd/stock-tiendas.timer" "$UNIDAD/"
instalar_trozo_nginx tiendas "$AQUI"

install -d -m 755 "$CONF"
if [ -e "$CONF/vigilar.json" ]; then
  echo "Ya existe $CONF/vigilar.json: no se toca."
else
  install -m 644 "$AQUI/vigilar.example.json" "$CONF/vigilar.json"
  echo "Creado $CONF/vigilar.json con una regla de ejemplo: cámbiala por lo que quieres vigilar."
fi

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable --now stock-tiendas.timer
fi
echo "Listo: stock-tiendas corre cada día a las 09:00. Para probar ahora: sudo systemctl start stock-tiendas"
