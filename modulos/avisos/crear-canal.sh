#!/usr/bin/env bash
# Crea un canal de ntfy nuevo: inventa el tópico, lo escribe en avisos.env, muestra el QR para el celular,
# manda el aviso de prueba y reinicia lo que lee ese archivo.
# Uso: sudo ayunka-crear-canal [--servidor URL] [--si] [--sin-reiniciar]
#   --servidor URL    la ntfy a usar; si no, la que ya está en avisos.env o https://ntfy.sh
#   --si              reemplaza el tópico que haya sin preguntar
#   --sin-reiniciar   no reinicia los servicios (SIN_SYSTEMCTL=1 hace lo mismo)
# Respeta RAIZ (prefijo, por defecto vacío) y AVISOS_ENV, igual que ayunka-probar-aviso.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
ENV="${AVISOS_ENV:-$RAIZ/etc/ayunka/avisos/avisos.env}"
DIR="$(dirname "$ENV")"

SERVIDOR_PEDIDO="" SI="" REINICIAR=1
[ "${SIN_SYSTEMCTL:-}" = "1" ] && REINICIAR=""
while [ $# -gt 0 ]; do
  case "$1" in
    --servidor) SERVIDOR_PEDIDO="${2:-}"; [ -n "$SERVIDOR_PEDIDO" ] || { echo "--servidor necesita la URL" >&2; exit 2; }; shift ;;
    --si) SI=1 ;;
    --sin-reiniciar) REINICIAR="" ;;
    *) echo "Opción desconocida: $1. Uso: ayunka-crear-canal [--servidor URL] [--si] [--sin-reiniciar]" >&2; exit 2 ;;
  esac
  shift
done

install -d -m 755 "$DIR" 2>/dev/null
if [ ! -w "$DIR" ] || { [ -e "$ENV" ] && [ ! -r "$ENV" ]; }; then
  echo "No puedo leer o escribir $ENV: lo guarda el administrador. Córrelo con sudo: sudo ayunka-crear-canal" >&2
  exit 2
fi

# Como systemd, acepta sangría y espacios alrededor del nombre y del «=».
leer() { [ -f "$ENV" ] && grep -E "^[[:space:]]*$1[[:space:]]*=" "$ENV" | tail -n 1 | cut -d= -f2- | sed -e 's/^[[:space:]]*//' -e 's/^["'\'']//' -e 's/["'\'']$//' -e 's/[[:space:]]*$//'; }
ACTUAL="$(leer NTFY_TOPICO)"
SERVIDOR_ACTUAL="$(leer NTFY_SERVIDOR)"
SERVIDOR="${SERVIDOR_PEDIDO:-${SERVIDOR_ACTUAL:-https://ntfy.sh}}"
SERVIDOR="${SERVIDOR%/}"
# El «]» va primero dentro de los corchetes (IPv6 entre corchetes).
FORMA='^https?://[][A-Za-z0-9._:/-]+$'
if ! [[ "$SERVIDOR" =~ $FORMA ]]; then
  echo "La dirección del servidor no sirve: «$SERVIDOR». Debe empezar con http:// o https:// (ejemplo: https://ntfy.sh)." >&2
  exit 2
fi

TENIA=""
if [ -n "$ACTUAL" ] && [ "$ACTUAL" != "tu-topico-secreto" ]; then
  TENIA=1
  if [ -z "$SI" ]; then
    echo "Ya hay un tópico en $ENV. Si lo reemplazas, el celular deja de recibir hasta que escanees el nuevo."
    if [ ! -t 0 ]; then
      echo "No hay terminal para preguntar: no se cambió nada. Para reemplazarlo igual: sudo ayunka-crear-canal --si" >&2
      exit 1
    fi
    read -r -p "¿Reemplazo el tópico? [s/N] " RESPUESTA || RESPUESTA=""
    case "$RESPUESTA" in s|S|si|Si|SI|sí|Sí) ;; *) echo "No se cambió nada."; exit 1 ;; esac
  fi
fi

TOPICO="ayunka-$(head -c 1024 /dev/urandom | LC_ALL=C tr -dc 'a-z0-9' | head -c 24)"
if [ "${#TOPICO}" != 31 ]; then
  echo "No pude generar un tópico al azar desde /dev/urandom: no se cambió nada." >&2
  exit 3
fi

