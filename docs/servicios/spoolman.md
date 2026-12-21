# Spoolman

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
Un inventario de carretes de filamento: cuánto queda de cada uno y de qué material es.

## Dónde corre
En la Pi (o cualquier Debian), dentro de Docker, con el puerto 7912. No es un módulo de este repo: es un programa ajeno que se instala aparte.

## Qué módulos lo usan
Los que declaran `spoolman` en `servicios` de su `modulo.json` (la tabla «Depende de» de cada README lo muestra).

## Cómo se instala
Docker y la imagen se instalan con el script de esta carpeta (nada de esto se supone ya instalado):

```
sudo python3 herramientas/requisitos.py --docker   # instala Docker con compose v2 desde download.docker.com (en una Debian limpia; `--plan` lo muestra)
sudo bash docs/servicios/spoolman/instalar.sh
```

Usa la imagen `ghcr.io/donkie/spoolman` con la etiqueta fija `0.27.1` (la más alta de la lista de etiquetas del registro, mirada el 20/12/2026; para subirla, cambia `IMAGEN` en el script). Los datos quedan en `/var/lib/spoolman` y el puerto es el 7912. Se puede repetir sin problema. Variables: `SPOOLMAN_PUERTO`, `SPOOLMAN_DATOS`.

## Cómo comprobar que funciona
```
curl -s http://mi-pi.local:7912/api/v1/health
```
Debe responder `{"status":"healthy"}`. También se abre `http://mi-pi.local:7912` en el navegador.

## Cómo quitarlo
```
sudo bash docs/servicios/spoolman/instalar.sh --quitar          # deja los datos
sudo bash docs/servicios/spoolman/instalar.sh --quitar --todo   # borra también los datos
```
