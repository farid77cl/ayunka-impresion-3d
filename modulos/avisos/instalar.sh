#!/usr/bin/env bash
# Instala el módulo avisos: la configuración de ntfy compartida y el comando de prueba.
#   $RAIZ/etc/ayunka/avisos/avisos.env           se crea desde config.example.env solo si no existe
#   $RAIZ/usr/local/bin/ayunka-probar-aviso      manda «Prueba de avisos» al celular
#   $RAIZ/usr/local/bin/ayunka-crear-canal       inventa el tópico, lo guarda y muestra el QR para el celular
# Respeta RAIZ (prefijo, por defecto vacío). Nunca pisa un avisos.env que ya exista; sirve para reinstalar.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/avisos"
BIN="$RAIZ/usr/local/bin"

install -d -m 755 "$CONF" "$BIN"
NUEVO=""
if [ -e "$CONF/avisos.env" ]; then
  echo "Ya existe $CONF/avisos.env: no se toca."
else
  install -m 600 "$AQUI/config.example.env" "$CONF/avisos.env"
  NUEVO=1
  echo "Creado $CONF/avisos.env con el tópico de ejemplo: cámbialo antes de probar."
fi
install -m 755 "$AQUI/probar-aviso.sh" "$BIN/ayunka-probar-aviso"
install -m 755 "$AQUI/crear-canal.sh" "$BIN/ayunka-crear-canal"

if [ -z "$NUEVO" ]; then
  echo "Siguiente paso: edita $CONF/avisos.env y corre ayunka-probar-aviso."
  echo "Cada vez que lo cambies, reinicia lo que tengas instalado: sudo systemctl restart k2-vigilante (y k2-asistente)."
  exit 0
fi
echo "Siguiente paso: sudo ayunka-crear-canal"
echo "Si en cambio editas avisos.env a mano, reinicia lo que tengas instalado: sudo systemctl restart k2-vigilante (y k2-asistente)."
# AYUNKA_SI=1 lo pone `bash instalar.sh --si`: sin preguntas.
if [ "${AYUNKA_SI:-}" != "1" ] && [ -t 0 ] && [ -t 1 ]; then
  read -r -p "¿Creo el canal ahora? [S/n] " RESPUESTA || RESPUESTA=n
  case "$RESPUESTA" in
    ""|s|S|si|Si|SI|sí|Sí)
      RAIZ="$RAIZ" bash "$BIN/ayunka-crear-canal" || echo "El canal quedó incompleto: repite con sudo ayunka-crear-canal." >&2 ;;
  esac
fi
