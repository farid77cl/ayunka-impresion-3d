# <img src="../../docs/imagenes/iconos/camara.svg" alt="" width="44" height="44" align="absmiddle"> camara

Toma la cámara de la impresora con go2rtc y la reparte como foto suelta, RTSP y WebRTC, sin tocar la impresora.

## Qué hace

```mermaid
flowchart LR
  k2["Cámara de la impresora<br/>WebRTC :8000"] --> go["go2rtc<br/>contenedor «go2rtc»"]
  go -- "foto suelta :1984" --> web["Tablero<br/>/camara/"]
  go -- "foto por capa" --> tl["timelapse"]
  vig["vigía<br/>cada 2 minutos"] -- "pide una foto; si no llega, reinicia" --> go
```

go2rtc corre en un contenedor Docker con la red de la Pi y toma la cámara de la K2 desde su propio WebRTC
(`webrtc_local`, puerto 8000, formato `creality`). Da la foto suelta en `http://<nombre o IP de tu Pi>:1984/api/frame.jpeg?src=k2`,
que el tablero muestra por `/camara/` y que el módulo [timelapse](../timelapse/README.md) pide una vez por capa. Además
instala un **vigía** (`vigia_camara.sh`, lo corre `vigia-camara.timer` cada 2 minutos): go2rtc puede quedar conectado a la
impresora sin recibir imágenes, y entonces pide una foto; si falla dos veces con la impresora encendida, reinicia el
contenedor `go2rtc`. La impresora apagada no entrega fotos y ahí el vigía no hace nada.

## Qué NO hace

- No toca la impresora: solo mira su cámara.
- No guarda video ni fotos: eso es del módulo [timelapse](../timelapse/README.md).
- No publica la cámara en internet: los puertos son de tu red local.
- No sirve la página del tablero: trae el trozo de nginx `nginx/camara.conf` para que el módulo tablero lo use.

> **El puerto 1984 es la API de administración de go2rtc.** Quien llegue a él puede reescribir su configuración y hacer
> que corra comandos en el contenedor, sin clave. Por eso el trozo de nginx de este módulo publica solo
> `/camara/frame.jpeg` y `/camara/streams`, con GET o HEAD. Cierra además el 1984 a tu red local con el módulo
> [filtro-red](../filtro-red/README.md).

## Dónde corre

En la Raspberry Pi (o cualquier Debian con Docker) que vea a la impresora en tu red local. El contenedor usa la red de la
Pi (`network_mode: host`), así que ocupa los puertos 1984, 8554 y 8555.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| curl | apt | sí | — | el vigía pide una foto a go2rtc para saber si la cámara responde |
| alexxit/go2rtc | docker | sí | 1.11.0 | go2rtc, que toma la cámara de la impresora y la reparte (red host, puertos 1984, 8554 y 8555) |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh camara
```

Instala `curl`, Docker con compose v2 si faltan, baja la imagen de go2rtc, deja el compose en `/opt/ayunka/camara`, la
configuración en `/etc/ayunka/camara/`, el vigía en `/usr/local/bin/vigia_camara.sh` y activa `vigia-camara.timer`. Se
puede repetir: no pisa tu `go2rtc.yaml` ni tu `camara.env`.

**Actualizar desde una instalación anterior.** Si antes corrías go2rtc a mano desde `~/go2rtc`, existe un contenedor
llamado `go2rtc-go2rtc-1`. El nuevo comparte con él la red de la Pi y los mismos puertos, así que no pueden vivir a la
vez: el instalador lo detecta, **no levanta el nuevo** y te lo avisa. Quítalo una sola vez y vuelve a instalar:

```
sudo docker rm -f go2rtc-go2rtc-1
sudo bash modulos/camara/instalar.sh
```

Si tenías ahí un `go2rtc.yaml` propio, cópialo antes a `/etc/ayunka/camara/go2rtc.yaml`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh camara`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends curl ca-certificates gnupg
# docker
if docker compose version 2>/dev/null | grep -Eq "version v?[2-9]"; then
  echo "docker compose v2 ya está instalado"
