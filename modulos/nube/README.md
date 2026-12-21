# <img src="../../docs/imagenes/iconos/nube.svg" alt="" width="44" height="44" align="absmiddle"> nube

El esquema de Supabase que comparten Studio, el puente de la impresora y el flujo del historial.

## Qué hace

```mermaid
flowchart LR
  studio["studio (navegador)"] -- "lee y escribe fichas, con sesión" --> esq[("esquema ayunka")]
  puente["puente-impresora"] -- "escribe el estado vivo, con la cuenta del taller" --> esq
  esq -- "estado de la impresora, con sesión" --> studio
  n8n["flujo n8n del historial"] -- "escribe historial.json y bandeja.json" --> bucket[("bucket archivos")]
  bucket -. "lectura con sesión" .-> studio
```

Es un solo archivo SQL, `esquema.sql`, que se pega una vez en el editor SQL de Supabase y deja listo:

- el esquema `ayunka` con la cabecera `espacios`, una tabla por colección de Studio y `impresora_estado`;
- seguridad por filas (RLS) activada en todas ellas: cada fila lleva su dueño y cada cuenta ve solo las suyas;
- el bucket privado `archivos`, donde el flujo del historial deja sus archivos;
- la publicación de cambios en vivo para que Studio se actualice cuando otro equipo guarda.

**Solo para proyectos nuevos, nunca sobre una base en uso.** El archivo crea su propio esquema y se puede correr dos
veces sin error, pero no está pensado para convivir con otras tablas ni para migrar datos ajenos.

## Qué NO hace

- No instala nada en tu equipo ni se conecta a Supabase: el SQL lo pegas y lo corres tú.
- No crea tu cuenta ni guarda ninguna llave: el correo y la clave los pones tú en Authentication y en Ajustes de Studio.
- No es para varios talleres en un mismo proyecto: es un proyecto de Supabase por taller, y los equipos del taller comparten la misma cuenta.
- No trae el flujo n8n del historial: ese vive en el módulo `historial`.

## Dónde corre

En tu propio proyecto de [Supabase](../../docs/servicios/supabase.md), en la nube. Este módulo es solo el archivo SQL.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| supabase | servicio | sí | — | es la base de datos donde se pega esquema.sql; sin un proyecto de Supabase este módulo no sirve |
<!-- dependencias:fin -->

## Instalar

```
bash instalar.sh nube
```

No instala nada en el equipo: imprime dónde está `esquema.sql` y los pasos en el editor SQL de Supabase. Se puede
repetir sin que cambie nada. Los pasos, en orden:

