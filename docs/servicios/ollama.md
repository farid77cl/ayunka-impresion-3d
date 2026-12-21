# Ollama

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
Un servidor de modelos de lenguaje que corre en tu propia máquina, sin enviar nada a internet.

## Dónde corre
En la Pi (o cualquier Debian) con Docker, puerto 11434, publicado solo en la propia máquina (127.0.0.1): el asistente lo usa por `localhost`. Un modelo grande necesita RAM; en una Pi chica elige uno pequeño.

## Qué módulos lo usan
Los que declaran `ollama` en `servicios` de su `modulo.json`.

## Cómo se instala
```
sudo python3 herramientas/requisitos.py --docker   # instala Docker con compose v2 desde download.docker.com (en una Debian limpia; `--plan` lo muestra)
sudo bash docs/servicios/ollama/instalar.sh
sudo docker exec ollama ollama pull <modelo>
```
Imagen `ollama/ollama` con la etiqueta fija `0.40.25` (la última estable de la lista de Docker Hub, mirada el 20/12/2026). Los modelos quedan en `/var/lib/ollama`. Variables: `OLLAMA_PUERTO`, `OLLAMA_DATOS`.

## Cómo comprobar que funciona
```
curl -s http://localhost:11434/api/tags
```
Debe responder una lista JSON (vacía si aún no bajaste ningún modelo).

## Cómo quitarlo
```
sudo bash docs/servicios/ollama/instalar.sh --quitar          # deja los modelos
sudo bash docs/servicios/ollama/instalar.sh --quitar --todo   # borra también los modelos
```
