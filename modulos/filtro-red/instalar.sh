#!/usr/bin/env bash
# Instala el módulo filtro-red:
#   $RAIZ/usr/local/sbin/filtro-red.sh                       el programa
#   $RAIZ/etc/ayunka/filtro-red/filtro-red.env               tu configuración; se crea desde config.example.env solo si no existe
#   $RAIZ/etc/systemd/system/pi-filtro-lan.service           la unidad (conserva el nombre de siempre)
# Reemplaza al script viejo /usr/local/sbin/pi-filtro-lan.sh si existe. Respeta RAIZ (prefijo, por defecto vacío) y
# SIN_SYSTEMCTL=1, que no toca ningún cortafuegos. Nunca pisa un filtro-red.env que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/filtro-red"
SBIN="$RAIZ/usr/local/sbin"
UNIDAD="$RAIZ/etc/systemd/system"

# La instalación vieja puso reglas con otra forma (multiport, --dport 8555 y la de 7912 en DOCKER-USER) que el «baja»
# nuevo no reconoce: se quitan con el script viejo, que sí las conoce, antes de borrarlo. Si no, quedarían puestas hasta
# el próximo reinicio aunque el puerto saliera de la lista.
if [ "${SIN_SYSTEMCTL:-}" != "1" ] && [ -e "$SBIN/pi-filtro-lan.sh" ]; then
  "$SBIN/pi-filtro-lan.sh" baja || true
fi

install -d -m 755 "$SBIN" "$UNIDAD" "$CONF"
install -m 755 "$AQUI/filtro-red.sh" "$SBIN/filtro-red.sh"
install -m 644 "$AQUI/systemd/pi-filtro-lan.service" "$UNIDAD/pi-filtro-lan.service"

if [ -e "$CONF/filtro-red.env" ]; then
  echo "Ya existe $CONF/filtro-red.env: no se toca."
else
  install -m 644 "$AQUI/config.example.env" "$CONF/filtro-red.env"
  echo "Creado $CONF/filtro-red.env con valores de ejemplo: revisa INTERFAZ y PUERTOS_CERRADOS."
fi

# La unidad nueva ya está en su sitio: ahora sí se quita el script de la instalación vieja.
rm -f "$SBIN/pi-filtro-lan.sh"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable pi-filtro-lan.service
  systemctl restart pi-filtro-lan.service
fi
