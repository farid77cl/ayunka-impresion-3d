# ntfy

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
Un servicio de avisos al celular: un programa manda un texto a un tópico y la app del teléfono lo muestra. El tópico funciona como contraseña: quien lo sabe puede leer y escribir, así que usa uno largo y difícil de adivinar (aquí el ejemplo `tu-topico-secreto`).

## Dónde corre
Dos formas, elige una:

- **A. Servidor público + app del celular.** No instalas nada en la Pi. Instala la app ntfy en el teléfono (Play Store, F-Droid o App Store), toca «+», escribe tu tópico y deja el servidor `ntfy.sh`. Los avisos pasan por un servidor ajeno.
- **B. Tu propio servidor, en la Pi, con Docker.** Los avisos no salen de tu red. Se instala con el script de esta carpeta (abajo).

## Crear el canal (un comando)
Con el módulo `avisos` instalado:
```
sudo ayunka-crear-canal                                        # con ntfy.sh (forma A)
sudo ayunka-crear-canal --servidor http://mi-pi.local:2586     # con tu servidor (forma B)
```
Inventa el tópico, lo guarda, muestra el QR para Android (necesita `qrencode`) y el tópico para pegar en iPhone, y manda un aviso de prueba. Los pasos a mano de abajo quedan como alternativa.

## Qué módulos lo usan
Los que declaran `ntfy` en `servicios` de su `modulo.json` (avisos, vigilante…). Siempre es opcional: sin tópico los módulos siguen andando.

## Cómo se instala (forma B)
```
sudo python3 herramientas/requisitos.py --docker   # instala Docker con compose v2 desde download.docker.com (en una Debian limpia; `--plan` lo muestra)
sudo bash docs/servicios/ntfy/instalar.sh
```
Imagen `binwiederhier/ntfy` con la etiqueta fija `v2.38.4` (la última estable de la lista de etiquetas de Docker Hub, mirada el 20/12/2026). Puerto 2586; caché en `/var/cache/ntfy`; configuración en `/etc/ayunka/ntfy`. Se puede repetir. Variables: `NTFY_PUERTO`, `NTFY_CACHE`, `NTFY_CONFIG`, `NTFY_URL`.

**Suscribir el celular a tu servidor:** en la app, menú ⋮ → Ajustes → «Servidor predeterminado» (o al tocar «+», activa «Usar otro servidor») y escribe `http://mi-pi.local:2586`; luego suscríbete al tópico `tu-topico-secreto`. El teléfono tiene que estar en la misma red que la Pi, o alcanzarla por una VPN.

**iPhone con servidor propio:** iOS no mantiene una conexión abierta con tu servidor; recibe los avisos por el servicio de notificaciones de Apple, y eso solo funciona si tu servidor le avisa a `ntfy.sh`. Pon `upstream-base-url: "https://ntfy.sh"` en `/etc/ayunka/ntfy/server.yml` (el instalador no lo crea: créalo si no existe, con esa sola línea) y reinicia el contenedor. Sin esa línea **no llega ningún aviso al iPhone**. Android no lo necesita: la app abre su propia conexión con tu servidor.

## Cómo comprobar que funciona
```
curl -d "hola" http://mi-pi.local:2586/tu-topico-secreto
```
El teléfono suscrito debe mostrar «hola». Con la forma A, el mismo comando con `https://ntfy.sh/tu-topico-secreto`.

## Cómo quitarlo
```
sudo bash docs/servicios/ntfy/instalar.sh --quitar          # deja caché y configuración
sudo bash docs/servicios/ntfy/instalar.sh --quitar --todo   # las borra
```
Con la forma A basta desuscribirse en la app.
