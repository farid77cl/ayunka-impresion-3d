# <img src="../../docs/imagenes/iconos/calculadora.svg" alt="" width="44" height="44" align="absmiddle"> calculadora

Calcula el costo y el precio sugerido de una pieza (impresión 3D, bordado o costura)

## Qué hace

![Captura de la calculadora con el desglose de una pieza de ejemplo](docs/captura.png)

Escribes los parámetros del taller (precio del kWh, mano de obra por hora, márgenes y precio del filamento por
material) y los datos de una pieza. La página muestra el desglose del costo (filamento, merma, electricidad,
amortización de la máquina, preparación y fallas) y el precio sugerido. Si falta un dato, dice qué falta en vez de
inventar un número. El botón «Leer un 3MF» llena las horas cuando el nombre del archivo las trae (`…_2h30m`).

## Qué NO hace

- No guarda clientes, productos ni cotizaciones: eso es de `studio`.
- No saca los gramos de un 3MF: se escriben a mano.
- No sube nada a ninguna nube: los parámetros quedan en el navegador (`localStorage`, clave `calculadora-v1`).

## Dónde corre

En el navegador, sin build. Hay que servirla por http, no con doble clic: la carpeta `calculadora/` y la carpeta
`_comun/` tienen que quedar hermanas.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| (nada) | — | — | — | No depende de nada externo. |
<!-- dependencias:fin -->

## Instalar

```
bash instalar.sh calculadora
```

Desde la raíz del repo, en una Debian recién instalada: no hay nada que instalar antes (solo necesita un navegador y
un servidor de archivos). Copia `calculadora/` y `_comun/` como carpetas hermanas en `$RAIZ/srv/portada` (con `RAIZ`
vacío: `/srv/portada`). Se puede repetir: deja el mismo resultado y nunca pisa un `config.js` que ya exista.
`bash instalar.sh --plan calculadora` muestra los comandos sin ejecutar nada.

**Cómo abrirla ya instalada.** Cuando el módulo `tablero` esté instalado, la sirve él. Mientras tanto, sirve la carpeta
tú mismo y abre la dirección en el navegador (no sirve el doble clic):

```
cd /srv/portada && python3 -m http.server 8000
# abre http://<nombre o IP de tu Pi>:8000/calculadora/
```

Para usarla sin instalar, desde `modulos/`: `python3 -m http.server` y abrir `http://localhost:8000/calculadora/`.
Solo la carpeta (sin el instalador): `bash modulos/calculadora/instalar.sh [destino]`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh calculadora`, sobre una Debian 13 recién instalada):

```bash
# el instalador del módulo
sudo bash modulos/calculadora/instalar.sh
```

Este módulo no necesita instalar nada antes.
<!-- instalacion:fin -->

## Configurar

No necesita configuración. Los parámetros se editan en la propia página y se guardan en el navegador.

## Probar que funciona

```
node --test 'modulos/calculadora/tests/*.test.js'
node herramientas/probar_navegador.mjs calculadora -
```

El segundo comando imprime `NAVEGADOR_OK calculadora`.

## Desinstalar

```
bash modulos/calculadora/desinstalar.sh [destino] [--todo]
```

Borra `calculadora/` y deja su `config.js` si existe; con `--todo` lo borra también. `_comun/` se borra solo si ningún
otro módulo del destino la sigue usando. Los parámetros guardados siguen en el navegador hasta que se borren sus
datos del sitio.

## Problemas conocidos

- Con doble clic (`file://`) la página muestra un aviso en vez de la calculadora: hay que usar `python3 -m http.server`.
- Un 3MF cuyo nombre no trae las horas no llena nada; los gramos nunca se leen del archivo.
- Las fuentes Outfit y Sacramento no se descargan: sin ellas la página usa la fuente del sistema.
