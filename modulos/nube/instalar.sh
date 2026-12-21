#!/usr/bin/env bash
# «Instala» el módulo nube: no toca ninguna base de datos ni pide ninguna llave. Solo dice dónde está
# esquema.sql y qué hacer en el editor SQL de Supabase. Sirve para repetirlo: no cambia nada.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
cat <<TXT
El módulo nube es un esquema de base de datos, no un programa: no hay nada que instalar en este equipo.

El esquema está en:
  $AQUI/esquema.sql

Solo para un proyecto nuevo de Supabase, nunca sobre una base en uso. Pasos:
  1. Crea un proyecto en https://supabase.com/ (guía: docs/servicios/supabase.md).
  2. Abre el editor SQL del proyecto (SQL Editor), pega todo el contenido de esquema.sql y pulsa Run.
  3. En Project Settings > API > Exposed schemas agrega «ayunka» y guarda.
  4. En Authentication crea tu cuenta (correo y clave) y cierra el registro abierto.
  5. En Storage comprueba que existe el bucket «archivos».
TXT
exit 0
