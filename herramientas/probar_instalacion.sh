#!/usr/bin/env bash
# Prueba la instalación limpia de un módulo de Pi en un contenedor Debian.
#
# Uso: bash herramientas/probar_instalacion.sh <modulo | ruta-a-una-carpeta-de-modulo> [--sin-root]
#   --sin-root: el instalador corre como un usuario normal con sudo (lo que hará una persona de verdad)
#
# Dentro del contenedor (Debian de herramientas/base_debian.txt, repo montado solo lectura):
#   1. no preinstala nada: es una Debian limpia (ni siquiera python3);
#   2. copia el repo a /tmp/repo;
#   3. corre el instalador raíz `bash instalar.sh --si <m>` dos veces (RAIZ=/tmp/raiz, SIN_SYSTEMCTL=1,
#      SIN_DOCKER=1: no hay Docker anidado) y comprueba que la
#      configuración editada en /etc/ayunka/<m> no cambia ni se duplican archivos;
#   4. instala aparte las herramientas de test (pytest, nodejs, python3 y curl) y corre los tests del módulo
#      (tests/*.py con pytest, tests/*.test.js con node, tests/*.test.sh con bash; otro archivo en tests/ falla);
#   5. corre desinstalar.sh --todo de cada módulo instalado y comprueba que /tmp/raiz queda sin archivos.
# Imprime INSTALACION_OK <modulo> (exit 0) o INSTALACION_FALLA <modulo>: <causa> (exit 1).
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$AQUI")"
ARG="${1:?uso: probar_instalacion.sh <modulo | ruta> [--sin-root]}"
MODO="root"
[ "${2:-}" = "--sin-root" ] && MODO="usuario"

if [ -d "$ARG" ]; then
  MOD="$(cd "$ARG" && pwd)"
else
  MOD="$REPO/modulos/$ARG"
fi
if [ ! -f "$MOD/modulo.json" ]; then
  echo "INSTALACION_FALLA $ARG: no existe $MOD/modulo.json"
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# --- el host lee modulo.json (con modulos.cargar para un módulo del repo) ---------------------
# apt.txt trae SOLO las herramientas para correr los tests del módulo dentro del contenedor.
# Lo que el módulo necesita para instalarse y andar lo instala el instalador raíz, no esta lista.
NOMBRE="$(python3 - "$REPO" "$MOD" "$TMP" <<'PY'
import json, sys
from pathlib import Path
repo, mod, tmp = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
m = json.loads((mod / "modulo.json").read_text(encoding="utf-8"))
pruebas = []
if (mod / "tests").is_dir():
    if list((mod / "tests").glob("*.py")):
        pruebas += ["python3", "python3-pytest"]
    if any((mod / "tests").glob("*.test.js")):
        pruebas.append("nodejs")
    if any((mod / "tests").glob("*.test.sh")):
        pruebas += ["python3", "curl"]
(tmp / "apt.txt").write_text(" ".join(dict.fromkeys(pruebas)) + "\n")
print(m["nombre"])
PY
)"

# Descargas reales: si el host sale a internet por un proxy, el contenedor usa el mismo
# (con red del host, porque el proxy suele ser local) y la misma colección de certificados.
# AYUNKA_NODE_TARBALL queda solo como opción sin conexión: si la defines, se usa ese archivo.
RED_ARGS=()
for v in HTTPS_PROXY HTTP_PROXY NO_PROXY https_proxy http_proxy no_proxy; do
  [ -n "${!v:-}" ] && RED_ARGS+=(-e "$v=${!v}")
done
if [ -n "${HTTPS_PROXY:-}${https_proxy:-}" ]; then
  RED_ARGS+=(--network host)
  CA="${PROBAR_CA_BUNDLE:-/root/.ccr/ca-bundle.crt}"
  if [ -f "$CA" ]; then
    RED_ARGS+=(-v "$CA:/entrada-ca.crt:ro")
    for v in SSL_CERT_FILE CURL_CA_BUNDLE PIP_CERT NODE_EXTRA_CA_CERTS REQUESTS_CA_BUNDLE; do
      RED_ARGS+=(-e "$v=/entrada-ca.crt")
    done
  fi
