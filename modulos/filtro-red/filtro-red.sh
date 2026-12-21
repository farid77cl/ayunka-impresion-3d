#!/usr/bin/env bash
# Cierra por la red local (la interfaz INTERFAZ) los puertos de PUERTOS_CERRADOS. Idempotente:
#   filtro-red.sh alta   pone las reglas (primero borra las suyas, así correrlo dos veces deja una sola copia)
#   filtro-red.sh baja   las quita
# La configuración está en /etc/ayunka/filtro-red/filtro-red.env (INTERFAZ y PUERTOS_CERRADOS). Lo que ya venga en el
# entorno (systemd carga el archivo con EnvironmentFile) manda sobre el archivo.
# Cada puerto de la lista se cierra, en tcp y en udp, en dos cadenas:
#   INPUT        el tráfico que llega a servicios de la propia Pi (los que escuchan en la red del equipo);
#   DOCKER-USER  el de los puertos que publica Docker, que no pasan por INPUT (solo si esa cadena existe).
# Una regla en la cadena que un puerto nunca cruza no hace nada. No toca la interfaz lo, Tailscale, el tráfico entre
# contenedores ni ningún puerto que no esté en la lista. Un puerto que no sea un número de 1 a 65535 es un error:
# mensaje y salida 2, antes de tocar ninguna regla.
# IPTABLES e IP6TABLES eligen los comandos (por defecto iptables e ip6tables); una familia sin comando se salta.
set -uo pipefail

ENV_ARCHIVO="${FILTRO_RED_ENV:-${RAIZ:-}/etc/ayunka/filtro-red/filtro-red.env}"
ACCION="${1:-alta}"

case "$ACCION" in
  alta | baja) ;;
  *) echo "uso: filtro-red.sh alta|baja" >&2; exit 2 ;;
esac

# Lee una variable del archivo sin ejecutarlo: solo líneas NOMBRE=valor.
leer() {
  [ -f "$ENV_ARCHIVO" ] || return 0
  sed -n "s/^$1=//p" "$ENV_ARCHIVO" | tail -n 1 | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/"
}
[ -n "${INTERFAZ:-}" ] || INTERFAZ="$(leer INTERFAZ)"
[ -n "${PUERTOS_CERRADOS:-}" ] || PUERTOS_CERRADOS="$(leer PUERTOS_CERRADOS)"
INTERFAZ="${INTERFAZ:-wlan0}"

if [ -z "$PUERTOS_CERRADOS" ]; then
  echo "filtro-red: PUERTOS_CERRADOS está vacío en $ENV_ARCHIVO" >&2
  exit 2
fi
PUERTOS=()
IFS=',' read -r -a PUERTOS <<< "$PUERTOS_CERRADOS"
for i in "${!PUERTOS[@]}"; do
  p="${PUERTOS[$i]//[[:space:]]/}"   # se admiten espacios: «1984, 8090»
  PUERTOS[$i]="$p"
  if ! [[ "$p" =~ ^[0-9]+$ ]] || [ "$p" -lt 1 ] || [ "$p" -gt 65535 ]; then
    echo "filtro-red: puerto no válido en PUERTOS_CERRADOS: '$p' (debe ser un número de 1 a 65535)" >&2
    exit 2
  fi
done

# Sin el comando de IPv4 no se puede aplicar nada: «alta» falla en vez de aparentar éxito. «baja» sin comando no tiene
# nada que quitar y sale 0. Un ip6tables ausente sí se salta.
if [ "$ACCION" = alta ] && ! command -v "${IPTABLES:-iptables}" > /dev/null; then
  echo "filtro-red: no se encontró ${IPTABLES:-iptables}; no se aplicó ninguna regla" >&2
  exit 1
fi

FALLOS=0
for ipt in "${IPTABLES:-iptables}" "${IP6TABLES:-ip6tables}"; do
  command -v "$ipt" > /dev/null || continue
  hay_docker=0
  "$ipt" -L DOCKER-USER -n > /dev/null 2>&1 && hay_docker=1
  for p in "${PUERTOS[@]}"; do
    for proto in tcp udp; do
      entrada=(-i "$INTERFAZ" -p "$proto" --dport "$p" -j DROP)
      docker=(-i "$INTERFAZ" -p "$proto" -m conntrack --ctorigdstport "$p" --ctdir ORIGINAL -j DROP)
      "$ipt" -D INPUT "${entrada[@]}" 2> /dev/null
      [ "$hay_docker" = 1 ] && "$ipt" -D DOCKER-USER "${docker[@]}" 2> /dev/null
      if [ "$ACCION" = alta ]; then
        if ! "$ipt" -I INPUT 1 "${entrada[@]}"; then
          echo "filtro-red: $ipt no pudo poner la regla en INPUT para $proto/$p" >&2
          FALLOS=$((FALLOS + 1))
        fi
        if [ "$hay_docker" = 1 ] && ! "$ipt" -I DOCKER-USER 1 "${docker[@]}"; then
          echo "filtro-red: $ipt no pudo poner la regla en DOCKER-USER para $proto/$p" >&2
          FALLOS=$((FALLOS + 1))
        fi
      fi
    done
  done
done
[ "$FALLOS" = 0 ] || exit 1
exit 0
