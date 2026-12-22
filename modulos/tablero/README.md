# <img src="../../docs/imagenes/iconos/tablero.svg" alt="" width="44" height="44" align="absmiddle"> tablero

La portada del taller: una página con el estado de tus impresoras, el filamento y los avisos, servida en el puerto 80 por un nginx en Docker que reúne las rutas de los demás módulos.

## Qué hace

![Captura del tablero con una impresora imprimiendo al 42 %, su cámara en vivo, tres bobinas de ejemplo y los accesos rápidos](docs/captura.png)

Instala la página del tablero y el contenedor `portada` (nginx con la etiqueta fijada), y deja a cada módulo colgarse de él:

- **La página** (`/`): una tarjeta por impresora con su avance, su cámara y sus temperaturas, el filamento por color con
  aviso de relevo, los avisos, los últimos trabajos y los timelapses. Lo que depende de otro módulo solo se muestra si
  ese módulo responde: sin `/camara/` no hay cámaras, sin `/tiendas/stock.json` no hay acceso a las tiendas, sin `/studio/`
  no hay pestaña de Studio y sin `/timelapse/` no hay galería ni timelapses. El acceso a Fluidd abre el de tu impresora.
- **La página de tiendas** (`/tiendas/`): cada filamento trae un botón 🔔 Vigilar para recibir un aviso en el celular
  cuando vuelva el stock o baje el precio. Los pasos, y qué hacer si algo falla, están en
  [Vigilar desde la página](../stock-tiendas/README.md#vigilar-desde-la-página) (módulo stock-tiendas).
- **Los trozos de nginx:** cada módulo que se ve en el tablero trae su `nginx/<módulo>.conf` y su instalador lo deja en
  `/etc/ayunka/tablero.d/`. Hoy son `asistente` (`/api/tablero`), `camara` (`/camara/`), `timelapse` (`/timelapse/`) y
  `studio` (`/studio/`). Si instalas el tablero después, recoge los de los módulos que ya estaban.
- **Dos rutas propias**, que se generan al instalar desde `tablero.env`: `/api/k2/` hacia Moonraker (los POST de pausar,
  reanudar y cancelar solo pasan si vienen de esta misma página) y `/api/spoolman/` hacia Spoolman, de solo lectura.

## Qué NO hace

- No lee las impresoras ni calcula nada: la página dibuja lo que le da `/api/tablero`, del módulo [asistente](../asistente/README.md). Sin él, la página oculta la parte de las impresoras, dice qué módulo instalar y deja los accesos.
- No trae cámara, timelapse ni Studio: son sus propios módulos, y el tablero solo les presta la ruta.
- No tiene usuarios ni contraseña. **La portada solo debe verse desde tu red local o tu tailnet, nunca publicada en
  internet:** muestra el enlace de suscripción a los avisos (con tu tópico de ntfy, para que el celular se suscriba) y
  reenvía el control de la impresora.
- No guarda ninguna dirección real en este repo: la de tu Moonraker vive en `/etc/ayunka/tablero/tablero.env`.

## Dónde corre

En la Raspberry Pi (o cualquier Debian con Docker) de tu red local, como el contenedor `portada` en el puerto 80. La
página es de navegador, sin build: la abre cualquier aparato de la red.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| asistente | módulo | no | — | la parte de las impresoras de la página (estado, filamento, avisos y trabajos, en /api/tablero); sin él la página muestra solo los accesos |
| camara | módulo | no | — | la foto en vivo de cada impresora; sin él la página no muestra las cámaras |
| timelapse | módulo | no | — | la lista de videos y fotos de cada impresión |
| studio | módulo | no | — | la pestaña de Studio dentro del tablero y su dirección /studio/ |
| stock-tiendas | módulo | no | — | el acceso a las tiendas con su stock; sin él esa sección no aparece |
| nginx | docker | sí | 1.28.1-alpine | el contenedor «portada», que sirve la página y le pasa a cada módulo su ruta (puerto 80) |
| moonraker | servicio | no | — | el control del taller (pausar, reanudar, cancelar) y la telemetría directa pasan por /api/k2/; sin él esa ruta no existe |
| spoolman | servicio | no | — | Studio consulta las bobinas por /api/spoolman/, solo lectura |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh tablero
```

Instala Docker si falta, baja la imagen de nginx, deja la página en `/srv/portada`, la base de nginx en
`/opt/ayunka/tablero/nginx`, tu configuración en `/etc/ayunka/tablero/tablero.env` y levanta el contenedor `portada`.
Se puede repetir: no pisa tu `tablero.env`, y si la portada ya corre solo recarga nginx. Una portada de una instalación
anterior (con la configuración montada como archivo) se rehace una sola vez.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh tablero`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends ca-certificates curl gnupg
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
sudo docker pull nginx:1.28.1-alpine
# el instalador del módulo
sudo bash modulos/tablero/instalar.sh
```

Servicio externo opcional: [moonraker](../../docs/servicios/moonraker.md): el control del taller (pausar, reanudar, cancelar) y la telemetría directa pasan por /api/k2/; sin él esa ruta no existe.

Servicio externo opcional: [spoolman](../../docs/servicios/spoolman.md): Studio consulta las bobinas por /api/spoolman/, solo lectura.
<!-- instalacion:fin -->

## Configurar

Edita `sudo nano /etc/ayunka/tablero/tablero.env` y vuelve a correr `sudo bash modulos/tablero/instalar.sh`, que
regenera los trozos de nginx:

```
K2_MOONRAKER=http://192.0.2.10:4408
SPOOLMAN_URL=http://host.docker.internal:7912
```

Los dos vienen vacíos: el tablero no depende de ningún módulo y cada parte aparece solo si lo que necesita está. Un valor
vacío significa «sin esa ruta»: el instalador no genera su trozo (y quita el de una corrida anterior).

- `K2_MOONRAKER`: la dirección de Moonraker de tu impresora, como la ve la Pi; da la ruta `/api/k2/`. Solo `http://` o
  `https://` con un nombre o una IP; el instalador rechaza cualquier otra cosa que no esté vacía.
- `SPOOLMAN_URL`: Spoolman visto desde el contenedor (`host.docker.internal` es la Pi); da la ruta `/api/spoolman/`.

Un módulo propio se cuelga igual que los demás: deja un archivo `.conf` con sus `location` en `/etc/ayunka/tablero.d/`
y recarga con `sudo docker exec portada nginx -s reload`. Un trozo que sea un `server` completo (por ejemplo, otra página en
otro nombre de host) va en `/etc/ayunka/tablero.d/servidores/`.

## Probar que funciona

```
curl -s -o /dev/null -w '%{http_code}\n' http://localhost/          # 200
curl -s http://localhost/api/tablero | head -c 200                  # el JSON del asistente
sudo docker exec portada nginx -t                                   # syntax is ok
```

Abre `http://<nombre o IP de tu Pi>/` en el navegador. Pruebas del módulo (desde la raíz del repo): `node --test 'modulos/tablero/tests/*.test.js'`.
Las de nginx usan Docker y la imagen fijada; si no hay Docker, se saltan diciendo por qué.

## Desinstalar

```
sudo bash modulos/tablero/desinstalar.sh          # baja la portada y quita la página; deja tablero.env
sudo bash modulos/tablero/desinstalar.sh --todo   # borra también /etc/ayunka/tablero
```

No toca los trozos ni los archivos de otros módulos (Studio, los timelapses).

## Problemas conocidos

- «Bind for 0.0.0.0:80 failed»: otro programa usa el puerto 80; páralo o cambia el `-p 80:80` del instalador.
- La página dice «No pude leer el tablero»: el módulo `asistente` está instalado pero no responde; revisa `systemctl status k2-asistente`. Si dice «instala el módulo asistente», es que `/api/tablero` no existe.
- `/api/k2/` da 404: `K2_MOONRAKER` está vacío. Da 502: esa dirección no responde desde la Pi.
- Un POST a `/api/k2/` da 403 si lo mandas desde otro sitio o sin cabecera `Origin`; es a propósito.
- Si abres la portada con un nombre distinto al que usaste al mandar el POST (por ejemplo IP en vez de `<nombre o IP de tu Pi>`),
  el botón da 403: usa siempre la misma dirección.
- La guarda de los POST compara `Origin` con `Host`; un ataque de DNS rebinding (una página que hace que su nombre apunte a tu Pi) la pasa, y detrás está el G-code de la impresora. Moonraker en la misma red tiene la misma exposición. Úsalo solo en una red de confianza.
