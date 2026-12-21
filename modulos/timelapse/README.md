# <img src="../../docs/imagenes/iconos/timelapse.svg" alt="" width="44" height="44" align="absmiddle"> timelapse

Saca una foto por capa mientras la impresora imprime y, al terminar, arma el video del trabajo.

## Qué hace

```mermaid
flowchart LR
  mk["Moonraker<br/>estado y capa"] -- "GET cada 5 s" --> tl["k2-timelapse"]
  cam["go2rtc<br/>módulo camara"] -- "foto" --> tl
  tl --> fotos[("fotos por trabajo<br/>/srv/portada/timelapse")]
  tl -- "al terminar: ffmpeg" --> vid["video .mp4"]
  fotos --> web["http://#lt;nombre o IP de tu Pi#gt;/timelapse/"]
  vid --> web
```

El servicio `k2-timelapse` le pregunta a Moonraker cada 5 segundos si la impresora está imprimiendo. Mientras imprime
guarda una foto cada vez que cambia la capa y, como respaldo, una cada 60 segundos (cada 15 en la primera capa, para
mirar cómo pega). Cada trabajo tiene su carpeta `AAAA-MM-DD_HHMM_<archivo>/` con las fotos `NNNNN.jpg`. Al terminar arma
`<carpeta>.mp4` con ffmpeg a 30 cuadros por segundo (si hay menos de 5 fotos no hace video). Solo lee: Moonraker por `GET`
y la foto de go2rtc; no toca la impresora.

## Qué NO hace

- No saca la foto él mismo: la pide al módulo [camara](../camara/README.md).
- No controla la impresora ni pausa para fotografiar: solo mira.
- No borra fotos ni videos viejos: cuida el espacio de `/srv/portada/timelapse` tú.
- No sirve la carpeta en la web: trae el trozo de nginx `nginx/timelapse.conf` para el módulo tablero.

## Dónde corre

En la misma Raspberry Pi que el módulo camara, como el servicio `k2-timelapse` con el usuario `k2timelapse`. Escribe en
`/srv/portada/timelapse` con permisos de lectura para todos, porque lo leen el nginx de la portada y el
[vigilante](../vigilante/README.md) (que cruza cada carpeta con el historial de trabajos).

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| camara | módulo | sí | — | entrega las fotos de la cámara por go2rtc (:1984), que el timelapse pide una por capa |
| python3 | runtime | sí | ≥ 3.11 | corre timelapse.py, que solo usa la biblioteca estándar |
| ffmpeg | apt | sí | — | arma el video con las fotos al terminar cada impresión |
| moonraker | servicio | sí | — | la impresora dice por ahí si está imprimiendo y en qué capa va (el timelapse solo lee) |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh timelapse
```

Instala `ffmpeg`, instala antes el módulo camara, deja el programa en `/opt/ayunka/timelapse`, la configuración en
`/etc/ayunka/timelapse/timelapse.env` y el servicio `k2-timelapse`. Se puede repetir: no pisa tu `timelapse.env`.
Con la dirección de ejemplo el servicio queda activado pero sin arrancar: se arranca cuando la completas.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh timelapse`, sobre una Debian 13 recién instalada):

```bash
# Primero el módulo 'camara', que este necesita:
bash instalar.sh camara
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends ffmpeg python3
# el instalador del módulo
sudo bash modulos/timelapse/instalar.sh
```

Servicio externo obligatorio: [moonraker](../../docs/servicios/moonraker.md): la impresora dice por ahí si está imprimiendo y en qué capa va (el timelapse solo lee).
<!-- instalacion:fin -->

## Configurar

Edita `sudo nano /etc/ayunka/timelapse/timelapse.env` (cada clave tiene un valor por defecto si falta):

```
MOONRAKER=http://192.0.2.10:4408
FOTO=http://localhost:1984/api/frame.jpeg?src=k2
BASE=/srv/portada/timelapse
CADA=60
CADA_CAPA1=15
```

- `MOONRAKER`: la dirección de Moonraker de tu impresora. **Hay que ponerla:** no existe un valor por defecto que sirva
  para todos, el del archivo es solo un ejemplo.
- `FOTO`: de dónde se pide la foto (el stream `k2` de go2rtc).
- `BASE`: dónde se guardan fotos y videos. Si la cambias, agrega esa carpeta a `ReadWritePaths` con
  `sudo systemctl edit k2-timelapse`, y cambia también `timelapse_dir` del vigilante: los dos leen la misma carpeta.
- `CADA` y `CADA_CAPA1`: segundos entre fotos de respaldo, en general y durante la primera capa.

Después de editar: `sudo systemctl restart k2-timelapse`.

## Probar que funciona

```
sudo systemctl start k2-timelapse
journalctl -u k2-timelapse -f
```

Al empezar una impresión dice «empieza /srv/portada/timelapse/…» y las fotos aparecen en esa carpeta; al terminar dice
«video … N fotos». A mano, para ver la configuración que lee: `sudo python3 /opt/ayunka/timelapse/timelapse.py` (se detiene
con Ctrl+C; sin sudo no puede leer `timelapse.env`, lo avisa y usa los valores por defecto).

Pruebas del módulo. Una Debian 13 no deja instalar con `pip` en el sistema, así que van en un entorno virtual. Desde la raíz del repo:

```
sudo apt-get install -y python3-venv
cd modulos/timelapse
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

## Desinstalar

```
sudo bash modulos/timelapse/desinstalar.sh          # quita el servicio y el programa; deja la configuración y los videos
sudo bash modulos/timelapse/desinstalar.sh --todo   # borra también /etc/ayunka/timelapse (tus videos no se tocan nunca)
```

## Problemas conocidos

- No saca fotos y el log calla: `MOONRAKER` apunta a la dirección de ejemplo; ponle la de tu impresora y reinicia.
- Fotos de menos de 5 KB no se guardan (la cámara devolvió algo vacío): revisa el módulo camara.
- Un video con pocos cuadros: la impresión duró menos de 5 fotos; no se arma.
- La carpeta de fotos solo se escribe con el usuario `k2timelapse`; si la creaste a mano con otro dueño, el servicio falla
  al guardar: `sudo chown k2timelapse: /srv/portada/timelapse`.
