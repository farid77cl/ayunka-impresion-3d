# <img src="../../docs/imagenes/iconos/avisos.svg" alt="" width="44" height="44" align="absmiddle"> avisos

Guarda a qué tópico de ntfy mandan sus avisos al celular los módulos de la Pi, y trae un comando para probarlo.

## Qué hace

```mermaid
flowchart LR
  vig["vigilante"] -- "lee NTFY_SERVIDOR y NTFY_TOPICO" --> env[("avisos.env")]
  stock["stock-tiendas"] -- "lee NTFY_SERVIDOR y NTFY_TOPICO" --> env
  env --> srv["servidor ntfy"]
  srv -- "aviso" --> app["app ntfy en el celular"]
```

Es un archivo de configuración, `/etc/ayunka/avisos/avisos.env`, con dos líneas: la dirección del servidor de ntfy y
tu tópico. Los módulos `vigilante` y `stock-tiendas` lo leen cuando tienen algo que contarte. Además instala el
comando `ayunka-probar-aviso`, que manda «Prueba de avisos» y termina bien solo si el servidor responde 200.

## Qué NO hace

- No manda avisos por su cuenta: solo los mandan los módulos que lo leen.
- No instala el servidor ntfy ni la app del celular: mira [ntfy](../../docs/servicios/ntfy.md).
- No guarda ningún tópico real en este repo: el tuyo vive solo en `/etc/ayunka/avisos/avisos.env`.

## Dónde corre

En la Pi, o en cualquier Debian donde corran los módulos que mandan avisos.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| curl | apt | sí | — | manda el aviso de prueba al servidor de ntfy |
| ntfy | servicio | sí | — | es el servidor que recibe el aviso y lo reenvía a la app del celular (el público ntfy.sh o uno propio) |
<!-- dependencias:fin -->

## Instalar

```
bash instalar.sh avisos
```

Crea `/etc/ayunka/avisos/avisos.env` con el tópico de ejemplo (si ya existe, no lo toca) y deja el comando
`ayunka-probar-aviso`. Se puede repetir sin que cambie nada.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh avisos`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends curl
# el instalador del módulo
sudo bash modulos/avisos/instalar.sh
```

Servicio externo obligatorio: [ntfy](../../docs/servicios/ntfy.md): es el servidor que recibe el aviso y lo reenvía a la app del celular (el público ntfy.sh o uno propio).
<!-- instalacion:fin -->

## Configurar

**El tópico es una contraseña.** En ntfy cualquiera que sepa el nombre de un tópico puede leer sus avisos y escribir
en él. Por eso no uses uno corto ni adivinable (`avisos`, tu nombre): invéntalo largo y al azar. Con este comando sale
uno de 24 letras y números, listo para copiar:

```
tr -dc 'a-z0-9' </dev/urandom | head -c 24; echo
```

Abre el archivo y pon tu tópico en lugar del de ejemplo:

```
sudo nano /etc/ayunka/avisos/avisos.env
```

```
NTFY_SERVIDOR=https://ntfy.sh
NTFY_TOPICO=tu-topico-secreto
```

No lo compartas ni lo subas a ningún repositorio.

**Reinicia lo que ya esté corriendo.** El vigilante y el asistente leen `avisos.env` solo al arrancar. Después de
cambiarlo, reinicia los que tengas instalados (las tiendas no: leen el archivo en cada pasada):

```
sudo systemctl restart k2-vigilante
sudo systemctl restart k2-asistente
```

**La app en el celular** (Android e iOS): instala «ntfy» desde Play Store, F-Droid o App Store, toca «+», escribe el
mismo tópico y deja el servidor `ntfy.sh`. Desde ese momento el teléfono muestra cada aviso.

**Un servidor propio.** Con `NTFY_SERVIDOR=https://ntfy.sh` tus avisos pasan por un servidor ajeno. Si prefieres que
no salgan de tu red, instala el servidor ntfy en la Pi con Docker (pasos en [ntfy](../../docs/servicios/ntfy.md)),
cambia `NTFY_SERVIDOR` por su dirección y en la app activa «Usar otro servidor».

## Probar que funciona

```
sudo ayunka-probar-aviso
```

Lleva `sudo` porque `avisos.env` es legible solo por el administrador (guarda tu tópico).

Debe decir «Aviso enviado» y el celular mostrar «Prueba de avisos». Para probar el script sin celular ni red:

```
bash modulos/avisos/tests/probar_aviso.test.sh
```

Imprime `AVISOS_TEST_OK`: levanta un servidor falso y comprueba que el aviso llega al tópico y que el comando falla
con un mensaje claro si falta el archivo, falta una variable o el tópico sigue siendo el de ejemplo.

## Desinstalar

```
bash modulos/avisos/desinstalar.sh          # quita el comando y deja avisos.env
bash modulos/avisos/desinstalar.sh --todo   # borra también avisos.env
```

## Problemas conocidos

- «El tópico sigue siendo el de ejemplo»: edita `avisos.env` como arriba; el comando no manda nada con el de ejemplo.
- «No pude conectar»: revisa `NTFY_SERVIDOR` y que la Pi tenga salida a internet (o a tu servidor propio).
- Dice «Aviso enviado» y el celular no muestra nada: el tópico de la app no es exactamente el mismo; se distingue entre mayúsculas y minúsculas.
- El comando solo muestra las tres primeras letras del tópico, a propósito: es una contraseña.
