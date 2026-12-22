#!/usr/bin/env bash
# Prueba filtro-red.sh con un iptables/ip6tables falsos puestos primero en el PATH: registran cada llamada y no tocan
# ningún cortafuegos. Uso: bash modulos/filtro-red/tests/filtro-red.test.sh   Imprime FILTRO_RED_TEST_OK o lo que falló.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$AQUI/../filtro-red.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FALLAS=0
falla() { echo "FALLA: $1"; FALLAS=$((FALLAS + 1)); }

mkdir -p "$TMP/bin"
for cmd in iptables ip6tables; do
  cat > "$TMP/bin/$cmd" <<FAKE
#!/bin/sh
# Falso: anota la llamada. Las reglas viven en un archivo para que -C/-D/-I se comporten como el real.
echo "$cmd \$*" >> "\$LOG"
[ -n "\${FALLA_I:-}" ] && [ "\$1" = -I ] && exit 1
case "\$1" in
  -L) [ -z "\${SIN_DOCKER_USER:-}" ] ;;
  -D) grep -qxF -- "\$(echo "\$*" | sed 's/^-D /-A /')" "\$ESTADO.$cmd" 2>/dev/null \
        && { grep -vxF -- "\$(echo "\$*" | sed 's/^-D /-A /')" "\$ESTADO.$cmd" > "\$ESTADO.$cmd.n"; mv "\$ESTADO.$cmd.n" "\$ESTADO.$cmd"; } ;;
  -I) shift; ch="\$1"; shift 2; echo "-A \$ch \$*" >> "\$ESTADO.$cmd" ;;
esac
FAKE
  chmod +x "$TMP/bin/$cmd"
done
export PATH="$TMP/bin:$PATH" LOG="$TMP/log" ESTADO="$TMP/estado"

cat > "$TMP/f.env" <<'ENV'
INTERFAZ=wlan0
PUERTOS_CERRADOS=1984,8090,7912
ENV
export FILTRO_RED_ENV="$TMP/f.env"
PUERTOS="1984 8090 7912"

reinicia() { : > "$LOG"; rm -f "$ESTADO".*; unset SIN_DOCKER_USER; }
cuenta() { grep -cxF -- "$2" "$1" 2>/dev/null || true; }

# 1. alta: una regla por puerto, por cadena y por protocolo, en las dos familias
reinicia
bash "$SCRIPT" alta >/dev/null 2>&1 || falla "alta salió con error"
for fam in iptables ip6tables; do
  for p in $PUERTOS; do
    for proto in tcp udp; do
      r="-A INPUT -i wlan0 -p $proto --dport $p -j DROP"
      [ "$(cuenta "$ESTADO.$fam" "$r")" = 1 ] || falla "$fam: falta INPUT $proto $p"
      r="-A DOCKER-USER -i wlan0 -p $proto -m conntrack --ctorigdstport $p --ctdir ORIGINAL -j DROP"
      [ "$(cuenta "$ESTADO.$fam" "$r")" = 1 ] || falla "$fam: falta DOCKER-USER $proto $p"
    done
  done
  [ "$(wc -l < "$ESTADO.$fam")" = 12 ] || falla "$fam: se esperaban 12 reglas (3 puertos x 2 cadenas x 2 protocolos)"
done

# 2. idempotencia: alta dos veces no duplica
bash "$SCRIPT" alta >/dev/null 2>&1
for fam in iptables ip6tables; do
  [ "$(wc -l < "$ESTADO.$fam")" = 12 ] || falla "$fam: alta dos veces duplicó reglas"
done

# 3. baja: quita todas, y no inserta nada
: > "$LOG"
bash "$SCRIPT" baja >/dev/null 2>&1 || falla "baja salió con error"
for fam in iptables ip6tables; do
  [ "$(wc -l < "$ESTADO.$fam")" = 0 ] || falla "$fam: baja dejó reglas"
done
grep -q -- ' -I ' "$LOG" && falla "baja insertó reglas"

# 4. sin la cadena DOCKER-USER solo se toca INPUT
reinicia
SIN_DOCKER_USER=1 bash "$SCRIPT" alta >/dev/null 2>&1
grep -q 'DOCKER-USER -i' "$ESTADO.iptables" && falla "puso reglas en DOCKER-USER sin la cadena"
[ "$(wc -l < "$ESTADO.iptables")" = 6 ] || falla "sin DOCKER-USER se esperaban 6 reglas en INPUT"

