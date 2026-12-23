# <img src="../../docs/imagenes/iconos/asistente.svg" alt="" width="44" height="44" align="absmiddle"> asistente

Sirve la página «pregúntale a la K2», el JSON del tablero del taller y los botones de los avisos, todo en el puerto 8090.

## Qué hace

```mermaid
flowchart LR
  nav["Navegador o celular"] -- ":8090" --> asis["asistente<br/>k2-asistente"]
  tab["Tablero<br/>nginx /api/tablero"] -- "host.docker.internal:8090" --> asis
  asis -- "solo lee" --> mr["Moonraker"]
  asis --> sp[("Spoolman")]
  asis -- "la hoja de hechos + tu pregunta" --> ol["Ollama<br/>gemma3:1b"]
  asis -- "estado del vigilante" --> est[("/var/lib/k2-vigilante")]
```

- **Pregúntale a la K2** (`/`): una página donde escribes «¿cuánto falta?» y responde el modelo `gemma3:1b` de Ollama,
  en una a tres frases, a partir de una hoja de hechos armada con lo que Moonraker y Spoolman dicen en ese momento.
  Si Ollama no está, la página igual muestra los hechos.
- **Tablero** (`/api/tablero`): un solo JSON con las tarjetas de cada impresora, las ranuras de la CFS, los avisos
  recientes y el enlace a la cámara. Se calcula una vez cada pocos segundos aunque haya varias pestañas abiertas.
- **Botones de los avisos** (`/api/rollo`): lo que llama el celular cuando tocas «Hyper PLA Amarillo» en el aviso
  «¿qué rollo pusiste?».
- **Otro rollo** (`/rollo`): la página del botón «Otro rollo». Lista las bobinas del estante, la más parecida primero, y
  en «Es nuevo» busca en tus filamentos y en el catálogo externo de Spoolman, registra la bobina y la deja en la ranura.
- **Mapeo de herramientas** (`/api/herramientas`): cambia qué bobina va en `T0` y `T1` y lo guarda en `printers.json`.

## Qué NO hace

- No vigila ni manda avisos: eso es del módulo [vigilante](../vigilante/README.md), del que usa el paquete y la configuración.
- No instala Ollama ni descarga el modelo: es un [servicio externo](../../docs/servicios/ollama.md).
- No controla la impresora: solo lee de Moonraker.
- No dibuja el tablero: lo dibuja el módulo `tablero`, que le pide el JSON a este.

## Dónde corre

En la misma Raspberry Pi que el vigilante, como el servicio `k2-asistente` (usuario `k2asist`), escuchando en `:8090`.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| vigilante | módulo | sí | — | trae el paquete k2asist y el printers.json que el asistente lee, y los archivos de estado que el vigilante deja |
| python3 | runtime | sí | ≥ 3.11 | corre el asistente, que solo usa la biblioteca estándar |
| ollama | servicio | no | — | responde las preguntas de la página con el modelo gemma3:1b; sin él la página muestra solo los hechos de la impresora |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh asistente
```

Instala antes el módulo `vigilante` (el asistente importa su paquete `k2asist` y lee su `printers.json`), deja el código en
`/opt/ayunka/asistente` y el servicio `k2-asistente`. Si el módulo [tablero](../tablero/README.md) está instalado, deja su
`nginx/asistente.conf` en `/etc/ayunka/tablero.d/` (`/api/tablero`, `/rollo` y lo que pide esa página →
`host.docker.internal:8090`) y recarga la portada. Así la página del rollo y los botones de los avisos llegan por el
puerto 80 aunque el `filtro-red` cierre el 8090 en el Wi-Fi.
`/api/tablero` trae el enlace de suscripción a los avisos con tu tópico: la portada solo debe verse en tu red local o tu
tailnet, nunca publicada en internet.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh asistente`, sobre una Debian 13 recién instalada):

```bash
# Primero el módulo 'vigilante', que este necesita:
bash instalar.sh vigilante
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends python3
# el instalador del módulo
sudo bash modulos/asistente/instalar.sh
```

Servicio externo opcional: [ollama](../../docs/servicios/ollama.md): responde las preguntas de la página con el modelo gemma3:1b; sin él la página muestra solo los hechos de la impresora.
<!-- instalacion:fin -->

**El modelo de Ollama** es un servicio aparte. Con Ollama ya instalado: `sudo docker exec ollama ollama pull gemma3:1b`.

## Configurar

El asistente no tiene configuración propia: lee la del vigilante, `/etc/ayunka/vigilante/printers.json` (o, si ahí no
existe, la de una instalación anterior en `/etc/k2-asistente/printers.json`). Lo que le toca a él:

- `port` (8090), `ollama_url` (`http://localhost:11434`), `ollama_model` (`gemma3:1b`) y `spoolman_url`.
- Para que el servicio guarde el mapeo de herramientas, `k2-asistente.service` puede escribir en esa carpeta; nada más.

## Probar que funciona

```
sudo systemctl status k2-asistente
curl -s 'http://<nombre o IP de tu Pi>:8090/api/hechos'
curl -s 'http://<nombre o IP de tu Pi>:8090/api/tablero'
```

Abre `http://<nombre o IP de tu Pi>:8090/` en el navegador y pregunta algo.

Pruebas del módulo (necesita el módulo vigilante al lado). Una Debian 13 no deja instalar con `pip` en el sistema, así que van en un entorno virtual. Desde la raíz del repo:

```
sudo apt-get install -y python3-venv
cd modulos/asistente
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

## Desinstalar

```
sudo bash modulos/asistente/desinstalar.sh          # quita el servicio y el código; no toca el vigilante
sudo bash modulos/asistente/desinstalar.sh --todo   # borra también /var/lib/k2-asistente
```

## Problemas conocidos

- «Falta el módulo vigilante»: instálalo antes (`bash instalar.sh asistente` lo hace solo desde la raíz del repo).
- La página dice «Gemma no respondió; mira los hechos de abajo.»: Ollama no está corriendo o no tiene el modelo `gemma3:1b`.
- Con `gemma3:1b` en una Pi chica las respuestas tardan varios segundos; la página muestra «pensando…».
- El puerto 8090 queda abierto a tu red local sin contraseña: no lo expongas a internet.
- Un POST que trae `Origin` de otra página (otro host o puerto) recibe 403: así una web cualquiera no puede cambiar el
  mapeo de herramientas ni la bobina. curl y el botón de ntfy no mandan `Origin` y pasan.
