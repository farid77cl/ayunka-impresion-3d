# <img src="../../docs/imagenes/iconos/studio.svg" alt="" width="44" height="44" align="absmiddle"> studio

La app de gestión del taller: cotizaciones, clientes, pedidos, productos, bobinas, cola de trabajo, finanzas y mensajes de WhatsApp

## Qué hace

![Captura de la vista Pedidos de Studio con tres pedidos de ejemplo de clientes inventados](docs/captura.png)

Una aplicación de navegador, instalable como app (PWA), con cuatro salones en el menú:

- **Ventas:** el cotizador (desde un 3MF o a mano, con PDF para el cliente), los pedidos con abono y saldo, los
  pendientes y los textos de WhatsApp listos para copiar.
- **Catálogo:** los productos con su costo y precio por oficio (impresión 3D, bordado y costura). Si el módulo
  `generadores-3d` está instalado, el menú suma sus tres vistas (Plantillas, Personalizados y Perfiles) como enlaces.
- **Taller K2:** el historial de la impresora, la cola de horas comprometidas y las bandejas mixtas.
- **Gestión:** clientes, bobinas y stock, finanzas y ajustes (parámetros de costeo y nube).

Guarda todo en el navegador (`localStorage`). La primera vez carga una semilla de ejemplo (tres clientes y cinco
productos inventados) que se edita o se borra a gusto; desde entonces lo guardado manda y la semilla no se vuelve a cargar.

## Qué NO hace

- No diseña piezas 3D ni arma perfiles de impresión: eso es de `generadores-3d`.
- No manda mensajes por WhatsApp: los textos se copian y se pegan a mano.
- No controla la impresora: solo muestra su estado cuando le das la dirección del tablero.
- No trae datos reales de ningún taller: los clientes, productos y precios de la semilla son de ejemplo.

## Dónde corre

En el navegador, sin build. Hay que servirlo por http, no con doble clic: las carpetas `studio/`, `_comun/` y
`calculadora/` tienen que quedar hermanas (el instalador las deja así). Usa jsPDF desde una CDN, con versión fija y
comprobación `sha384`, así que hace falta conexión a internet para generar el PDF. La nube (supabase-js, también por
CDN con `sha384`) solo se baja si la configuras.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| calculadora | módulo | sí | — | costos.js calcula costos y precios, y lector3mf.js lee los 3MF al cotizar |
| asistente | módulo | no | — | trae el estado de la impresora y los avisos del tablero del taller; sin él Studio funciona igual |
| nube | módulo | no | — | los archivos y el estado en vivo de la impresora, en tu proyecto de Supabase; sin él Studio guarda todo en el navegador |
| puente-impresora | módulo | no | — | el estado en vivo de la impresora en la vista Historial K2; sin él esa vista no se actualiza |
| jsPDF | cdn | sí | 2.5.1 | https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js |
| supabase-js | cdn | sí | 2.120.1 | https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/dist/umd/supabase.js |
| supabase | servicio | no | — | guardar los datos en la nube y compartirlos entre aparatos; sin él todo queda en el navegador |
| spoolman | servicio | no | — | traer las bobinas reales (material, precio y gramos que quedan) al cotizar y al sincronizar filamentos |
<!-- dependencias:fin -->

## Instalar

```
bash instalar.sh studio
```

Desde la raíz del repo, en una Debian recién instalada: no hay nada que instalar antes (solo necesita un navegador y
un servidor de archivos). Copia `studio/`, `calculadora/` y `_comun/` como carpetas hermanas en `$RAIZ/srv/portada`
(con `RAIZ` vacío: `/srv/portada`). Se puede repetir: deja el mismo resultado y no pisa un `config.js` que ya exista.
`bash instalar.sh --plan studio` muestra los comandos sin ejecutar nada.

Para usarlo sin instalar, desde `modulos/`: `python3 -m http.server` y abrir `http://localhost:8000/studio/`.
Instalado, el módulo [tablero](../tablero/README.md) lo sirve en `/studio/`: el instalador de Studio deja `nginx/studio.conf`
en `/etc/ayunka/tablero.d/` (o lo recoge el tablero al instalarse) y recarga la portada. Sin el tablero: `cd /srv/portada &&
python3 -m http.server 8000` y abrir `http://<nombre o IP de tu Pi>:8000/studio/`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh studio`, sobre una Debian 13 recién instalada):

```bash
# Primero el módulo 'calculadora', que este necesita:
bash instalar.sh calculadora
# el instalador del módulo
sudo bash modulos/studio/instalar.sh
```

Servicio externo opcional: [supabase](../../docs/servicios/supabase.md): guardar los datos en la nube y compartirlos entre aparatos; sin él todo queda en el navegador.

Servicio externo opcional: [spoolman](../../docs/servicios/spoolman.md): traer las bobinas reales (material, precio y gramos que quedan) al cotizar y al sincronizar filamentos.
<!-- instalacion:fin -->

## Configurar

Sin configuración Studio funciona: la nube apagada y los datos solo en el navegador. Para cambiar algo, copia
`config.example.js` como `config.js` (al lado de `index.html`; no se sube al repo) y edita:

- `negocio`: nombre, usuario, teléfono y lema que salen en el PDF de la cotización, en el catálogo exportado y en los
  textos de WhatsApp.
- `api.spoolman` y `api.tablero`: direcciones, en el mismo servidor que sirve Studio (por ejemplo `/api/spoolman` y
  `/api/tablero`), de [Spoolman](../../docs/servicios/spoolman.md) y del estado de la impresora (lo sirve el módulo
  `asistente`). Con `null` esa parte no consulta nada.
- `supabase`: la dirección y la llave **pública** de tu proyecto en [Supabase](../../docs/servicios/supabase.md), para
  guardar en la nube y compartir entre aparatos. El correo y la clave se escriben en Ajustes y quedan solo en ese equipo.

Los parámetros de costeo (luz, mano de obra, máquina, márgenes) se cambian en **Ajustes**; sus valores de partida son
`Costos.DEFAULTS` de la calculadora.

## Probar que funciona

```
node --test 'modulos/studio/tests/*.test.js'
node herramientas/probar_navegador.mjs studio -
```

El segundo comando imprime `NAVEGADOR_OK studio`. Las pruebas cubren, entre otras cosas, que lo guardado con la clave
de siempre se conserva y la semilla no se carga encima, que sin `config.js` la nube queda apagada, y que cada archivo
que cita `sw.js` existe tanto en el árbol de desarrollo como ya instalado.

## Desinstalar

```
bash modulos/studio/desinstalar.sh [destino] [--todo]
```

Borra `studio/` y deja su `config.js` salvo con `--todo`. Nunca toca `calculadora/`; `_comun/` se borra solo si ningún
otro módulo del destino la sigue usando. Los datos guardados viven en el navegador: se quitan desde sus ajustes.

## Problemas conocidos

- Con doble clic (`file://`) la página muestra un aviso en vez de la app: hay que usar `python3 -m http.server`.
- Sin `config.js` el estado de la impresora y las bobinas de Spoolman no aparecen: hay que declarar `api` (ver Configurar).
- Las vistas de diseño 3D salen en el menú solo cuando `generadores-3d` está instalado; si no, el menú no las muestra.
- La clave de los datos guardados (`ayunka-db`) no cambia entre versiones: un navegador con datos de la versión
  anterior los conserva tal cual.
