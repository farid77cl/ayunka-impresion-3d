#!/usr/bin/env bash
# Trozos de nginx de la portada. No se ejecuta sola: los instalar.sh y desinstalar.sh la cargan con `source`.
#
# Un módulo que se muestra en el tablero trae nginx/<modulo>.conf (sus `location`). El tablero guarda los trozos en
# $RAIZ/etc/ayunka/tablero.d/ (el contenedor `portada` lo ve como /etc/nginx/ayunka.d/). Sin tablero instalado esa
# carpeta no existe y no se hace nada. Respeta RAIZ (prefijo, por defecto vacío) y SIN_DOCKER=1 (no recarga nginx).

# recargar_portada: nginx lee otra vez sus archivos; si el contenedor no corre, no pasa nada. Antes comprueba la
# configuración con `nginx -t`: si no pasa, no recarga y falla en voz alta (un trozo roto dejaría la portada sin
# arrancar en el próximo reinicio).
recargar_portada() {
  [ "${SIN_DOCKER:-}" = "1" ] && return 0
  local salida
  if ! salida="$(docker exec portada nginx -t 2>&1)"; then
    case "$salida" in
      *"No such container"*|*"is not running"*) return 0 ;;   # no hay portada: nada que recargar
    esac
    echo "ERROR: nginx -t no acepta la configuración de la portada; no la recargo." >&2
    echo "$salida" >&2
    return 1
  fi
  docker exec portada nginx -s reload >/dev/null 2>&1 || true
}

# instalar_trozo_nginx <modulo> <carpeta-del-modulo>
instalar_trozo_nginx() {
  local modulo="$1" dir="$2" destino="${RAIZ:-}/etc/ayunka/tablero.d"
  [ -f "$dir/nginx/$modulo.conf" ] && [ -d "$destino" ] || return 0
  install -m 644 "$dir/nginx/$modulo.conf" "$destino/$modulo.conf"
  recargar_portada
}

# quitar_trozo_nginx <modulo>
quitar_trozo_nginx() {
  local destino="${RAIZ:-}/etc/ayunka/tablero.d"
  [ -f "$destino/$1.conf" ] || return 0
  rm -f "$destino/$1.conf"
  recargar_portada
}

# recoger_trozos_nginx <carpeta-modulos>: el tablero se instaló después que otros módulos; copia cada trozo de los
# módulos que ya están instalados (su carpeta en /opt/ayunka, o en /srv/portada si es de navegador). El trozo se llama
# como el módulo (nginx/<modulo>.conf) o como la página que sirve (stock-tiendas trae nginx/tiendas.conf).
recoger_trozos_nginx() {
  local origen="$1" f m
  for f in "$origen"/*/nginx/*.conf; do
    [ -f "$f" ] || continue
    m="$(basename "$(dirname "$(dirname "$f")")")"
    [ "$m" = tablero ] && continue   # los archivos del tablero (base.conf, plantillas) no son trozos
    if [ -d "${RAIZ:-}/opt/ayunka/$m" ] || [ -d "${RAIZ:-}/srv/portada/$m" ]; then
      instalar_trozo_nginx "$(basename "$f" .conf)" "$origen/$m"
    fi
  done
}
