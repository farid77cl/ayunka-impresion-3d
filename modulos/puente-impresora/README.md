# <img src="../../docs/imagenes/iconos/puente-impresora.svg" alt="" width="44" height="44" align="absmiddle"> puente-impresora

Lee el estado de la K2 por WebSocket y lo escribe en Supabase para la vista Historial K2 de Studio.

## Qué hace

```mermaid
flowchart LR
  k2["Impresora K2<br/>WebSocket :9999"] -- "estado, capa, progreso" --> puente["puente-impresora<br/>k2-puente.js"]
  puente -- "inicia sesión con la cuenta del taller" --> sb[("Supabase<br/>impresora_estado")]
  sb --> studio["Studio<br/>vista Historial K2"]
```

Se conecta a la K2 (`ws://<ip>:9999`, subprotocolo `wsslicer`) y, cada vez que la impresora informa algo, escribe en la
tabla `impresora_estado` una fila por `espacio` con `estado` (`preparando`, `imprimiendo`, `detenida` o `pausada`),
`capa_actual`, `capa_total` y `progreso` (0 a 100). Studio lee esa fila y muestra la impresión en vivo, aunque Studio
corra en un navegador fuera de tu red. Escribe como mucho una vez cada 3 segundos, y si la K2 se apaga o cambia de
dirección reintenta con una espera creciente (hasta 30 segundos) sin caerse.

Entra a Supabase con **la cuenta del taller** (la misma de Studio): la llave pública más un correo y una contraseña.
Así rigen las reglas de seguridad por fila del módulo [nube](../nube/README.md).

## Qué NO hace

- No controla la impresora: no pausa, no detiene ni manda trabajos; solo lee.
- No guarda el historial de impresiones: eso es del módulo `historial`. Aquí solo hay el estado de ahora mismo.
- No trae la tabla ni la cuenta: las crea el módulo [nube](../nube/README.md) y tu proyecto de [Supabase](../../docs/servicios/supabase.md).
- No guarda ninguna credencial real en este repo: viven solo en tu `config.json`, que Git ignora.

## Dónde corre

En un equipo que vea a la K2 en la red local: la Raspberry Pi (servicio `k2-puente`) o un PC con Windows
(`arrancar.bat`). Solo sirve con la impresora K2.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| nube | módulo | sí | — | trae la tabla impresora_estado donde el puente escribe el estado |
| node | runtime | sí | ≥ 22.23.5 | corre el puente |
| @supabase/supabase-js | npm | sí | 2.120.1 | inicia sesión y escribe en Supabase |
| ws | npm | sí | 8.23.4 | habla por WebSocket con la K2 |
| supabase | servicio | sí | — | guarda el estado de la impresora y la cuenta del taller con la que el puente entra |
<!-- dependencias:fin -->

## Instalar

**Debian o Raspberry Pi** (con `sudo`, desde la raíz del repo):

```
bash instalar.sh puente-impresora
```

Instala Node si falta, las dependencias con `npm ci`, el servicio `k2-puente` y deja `/etc/ayunka/puente-impresora/config.json`
(si ya existe, no lo toca). Se puede repetir sin que cambie nada.

**Windows** (con [Node 22](https://nodejs.org/) instalado), en una terminal dentro de esta carpeta:

```
npm ci
copy config.example.json config.json
```

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh puente-impresora`, sobre una Debian 13 recién instalada):

```bash
# Primero el módulo 'nube', que este necesita:
bash instalar.sh nube
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends ca-certificates curl xz-utils
# node
case "$(uname -m)" in
  x86_64)  F=node-v22.24.0-linux-x64.tar.xz; S=d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2 ;;
  aarch64) F=node-v22.24.0-linux-arm64.tar.xz; S=2c80687029b236cb3db838be270e061391b6cee0bf32ac9aa303a3f15c405152 ;;
  *) F=; S= ;;
