#!/usr/bin/env bash
# Prueba el vigía de la cámara y el instalador con un curl y un docker falsos en el PATH.
# Uso: bash modulos/camara/tests/camara.test.sh      Imprime CAMARA_TEST_OK o el caso que falló.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
MOD="$AQUI/.."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FALLAS=0
falla() { echo "FALLA: $1"; FALLAS=$((FALLAS + 1)); }

mkdir -p "$TMP/bin"
# curl falso: con -w es el pedido de la foto (devuelve FAKE_TAM bytes); sin -w es el ping a la K2 (FAKE_K2=ok|no).
cat > "$TMP/bin/curl" <<'FAKE'
#!/usr/bin/env bash
echo "curl $*" >> "$LOG"
if [[ " $* " == *" -w "* ]]; then echo "${FAKE_TAM:-0}"; exit 0; fi
[ "${FAKE_K2:-no}" = "ok" ] && exit 0
exit 7
FAKE
# docker falso: anota lo que le piden; «ps -a» responde con FAKE_VIEJO si hay que simular el contenedor de antes.
cat > "$TMP/bin/docker" <<'FAKE'
#!/usr/bin/env bash
echo "docker $*" >> "$LOG"
if [ "$*" = "exec portada nginx -t" ] && [ -n "${FAKE_NGINX_MAL:-}" ]; then echo "nginx: [emerg] unknown directive" >&2; exit 1; fi
if [ "$1" = "ps" ]; then [ -n "${FAKE_VIEJO:-}" ] && echo "$FAKE_VIEJO"; fi
exit 0
FAKE
cat > "$TMP/bin/systemctl" <<'FAKE'
#!/usr/bin/env bash
echo "systemctl $*" >> "$LOG"
exit 0
FAKE
chmod +x "$TMP/bin/curl" "$TMP/bin/docker" "$TMP/bin/systemctl"
export PATH="$TMP/bin:$PATH"
export ESPERA=0
unset SIN_DOCKER SIN_SYSTEMCTL RAIZ  # el entorno de quien corre la prueba no debe cambiarla

vigia() { # tamaño-de-foto k2 [contenido-del-env]
  export LOG="$TMP/log"; : > "$LOG"
  export FAKE_TAM="$1" FAKE_K2="$2"
  rm -f "$TMP/camara.env"
  [ -n "${3:-}" ] && printf '%s\n' "$3" > "$TMP/camara.env"
  CAMARA_ENV="$TMP/camara.env" bash "$MOD/vigia_camara.sh" > "$TMP/salida" 2>&1
  RC=$?
}

# 1. Hay foto: no reinicia nada
vigia 9000 no
[ "$RC" = 0 ] || falla "con foto debía salir 0"
grep -q "docker" "$LOG" && falla "con foto no debía tocar docker"

# 2. Sin foto y la K2 encendida: reinicia el contenedor por su nombre fijo
vigia 0 ok
grep -qx "docker restart go2rtc" "$LOG" || falla "sin foto y con la K2 encendida debía reiniciar «go2rtc»"
grep -q "go2rtc-go2rtc-1" "$LOG" && falla "el nombre viejo del contenedor no debe aparecer"
grep -q "http://192.0.2.10:8000/" "$LOG" || falla "sin env debía mirar la K2 de ejemplo 192.0.2.10"

# 3. Sin foto y la K2 apagada: no hay nada que arreglar
vigia 0 no
grep -q "docker" "$LOG" && falla "con la K2 apagada no debía reiniciar"

# 4. La dirección y la foto salen de camara.env
vigia 100 ok $'K2_IP=192.0.2.77\nFOTO=http://localhost:1984/api/frame.jpeg?src=otra'
grep -q "http://192.0.2.77:8000/" "$LOG" || falla "debía usar K2_IP de camara.env"
grep -q "src=otra" "$LOG" || falla "debía usar FOTO de camara.env"

# --- instalador, con RAIZ y docker falso ------------------------------------------------------
instalar() { # [variables…]  -> usa env para pasar SIN_DOCKER, FAKE_VIEJO
  export LOG="$TMP/log"; : > "$LOG"
  env RAIZ="$TMP/raiz" "$@" bash "$MOD/instalar.sh" > "$TMP/salida" 2>&1
  RC=$?
}
instalar
[ "$RC" = 0 ] || { cat "$TMP/salida"; falla "instalar.sh falló"; }
[ -f "$TMP/raiz/etc/ayunka/camara/go2rtc.yaml" ] || falla "no creó go2rtc.yaml"
[ -f "$TMP/raiz/etc/ayunka/camara/camara.env" ] || falla "no creó camara.env"
[ -x "$TMP/raiz/usr/local/bin/vigia_camara.sh" ] || falla "no instaló el vigía"
grep -q "docker compose -f $TMP/raiz/opt/ayunka/camara/docker-compose.yml up -d" "$LOG" || falla "no levantó el contenedor con compose"
echo "# editado" >> "$TMP/raiz/etc/ayunka/camara/go2rtc.yaml"
instalar
grep -q "# editado" "$TMP/raiz/etc/ayunka/camara/go2rtc.yaml" || falla "reinstalar pisó go2rtc.yaml"

