#!/usr/bin/env bash
# Manda el historial completo de la impresora (Moonraker) a un webhook, normalmente un flujo de n8n que lo agrega por
# archivo y lo guarda para Studio. Lo corre el timer historial-k2.timer cada hora.
# Configuración: K2 (dirección de Moonraker) y WEBHOOK (dirección del webhook), en /etc/ayunka/historial/historial.env.
# Con systemd llegan como variables de entorno (EnvironmentFile=); a mano se lee el archivo (HISTORIAL_ENV lo cambia).
# Códigos de salida: 0 enviado, o impresora apagada (no es un fallo de la Pi); 1 falló el envío; 2 falta configuración.
set -uo pipefail

ARCHIVO="${HISTORIAL_ENV:-/etc/ayunka/historial/historial.env}"
if [ -r "$ARCHIVO" ]; then
  while IFS='=' read -r clave valor; do
    case "$clave" in
      K2|WEBHOOK) [ -z "${!clave:-}" ] && export "$clave=${valor%$'\r'}" ;;
    esac
  done < "$ARCHIVO"
fi

for clave in WEBHOOK K2; do
  if [ -z "${!clave:-}" ]; then
    echo "Falta $clave en $ARCHIVO: sin eso no se puede enviar el historial" >&2
    exit 2
  fi
done

# Si la impresora está apagada o fuera de la red, no es un fallo de la Pi: se avisa en el registro y se sale bien
# (si no, la unidad quedaría en failed cada hora). Si la impresora responde y el webhook no, ahí sí falla.
JSON=$(curl -sf -m 30 "$K2/server/history/list?limit=10000" || true)
if [ -z "$JSON" ]; then
  echo "Impresora apagada, nada que enviar"
  exit 0
fi

CUERPO=$(printf '%s' "$JSON" | python3 -c 'import sys,json; print(json.dumps({"jobs": json.load(sys.stdin)["result"]["jobs"]}))') || {
  echo "La impresora respondió algo que no es el historial de Moonraker: no se envía nada" >&2
  exit 1
}
if ! printf '%s' "$CUERPO" | curl -sf -m 60 -H 'Content-Type: application/json' -X POST --data-binary @- "$WEBHOOK"; then
  echo "No se pudo enviar al webhook: está caído, la dirección está mal o respondió con error" >&2
  exit 1
fi
echo
