#!/usr/bin/env bash
# Prueba crear-canal.sh con un RAIZ temporal y curl, qrencode y systemctl falsos por PATH (sin red ni systemd).
# Uso: bash modulos/avisos/tests/crear_canal.test.sh      Imprime CANAL_TEST_OK o el caso que falló.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FALLAS=0
falla() { echo "FALLA: $1"; FALLAS=$((FALLAS + 1)); }

# PATH cerrado: solo estas herramientas, para que el qrencode, el curl y el systemctl de la máquina no se cuelen.
mkdir -p "$TMP/bin" "$TMP/qr"
for c in bash sh env cat grep sed cut tail head tr mktemp chmod mv cp rm install mkdir dirname basename stat id script; do
  p="$(command -v "$c")" && ln -s "$p" "$TMP/bin/$c"
done
cat > "$TMP/bin/curl" <<'F'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$REGISTRO/curl"
case "$*" in *"-K -"*) cat >> "$REGISTRO/curl.in" ;; esac
printf 200
F
cat > "$TMP/bin/systemctl" <<'F'
#!/usr/bin/env bash
# is-active responde que sí a todo menos a apagado.service; lo demás solo se anota.
[ "$1" = "is-active" ] && { [ "${!#}" != "apagado.service" ]; exit; }
printf '%s\n' "$*" >> "$REGISTRO/systemctl"
F
cat > "$TMP/qr/qrencode" <<'F'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$REGISTRO/qrencode"
[ -t 0 ] || { cat; echo; } >> "$REGISTRO/qrencode.in"
echo QR-FALSO
F
# awk envuelto: anota sus argumentos (lo que vería «ps») y corre el de verdad.
printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "$REGISTRO/awk"\nexec %q "$@"\n' "$(command -v awk)" > "$TMP/bin/awk"
chmod 755 "$TMP/bin/curl" "$TMP/bin/systemctl" "$TMP/bin/awk" "$TMP/qr/qrencode"

