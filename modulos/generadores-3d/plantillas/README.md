# Plantillas

Cada archivo `<id>.json` de esta carpeta es un producto personalizable (formato
`plantilla/1`). La pantalla **Plantillas** de la app se arma sola desde el JSON: no se
programa una pantalla por producto.

| Plantilla | Qué se personaliza |
|---|---|
| `llavero-ejemplo` | variante azul/rosa, nombre, teléfono para el QR del reverso (plantilla genérica de ejemplo) |

Las plantillas con diseño propio del taller se instalan aparte, con su `.json` junto a `catalogo.json`.

## Qué trae una plantilla

- **`variantes`**: cada una con sus colores por rol, su lista de carretes (`filamentos`) y
  su **perfil** de Creality ya armado para esa cantidad de carretes.
- **`piezas`**: en el orden de los part id del 3MF. La parte FIJA viene como figuras 2D
  (`figs`) con su altura (`z`). `soloSi` / `figsSi` las prenden o cambian según un
  parámetro. El `negative_part` (bolsillo del chip) va **siempre último**.
- **`parametros`**: lo que la usuaria edita. Tipos: `texto` (se ajusta solo a su `zona`,
  con trazo mínimo), `telefono-qr`, `interruptor` (on/off), `color` (de una lista).
- **`instrucciones`**: la ayuda «Después de descargar» que sale bajo el botón.
- **`armazon3mf`**: las cabeceras del 3MF, la pausa y dónde va cada cosa generada.

## Cómo se agrega una plantilla nueva

1. Diseñarla y validarla fuera de la página, como un 3MF que ya imprimió bien.
2. Escribir el JSON `plantilla/1`: la geometría fija ya simplificada, las variantes (cada una con su perfil de
   Creality Print) y el armazón del 3MF sacado de un archivo que pasó la prueba de impresión.
3. Sumarla a `catalogo.json`: `{ "id": "<id>", "archivo": "<id>.json", "nombre": "…" }`.
4. Las fuentes que pide un parámetro de texto se citan con la ruta desde la página: las que trae el repo están en
   `../_comun/fuentes/` (por ejemplo `../_comun/fuentes/Fredoka-Bold.ttf`, con su licencia OFL).
5. Correr las pruebas: `node --test 'modulos/generadores-3d/tests/*.test.js'`. Para que revisen también una plantilla propia,
   `PLANTILLA_PROPIA=<ruta a su .json>`.
6. Abrir la página en **Plantillas**, hacer un pedido de prueba, y cortar el 3MF en Creality Print antes de venderla.