grep -q "systemctl enable --now vigia-camara.timer" "$LOG" || falla "no activó el timer del vigía"

# Con SIN_SYSTEMCTL=1 (prueba en un contenedor) tampoco levanta nada
instalar SIN_SYSTEMCTL=1
grep -qE "docker|systemctl" "$LOG" && falla "con SIN_SYSTEMCTL=1 no debía tocar docker ni systemctl"

# Con SIN_DOCKER=1 no toca docker
instalar SIN_DOCKER=1
grep -q "up -d" "$LOG" && falla "con SIN_DOCKER=1 no debía levantar el contenedor"

# Con el contenedor de antes (host network, mismos puertos) avisa y no levanta el nuevo
instalar FAKE_VIEJO=go2rtc-go2rtc-1
grep -q "docker rm -f go2rtc-go2rtc-1" "$TMP/salida" || falla "debía decir cómo quitar el contenedor viejo"
grep -q "up -d" "$LOG" && falla "con el contenedor viejo en pie no debía levantar el nuevo"

# --- el trozo de nginx de la portada (solo si el tablero dejó su carpeta de trozos) ------------
instalar SIN_DOCKER=1
[ -e "$TMP/raiz/etc/ayunka/tablero.d/camara.conf" ] && falla "sin tablero instalado no debía dejar un trozo"
mkdir -p "$TMP/raiz/etc/ayunka/tablero.d"
instalar
cmp -s "$MOD/nginx/camara.conf" "$TMP/raiz/etc/ayunka/tablero.d/camara.conf" || falla "no dejó nginx/camara.conf en tablero.d"
grep -qx "docker exec portada nginx -s reload" "$LOG" || falla "no recargó la portada"
instalar SIN_DOCKER=1
grep -q "exec portada" "$LOG" && falla "con SIN_DOCKER=1 no debía recargar la portada"
instalar
RAIZ="$TMP/raiz" bash "$MOD/desinstalar.sh" > "$TMP/salida" 2>&1 || falla "desinstalar.sh falló con tablero.d"
[ -e "$TMP/raiz/etc/ayunka/tablero.d/camara.conf" ] && falla "desinstalar debía quitar el trozo"
grep -qx "docker exec portada nginx -s reload" "$LOG" || falla "desinstalar no recargó la portada"
# un trozo que nginx no acepta: nginx -t falla, no se recarga y el instalador lo dice (sale distinto de 0)
instalar FAKE_NGINX_MAL=1
[ "$RC" != 0 ] || falla "con nginx -t en rojo el instalador debía fallar"
grep -q "nginx -t" "$TMP/salida" || falla "el mensaje no dice que nginx -t falló"
grep -qx "docker exec portada nginx -s reload" "$LOG" && falla "con nginx -t en rojo no debía recargar"
rm -rf "$TMP/raiz/etc/ayunka/tablero.d"
instalar

# --- desinstalar -----------------------------------------------------------------------------
export LOG="$TMP/log"; : > "$LOG"
RAIZ="$TMP/raiz" bash "$MOD/desinstalar.sh" > "$TMP/salida" 2>&1 || falla "desinstalar.sh falló"
[ -f "$TMP/raiz/etc/ayunka/camara/go2rtc.yaml" ] || falla "desinstalar sin --todo debía dejar la configuración"
grep -q "docker compose -f $TMP/raiz/opt/ayunka/camara/docker-compose.yml down" "$LOG" || falla "no bajó el contenedor"
RAIZ="$TMP/raiz" bash "$MOD/desinstalar.sh" --todo > "$TMP/salida" 2>&1 || falla "desinstalar.sh --todo falló"
[ -z "$(find "$TMP/raiz" -type f)" ] || falla "desinstalar --todo dejó archivos: $(find "$TMP/raiz" -type f | tr '\n' ' ')"

[ "$FALLAS" = 0 ] && echo "CAMARA_TEST_OK" || { echo "$FALLAS caso(s) fallaron"; exit 1; }