nueva() { # deja RAIZ, ENV y REGISTRO limpios
  rm -rf "$TMP/raiz" "$TMP/reg"; RAIZ="$TMP/raiz"; ENV="$RAIZ/etc/ayunka/avisos/avisos.env"; REGISTRO="$TMP/reg"
  mkdir -p "$REGISTRO" "$(dirname "$ENV")" "$RAIZ/etc/systemd/system"
}
RUTA="$TMP/qr:$TMP/bin"
PUBLICO=ntfy.sh   # aparte, para que el revisor de privacidad no lea un tópico real
correr() { env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" bash "$AQUI/../crear-canal.sh" "$@" >"$TMP/salida" 2>&1 </dev/null; RC=$?; }
topico() { sed -n 's/^NTFY_TOPICO=//p' "$ENV" 2>/dev/null; }
formato() { [[ "$1" =~ ^ayunka-[a-z0-9]{24}$ ]]; }

# 1. sin archivo: lo crea con servidor y tópico, modo 600, QR, links y aviso de prueba
nueva
correr
[ "$RC" = 0 ] || falla "1: debía salir 0 y salió $RC"
T1="$(topico)"
formato "$T1" || falla "1: el tópico «$T1» no tiene el formato ayunka- + 24"
grep -qx 'NTFY_SERVIDOR=https://ntfy.sh' "$ENV" 2>/dev/null || falla "1: falta NTFY_SERVIDOR"
[ "$(stat -c %a "$ENV" 2>/dev/null)" = 600 ] || falla "1: el modo no es 600"
grep -qxF "ntfy://$PUBLICO/$T1?display=Ayünka" "$REGISTRO/qrencode.in" 2>/dev/null || falla "1: el QR no lleva el link ntfy://"
grep -q 'secure=false' "$REGISTRO/qrencode.in" 2>/dev/null && falla "1: https no lleva secure=false"
grep -qF "https://$PUBLICO/$T1" "$TMP/salida" || falla "1: no imprime el link https"
grep -q 'iPhone' "$TMP/salida" || falla "1: no explica el iPhone"
grep -qF "https://$PUBLICO/$T1" "$REGISTRO/curl.in" 2>/dev/null || falla "1: no mandó el aviso de prueba"
[ -s "$REGISTRO/awk" ] && [ -s "$REGISTRO/curl" ] && [ -s "$REGISTRO/qrencode" ] || falla "1: los falsos no anotaron sus argumentos"
grep -qF "${T1:-ayunka-}" "$REGISTRO/awk" "$REGISTRO/curl" "$REGISTRO/qrencode" 2>/dev/null && falla "1: el tópico quedó a la vista en los argumentos (ps)"
[ ! -e "$ENV.anterior" ] || falla "1: creó .anterior sin haber tópico"

# 2. el tópico cambia entre corridas
nueva; correr
formato "$(topico)" && [ "$(topico)" != "$T1" ] || falla "2: el tópico no cambió entre corridas"

# 3. un tópico real no se pisa sin --si ni sin terminal
nueva
printf 'NTFY_SERVIDOR=https://ntfy.sh\nNTFY_TOPICO=mi-topico-de-antes\n' > "$ENV"; chmod 600 "$ENV"; cp "$ENV" "$TMP/antes"
correr
[ "$RC" = 1 ] || falla "3: debía salir 1 y salió $RC"
cmp -s "$ENV" "$TMP/antes" || falla "3: tocó el archivo"
[ ! -e "$ENV.anterior" ] || falla "3: creó .anterior"
[ ! -e "$REGISTRO/curl" ] && [ ! -e "$REGISTRO/systemctl" ] || falla "3: mandó aviso o reinició"
grep -q 'deja de recibir hasta que escanees' "$TMP/salida" || falla "3: no explica qué pasa al reemplazar"

# 4. en una terminal pregunta: «n» no toca nada, «s» reemplaza
en_terminal() { printf '%s\n\n' "$1" | env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" script -qec "bash '$2'" /dev/null >"$TMP/salida" 2>&1; RC=$?; }
en_terminal n "$AQUI/../crear-canal.sh"
[ "$RC" = 1 ] || falla "4: con «n» debía salir 1 y salió $RC"
cmp -s "$ENV" "$TMP/antes" || falla "4: con «n» tocó el archivo"
en_terminal s "$AQUI/../crear-canal.sh"
[ "$RC" = 0 ] || falla "4: con «s» debía salir 0 y salió $RC"
formato "$(topico)" || falla "4: con «s» no reemplazó el tópico"

# 5. con --si el viejo queda en .anterior (600) y las otras líneas intactas; el de ejemplo no se pregunta
nueva
printf '# mi nota\nNTFY_SERVIDOR=http://mi-pi.local:2586\nOTRA="con espacios"\nNTFY_TOPICO=mi-topico-de-antes\nFINAL=1\n' > "$ENV"
chmod 644 "$ENV"
correr --si
[ "$RC" = 0 ] || falla "5: debía salir 0 y salió $RC"
grep -qx 'NTFY_TOPICO=mi-topico-de-antes' "$ENV.anterior" 2>/dev/null || falla "5: el viejo no quedó en .anterior"
[ "$(stat -c %a "$ENV.anterior" 2>/dev/null)" = 600 ] || falla "5: .anterior no es 600"
[ "$(stat -c %a "$ENV")" = 600 ] || falla "5: avisos.env no quedó en 600"
printf '# mi nota\nNTFY_SERVIDOR=http://mi-pi.local:2586\nOTRA="con espacios"\nNTFY_TOPICO=%s\nFINAL=1\n' "$(topico)" > "$TMP/esperado"
formato "$(topico)" && cmp -s "$ENV" "$TMP/esperado" || falla "5: cambió otras líneas"
grep -qF "ntfy://mi-pi.local:2586/$(topico)?display=Ayünka&secure=false" "$REGISTRO/qrencode.in" 2>/dev/null || falla "5: en http falta secure=false"
nueva; printf 'NTFY_TOPICO=tu-topico-secreto\n' > "$ENV"
correr
[ "$RC" = 0 ] && formato "$(topico)" || falla "5: el tópico de ejemplo debía reemplazarse sin preguntar"

# 6. sin qrencode lo dice, da el comando y sigue
nueva; RUTA="$TMP/bin"; correr; RUTA="$TMP/qr:$TMP/bin"
[ "$RC" = 0 ] || falla "6: sin qrencode debía salir 0 y salió $RC"
grep -q 'apt-get install -y qrencode' "$TMP/salida" || falla "6: no dice cómo instalar qrencode"

# 7. solo reinicia las unidades activas que leen avisos.env
unidades() {
  printf '[Service]\nEnvironmentFile=-/etc/ayunka/avisos/avisos.env\n' > "$RAIZ/etc/systemd/system/activo.service"
  printf '[Service]\nEnvironmentFile=/etc/ayunka/avisos/avisos.env\n' > "$RAIZ/etc/systemd/system/apagado.service"
  printf '[Service]\n# avisos.env\nEnvironmentFile=-/etc/ayunka/otro/otro.env\n' > "$RAIZ/etc/systemd/system/ajeno.service"
}
nueva; unidades; correr
[ "$(cat "$REGISTRO/systemctl" 2>/dev/null)" = "restart activo.service" ] || falla "7: debía reiniciar solo activo.service"
grep -q 'Reinicié: activo.service' "$TMP/salida" || falla "7: no dice cuáles reinició"
nueva; unidades; correr --sin-reiniciar
[ ! -e "$REGISTRO/systemctl" ] || falla "7: --sin-reiniciar reinició igual"

# 8. --servidor manda sobre el archivo; un servidor sin http se rechaza sin tocar nada
nueva
printf 'NTFY_SERVIDOR=https://ntfy.sh\nNTFY_TOPICO=tu-topico-secreto\n' > "$ENV"
correr --servidor http://mi-pi.local:2586/
[ "$RC" = 0 ] || falla "8: debía salir 0 y salió $RC"
grep -qx 'NTFY_SERVIDOR=http://mi-pi.local:2586' "$ENV" || falla "8: no escribió el servidor"
[ "$(grep -c '^NTFY_SERVIDOR=' "$ENV")" = 1 ] || falla "8: duplicó NTFY_SERVIDOR"
cp "$ENV" "$TMP/antes"; correr --si --servidor mi-pi.local
[ "$RC" != 0 ] && cmp -s "$ENV" "$TMP/antes" || falla "8: aceptó un servidor sin http"

# 9. instalar.sh deja el comando, ofrece correrlo en una terminal y desinstalar.sh lo quita
nueva; rm -rf "$RAIZ"
RAIZ="$RAIZ" bash "$AQUI/../instalar.sh" >"$TMP/salida" 2>&1 </dev/null || falla "9: el instalador falló"
CMD="$RAIZ/usr/local/bin/ayunka-crear-canal"
[ -x "$CMD" ] || falla "9: no instaló ayunka-crear-canal"
grep -q 'sudo ayunka-crear-canal' "$TMP/salida" || falla "9: el siguiente paso no es ayunka-crear-canal"
grep -q '\[S/n\]' "$TMP/salida" && falla "9: preguntó sin terminal"
env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" bash "$CMD" >"$TMP/salida" 2>&1 </dev/null || falla "9: el comando instalado falló"
grep -q 'Aviso enviado' "$TMP/salida" || falla "9: el comando instalado no usa ayunka-probar-aviso"
rm -rf "$RAIZ"
printf 'n\n' | RAIZ="$RAIZ" script -qec "bash '$AQUI/../instalar.sh'" /dev/null >"$TMP/salida" 2>&1
grep -q '\[S/n\]' "$TMP/salida" || falla "9: en una terminal no ofrece crear el canal"
grep -qx 'NTFY_TOPICO=tu-topico-secreto' "$ENV" || falla "9: con «n» creó el canal"
rm -rf "$RAIZ"
printf '\n\n' | env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" script -qec "bash '$AQUI/../instalar.sh'" /dev/null >"$TMP/salida" 2>&1
formato "$(topico)" || falla "9: con Enter no creó el canal"
RAIZ="$RAIZ" bash "$AQUI/../desinstalar.sh" >/dev/null 2>&1
[ ! -e "$CMD" ] || falla "9: desinstalar.sh no quitó ayunka-crear-canal"

# 10. con terminal y sin --si espera Enter antes del aviso de prueba; con --si o sin terminal, no
ESPERA='presiona Enter cuando ya estés suscrita'
linea() { grep -n "$1" "$TMP/salida" | head -n 1 | cut -d: -f1; }
nueva
printf '\n' | env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" script -qec "bash '$AQUI/../crear-canal.sh'" /dev/null >"$TMP/salida" 2>&1
E="$(linea "$ESPERA")"; A="$(linea 'Aviso enviado')"
[ -n "$E" ] && [ -n "$A" ] && [ "$E" -le "$A" ] || falla "10: en terminal no espera Enter antes del aviso"
env RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" script -qec "bash '$AQUI/../crear-canal.sh' --si" /dev/null >"$TMP/salida" 2>&1 </dev/null
grep -q "$ESPERA" "$TMP/salida" && falla "10: con --si esperó Enter"
nueva; correr
grep -q "$ESPERA" "$TMP/salida" && falla "10: sin terminal esperó Enter"

# 11. una línea con sangría o espacios también es un tópico existente
nueva
printf '  NTFY_SERVIDOR=https://%s\n\t NTFY_TOPICO = mi-topico-de-antes\n' "$PUBLICO" > "$ENV"; cp "$ENV" "$TMP/antes"
correr
[ "$RC" = 1 ] && cmp -s "$ENV" "$TMP/antes" || falla "11: pisó un tópico con sangría sin preguntar"
correr --si
[ "$RC" = 0 ] || falla "11: con --si debía salir 0 y salió $RC"
[ -e "$ENV.anterior" ] || falla "11: no guardó el anterior"
[ "$(grep -c 'NTFY_TOPICO' "$ENV")" = 1 ] && formato "$(topico)" || falla "11: quedó el tópico viejo en el archivo"

# 12. el ntfy_topic de printers.json manda sobre avisos.env: lo avisa sin imprimirlo
PJ() { mkdir -p "$RAIZ/etc/ayunka/vigilante"; printf '%s\n' "$1" > "$RAIZ/etc/ayunka/vigilante/printers.json"; }
nueva; PJ '{"ntfy_topic": "valor-del-vigilante", "printers": []}'; correr
grep -q 'printers.json' "$TMP/salida" && grep -q 'bórralo' "$TMP/salida" || falla "12: no avisa que el vigilante usa otro tópico"
grep -q 'valor-del-vigilante' "$TMP/salida" && falla "12: imprimió el valor"
nueva; PJ '{"ntfy_topic": "", "printers": []}'; correr
grep -q 'printers.json' "$TMP/salida" && falla "12: avisó con el ntfy_topic vacío"

# 13. si el instalador general va con --si, en una terminal tampoco pregunta
nueva; rm -rf "$RAIZ"
printf '\n\n' | env AYUNKA_SI=1 RAIZ="$RAIZ" REGISTRO="$REGISTRO" PATH="$RUTA" script -qec "bash '$AQUI/../instalar.sh'" /dev/null >"$TMP/salida" 2>&1
grep -q '\[S/n\]' "$TMP/salida" && falla "13: con AYUNKA_SI=1 preguntó"
grep -qx 'NTFY_TOPICO=tu-topico-secreto' "$ENV" || falla "13: con AYUNKA_SI=1 creó el canal"

if [ "$FALLAS" = 0 ]; then echo "CANAL_TEST_OK"; else echo "CANAL_TEST_FALLA ($FALLAS)"; exit 1; fi