fi
if [ -n "${AYUNKA_NODE_TARBALL:-}" ]; then
  RED_ARGS+=(-v "$AYUNKA_NODE_TARBALL:/entrada-node.tar.xz:ro" -e AYUNKA_NODE_TARBALL=/entrada-node.tar.xz)
fi

BASE="$(tr -d '[:space:]' < "$AQUI/base_debian.txt")"

# --- lo que corre dentro del contenedor -------------------------------------------------------
cat > "$TMP/dentro.sh" <<'DENTRO'
#!/usr/bin/env bash
set -uo pipefail
NOM="$1"
MODO="$2"
export DEBIAN_FRONTEND=noninteractive
falla() { echo "INSTALACION_FALLA $NOM: $*"; exit 1; }

mkdir -p /tmp/repo
cp -r /repo/. /tmp/repo/
rm -rf /tmp/repo/.git "/tmp/repo/modulos/$NOM"
mkdir -p "/tmp/repo/modulos/$NOM"
cp -r /modulo/. "/tmp/repo/modulos/$NOM/"
cd /tmp/repo || falla "no se pudo copiar el módulo"

# como <comando…>: en modo usuario lo corre un usuario normal con sudo (sin ser root, como una persona)
como() { "$@"; }
if [ "$MODO" = "usuario" ]; then
  apt-get update -qq >/dev/null 2>&1 && apt-get install -y -qq --no-install-recommends sudo >/dev/null 2>&1 \
    || falla "no se pudo instalar sudo para el usuario de prueba"
  useradd -m prueba && echo 'prueba ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/prueba && chmod 440 /etc/sudoers.d/prueba
  # sudo borra el proxy del entorno y sin él apt no llega al repositorio de Docker: solo con proxy, se conserva
  if [ -n "${HTTPS_PROXY:-}${https_proxy:-}${HTTP_PROXY:-}${http_proxy:-}" ]; then
    echo 'Defaults env_keep += "http_proxy https_proxy HTTP_PROXY HTTPS_PROXY no_proxy NO_PROXY"' >> /etc/sudoers.d/prueba
  fi
  chown -R prueba /tmp/repo
  # el destino es de root, como /srv o /etc en una máquina real: sin sudo el instalador del módulo no puede escribir
  mkdir -p /tmp/raiz && chown root:root /tmp/raiz && chmod 755 /tmp/raiz
  como() { runuser -u prueba -- bash -c 'cd /tmp/repo && "$@"' _ "$@"; }
  echo "aviso: el instalador corre como el usuario 'prueba' (sin root, con sudo)"
fi

# SIN_DOCKER=1: dentro de este contenedor no hay Docker anidado; los 'docker pull' se imprimen y se saltan.
export RAIZ=/tmp/raiz SIN_SYSTEMCTL=1 SIN_DOCKER=1 PYTHONUNBUFFERED=1
# Node queda en $RAIZ/usr/local: en una máquina real (RAIZ vacío) ya está en el PATH; aquí hay que decirlo.
export PATH="$RAIZ/usr/local/bin:$PATH"
CONF="$RAIZ/etc/ayunka/$NOM"
huella() { (cd "$CONF" 2>/dev/null && find . -type f -print0 | sort -z | xargs -0 -r sha256sum | sha256sum); }
lista() { find "$RAIZ" -type f | sort; }

# Debian limpia: lo primero que corre es el instalador raíz, que instala python3 y todo lo demás.
como bash instalar.sh --si "$NOM" >/tmp/inst1.log 2>&1 || { tail -25 /tmp/inst1.log; falla "instalar.sh falló la primera vez"; }
grep -q "^INSTALAR_OK .*$NOM" /tmp/inst1.log || falla "instalar.sh no terminó con INSTALAR_OK $NOM"
ORDEN="$(python3 herramientas/requisitos.py --orden "$NOM")"
if [ -d "$CONF" ] && [ -n "$(find "$CONF" -type f)" ]; then
  # simula que el dueño editó su configuración antes de reinstalar
  find "$CONF" -type f -exec sh -c 'echo "# editado por el dueño" >> "$1"' _ {} \;
  H1="$(huella)"
