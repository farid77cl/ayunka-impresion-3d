#!/usr/bin/env bash
# Desinstala modulo_prueba. Deja la configuración salvo con --todo.
set -euo pipefail
RAIZ="${RAIZ:-}"
if [ "${SIN_SYSTEMCTL:-0}" != "1" ]; then
  systemctl disable --now modulo-prueba.service || true
fi
rm -f "$RAIZ/etc/systemd/system/modulo-prueba.service"
rm -rf "$RAIZ/opt/ayunka/modulo_prueba"
if [ "${1:-}" = "--todo" ]; then rm -rf "$RAIZ/etc/ayunka/modulo_prueba"; fi
echo "modulo_prueba desinstalado"
