#!/usr/bin/env bash
# Vigía de la cámara: si go2rtc no entrega una foto en dos intentos, reinicia su contenedor.
# go2rtc puede quedar conectado a la impresora sin recibir imágenes: los pedidos se quedan esperando.
# Solo toca el contenedor de la Pi; la impresora no se toca. Lo corre vigia-camara.timer cada 2 minutos.
# Lee /etc/ayunka/camara/camara.env (K2_IP y FOTO); otro archivo con CAMARA_ENV. ESPERA = segundos entre intentos.
set -u
ARCHIVO="${CAMARA_ENV:-/etc/ayunka/camara/camara.env}"
ESPERA="${ESPERA:-5}"

leer() { # clave -> valor del archivo, sin comillas
  [ -r "$ARCHIVO" ] || return 0
  grep -E "^$1=" "$ARCHIVO" | tail -1 | cut -d= -f2- | tr -d "\"'"
}
K2_IP="${K2_IP:-$(leer K2_IP)}"
K2_IP="${K2_IP:-192.0.2.10}"
URL="${FOTO:-$(leer FOTO)}"
URL="${URL:-http://localhost:1984/api/frame.jpeg?src=k2}"

for intento in 1 2; do
  tam=$(curl -s -m 15 -o /dev/null -w "%{size_download}" "$URL" || echo 0)
  [ "${tam:-0}" -gt 5000 ] && exit 0
  sleep "$ESPERA"
done
# la impresora apagada tampoco entrega fotos: entonces no hay nada que arreglar
curl -s -m 5 -o /dev/null "http://$K2_IP:8000/" || exit 0
echo "cámara sin fotos: reinicio go2rtc"
docker restart go2rtc >/dev/null