else
  H1=""
  echo "aviso: $NOM no deja archivos en /etc/ayunka/$NOM"
fi
command -v docker >/dev/null 2>&1 && echo "docker compose: $(docker compose version)"
L1="$(lista)"
como bash instalar.sh --si "$NOM" >/tmp/inst2.log 2>&1 || { tail -15 /tmp/inst2.log; falla "instalar.sh falló la segunda vez"; }
H2=""
[ -n "$H1" ] && H2="$(huella)"
[ "$H1" = "$H2" ] || falla "instalar.sh pisó la configuración existente en /etc/ayunka/$NOM"
[ "$L1" = "$(lista)" ] || falla "instalar.sh dos veces cambió la lista de archivos instalados"

# --- SOLO PARA PROBAR: herramientas de test que el módulo no necesita para andar ---------------
PAQ="$(tr -d '\r' < /entrada/apt.txt)"   # sin \r: si el host es Windows, Python escribe CRLF
if [ -n "${PAQ// /}" ]; then
  apt-get install -y -qq --no-install-recommends $PAQ >/tmp/apt.log 2>&1 \
    || { tail -5 /tmp/apt.log; falla "no se pudieron instalar las herramientas de prueba: $PAQ"; }
fi
cd "/tmp/repo/modulos/$NOM" || falla "no existe el módulo copiado"
if [ -d tests ] && ls tests/*.py >/dev/null 2>&1; then
  python3 -m pytest tests -q -p no:cacheprovider >/tmp/t.log 2>&1 || { tail -15 /tmp/t.log; falla "fallan los tests de Python del módulo"; }
elif [ -d tests ] && ls tests/*.test.js >/dev/null 2>&1; then
  node --test tests/*.test.js >/tmp/t.log 2>&1 || { tail -15 /tmp/t.log; falla "fallan los tests de Node del módulo"; }
elif [ -d tests ] && ls tests/*.test.sh >/dev/null 2>&1; then
  for t in tests/*.test.sh; do
    bash "$t" >/tmp/t.log 2>&1 || { tail -15 /tmp/t.log; falla "falla el test de bash $t"; }
    echo "test de bash $t: $(tail -1 /tmp/t.log)"
  done
elif [ -d tests ] && [ -n "$(find tests -type f -not -name '*.pyc' | head -1)" ]; then
  falla "tests/ trae archivos que este script no sabe correr (se esperan *.py, *.test.js o *.test.sh)"
else
  echo "aviso: $NOM no tiene tests"
fi

for M in $(echo "$ORDEN" | tr ' ' '\n' | tac); do
  (cd "/tmp/repo/modulos/$M" && bash desinstalar.sh --todo) >>/tmp/desinst.log 2>&1 || { tail -5 /tmp/desinst.log; falla "desinstalar.sh --todo de $M falló"; }
done
# Node (en $RAIZ/usr/local) es un runtime compartido que instala el instalador raíz: no lo borra un desinstalar.sh
SOBRAN="$(find "$RAIZ" -type f -not -path "$RAIZ/usr/local/*")"
[ -z "$SOBRAN" ] || falla "desinstalar.sh --todo dejó archivos: $(echo "$SOBRAN" | tr '\n' ' ')"

echo "INSTALACION_OK $NOM"
DENTRO

set +e
docker run --rm \
  -v "$REPO:/repo:ro" -v "$MOD:/modulo:ro" -v "$TMP:/entrada:ro" \
  "${RED_ARGS[@]}" "debian:$BASE" bash /entrada/dentro.sh "$NOMBRE" "$MODO"
RC=$?
exit $RC
