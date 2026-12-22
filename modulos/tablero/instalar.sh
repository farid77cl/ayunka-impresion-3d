#!/usr/bin/env bash
# Instala el módulo tablero:
#   $RAIZ/srv/portada/                           la página del tablero, las tiendas y las fuentes
#   $RAIZ/opt/ayunka/tablero/nginx/default.conf  la configuración base de nginx (el contenedor monta esa carpeta)
#   $RAIZ/etc/ayunka/tablero/tablero.env         tu configuración; se crea desde config.example.env solo si no existe
#   $RAIZ/etc/ayunka/tablero.d/                  los trozos de nginx de cada módulo, más los dos que genera este instalador
#                                                (k2.conf y spoolman.conf, a partir de tablero.env; con un valor vacío, ese trozo no se genera)
#   el contenedor Docker `portada` (nginx fijado por etiqueta), en el puerto 80
# Los módulos asistente, camara, timelapse y studio que ya estén instalados dejan aquí su trozo; los que se instalen
# después lo dejan solos. La portada muestra el enlace de avisos de tu tópico y reenvía el control de la impresora: déjala
# solo en tu red local o en tu tailnet, nunca publicada en internet.
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1 (no toca el contenedor).
# Nunca pisa un tablero.env que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
IMAGEN="nginx:1.28.1-alpine"
PORTADA="$RAIZ/srv/portada"
DEST="$RAIZ/opt/ayunka/tablero"
CONF="$RAIZ/etc/ayunka/tablero"
TROZOS="$RAIZ/etc/ayunka/tablero.d"

install -d -m 755 "$PORTADA/fuentes" "$PORTADA/tiendas" "$DEST/nginx" "$CONF" "$TROZOS/servidores"
install -m 644 "$AQUI/index.html" "$AQUI/favicon.svg" "$AQUI/favicon-32.png" "$AQUI/apple-touch-icon.png" "$PORTADA/"
install -m 644 "$AQUI"/fuentes/*.woff2 "$AQUI/fuentes/OFL.txt" "$PORTADA/fuentes/"
install -m 644 "$AQUI/tiendas/index.html" "$AQUI/tiendas/vigilar.js" "$PORTADA/tiendas/"
install -m 644 "$AQUI/nginx/base.conf" "$DEST/nginx/default.conf"

if [ -e "$CONF/tablero.env" ]; then
  echo "Ya existe $CONF/tablero.env: no se toca."
else
  install -m 644 "$AQUI/config.example.env" "$CONF/tablero.env"
  echo "Creado $CONF/tablero.env sin direcciones: pon la de Moonraker (y la de Spoolman) si quieres esas rutas."
fi

# valor de una variable de tablero.env (la última que aparezca); solo direcciones http(s) sin espacios ni caracteres de nginx
valor() {
  local v
  v="$(sed -n "s/^$1=//p" "$CONF/tablero.env" | tail -n 1)"
  v="${v%/}"
  [ -n "$v" ] || return 0   # vacío: esa ruta no se genera
  if ! printf '%s' "$v" | grep -Eq '^https?://[A-Za-z0-9._:-]+(/[A-Za-z0-9._~/-]*)?$'; then
    echo "$CONF/tablero.env: $1 tiene que ser una dirección http:// o https:// sin espacios (ahora dice «$v»)." >&2
    exit 1
  fi
  printf '%s' "$v"
}
K2="$(valor K2_MOONRAKER)"
SPOOL="$(valor SPOOLMAN_URL)"
# un valor vacío significa «sin esa ruta»: no se genera su trozo y el de una corrida anterior se quita
if [ -n "$K2" ]; then
  sed "s|@K2_MOONRAKER@|$K2|" "$AQUI/nginx/k2.conf.plantilla" > "$TROZOS/k2.conf"
  chmod 644 "$TROZOS/k2.conf"
else
  rm -f "$TROZOS/k2.conf"
fi
if [ -n "$SPOOL" ]; then
  sed "s|@SPOOLMAN_URL@|$SPOOL|" "$AQUI/nginx/spoolman.conf.plantilla" > "$TROZOS/spoolman.conf"
  chmod 644 "$TROZOS/spoolman.conf"
else
  rm -f "$TROZOS/spoolman.conf"
fi
recoger_trozos_nginx "$(dirname "$AQUI")"

if [ "${SIN_DOCKER:-}" != "1" ]; then
  # un contenedor de una instalación anterior (sin la carpeta de trozos montada) se rehace una sola vez
  ACTUAL="$(docker inspect portada --format '{{.Config.Image}} {{range .Mounts}}{{.Destination}} {{end}}' 2>/dev/null || true)"
  if [ -n "$ACTUAL" ] && [ "${ACTUAL%% *}" = "$IMAGEN" ] && [[ "$ACTUAL" == *"/etc/nginx/ayunka.d"* ]]; then
    docker exec portada nginx -t
    docker exec portada nginx -s reload
  else
    docker rm -f portada >/dev/null 2>&1 || true
    docker run -d --name portada --restart unless-stopped -p 80:80 \
      --add-host=host.docker.internal:host-gateway \
      -v "$PORTADA:/usr/share/nginx/html:ro" \
      -v "$DEST/nginx:/etc/nginx/conf.d:ro" \
      -v "$TROZOS:/etc/nginx/ayunka.d:ro" \
      "$IMAGEN" >/dev/null
  fi
fi

echo "Siguiente paso: abre http://localhost/ en la Pi."
[ -n "$K2" ] || echo "Sin K2_MOONRAKER no hay control del taller (/api/k2/): ponlo en $CONF/tablero.env y vuelve a correr este instalador."
