# <img src="../../docs/imagenes/iconos/filtro-red.svg" alt="" width="44" height="44" align="absmiddle"> filtro-red

Cierra por la red local de la casa los puertos internos de la Pi (cámara, asistente, Spoolman), para que solo los usen tú y Tailscale.

## Qué hace

```mermaid
flowchart LR
  lan["Otros equipos de la red local"] -- "puertos de la lista" --> fr["filtro-red<br/>reglas DROP"]
  fr -. "cortado" .-> srv["Servicios de la Pi"]
  lan -- "los demás puertos (22, 80...)" --> srv
  ts["Tailscale, la Pi misma, Docker"] --> srv
```

Al arrancar, `pi-filtro-lan.service` corre `filtro-red.sh alta`, que pone una regla `DROP` por cada puerto de
`PUERTOS_CERRADOS`, en tcp y en udp, para el tráfico que entra por `INTERFAZ`. Lo hace en dos cadenas: `INPUT` (servicios
que escuchan en la propia Pi) y `DOCKER-USER` (los puertos que publica Docker, que no pasan por `INPUT`; solo si esa
cadena existe). Una regla en la cadena que un puerto nunca cruza no hace nada, así que una sola lista sirve para ambos
casos. Al parar la unidad corre `filtro-red.sh baja` y quita todo. Se puede repetir `alta`: borra sus reglas antes de
ponerlas y nunca deja copias.

La lista de ejemplo cierra el 1984 (go2rtc), el 8090 (asistente), el 8554, 8555 y 8556 (RTSP y WebRTC de la cámara) y el
7912 (Spoolman) y el 8093 (los botones Vigilar de la página `/tiendas/`, del módulo
[stock-tiendas](../stock-tiendas/README.md)). La tabla de puertos que abre cada módulo se genera en el [README raíz](../../README.md).

## Qué NO hace

- No toca Tailscale, la interfaz local (`lo`) ni el tráfico de Docker entre contenedores.
- No cierra ningún puerto que no esté en la lista: el 22 (SSH) y el 80 (portada) siguen abiertos si tú no los pones.
- No es un cortafuegos completo: no hay política por defecto ni reglas de entrada para el resto.
- No guarda las reglas entre arranques por sí mismo: las pone la unidad cada vez que la Pi enciende.

## Dónde corre

En la Raspberry Pi, como `pi-filtro-lan.service` (una unidad `oneshot` que queda «activa» mientras las reglas están
puestas). El programa queda en `/usr/local/sbin/filtro-red.sh`. Si vienes de la instalación vieja, el instalador la reemplaza
en el mismo sitio y borra el script viejo `/usr/local/sbin/pi-filtro-lan.sh`.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| iptables | apt | sí | — | pone y quita las reglas que cierran los puertos |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh filtro-red
```

Deja el programa en `/usr/local/sbin/filtro-red.sh`, la configuración en `/etc/ayunka/filtro-red/filtro-red.env` y la unidad.
Se puede repetir: no pisa tu `filtro-red.env`. El instalador activa el filtro de inmediato con la lista de ejemplo: antes de
instalarlo por ssh, mira la advertencia de «Configurar».

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh filtro-red`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends iptables
# el instalador del módulo
sudo bash modulos/filtro-red/instalar.sh
```
<!-- instalacion:fin -->

## Configurar

Edita `sudo nano /etc/ayunka/filtro-red/filtro-red.env` y aplica el cambio con `sudo systemctl restart pi-filtro-lan`:

```
INTERFAZ=wlan0
PUERTOS_CERRADOS=1984,8090,8554,8555,8556,7912,8093
```

- `INTERFAZ`: la interfaz de tu red local (míralo con `ip -br link`); solo el tráfico que entra por ella se corta.
- `PUERTOS_CERRADOS`: puertos separados por comas. **Para agregar uno**, súmalo a la lista y reinicia la unidad. Cada
  puerto debe ser un número de 1 a 65535; si no, el script lo dice y sale con el código 2 sin tocar ninguna regla.

> **Ojo:** si cierras el puerto por el que estás conectado a la Pi (por ejemplo el 22 por la red local), pierdes esa conexión
> en el acto. Entra por Tailscale, o ten a mano un teclado y pantalla, antes de agregarlo.

## Probar que funciona

```
sudo iptables -S INPUT | grep DROP
sudo iptables -S DOCKER-USER | grep DROP
```

Debe verse una línea por puerto y protocolo. Desde otro equipo de la red, el puerto cerrado no responde. Pruebas del módulo,
con un `iptables` falso que no toca nada: `bash modulos/filtro-red/tests/filtro-red.test.sh` → `FILTRO_RED_TEST_OK`.

## Desinstalar

```
sudo systemctl disable --now pi-filtro-lan          # quita las reglas (corre «baja») y apaga la unidad
sudo bash modulos/filtro-red/desinstalar.sh          # además borra el programa y la unidad; deja la configuración
sudo bash modulos/filtro-red/desinstalar.sh --todo   # borra también /etc/ayunka/filtro-red
```

## Problemas conocidos

- Perdí el acceso a la Pi: cerraste el puerto de tu propia conexión. Entra por Tailscale o con pantalla y teclado y corre
  `sudo systemctl disable --now pi-filtro-lan`.
- Un puerto de Docker sigue abierto: confirma que `iptables -L DOCKER-USER` existe (Docker tiene que estar arrancado antes;
  la unidad espera a `docker.service`) y reinicia la unidad.
- «puerto no válido»: hay algo que no es un número de 1 a 65535 en `PUERTOS_CERRADOS` (una letra, una coma de más). Los espacios alrededor de cada puerto se admiten.
- El filtro vale para IPv6 solo si existe `ip6tables`; si no existe, esa familia se salta. Sin `iptables`, o si una regla no se puede poner, `alta` sale con error y la unidad queda en failed en vez de aparentar éxito.
