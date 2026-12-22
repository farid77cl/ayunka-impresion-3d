#!/usr/bin/env bash
# Manda «Prueba de avisos» al tópico de ntfy configurado y sale con 0 solo si el servidor responde 200.
# Lee NTFY_SERVIDOR y NTFY_TOPICO de /etc/ayunka/avisos/avisos.env (con RAIZ como prefijo).
# AVISOS_ENV=/otra/ruta cambia el archivo que se lee (lo usan los tests).
# El tópico es una contraseña: nunca se imprime completo.
set -uo pipefail

ENV="${AVISOS_ENV:-${RAIZ:-}/etc/ayunka/avisos/avisos.env}"

if [ ! -f "$ENV" ]; then
  echo "No encuentro la configuración de avisos: $ENV" >&2
  echo "Instálala con: sudo bash modulos/avisos/instalar.sh  (o bash instalar.sh avisos desde la raíz del repo)." >&2
  exit 2
fi

if [ ! -r "$ENV" ]; then
  echo "No puedo leer $ENV: lo guarda el administrador (modo 600). Córrelo con sudo: sudo ayunka-probar-aviso" >&2
  exit 2
fi

# Se leen solo las dos variables, línea a línea; el archivo no se ejecuta.
leer() { grep -E "^$1=" "$ENV" | tail -n 1 | cut -d= -f2- | sed -e 's/^["'\'']//' -e 's/["'\'']$//' -e 's/[[:space:]]*$//'; }
SERVIDOR="$(leer NTFY_SERVIDOR)"
TOPICO="$(leer NTFY_TOPICO)"

FALTAN=""
[ -n "$SERVIDOR" ] || FALTAN="$FALTAN NTFY_SERVIDOR"
[ -n "$TOPICO" ] || FALTAN="$FALTAN NTFY_TOPICO"
if [ -n "$FALTAN" ]; then
  echo "Faltan variables en $ENV:$FALTAN" >&2
  echo "Ábrelo y completa cada una (ejemplo: NTFY_SERVIDOR=https://ntfy.sh y NTFY_TOPICO=un-texto-largo-al-azar)." >&2
  exit 2
fi

if [ "$TOPICO" = "tu-topico-secreto" ]; then
  echo "El tópico sigue siendo el de ejemplo. Invéntate uno largo y al azar y ponlo en NTFY_TOPICO de $ENV:" >&2
  echo "  tr -dc 'a-z0-9' </dev/urandom | head -c 24; echo" >&2
  exit 2
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "Falta curl. Instálalo con: sudo apt-get install -y curl" >&2
  exit 3
fi

PISTA="${TOPICO:0:3}…"
# La URL lleva el tópico: entra por stdin (-K -) para que no se vea con ps. Se escapan \ y " del formato de curl.
URL="${SERVIDOR%/}/$TOPICO"
URL="${URL//\\/\\\\}"
URL="${URL//\"/\\\"}"
CODIGO="$(printf 'url = "%s"\n' "$URL" | curl -sS --max-time 15 -o /dev/null -w '%{http_code}' -d 'Prueba de avisos' -K - 2>/dev/null)"
CODIGO="${CODIGO:-000}"

if [ "$CODIGO" = "200" ]; then
  echo "Aviso enviado a $SERVIDOR (tópico $PISTA). Revisa el celular: debe decir «Prueba de avisos»."
  exit 0
fi
if [ "$CODIGO" = "000" ]; then
  echo "No pude conectar con $SERVIDOR. Revisa la dirección y que el servidor esté encendido." >&2
else
  echo "El servidor $SERVIDOR respondió HTTP $CODIGO (se esperaba 200). Revisa la dirección y el tópico (empieza con $PISTA)." >&2
fi
exit 1
