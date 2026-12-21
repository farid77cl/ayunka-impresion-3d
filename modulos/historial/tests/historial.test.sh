#!/usr/bin/env bash
# Prueba enviar_historial.sh con un Moonraker falso y un webhook falso (python3 -m http.server con un manejador).
# Uso: bash modulos/historial/tests/historial.test.sh      Imprime HISTORIAL_TEST_OK o el caso que falló.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$AQUI/../enviar_historial.sh"
TMP="$(mktemp -d)"
PIDS=()
trap 'for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null; done; rm -rf "$TMP"' EXIT
FALLAS=0
falla() { echo "FALLA: $1"; FALLAS=$((FALLAS + 1)); }

cat > "$TMP/servidor.py" <<'PY'
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
rol, estado, registro, portf = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
JOBS = '{"result": {"jobs": [{"filename": "pieza_ejemplo_1h30m.gcode", "status": "completed", "print_duration": 5400.0, "filament_used": 4200.0, "total_duration": 5700.0}]}}'

class H(BaseHTTPRequestHandler):
    def do_GET(self):  # Moonraker falso
        self.send_response(estado)
        self.end_headers()
        self.wfile.write(JOBS.encode())
    def do_POST(self):  # webhook falso
        n = int(self.headers.get("Content-Length") or 0)
        with open(registro, "w", encoding="utf-8") as f:
            f.write(self.rfile.read(n).decode("utf-8"))
        self.send_response(estado)
        self.end_headers()
    def log_message(self, *a):
        pass

s = HTTPServer(("127.0.0.1", 0), H)
open(portf, "w").write(str(s.server_port))
s.serve_forever()
PY

levantar() { # rol estado nombre -> deja PUERTO_<nombre> y agrega el pid
  python3 "$TMP/servidor.py" "$1" "$2" "$TMP/registro_$3" "$TMP/puerto_$3" &
  PIDS+=("$!")
  for _ in $(seq 1 50); do [ -s "$TMP/puerto_$3" ] && break; sleep 0.1; done
}
correr() { # K2 WEBHOOK -> RC y $TMP/salida
  printf 'K2=%s\nWEBHOOK=%s\n' "$1" "$2" > "$TMP/historial.env"
  HISTORIAL_ENV="$TMP/historial.env" bash "$SCRIPT" >"$TMP/salida" 2>&1
  RC=$?
}

levantar k2 200 k2
levantar webhook 200 hook
K2="http://127.0.0.1:$(cat "$TMP/puerto_k2")"
HOOK="http://127.0.0.1:$(cat "$TMP/puerto_hook")/webhook/historial-impresora"

# 1. camino feliz: el webhook recibe {"jobs": [...]} y el script sale 0
rm -f "$TMP/registro_hook"
correr "$K2" "$HOOK"
[ "$RC" = 0 ] || falla "1: debía salir 0 y salió $RC"
python3 - "$TMP/registro_hook" <<'PY' || falla "1: el webhook no recibió {\"jobs\": [...]} con el trabajo de ejemplo"
import json, sys
d = json.load(open(sys.argv[1]))
assert list(d) == ["jobs"] and d["jobs"][0]["filename"] == "pieza_ejemplo_1h30m.gcode"
PY

# 2. webhook caído: mensaje y código distinto de 0
correr "$K2" "http://127.0.0.1:9/webhook/historial-impresora"
[ "$RC" != 0 ] || falla "2: con el webhook caído debía salir distinto de 0"
grep -q "webhook" "$TMP/salida" || falla "2: no dijo nada del webhook"

# 3. webhook que responde 500: también falla
levantar webhook 500 mal
correr "$K2" "http://127.0.0.1:$(cat "$TMP/puerto_mal")/webhook/historial-impresora"
[ "$RC" != 0 ] || falla "3: con HTTP 500 debía salir distinto de 0"

# 4. K2 apagada: no es un fallo de la Pi, sale 0 con el mensaje
correr "http://127.0.0.1:9" "$HOOK"
[ "$RC" = 0 ] || falla "4: con la impresora apagada debía salir 0 y salió $RC"
grep -q "apagada, nada que enviar" "$TMP/salida" || falla "4: falta «apagada, nada que enviar»"

# 5. sin WEBHOOK: configuración incompleta, sale 2 con un mensaje claro
correr "$K2" ""
[ "$RC" = 2 ] || falla "5: sin WEBHOOK debía salir 2 y salió $RC"
grep -q "WEBHOOK" "$TMP/salida" || falla "5: el mensaje no nombra WEBHOOK"

# 6. sin archivo de configuración y sin variables: también 2
HISTORIAL_ENV="$TMP/no_existe.env" bash "$SCRIPT" >"$TMP/salida" 2>&1; RC=$?
[ "$RC" = 2 ] || falla "6: sin configuración debía salir 2 y salió $RC"

# 7. las variables del entorno (EnvironmentFile de systemd) ganan al archivo
rm -f "$TMP/registro_hook"
printf 'K2=http://127.0.0.1:9\nWEBHOOK=http://127.0.0.1:9/x\n' > "$TMP/historial.env"
K2="$K2" WEBHOOK="$HOOK" HISTORIAL_ENV="$TMP/historial.env" bash "$SCRIPT" >"$TMP/salida" 2>&1; RC=$?
[ "$RC" = 0 ] && [ -s "$TMP/registro_hook" ] || falla "7: el entorno debía ganarle al archivo"

# 8. el instalador deja historial.env en modo 600 (WEBHOOK es un secreto; el servicio lo lee como root)
RAIZ="$TMP/raiz" SIN_SYSTEMCTL=1 bash "$AQUI/../instalar.sh" >"$TMP/salida" 2>&1 || falla "8: instalar.sh falló"
[ "$(stat -c %a "$TMP/raiz/etc/ayunka/historial/historial.env" 2>/dev/null)" = 600 ] || falla "8: historial.env debía quedar en 600"

if [ "$FALLAS" = 0 ]; then echo HISTORIAL_TEST_OK; else exit 1; fi
