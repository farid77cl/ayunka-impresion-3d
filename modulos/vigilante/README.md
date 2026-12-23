# <img src="../../docs/imagenes/iconos/vigilante.svg" alt="" width="44" height="44" align="absmiddle"> vigilante

Vigila tus impresoras Klipper, avisa al celular cuando pasa algo y descuenta de Spoolman el filamento que gastó cada trabajo.

## Qué hace

```mermaid
flowchart LR
  imp["Impresora Klipper<br/>Moonraker"] -- "solo lee (GET)" --> vig["vigilante<br/>k2-vigilante"]
  vig -- "avisos" --> ntfy["ntfy"] --> cel["Celular"]
  vig -- "gramos gastados y rollo de cada ranura" --> sp[("Spoolman")]
  vig -- "estado y eventos" --> est[("/var/lib/k2-vigilante")]
  est --> asis["asistente<br/>:8090"]
```

Cada 25 segundos (`poll_seconds`) le pregunta a Moonraker cómo va cada impresora y manda un aviso por ntfy cuando empieza,
termina o se cancela una impresión, cuando se pausa, falla o deja de responder, cuando llega la primera capa (con la foto
de la cámara) y cada media hora de avance. Al terminar cada trabajo lee los gramos del G-code y los descuenta de la bobina
que Spoolman tiene en esa ranura de la CFS; si una bobina baja de 60 g avisa. Si cambias el rollo de una ranura en la
pantalla de la impresora, deja Spoolman igual: mueve la bobina sola si hay una sola candidata y, si dudas, te pregunta
con botones. Además de los rollos parecidos va «Otro rollo», que abre en el celular una
página del módulo [asistente](../asistente/README.md) para elegir cualquiera del estante o registrar uno nuevo. Un fallo en una impresora, en Spoolman o en ntfy se anota y no detiene el resto. Todo el paquete es
biblioteca estándar de Python: no instala librerías.

## Qué NO hace

- No controla la impresora: solo hace `GET` a Moonraker; no pausa, no detiene ni manda trabajos.
- No sirve páginas ni responde preguntas: eso es del módulo [asistente](../asistente/README.md), que usa este mismo paquete.
- No trae Moonraker, Spoolman ni ntfy: son [servicios externos](../../docs/servicios/moonraker.md) que instalas aparte.
- No guarda ningún tópico real en este repo: el tuyo vive en tu `avisos.env` o en tu `printers.json`.

## Dónde corre