# 5. puerto inválido: exit 2, mensaje, ninguna regla tocada
for malo in "1984,abc" "0" "70000" "1984,,8090" ""; do
  reinicia
  printf 'INTERFAZ=wlan0\nPUERTOS_CERRADOS=%s\n' "$malo" > "$TMP/malo.env"
  FILTRO_RED_ENV="$TMP/malo.env" bash "$SCRIPT" alta > "$TMP/salida" 2>&1
  rc=$?
  [ "$rc" = 2 ] || falla "puerto '$malo': exit $rc, se esperaba 2"
  [ -s "$TMP/salida" ] || falla "puerto '$malo': sin mensaje"
  [ ! -s "$LOG" ] || falla "puerto '$malo': tocó el cortafuegos antes de validar"
done

# 6. lo que ya viene en el entorno (systemd) manda sobre el archivo
reinicia
PUERTOS_CERRADOS=5555 bash "$SCRIPT" alta >/dev/null 2>&1
grep -q -- '--dport 5555 ' "$ESTADO.iptables" || falla "el entorno no mandó sobre el archivo"
grep -q -- '--dport 1984 ' "$ESTADO.iptables" && falla "usó el puerto del archivo pese al entorno"

# 7. una familia sin comando se salta
reinicia
IP6TABLES=no-existe-ip6 bash "$SCRIPT" alta >/dev/null 2>&1 || falla "con ip6tables ausente salió con error"
[ -f "$ESTADO.iptables" ] || falla "no aplicó iptables"
[ -f "$ESTADO.ip6tables" ] && falla "usó ip6tables pese a no existir"

# 8. un -I que falla hace fallar a alta (y dice cadena y puerto); un -D que falla no
reinicia
FALLA_I=1 bash "$SCRIPT" alta > "$TMP/salida" 2>&1
[ "$?" = 1 ] || falla "un -I fallido no dio exit 1"
grep -q 'INPUT' "$TMP/salida" && grep -q '1984' "$TMP/salida" || falla "el error no nombra cadena y puerto"

# 9. sin el comando de IPv4, alta falla; baja no
reinicia
IPTABLES=/no/existe bash "$SCRIPT" alta > "$TMP/salida" 2>&1
[ "$?" = 1 ] || falla "alta sin iptables no dio exit 1"
[ -s "$TMP/salida" ] || falla "alta sin iptables no dijo nada"
IPTABLES=/no/existe bash "$SCRIPT" baja > /dev/null 2>&1 || falla "baja sin iptables debía salir 0"

# 10. espacios en la lista
reinicia
printf 'INTERFAZ=wlan0\nPUERTOS_CERRADOS=1984, 8090 ,7912\n' > "$TMP/esp.env"
FILTRO_RED_ENV="$TMP/esp.env" bash "$SCRIPT" alta > /dev/null 2>&1 || falla "lista con espacios dio error"
[ "$(wc -l < "$ESTADO.iptables")" = 12 ] || falla "lista con espacios: se esperaban 12 reglas"

# 11. el instalador baja las reglas del script viejo antes de quitarlo (y no toca nada con SIN_SYSTEMCTL=1)
for modo in con sin; do
  R="$TMP/raiz_$modo"; mkdir -p "$R/usr/local/sbin"
  printf '#!/bin/sh\necho "$1" >> "%s"\n' "$TMP/viejo_$modo" > "$R/usr/local/sbin/pi-filtro-lan.sh"
  chmod +x "$R/usr/local/sbin/pi-filtro-lan.sh"
  printf '#!/bin/sh\nexit 0\n' > "$TMP/bin/systemctl"; chmod +x "$TMP/bin/systemctl"
  if [ "$modo" = con ]; then env -u SIN_SYSTEMCTL RAIZ="$R" bash "$AQUI/../instalar.sh" > /dev/null 2>&1
  else RAIZ="$R" SIN_SYSTEMCTL=1 bash "$AQUI/../instalar.sh" > /dev/null 2>&1; fi
  [ -e "$R/usr/local/sbin/pi-filtro-lan.sh" ] && falla "instalador ($modo systemctl) no quitó el script viejo"
done
[ "$(cat "$TMP/viejo_con" 2>/dev/null)" = baja ] || falla "el instalador no llamó a baja del script viejo"
[ -e "$TMP/viejo_sin" ] && falla "con SIN_SYSTEMCTL=1 el instalador tocó reglas"

# 12. la config de ejemplo cierra los puertos de los servicios propios de la Pi (8093 = botones Vigilar de stock-tiendas)
for p in 1984 8090 7912 8093; do
  grep -E '^PUERTOS_CERRADOS=' "$AQUI/../config.example.env" | tr ',=' '\n\n' | grep -qx "$p" \
    || falla "config.example.env no cierra el puerto $p"
done

if [ "$FALLAS" = 0 ]; then echo FILTRO_RED_TEST_OK; else echo "$FALLAS fallas"; exit 1; fi
