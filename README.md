<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/imagenes/logo-oscuro.svg">
    <img src="docs/imagenes/logo.svg" alt="Ayünka Crea · Impresión 3D" width="360">
  </picture>
</p>

<p align="center">Calcula, diseña, gestiona y vigila tu taller de impresión 3D.</p>

<p align="center">
  <a href="LICENSE"><img src="docs/imagenes/insignias/licencia.svg" alt="Licencia: PolyForm Noncommercial 1.0.0"></a>
  <img src="docs/imagenes/insignias/plataforma.svg" alt="Plataforma: Debian y Raspberry Pi">
</p>

Módulos para un taller de impresión 3D: calculadora de costos, generadores de piezas, un panel de gestión
(Studio) y utilidades para vigilar impresoras Klipper desde una Raspberry Pi (con Raspberry Pi OS de 64 bits). Cada módulo se instala por separado
y declara sus dependencias en su `modulo.json`.

> **¿Funciona con mi impresora?** Los módulos que vigilan la impresora necesitan una impresora con **Klipper y
> Moonraker**. Hoy solo están probados con una Creality K2 Combo. Bambu Lab y Prusa todavía no funcionan. Cómo
> saber si la tuya sirve, y qué está pensado para las demás: [docs/impresoras.md](docs/impresoras.md).

**Licencia:** [PolyForm Noncommercial 1.0.0](LICENSE). Puedes usarlo, estudiarlo y modificarlo para fines no comerciales.
El uso comercial solo se permite con el permiso escrito de la dueña del repo; se pide abriendo un issue.
El logo y el nombre Ayünka son marca de su dueña y no están cubiertos por la licencia del código.

## Módulos

<!-- modulos:inicio -->
| | Módulo | Qué hace | Corre en | Solo K2 | Depende de |
|---|---|---|---|---|---|
| <img src="docs/imagenes/iconos/asistente.svg" alt="" width="32" height="32"> | [asistente](modulos/asistente/README.md) | Sirve en el puerto 8090 la página «pregúntale a la K2» y el JSON del tablero del taller | pi | sí | vigilante |
| <img src="docs/imagenes/iconos/avisos.svg" alt="" width="32" height="32"> | [avisos](modulos/avisos/README.md) | Guarda a qué tópico de ntfy mandan sus avisos al celular los módulos de la Pi, y trae un comando para probarlo | pi | no | — |
| <img src="docs/imagenes/iconos/calculadora.svg" alt="" width="32" height="32"> | [calculadora](modulos/calculadora/README.md) | Calcula el costo y el precio sugerido de una pieza (impresión 3D, bordado o costura) | navegador | no | — |
| <img src="docs/imagenes/iconos/camara.svg" alt="" width="32" height="32"> | [camara](modulos/camara/README.md) | Toma la cámara de la impresora con go2rtc y la reparte como foto suelta, RTSP y WebRTC, con un vigía que la reinicia si se queda sin imagen | pi | sí | — |
| <img src="docs/imagenes/iconos/filtro-red.svg" alt="" width="32" height="32"> | [filtro-red](modulos/filtro-red/README.md) | Cierra por la red local los puertos internos de la Pi (cámara, asistente, Spoolman) para que solo los usen tú y Tailscale | pi | no | — |
| <img src="docs/imagenes/iconos/generadores-3d.svg" alt="" width="32" height="32"> | [generadores-3d](modulos/generadores-3d/README.md) | Genera llaveros 3MF multicolor, arma pedidos desde plantillas y convierte un 3MF en un perfil de Creality Print | navegador | no | — |
| <img src="docs/imagenes/iconos/historial.svg" alt="" width="32" height="32"> | [historial](modulos/historial/README.md) | Manda cada hora el historial de la impresora a un webhook (n8n) para calcular gramos y horas reales | pi | sí | nube (opcional) |
| <img src="docs/imagenes/iconos/nube.svg" alt="" width="32" height="32"> | [nube](modulos/nube/README.md) | El esquema de Supabase que comparten Studio, el puente de la impresora y el flujo del historial | supabase | no | — |
| <img src="docs/imagenes/iconos/puente-impresora.svg" alt="" width="32" height="32"> | [puente-impresora](modulos/puente-impresora/README.md) | Lee el estado de la K2 por WebSocket y lo escribe en Supabase para la vista Historial K2 de Studio | pc-o-pi | sí | nube |
| <img src="docs/imagenes/iconos/stock-tiendas.svg" alt="" width="32" height="32"> | [stock-tiendas](modulos/stock-tiendas/README.md) | Lee cada día el stock y el precio del filamento en cuatro tiendas chilenas y avisa al celular cuando vuelve un color que vigilas o baja de precio | pi | no | avisos (opcional), tablero (opcional) |
| <img src="docs/imagenes/iconos/studio.svg" alt="" width="32" height="32"> | [studio](modulos/studio/README.md) | La app de gestión del taller: cotizaciones, clientes, pedidos, productos, bobinas, cola de trabajo, finanzas y mensajes de WhatsApp | navegador | no | calculadora, asistente (opcional), nube (opcional), puente-impresora (opcional) |
| <img src="docs/imagenes/iconos/tablero.svg" alt="" width="32" height="32"> | [tablero](modulos/tablero/README.md) | La portada del taller: el tablero de las impresoras en el puerto 80, con un nginx en Docker que reúne los trozos de cada módulo | pi | sí | asistente (opcional), camara (opcional), timelapse (opcional), studio (opcional), stock-tiendas (opcional) |
| <img src="docs/imagenes/iconos/timelapse.svg" alt="" width="32" height="32"> | [timelapse](modulos/timelapse/README.md) | Saca una foto por capa mientras la impresora imprime y arma un video al terminar | pi | no | camara |
| <img src="docs/imagenes/iconos/vigilante.svg" alt="" width="32" height="32"> | [vigilante](modulos/vigilante/README.md) | Vigila las impresoras Klipper por Moonraker, avisa al celular por ntfy y descuenta el filamento gastado en Spoolman | pi | sí | avisos (opcional) |