# Se escribe aparte y se mueve encima: el archivo nunca queda a medias. Solo cambian las dos variables.
CAMBIAR_SERVIDOR=""
{ [ -n "$SERVIDOR_PEDIDO" ] || [ -z "$SERVIDOR_ACTUAL" ]; } && CAMBIAR_SERVIDOR=1
NUEVO="$(mktemp "$DIR/.avisos.env.XXXXXX")" || exit 3
trap 'rm -f "$NUEVO"' EXIT
chmod 600 "$NUEVO"
ORIGEN="$ENV"
[ -f "$ORIGEN" ] || ORIGEN=/dev/null
# El tópico va por el entorno y no con «-v»: los argumentos se ven con ps.
TOPICO="$TOPICO" awk -v servidor="$SERVIDOR" -v cambiar="$CAMBIAR_SERVIDOR" '
  /^[ \t]*NTFY_SERVIDOR[ \t]*=/ { hay_s = 1; if (cambiar || $0 !~ /^NTFY_SERVIDOR=/) $0 = "NTFY_SERVIDOR=" servidor }
  /^[ \t]*NTFY_TOPICO[ \t]*=/   { hay_t = 1; $0 = "NTFY_TOPICO=" ENVIRON["TOPICO"] }
  { print }
  END {
    if (!hay_s) print "NTFY_SERVIDOR=" servidor
    if (!hay_t) print "NTFY_TOPICO=" ENVIRON["TOPICO"]
  }' "$ORIGEN" > "$NUEVO" || exit 3
if [ -n "$TENIA" ]; then
  install -m 600 "$ENV" "$ENV.anterior" || exit 3
  echo "El tópico anterior quedó guardado en $ENV.anterior."
fi
mv "$NUEVO" "$ENV" || exit 3
echo "Tópico nuevo guardado en $ENV."

HOST="${SERVIDOR#*://}"
LINK="ntfy://$HOST/$TOPICO?display=Ayünka"
case "$SERVIDOR" in http://*) LINK="$LINK&secure=false" ;; esac
echo
if command -v qrencode >/dev/null 2>&1; then
  echo "Android: escanea este código con la cámara del celular (con la app ntfy ya instalada):"
  printf '%s' "$LINK" | qrencode -t ansiutf8   # por stdin: como argumento se vería con ps
else
  echo "No puedo dibujar el QR porque falta qrencode. Instálalo con: sudo apt-get install -y qrencode"
fi
echo
echo "Link del canal: $SERVIDOR/$TOPICO"
echo "iPhone: abre ntfy, toca +, pega este tópico: $TOPICO"
[ "$SERVIDOR" = "https://ntfy.sh" ] || echo "  (activa «Usar otro servidor» y escribe $SERVIDOR)"
echo "El tópico es una contraseña: no lo compartas."
echo

PROBAR="$AQUI/ayunka-probar-aviso"
[ -f "$PROBAR" ] || PROBAR="$AQUI/probar-aviso.sh"
SALIDA=0
if [ -t 0 ] && [ -z "$SI" ]; then
  read -r -p "Escanea el código y presiona Enter cuando ya estés suscrita " _ || true
fi
AVISOS_ENV="$ENV" bash "$PROBAR" || SALIDA=1

if [ -n "$REINICIAR" ]; then
  REINICIADAS=""
  for f in "$RAIZ"/etc/systemd/system/*.service; do
    [ -f "$f" ] && grep -Eq '^[[:space:]]*EnvironmentFile=.*avisos\.env' "$f" || continue
    UNIDAD="$(basename "$f")"
    systemctl is-active --quiet "$UNIDAD" 2>/dev/null || continue
    if systemctl restart "$UNIDAD"; then
      REINICIADAS="$REINICIADAS $UNIDAD"
    else
      echo "No pude reiniciar $UNIDAD: hazlo con sudo systemctl restart $UNIDAD" >&2
      SALIDA=1
    fi
  done
  echo "Reinicié:${REINICIADAS:- nada (no hay servicios activos que lean avisos.env)}"
fi
# El vigilante prefiere el ntfy_topic de su printers.json; solo se mira si hay uno, sin leer el valor.
IMPRESORAS="$RAIZ/etc/ayunka/vigilante/printers.json"
if [ -r "$IMPRESORAS" ] && tr -d '\n' < "$IMPRESORAS" | grep -Eq '"ntfy_topic"[[:space:]]*:[[:space:]]*"[^"]+"'; then
  echo "OJO: el vigilante usa el ntfy_topic de $IMPRESORAS, no el tópico nuevo: bórralo de ahí y corre sudo systemctl restart k2-vigilante."
fi
exit "$SALIDA"
