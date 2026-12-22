#!/usr/bin/env bash
# Instala el módulo asistente:
#   $RAIZ/opt/ayunka/asistente/                      asistente.py, pagina.html y rollo.html
#   $RAIZ/etc/systemd/system/k2-asistente.service    el servicio (:8090)
#   $RAIZ/etc/ayunka/tablero.d/asistente.conf        el trozo de nginx de la portada, si el módulo tablero está instalado
# El asistente usa el paquete k2asist y el printers.json del módulo vigilante, que debe estar instalado.
# Respeta RAIZ (prefijo, por defecto vacío), SIN_SYSTEMCTL=1 y SIN_DOCKER=1 (no recarga la portada). Con RAIZ no crea el usuario ni cambia dueños.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=../_comun/trozo_nginx.sh
source "$AQUI/../_comun/trozo_nginx.sh"
RAIZ="${RAIZ:-}"
DEST="$RAIZ/opt/ayunka/asistente"
UNIDAD="$RAIZ/etc/systemd/system"

if [ ! -d "$RAIZ/opt/ayunka/vigilante/k2asist" ]; then
  echo "Falta el módulo vigilante: corre 'bash instalar.sh asistente' desde la raíz del repo, que lo instala antes." >&2
  exit 1
fi
if [ -z "$RAIZ" ] && ! id k2asist >/dev/null 2>&1; then
  useradd --system --no-create-home --shell /usr/sbin/nologin k2asist
fi

rm -rf "${DEST:?}"
install -d -m 755 "$DEST" "$UNIDAD"
install -m 644 "$AQUI/asistente.py" "$AQUI/pagina.html" "$AQUI/rollo.html" "$DEST/"
install -m 644 "$AQUI/systemd/k2-asistente.service" "$UNIDAD/k2-asistente.service"
instalar_trozo_nginx asistente "$AQUI"

if [ "${SIN_SYSTEMCTL:-}" != "1" ]; then
  systemctl daemon-reload
  systemctl enable k2-asistente.service
  systemctl restart k2-asistente.service
fi
echo "El asistente queda en el puerto 8090. Si instalas el tablero, su portada lo ve sola (/api/tablero)."