1. Crea un proyecto **nuevo** en Supabase.
2. En *SQL Editor* pega todo `esquema.sql` y pulsa *Run*. Si lo corres otra vez, no da error.
3. En *Project Settings → API → Exposed schemas* agrega `ayunka` y guarda.
4. En *Authentication* crea tu cuenta (correo y clave) y cierra el registro abierto.
5. En *Storage* comprueba que existe el bucket `archivos`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh nube`, sobre una Debian 13 recién instalada):

```bash
# el instalador del módulo
sudo bash modulos/nube/instalar.sh
```

Este módulo no necesita instalar nada antes.

Servicio externo obligatorio: [supabase](../../docs/servicios/supabase.md): es la base de datos donde se pega esquema.sql; sin un proyecto de Supabase este módulo no sirve.
<!-- instalacion:fin -->

## Configurar

En Studio, el `config.js` lleva la dirección y la llave **pública** de tu proyecto (nunca la de servicio):

```js
supabase: { url: 'https://tu-proyecto.supabase.co', clave: 'tu-llave-publica', bucket: 'archivos' }
```

El correo y la clave de la cuenta se escriben en Ajustes de Studio. La llave de servicio solo la usa el
flujo n8n del historial (y el `puente-impresora` en su modo heredado), en su propia configuración.

**Quién ve qué, en palabras simples.** Cada fila se guarda con una columna `dueno`, que se llena sola con la cuenta que
la crea; no hay que enviarla. Una cuenta solo ve, cambia y borra las filas que son suyas. Si dos aparatos usan la misma
cuenta (lo normal en un taller), ven lo mismo. Si alguien más se registra en tu proyecto, no ve nada tuyo. Aun así,
**cierra el registro abierto** en Authentication. El estado de la impresora lo escribe el puente entrando con la
cuenta del taller, así que esa fila también es de esa cuenta; solo en el modo heredado (llave de servicio) se guarda sin
dueño y la ve cualquier cuenta con sesión. El bucket `archivos` las cuentas solo lo
leen; lo escribe el flujo n8n con la llave de servicio.

Qué usa cada llamada, y de dónde sale cada fila. «Código» = lo leí en el código de este repo o de los módulos
hermanos; «Supuesto» = no pude leerlo, lo deduje.

| Tabla o ruta | Columnas | Quién y cómo | Origen |
|---|---|---|---|
| `espacios` | `espacio` (clave), `params` jsonb, `actualizado` (ms desde 1970), `por_quien`, `motivo`, `dueno` | studio: `select`, `upsert` | Código (`modulos/studio/js/nube.js`) |
| `productos`, `filamentos`, `clientes`, `pedidos`, `ventas`, `gastos`, `bandejas`, `cotizaciones`, `disenos3d`, `movimientos` | `espacio`, `id` (clave conjunta), `actualizado`, `ficha` jsonb, `dueno` | studio: `select id,ficha`, `upsert`, `select ficha` por `id` | Código (`nube.js`; lista de `COLECCIONES` en `js/db.js`) |
| `impresora_estado` | `espacio` (clave), `estado`, `capa_actual`, `capa_total`, `progreso` (0 a 100), `actualizado`, `dueno` (se llena sola con la cuenta del puente; vacío solo con la llave de servicio) | puente-impresora: `upsert` con la cuenta del taller (excepción heredada: llave de servicio). studio: `select` | Código (`k2-puente.js`, `nube.js`) |
| Cambios en vivo | las 11 tablas de arriba, filtradas por `espacio` | studio: suscripción `postgres_changes` | Código (`nube.js`) |
| Inicio de sesión | cuenta de Authentication | studio: `signInWithPassword` | Código (`nube.js`) |
| Bucket `archivos` | ruta `impresion/historial.json` | flujo n8n escribe; studio no lo lee hoy | Código solo para el nombre del bucket (`config.example.js`) y la ruta (comentario de `enviar_historial.sh`); el resto, supuesto |
| Bucket `archivos` | ruta `impresion/bandeja.json` | flujo n8n escribe | Supuesto: ningún código que pude leer la nombra; asumo la misma carpeta que `historial.json` |

El flujo n8n no estaba disponible al escribir esto (vive en el equipo de su dueña): el bucket es privado, la cuenta con
sesión puede leer y la llave de servicio del flujo escribe. Si tu flujo usa otra ruta, no hace falta cambiar el
esquema: el bucket vale para cualquier ruta.

## Probar que funciona

Una Debian 13 no deja instalar con `pip` en el sistema, así que van en un entorno virtual. Desde la raíz del repo:

```
sudo apt-get install -y python3-venv
python3 -m venv .venv
.venv/bin/pip install -r herramientas/requirements-dev.txt
.venv/bin/python -m pytest herramientas/tests/test_nube.py -q -p no:cacheprovider
```

Esa prueba revisa el archivo SQL (cada política precedida de su `drop policy if exists`, RLS en cada tabla). Para
probarlo de verdad, corre `esquema.sql` dos veces en un `postgres:16` desechable con un esquema `auth` y roles
`authenticated`, `anon` y `service_role` de mentira: las dos veces deben terminar sin errores. En tu proyecto, con el
esquema expuesto, esto debe responder un JSON y no un error:

```
curl -s -H "apikey: tu-llave-publica" -H "Accept-Profile: ayunka" https://tu-proyecto.supabase.co/rest/v1/
```

## Desinstalar

```
bash modulos/nube/desinstalar.sh
```

No hay nada instalado en tu equipo. El script solo muestra, como texto, el SQL que quita el esquema `ayunka` y el
bucket, y no lo ejecuta (el bucket se vacía desde el panel de Supabase o con la API de Storage, no con SQL): borrarlos es manual y **destructivo** (se pierden todos los datos guardados en ellos).

## Problemas conocidos

- Si Studio dice «no pude entrar» o las tablas no responden, falta agregar `ayunka` en *Exposed schemas*.
- Cada cuenta ve solo sus filas: si cambias de cuenta, los datos de la anterior no aparecen. Usa la misma en todos tus equipos y cierra el registro abierto.
- La llave de servicio se salta las políticas: nunca va en el navegador.
- Si los cambios en vivo no llegan, el proyecto no tiene la publicación `supabase_realtime`; Studio sigue funcionando y
  actualiza al guardar.