else
  K="$(mktemp)" && curl -fsSL https://download.docker.com/linux/debian/gpg -o "$K" \
  && G="$(mktemp -d)" && gpg --batch --quiet --homedir "$G" --import "$K" && gpg --batch --quiet --homedir "$G" --export 9DC858229FC7DD38854AE2D88D81803C0EBFCD88 > "$K.gpg" && [ "$(gpg --show-keys --with-colons "$K.gpg" | grep -c "^pub:")" = 1 ] && [ "$(gpg --show-keys --with-colons "$K.gpg" | awk -F: '/^fpr:/ {print $10; exit}')" = "9DC858229FC7DD38854AE2D88D81803C0EBFCD88" ] \
  && sudo install -m 0755 -d /etc/apt/keyrings \
  && sudo install -m 0644 "$K.gpg" /etc/apt/keyrings/docker.gpg \
  && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null \
  && sudo apt-get update && sudo apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-compose-plugin \
  && rm -rf "$K" "$K.gpg" "$G" \
  || { echo "No se instaló Docker: la clave no coincide con la huella fijada o falló un paso." >&2; rm -rf "$K" "$K.gpg" "$G"; false; }
fi
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
# imagen
sudo docker pull alexxit/go2rtc:1.11.0
# el instalador del módulo
sudo bash modulos/camara/instalar.sh
```
<!-- instalacion:fin -->

## Configurar

Edita `sudo nano /etc/ayunka/camara/go2rtc.yaml` y reinicia con `sudo docker restart go2rtc`:

```yaml
streams:
  k2: webrtc:http://192.0.2.10:8000/call/webrtc_local#format=creality
```

- **La fuente de la K2** es su propio WebRTC (`webrtc_local`, puerto 8000, `#format=creality`): cambia `192.0.2.10` por la
  dirección de tu impresora.
- **Cualquier otra cámara** se pone con una fuente RTSP en la misma línea, por ejemplo
  `k2: rtsp://usuario:clave@192.0.2.30:554/stream1`. Conserva el nombre del stream (`k2`) y nada más tiene que cambiar.
- El vigía lee `/etc/ayunka/camara/camara.env`: `K2_IP` (la impresora, para no reiniciar nada si está apagada) y `FOTO`
  (solo si cambiaste el nombre del stream).
- La zona horaria del contenedor sale de la variable `TZ` (por defecto UTC); para fijarla, escribe `TZ=tu/zona` en un
  archivo `.env` junto a `/opt/ayunka/camara/docker-compose.yml`.
- Para mostrarla en el tablero basta instalar el módulo tablero: el instalador deja `nginx/camara.conf` en `/etc/ayunka/tablero.d/` (o lo recoge el tablero al instalarse).

## Probar que funciona

```
curl -s -o /tmp/foto.jpg -w "%{size_download}\n" "http://localhost:1984/api/frame.jpeg?src=k2"
```

Debe imprimir un número mayor que 5000 (los bytes de la foto). También puedes abrir `http://<nombre o IP de tu Pi>:1984/` y ver el
stream. Para el vigía: `sudo systemctl start vigia-camara.service; journalctl -u vigia-camara -n 5`. Pruebas del módulo
(desde la raíz del repo): `bash modulos/camara/tests/camara.test.sh`.

## Desinstalar

```
sudo bash modulos/camara/desinstalar.sh          # baja el contenedor y quita el vigía; deja go2rtc.yaml y camara.env
sudo bash modulos/camara/desinstalar.sh --todo   # borra también /etc/ayunka/camara
```

## Problemas conocidos

- «Hay un contenedor de una instalación anterior»: ver «Actualizar desde una instalación anterior», más arriba.
- La foto no llega pero el vigía no reinicia nada: la impresora está apagada o `K2_IP` está mal en `camara.env`.
- go2rtc conectado y sin imagen: es el caso que el vigía arregla solo a los pocos minutos reiniciando el contenedor.
- La imagen va fijada a una versión de go2rtc. Con versiones anteriores a la 1.9.14 la K2 no entrega imagen
  (necesita `#format=creality`).
