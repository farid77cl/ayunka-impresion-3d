#!/usr/bin/env bash
# El módulo nube no instala nada en este equipo, así que no hay nada que quitar aquí. Quitar el
# esquema de Supabase es manual y DESTRUCTIVO: borra todos los datos guardados en él. Este script
# solo muestra el SQL como texto, no lo ejecuta ni se conecta a ninguna base.
set -euo pipefail
cat <<'TXT'
No hay nada que desinstalar en este equipo.

Para quitar el esquema de tu proyecto de Supabase (borra TODOS sus datos, sin vuelta atrás), copia
esto en el editor SQL solo si estás segura de lo que haces:

  drop schema ayunka cascade;

Las políticas del bucket también se quitan a mano, con el mismo editor SQL:

  drop policy if exists archivos_lectura on storage.objects;

Los archivos del bucket «archivos» no se borran con SQL (Supabase lo rechaza). Vacíalo desde el panel:
Storage, bucket «archivos», selecciona todo y borra; o con la API de Storage (vaciar el bucket).
Después borra el bucket desde el mismo panel.
TXT
exit 0
