#!/usr/bin/env bash
# Desinstala el módulo avisos: quita los dos comandos y deja avisos.env (tu tópico), salvo con --todo.
# Uso: bash desinstalar.sh [--todo]
# Respeta RAIZ (prefijo, por defecto vacío).
set -euo pipefail
RAIZ="${RAIZ:-}"
CONF="$RAIZ/etc/ayunka/avisos"

rm -f "$RAIZ/usr/local/bin/ayunka-probar-aviso" "$RAIZ/usr/local/bin/ayunka-crear-canal"
if [ "${1:-}" = "--todo" ]; then
  rm -rf "${CONF:?}"
  rmdir "$RAIZ/etc/ayunka" 2>/dev/null || true
  echo "avisos quitado, con su configuración"
else
  echo "avisos quitado; la configuración sigue en $CONF (usa --todo para borrarla)"
fi
