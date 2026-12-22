#!/usr/bin/env bash
# Instala el módulo stock-tiendas:
#   $RAIZ/opt/ayunka/stock-tiendas/stock_tiendas.py        el programa
#   $RAIZ/opt/ayunka/stock-tiendas/vigilar_api.py          el servicio de los botones Vigilar de /tiendas/ (puerto 8093)
#   $RAIZ/etc/systemd/system/stock-tiendas-vigilar.service su unidad; corre con el usuario del sistema ayunka-tiendas (se crea aquí)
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

if [ -z "$RAIZ" ] && ! id ayunka-tiendas >/dev/null 2>&1; then
  useradd --system --no-create-home --shell /usr/sbin/nologin ayunka-tiendas
fi

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
install -m 644 "$AQUI/stock_tiendas.py" "$AQUI/vigilar_api.py" "$DEST/"
install -m 644 "$AQUI/systemd/stock-tiendas.service" "$AQUI/systemd/stock-tiendas.timer" \
  "$AQUI/systemd/stock-tiendas-vigilar.service" "$UNIDAD/"
instalar_trozo_nginx tiendas "$AQUI"

install -d -m 755 "$CONF"
if [ -e "$CONF/vigilar.json" ]; then
  echo "Ya existe $CONF/vigilar.json: no se toca."
else
  install -m 644 "$AQUI/vigilar.example.json" "$CONF/vigilar.json"
  echo "Creado $CONF/vigilar.json vacío: agrega lo que quieres vigilar con el botón «Vigilar» de la página de tiendas."
fi
# El servicio de los botones corre como ayunka-tiendas y guarda ahí la lista; el archivo sigue legible para todos
# porque stock-tiendas.service (usuario temporal) lo lee. Con RAIZ (pruebas) no se cambian dueños.
if [ -z "$RAIZ" ]; then
  chown ayunka-tiendas: "$CONF" "$CONF/vigilar.json"
fi

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable --now stock-tiendas.timer
  systemctl enable stock-tiendas-vigilar.service
  systemctl restart stock-tiendas-vigilar.service
fi
echo "Listo: stock-tiendas corre cada día a las 09:00. Para probar ahora: sudo systemctl start stock-tiendas"
echo "Los botones Vigilar de /tiendas/ usan el puerto 8093 de esta Pi (servicio stock-tiendas-vigilar). Si algo falla: sudo systemctl status stock-tiendas-vigilar"