En la Raspberry Pi (o cualquier Debian) que vea a la impresora en tu red local, como el servicio `k2-vigilante` con el
usuario `k2asist`. Está pensado para la K2 con su CFS; con otra impresora Klipper vigila y avisa, pero el descuento por
ranura depende de lo que la CFS informe.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| avisos | módulo | no | — | guarda el tópico de ntfy al que el vigilante manda sus avisos; sin él vigila igual, pero sin avisar |
| python3 | runtime | sí | ≥ 3.11 | corre el vigilante, que solo usa la biblioteca estándar |
| moonraker | servicio | sí | — | la impresora responde por ahí su estado, su progreso y su historial de trabajos (el vigilante solo lee) |
| spoolman | servicio | no | — | descontar los gramos gastados de cada bobina y seguir qué rollo hay en cada ranura de la CFS |
| ntfy | servicio | no | — | recibe los avisos y los reenvía al celular (el tópico se configura con el módulo avisos) |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh vigilante
```

Instala Python si falta, crea el usuario `k2asist`, deja el código en `/opt/ayunka/vigilante`, la configuración en
`/etc/ayunka/vigilante/printers.json` y el servicio `k2-vigilante`. Se puede repetir: no pisa tu `printers.json`. Si venías
de una instalación anterior con `/etc/k2-asistente/printers.json`, la copia a la ruta nueva una sola vez y conserva el
historial del vigilante.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh vigilante`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends python3
# el instalador del módulo
sudo bash modulos/vigilante/instalar.sh
```

Servicio externo obligatorio: [moonraker](../../docs/servicios/moonraker.md): la impresora responde por ahí su estado, su progreso y su historial de trabajos (el vigilante solo lee).

Servicio externo opcional: [spoolman](../../docs/servicios/spoolman.md): descontar los gramos gastados de cada bobina y seguir qué rollo hay en cada ranura de la CFS.

Servicio externo opcional: [ntfy](../../docs/servicios/ntfy.md): recibe los avisos y los reenvía al celular (el tópico se configura con el módulo avisos).
<!-- instalacion:fin -->

## Configurar

Edita `sudo nano /etc/ayunka/vigilante/printers.json` (el servicio relee `printers.json` solo cuando cambia; `avisos.env` no):

```json
{
  "printers": [
    {
      "name": "K2",
      "moonraker_url": "http://192.0.2.10:4408",
      "herramientas": { "T0": 1, "T1": 2 },
      "camara_url": "/camara/frame.jpeg?src=k2_nitida"
    }
  ],
  "spoolman_url": "http://localhost:7912/api/v1"
}
```

- `moonraker_url`: la dirección de Moonraker de tu impresora (puerto 4408 o 7125 según el modelo).
- `herramientas`: qué bobina de Spoolman va en cada herramienta (`T0`, `T1`…). Si no sabes los números, déjalo y corrígelo
  luego desde el asistente.
- `api_botones` (no hace falta ponerlo): la dirección de tu Pi a la que apuntan los botones y enlaces de los avisos. Si
  no está, la Pi usa sola su dirección en tu red local (la misma con la que abres el tablero). Los botones entran por la
  portada del módulo `tablero`, así que funcionan desde el celular conectado al Wi-Fi de tu casa.
- Otros ajustes con valor de fábrica: `poll_seconds`, `progress_minutes`, `unreachable_seconds`, `filamento_bajo_g`,
  `spoolman_url`, `go2rtc_url`, `timelapse_dir`.

**Los avisos al celular.** El tópico de ntfy se busca en este orden:

1. `ntfy_server` y `ntfy_topic` dentro de `printers.json`.
2. Las variables `NTFY_SERVIDOR` y `NTFY_TOPICO` del entorno: el servicio las recibe de `/etc/ayunka/avisos/avisos.env`
   (módulo [avisos](../avisos/README.md)) y systemd las lee antes de soltar privilegios, así el archivo puede seguir en
   modo 600 de root.
3. Ese mismo archivo, si lo puede leer quien lo corre (por ejemplo, una prueba a mano como root).
4. Si no hay tópico en ninguno, el vigilante arranca, escribe «avisos apagados: falta ntfy_topic» y sigue vigilando.

`avisos.env` se lee al arrancar: si lo cambias, `sudo systemctl restart k2-vigilante` (y `k2-asistente`, si está instalado).

## Probar que funciona

```
sudo systemctl start k2-vigilante
journalctl -u k2-vigilante -f
```

Debe decir «vigilando 1 impresora(s)». Con los avisos configurados, manda uno de prueba al celular (como root, que sí lee
`avisos.env`):

```
sudo python3 /opt/ayunka/vigilante/vigilante.py --prueba
```

Para ver qué descontaría del último trabajo terminado, sin escribir nada: `python3 /opt/ayunka/vigilante/vigilante.py --simular-descuento`.

Pruebas del módulo. Una Debian 13 no deja instalar con `pip` en el sistema, así que van en un entorno virtual. Desde la raíz del repo:

```
sudo apt-get install -y python3-venv
cd modulos/vigilante
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

## Desinstalar

```
sudo bash modulos/vigilante/desinstalar.sh          # quita el servicio y el código; deja la configuración y el historial
sudo bash modulos/vigilante/desinstalar.sh --todo   # borra también /etc/ayunka/vigilante y /var/lib/k2-vigilante
```

## Problemas conocidos

- «avisos apagados: falta ntfy_topic»: no hay tópico en ninguna de las cuatro fuentes; instala `avisos` o pon
  `ntfy_topic` en `printers.json`. El vigilante sigue funcionando.
- «sin lectura de http://…»: la Pi no ve a Moonraker; revisa `moonraker_url` y que la impresora esté encendida.
- El descuento solo corre con una bobina asignada a la herramienta (`herramientas` y Spoolman con la ubicación de la
  ranura); sin ella el trabajo queda como «sin bobina» en el log.
- Tras migrar desde `/etc/k2-asistente`, esa carpeta vieja sigue ahí sin usarse; bórrala cuando confirmes que todo anda.
