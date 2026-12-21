#!/usr/bin/env bash
# Lógica común de instalar y desinstalar los módulos de navegador. No se ejecuta sola: cada
# módulo la carga con `source` desde su instalar.sh / desinstalar.sh.
#
# Los módulos quedan como carpetas hermanas en el destino (destino/<modulo>, destino/_comun),
# igual que en modulos/, para que las rutas relativas ../_comun/ funcionen en los dos sitios.

# instalar_navegador <modulo> <carpeta-modulos-origen> <destino>
instalar_navegador() {
  local modulo="$1" origen="$2" destino="$3" guardado
  [ -d "$origen/$modulo" ] || { echo "no existe $origen/$modulo" >&2; return 1; }
  [ -d "$origen/_comun" ] || { echo "no existe $origen/_comun" >&2; return 1; }
  mkdir -p "$destino"
  guardado="$(mktemp)"
  if [ -f "$destino/$modulo/config.js" ]; then cp "$destino/$modulo/config.js" "$guardado"; else : > "$guardado.vacio"; fi
  rm -rf "${destino:?}/$modulo" "${destino:?}/_comun"
  cp -r "$origen/$modulo" "$destino/$modulo"
  cp -r "$origen/_comun" "$destino/_comun"
  rm -rf "$destino/$modulo/tests" "$destino/$modulo/docs" "$destino/$modulo/nginx" "$destino/_comun/tests"
  # una configuración que ya existía nunca se pisa; y la del árbol de desarrollo nunca se copia
  rm -f "$destino/$modulo/config.js"
  if [ ! -f "$guardado.vacio" ]; then cp "$guardado" "$destino/$modulo/config.js"; fi
  rm -f "$guardado" "$guardado.vacio"
  echo "instalado $modulo en $destino"
}

# desinstalar_navegador <modulo> <destino> <todo: 1 o 0>
desinstalar_navegador() {
  local modulo="$1" destino="$2" todo="$3" d otro_usa=0
  if [ -d "$destino/$modulo" ]; then
    if [ "$todo" = "1" ]; then
      rm -rf "${destino:?}/$modulo"
    else
      find "$destino/$modulo" -mindepth 1 ! -name config.js -delete 2>/dev/null || true
      find "$destino/$modulo" -mindepth 1 -type d -empty -delete 2>/dev/null || true
      [ -f "$destino/$modulo/config.js" ] || rmdir "$destino/$modulo" 2>/dev/null || true
    fi
  fi
  # _comun se queda mientras otra carpeta del destino la siga citando
  if [ -d "$destino/_comun" ]; then
    for d in "$destino"/*/; do
      d="${d%/}"
      case "$(basename "$d")" in _comun|"$modulo") continue ;; esac
      if grep -rqs --include='*.html' --include='*.js' -F '../_comun/' "$d"; then otro_usa=1; break; fi
    done
    [ "$otro_usa" = "1" ] || rm -rf "${destino:?}/_comun"
  fi
  rmdir "$destino" 2>/dev/null || true
  echo "desinstalado $modulo de $destino"
}
