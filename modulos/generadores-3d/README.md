# <img src="../../docs/imagenes/iconos/generadores-3d.svg" alt="" width="44" height="44" align="absmiddle"> generadores-3d

Genera llaveros 3MF multicolor, arma pedidos desde plantillas y convierte un 3MF en un perfil de Creality Print

## Qué hace

![Captura de la vista Plantillas con un llavero azul que dice LUNA, de ejemplo, en el visor 3D](docs/captura.png)

Una página con tres vistas, que se cambian con el menú de arriba (`#disenos3d`, `#plantillas`, `#perfiles`):

- **Personalizados 3D:** elige un modelo (hoy, un llavero publicitario con placa, texto, argolla y bolsillo opcional
  para un chip NFC), edita sus textos, ve la pieza en 3D y descarga el 3MF multicolor.
- **Plantillas:** un pedido en un minuto. La pantalla se arma sola desde un archivo JSON (variante, nombre, teléfono para
  un QR, colores), muestra la pieza en vivo y descarga el 3MF con la pausa de cambio de color ya puesta. El catálogo
  trae una plantilla de ejemplo, `llavero-ejemplo` (placa con marco, nombre, bolsillo para un sticker NFC y QR
  opcional); las plantillas con diseño propio se agregan aparte (`plantillas/README.md`).
- **Perfiles:** lee un 3MF, mide el grosor de pared y el detalle más fino, y a partir de unas metas (rapidez,
  resistencia, acabado) arma un perfil de proceso `.creality_printer` para la K2 con el porqué de cada cambio.

## Qué NO hace

- No guarda clientes, pedidos ni precios: eso es de `studio` y de `calculadora`.
- No manda nada a la impresora ni corta el G-code: el 3MF se abre en Creality Print.
- No sube nada a ninguna nube: todo se calcula en el navegador.
- No trae plantillas con diseño propio del taller: solo el motor y una plantilla genérica de ejemplo.

## Dónde corre

En el navegador, sin build. Hay que servirla por http, no con doble clic: las carpetas `generadores-3d/` y `_comun/`
tienen que quedar hermanas. Las bibliotecas three.js, opentype.js, clipper-lib y qrcode-generator se cargan desde una
CDN, con versión fija y comprobación `sha384`, así que hace falta conexión a internet.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| three.js | cdn | sí | r128 | https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js |
| opentype.js | cdn | sí | 1.3.4 | https://cdnjs.cloudflare.com/ajax/libs/opentype.js/1.3.4/opentype.min.js |
| clipper-lib | cdn | sí | 6.4.2 | https://cdn.jsdelivr.net/npm/clipper-lib@6.4.2/clipper.js |
| qrcode-generator | cdn | sí | 1.4.4 | https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js |
<!-- dependencias:fin -->

## Instalar

```
bash instalar.sh generadores-3d
```

Desde la raíz del repo, en una Debian recién instalada: no hay nada que instalar antes (solo necesita un navegador y
un servidor de archivos). Copia `generadores-3d/` y `_comun/` como carpetas hermanas en `$RAIZ/srv/portada` (con `RAIZ`
vacío: `/srv/portada`). Se puede repetir: deja el mismo resultado. `bash instalar.sh --plan generadores-3d` muestra los
comandos sin ejecutar nada.

**Cómo abrirla ya instalada.** Cuando el módulo `tablero` esté instalado, la sirve él. Mientras tanto, sirve la carpeta
tú mismo y abre la dirección en el navegador (no sirve el doble clic):

```
cd /srv/portada && python3 -m http.server 8000
# abre http://<nombre o IP de tu Pi>:8000/generadores-3d/
```

Para usarla sin instalar, desde `modulos/`: `python3 -m http.server` y abrir `http://localhost:8000/generadores-3d/`.
Solo la carpeta (sin el instalador): `bash modulos/generadores-3d/instalar.sh [destino]`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh generadores-3d`, sobre una Debian 13 recién instalada):

```bash
# el instalador del módulo
sudo bash modulos/generadores-3d/instalar.sh
```

Este módulo no necesita instalar nada antes.
<!-- instalacion:fin -->

## Configurar

No necesita configuración. Las plantillas se anotan en `plantillas/catalogo.json`.

## Probar que funciona

```
node --test 'modulos/generadores-3d/tests/*.test.js'
node herramientas/probar_navegador.mjs generadores-3d disenos3d
```

El segundo comando imprime `NAVEGADOR_OK generadores-3d`. Las pruebas bajan las cuatro bibliotecas de la CDN una vez a
`tests/.cache/` y comprueban su `sri` contra `modulo.json`. Ninguna prueba se salta. Con
`PLANTILLA_PROPIA=<ruta a su .json>` se revisa además una plantilla propia del taller.

## Desinstalar

```
bash modulos/generadores-3d/desinstalar.sh [destino] [--todo]
```

Borra `generadores-3d/`; `_comun/` se borra solo si ningún otro módulo del destino la sigue usando.

## Problemas conocidos

- Con doble clic (`file://`) la página muestra un aviso en vez de las vistas: hay que usar `python3 -m http.server`.
- Sin internet no cargan las bibliotecas de la CDN y las vistas no funcionan.
- Una plantilla con un parámetro de texto debe citar sus fuentes con la ruta desde la página, por ejemplo
  `../_comun/fuentes/Fredoka-Bold.ttf`.
- El perfil de impresora incrustado es el de la K2 de 0.4 mm; para otra máquina hay que regenerarlo (ver
  `js/perfil-impresora-k2.js`).