esac
T="$(mktemp)" && [ -n "$F" ] && curl -fsSL "https://nodejs.org/dist/v22.24.0/$F" -o "$T" && echo "$S  $T" | sha256sum -c - && sudo mkdir -p /usr/local && sudo tar -xJf "$T" -C /usr/local --strip-components=1 --no-same-owner && rm -f "$T" || { echo "No se instaló Node: falló la arquitectura, la descarga o el sha256." >&2; rm -f "$T"; false; }
# npm
(cd modulos/puente-impresora && npm ci)
# el instalador del módulo
sudo bash modulos/puente-impresora/instalar.sh
```

Servicio externo obligatorio: [supabase](../../docs/servicios/supabase.md): guarda el estado de la impresora y la cuenta del taller con la que el puente entra.
<!-- instalacion:fin -->

## Configurar

Edita `config.json` (en la Pi, `sudo nano /etc/ayunka/puente-impresora/config.json`; en Windows, el que está junto a
`k2-puente.js`):

```json
{
  "impresoraIp": "192.0.2.10",
  "espacio": "ayunka",
  "supabaseUrl": "https://tu-proyecto.supabase.co",
  "supabaseKey": "tu-llave-publica",
  "correo": "correo-de-la-cuenta-del-taller",
  "contrasena": "contrasena-de-la-cuenta-del-taller"
}
```

- `impresoraIp`: la dirección de la K2 en tu red.
- `espacio`: el mismo que usas en los ajustes de Studio.
- `supabaseUrl` y `supabaseKey`: la dirección del proyecto y su llave **pública** (*Project Settings → API*).
- `correo` y `contrasena`: la cuenta del taller, la misma con la que entras a Studio.

**El archivo guarda una contraseña**: no lo subas a ningún repositorio (por eso `config.json` está en `.gitignore`).

**Modo heredado con llave de servicio.** Si en vez de la cuenta pones `"supabaseServiceKey"`, el puente sigue funcionando
y avisa al arrancar. Esa llave se salta la seguridad por fila (RLS) y da acceso total al proyecto, así que úsala solo
en un equipo de confianza y pasa a la cuenta del taller en cuanto puedas. Si el archivo no trae ni la cuenta ni esa
llave, el puente sale con código 2 y un mensaje en español.

**Pasar del modo heredado a la cuenta.** Lo que escribió la llave de servicio queda sin dueño, y la cuenta no puede
cambiar ni borrar una fila ajena: tras el cambio, cada escritura falla con «No se pudo escribir en Supabase». Se
arregla una sola vez, borrando esa fila en el editor SQL de Supabase (el puente la vuelve a crear con tu cuenta como
dueña; cambia `ayunka` por tu `espacio`):

```sql
delete from ayunka.impresora_estado where espacio = 'ayunka' and dueno is null;
```

Otra ruta para la configuración: `node k2-puente.js --config <ruta>` o la variable `AYUNKA_PUENTE_CONFIG`.

## Probar que funciona

Mirar los mensajes crudos de la K2, sin escribir nada en Supabase:

```
node k2-puente.js --debug
```

Con la cuenta ya configurada, en la Pi:

```
sudo systemctl restart k2-puente
journalctl -u k2-puente -f
```

Debe decir «Conectado a la K2» y «Sesión iniciada con la cuenta del taller». En Windows, ejecuta `arrancar.bat`: todo
queda en `registro.log`. Para que arranque con Windows, pon un acceso directo a `arrancar.bat` en la carpeta de Inicio
(`shell:startup`). Pruebas del módulo:

```
node --test 'modulos/puente-impresora/tests/*.test.js'
```

## Desinstalar

```
bash modulos/puente-impresora/desinstalar.sh          # quita el servicio y el código, deja config.json
bash modulos/puente-impresora/desinstalar.sh --todo   # borra también config.json
```

## Problemas conocidos

- «Falta … copia config.example.json a config.json»: crea el archivo como arriba. El servicio no se reintenta solo
  con este error; corrígelo y reinicia.
- «No se pudo iniciar sesión en Supabase»: revisa `correo`, `contrasena` y que la cuenta exista en tu proyecto. El
  puente reintenta cada vez más lento (hasta 30 s) sin caerse.
- «No se pudo escribir en Supabase» en cada intento, con un error de seguridad por fila: la fila de tu `espacio` la
  escribió antes la llave de servicio y no tiene dueño. Bórrala una vez, como se explica en «Configurar»
  (`delete from ayunka.impresora_estado where espacio = 'ayunka' and dueno is null;`).
- «Error de WebSocket» y «Reintentando»: la K2 está apagada o `impresoraIp` cambió; en cuanto vuelva, se reconecta sola.
- Solo el estado `imprimiendo` está confirmado contra una K2 real; `preparando`, `detenida` y `pausada` salen del
  proyecto de referencia [`ha_creality_ws`](https://github.com/3dg1luk43/ha_creality_ws).