| Puerto | Protocolo | Módulo | Para qué |
|---|---|---|---|
| 8090 | tcp | asistente | la página «pregúntale a la K2», /api/tablero y los botones de los avisos |
| 1984 | tcp | camara | la API de go2rtc: la foto suelta en /api/frame.jpeg?src=k2 y su página |
| 8554 | tcp | camara | RTSP de go2rtc |
| 8555 | tcp | camara | WebRTC de go2rtc (también en udp) |
| 8093 | tcp | stock-tiendas | recibe los botones Vigilar de la página /tiendas/ |
| 80 | tcp | tablero | la portada del taller: el tablero, Studio, los timelapses y las tiendas |
<!-- modulos:fin -->

Cada módulo tiene su `README.md` con la misma forma: qué hace, qué no hace, dónde corre, de qué depende, cómo
instalarlo, configurarlo, probarlo y desinstalarlo. La tabla de dependencias de cada README y la de arriba se generan
desde los `modulo.json` con `python3 herramientas/modulos.py`.

## Instalar

**Paso 0: conseguir el repo.** Una Debian 13 recién instalada no trae `git` ni `unzip`. Elige una de las dos formas
(cambia `<dueño>` por el nombre de usuario que se ve arriba en la página del repo en GitHub, antes de
`/ayunka-impresion-3d`):

```
sudo apt-get install -y git
git clone https://github.com/<dueño>/ayunka-impresion-3d.git
cd ayunka-impresion-3d
```

o, sin git, con el zip:

```
sudo apt-get install -y curl unzip
curl -L -o ayunka.zip https://github.com/<dueño>/ayunka-impresion-3d/archive/refs/heads/main.zip
unzip ayunka.zip && cd ayunka-impresion-3d-main
```

Si tu Debian no tiene `sudo` (pasa cuando se instala con clave de root), entra con `su -` y corre los mismos comandos
sin la palabra `sudo`.

**Paso 1:** desde la carpeta del repo:

```
bash instalar.sh
```

Muestra el menú de módulos; escribes los números que quieres, te enseña el plan completo y te pide confirmar.
También: `bash instalar.sh <módulo>…` (instala además lo que ese módulo necesita obligatoriamente) y `--si` para no
preguntar. Instala de verdad lo que hace falta: paquetes de Debian, Node (versión fija, con su sha256), Docker (de su repositorio oficial, con compose v2) y las
imágenes con etiqueta fija. `bash instalar.sh --plan <módulo>` imprime cada comando sin cambiar nada: es la instalación a
mano, paso a paso (el mismo bloque está en el README de cada módulo, en «Instalar»). Las versiones fijas viven en
`herramientas/versiones.json`.

Lo que corre aparte y no es un módulo (Spoolman, Ollama, Moonraker en la impresora, ntfy, Supabase, n8n) tiene su
página en [`docs/servicios/`](docs/servicios/); Spoolman, Ollama y ntfy traen además su script de Docker.

## Caminos rápidos

- **Primera vez en una Pi:** `bash instalar.sh vigilante avisos asistente tablero` y después abre
  `http://<nombre o IP de tu Pi>/`. Para decirle dónde está tu impresora, sigue el camino «Vigilar una impresora
  Klipper», más abajo.
- **Solo la calculadora:** desde la carpeta `modulos/` corre `python3 -m http.server` y abre `http://localhost:8000/calculadora/`. No necesita nada más. (Sirve la carpeta `modulos/` entera: la calculadora usa los estilos y el ícono de `_comun/`.)
- **Studio:** instala `studio` (y `calculadora`, que usa para cotizar); se sirve igual, desde un servidor estático.
- **Vigilar una impresora Klipper:** instala `vigilante` en una Pi. El instalador ya crea
  `/etc/ayunka/vigilante/printers.json`: pon ahí la IP de tu impresora y arranca el servicio con
  `sudo systemctl start k2-vigilante`. Si quieres avisos al celular, instala `avisos`.

## Licencias de terceros

| Qué | Versión | Licencia | Enlace |
|---|---|---|---|
| jsPDF (CDN) | 2.5.1 | MIT | https://github.com/parallax/jsPDF/blob/v2.5.1/LICENSE |
| supabase-js (CDN, módulo `studio`) | 2.120.1 | MIT | https://github.com/supabase/supabase-js/blob/master/LICENSE |
| three.js (CDN) | r128 | MIT | https://github.com/mrdoob/three.js/blob/r128/LICENSE |
| opentype.js (CDN) | 1.3.4 | MIT | https://github.com/opentypejs/opentype.js/blob/master/LICENSE |
| clipper-lib (CDN) | 6.4.2 | Boost Software License 1.0 | https://www.boost.org/LICENSE_1_0.txt |
| qrcode-generator (CDN) | 1.4.4 | MIT | https://github.com/kazuhikoarase/qrcode-generator/blob/master/LICENSE |
| go2rtc (imagen Docker, módulo `camara`) | etiqueta fija | MIT | https://github.com/AlexxIT/go2rtc/blob/master/LICENSE |
| nginx (imagen Docker) | etiqueta fija | BSD de 2 cláusulas | https://github.com/nginx/nginx/blob/master/LICENSE |
| Fuentes Outfit y Sacramento (`modulos/tablero/fuentes/`) | — | SIL Open Font License 1.1 | https://openfontlicense.org/ |
| Fuente Fredoka (`modulos/_comun/fuentes/`) | — | SIL Open Font License 1.1 | https://openfontlicense.org/ |
