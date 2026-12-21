#!/usr/bin/env bash
# Prueba probar-aviso.sh contra un servidor falso (python3) que responde a un POST y anota la ruta.
# Uso: bash modulos/avisos/tests/probar_aviso.test.sh      Imprime AVISOS_TEST_OK o el caso que falló.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$AQUI/../probar-aviso.sh"
TMP="$(mktemp -d)"
SRV_PID=""
trap '[ -n "$SRV_PID" ] && kill "$SRV_PID" 2>/dev/null; rm -rf "$TMP"' EXIT
FALLAS=0
falla() { echo "FALLA: $1"; FALLAS=$((FALLAS + 1)); }

cat > "$TMP/servidor.py" <<'PY'
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
estado, registro, portf = int(sys.argv[1]), sys.argv[2], sys.argv[3]

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(n).decode("utf-8")
        with open(registro, "w", encoding="utf-8") as f:
            f.write(self.path + "\n" + cuerpo + "\n")
        self.send_response(estado)
        self.end_headers()
    def log_message(self, *a):
        pass

s = HTTPServer(("127.0.0.1", 0), H)
open(portf, "w").write(str(s.server_port))
s.serve_forever()
PY

levantar() { # estado -> deja PUERTO y SRV_PID
  rm -f "$TMP/puerto" "$TMP/registro"
  python3 "$TMP/servidor.py" "$1" "$TMP/registro" "$TMP/puerto" &
  SRV_PID=$!
  for _ in $(seq 1 50); do [ -s "$TMP/puerto" ] && break; sleep 0.1; done
  PUERTO="$(cat "$TMP/puerto")"
}
bajar() { kill "$SRV_PID" 2>/dev/null; wait "$SRV_PID" 2>/dev/null; SRV_PID=""; }
correr() { AVISOS_ENV="$1" bash "$SCRIPT" >"$TMP/salida" 2>&1; RC=$?; }

TOPICO="abcd1234efgh5678ijkl9012"

# 1. responde 200: sale 0, el POST llegó al tópico y lleva el texto, y no se imprime el tópico entero
levantar 200
printf 'NTFY_SERVIDOR=http://127.0.0.1:%s\nNTFY_TOPICO=%s\n' "$PUERTO" "$TOPICO" > "$TMP/ok.env"
correr "$TMP/ok.env"
[ "$RC" = 0 ] || falla "1: debía salir 0 y salió $RC"
[ "$(sed -n 1p "$TMP/registro" 2>/dev/null)" = "/$TOPICO" ] || falla "1: la petición no llegó a /$TOPICO"
[ "$(sed -n 2p "$TMP/registro" 2>/dev/null)" = "Prueba de avisos" ] || falla "1: el cuerpo no es «Prueba de avisos»"
grep -q "$TOPICO" "$TMP/salida" && falla "1: imprimió el tópico completo"
bajar

# 2. el servidor responde 500: sale distinto de 0
levantar 500
printf 'NTFY_SERVIDOR=http://127.0.0.1:%s\nNTFY_TOPICO=%s\n' "$PUERTO" "$TOPICO" > "$TMP/mal.env"
correr "$TMP/mal.env"
[ "$RC" != 0 ] || falla "2: con HTTP 500 debía salir distinto de 0"
grep -q "500" "$TMP/salida" || falla "2: el mensaje no dice el código 500"
bajar

# 3. no hay archivo de configuración
correr "$TMP/no-existe.env"
[ "$RC" != 0 ] || falla "3: sin archivo debía salir distinto de 0"
grep -q "instalar.sh" "$TMP/salida" || falla "3: el mensaje no dice qué hacer"

# 4. faltan variables
printf 'NTFY_SERVIDOR=http://127.0.0.1:9\n' > "$TMP/falta.env"
correr "$TMP/falta.env"
[ "$RC" != 0 ] || falla "4: sin NTFY_TOPICO debía salir distinto de 0"
grep -q "NTFY_TOPICO" "$TMP/salida" || falla "4: el mensaje no nombra NTFY_TOPICO"

# 5. el tópico de ejemplo sigue puesto: no manda nada
levantar 200
printf 'NTFY_SERVIDOR=http://127.0.0.1:%s\nNTFY_TOPICO=tu-topico-secreto\n' "$PUERTO" > "$TMP/ejemplo.env"
correr "$TMP/ejemplo.env"
[ "$RC" != 0 ] || falla "5: con el tópico de ejemplo debía salir distinto de 0"
[ ! -e "$TMP/registro" ] || falla "5: mandó una petición con el tópico de ejemplo"
grep -q "tópico" "$TMP/salida" || falla "5: el mensaje no explica qué cambiar"
bajar

# 6. el servidor no responde: sale distinto de 0 sin colgarse
printf 'NTFY_SERVIDOR=http://127.0.0.1:9\nNTFY_TOPICO=%s\n' "$TOPICO" > "$TMP/caido.env"
correr "$TMP/caido.env"
[ "$RC" != 0 ] || falla "6: con el servidor caído debía salir distinto de 0"
grep -q "$TOPICO" "$TMP/salida" && falla "6: imprimió el tópico completo"

# 7. el archivo existe pero quien corre no puede leerlo: dice «córrelo con sudo» y no «faltan variables»
printf 'NTFY_SERVIDOR=http://127.0.0.1:9\nNTFY_TOPICO=%s\n' "$TOPICO" > "$TMP/cerrado.env"
chmod 600 "$TMP/cerrado.env"
if [ "$(id -u)" = 0 ]; then
  # root lee todo: se corre como «nobody». El script se copia a $TMP (que queda 755), porque el checkout puede vivir
  # donde nobody no entra (bajo /root, 700) y entonces bash no podría abrirlo. No se toca ningún permiso del checkout.
  chmod 755 "$TMP"; install -m 755 "$SCRIPT" "$TMP/probar-aviso.sh"
  AVISOS_ENV="$TMP/cerrado.env" setpriv --reuid=65534 --regid=65534 --clear-groups bash "$TMP/probar-aviso.sh" >"$TMP/salida" 2>&1; RC=$?
else
  chmod 000 "$TMP/cerrado.env"
  correr "$TMP/cerrado.env"
fi
[ "$RC" != 0 ] || falla "7: sin permiso de lectura debía salir distinto de 0"
grep -q "sudo" "$TMP/salida" || falla "7: el mensaje no dice que se corra con sudo"
grep -qi "faltan variables" "$TMP/salida" && falla "7: dijo «faltan variables» con el archivo sin leer"

# 8. el instalador dice qué reiniciar después de cambiar avisos.env
RAIZ="$TMP/raiz" bash "$AQUI/../instalar.sh" >"$TMP/salida" 2>&1 || falla "8: el instalador falló"
grep -q "systemctl restart k2-vigilante" "$TMP/salida" || falla "8: no dice cómo reiniciar el vigilante"
grep -q "k2-asistente" "$TMP/salida" || falla "8: no nombra el asistente"

if [ "$FALLAS" = 0 ]; then echo "AVISOS_TEST_OK"; else echo "AVISOS_TEST_FALLA ($FALLAS)"; exit 1; fi
