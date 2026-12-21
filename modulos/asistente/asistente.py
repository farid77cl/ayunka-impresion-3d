"""Asistente del taller: página «pregúntale a la K2» en :8090, respondida por Gemma con la hoja de hechos.

Uso: python asistente.py [--config printers.json]   (sin --config usa la misma búsqueda que el vigilante)
"""
import argparse
import json
import logging
import os
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from k2asist import cfs, config, estado as almacen, eventos, fuentes, mapeo, ollama, pausas, sincro, spoolman, tablero

log = logging.getLogger("asistente")
PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pagina.html")
MAX_PREGUNTA = 500


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, direccion, obtener_hechos, preguntar, mapeo=None, tablero=None, rollo=None):
        super().__init__(direccion, Manejador)
        self.rollo = rollo
        self.obtener_hechos = obtener_hechos
        self.preguntar = preguntar
        self.mapeo = mapeo
        self.tablero = tablero
        with open(PAGINA, "rb") as f:
            self.pagina = f.read()


def crear_servidor(direccion, obtener_hechos, preguntar, mapeo=None, tablero=None, rollo=None):
    return Servidor(direccion, obtener_hechos, preguntar, mapeo, tablero, rollo)


class Manejador(BaseHTTPRequestHandler):
    server_version = "k2-asistente"

    def _responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        if not isinstance(cuerpo, bytes):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._responder(200, self.server.pagina, "text/html; charset=utf-8")
        elif self.path == "/api/hechos":
            self._responder(200, {"hechos": self.server.obtener_hechos()})
        elif self.path == "/api/herramientas" and self.server.mapeo:
            self._responder(200, self.server.mapeo.leer())
        elif self.path == "/api/tablero" and self.server.tablero:
            try:
                datos = self.server.tablero()
            except Exception:
                log.exception("el tablero falló")
                return self._responder(500, {"error": "el tablero falló; mira el log de k2-asistente"})
            self._responder(200, datos)
        else:
            self._responder(404, {"error": "no existe"})

    def _leer_json(self):
        largo = min(int(self.headers.get("Content-Length") or 0), 8192)
        datos = json.loads(self.rfile.read(largo).decode("utf-8"))
        if not isinstance(datos, dict):
            raise ValueError("se esperaba un objeto JSON")
        return datos

    def _origen_ajeno(self):
        """Un navegador manda Origin en todo POST; si viene, su host:puerto tiene que ser el Host llamado.

        Sin Origin pasa: así llegan curl y el botón de ntfy, que no son una página de otro sitio.
        """
        origen = self.headers.get("Origin")
        if origen is None:
            return False
        partes = urllib.parse.urlsplit(origen)
        host = (self.headers.get("Host") or "").lower()
        return partes.scheme not in ("http", "https") or not host or partes.netloc.lower() != host

    def do_POST(self):
        if self._origen_ajeno():
            return self._responder(403, {"error": "este pedido viene de otra página"})
        if self.path == "/api/herramientas" and self.server.mapeo:
            return self._herramientas()
        if self.path.startswith("/api/rollo?") and self.server.rollo:
            return self._rollo()
        if self.path != "/api/preguntar":
            return self._responder(404, {"error": "no existe"})
        try:
            pregunta = str(self._leer_json().get("pregunta") or "").strip()
        except ValueError:
            return self._responder(400, {"error": "pedido ilegible"})
        if not pregunta or len(pregunta) > MAX_PREGUNTA:
            return self._responder(400, {"error": f"escribe una pregunta de hasta {MAX_PREGUNTA} letras"})
        inicio = time.monotonic()
        hechos = self.server.obtener_hechos()
        try:
            respuesta = self.server.preguntar(hechos, pregunta)
        except Exception as e:
            log.error("Gemma no respondió: %s", e)
            return self._responder(502, {"error": "Gemma no respondió; mira los hechos de abajo.",
                                         "hechos": hechos, "segundos": round(time.monotonic() - inicio, 1)})
        segundos = round(time.monotonic() - inicio, 1)
        log.info("pregunta %r -> %r (%.1f s)", pregunta, respuesta, segundos)
        self._responder(200, {"respuesta": respuesta or "no sé", "hechos": hechos, "segundos": segundos})

    def _herramientas(self):
        try:
            datos = self._leer_json()
            nuevo = self.server.mapeo.guardar(str(datos.get("impresora") or ""), datos.get("herramientas"))
        except ValueError as e:
            return self._responder(400, {"error": str(e)})
        except OSError as e:
            log.error("no pude guardar el mapeo: %s", e)
            return self._responder(500, {"error": "no pude guardar printers.json"})
        log.info("mapeo de herramientas cambiado: %s -> %s", datos.get("impresora"), datos.get("herramientas"))
        self._responder(200, nuevo)

    def _rollo(self):
        """El botón del aviso «¿qué rollo pusiste?» (ntfy hace el POST desde el celular)."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        impresora, slot, bobina = (q.get(k, [""])[0] for k in ("impresora", "slot", "bobina"))
        if not impresora or not slot or not bobina:
            return self._responder(400, {"ok": False, "mensaje": "faltan impresora, slot o bobina"})
        try:
            ok, mensaje = self.server.rollo(impresora, slot, bobina)
        except Exception as e:
            log.error("no pude cambiar el rollo de %s %s: %s", impresora, slot, e)
            return self._responder(502, {"ok": False, "mensaje": "Spoolman no aceptó el cambio"})
        log.info("botón de rollo: %s %s <- %s: %s", impresora, slot, bobina, mensaje)
        self._responder(200 if ok else 400, {"ok": ok, "mensaje": mensaje})

    def log_message(self, formato, *args):
        log.debug("%s %s", self.address_string(), formato % args)


def armar_tablero(cfg_fn, ruta_pausas):
    """El /api/tablero real: Moonraker (solo GET), Spoolman y los archivos del vigilante."""
    def leer_trozos(url, archivo):
        return fuentes.trozos_gcode(url, archivo, cfg_fn()["http_timeout"] * 3)

    cache = pausas.Pausas(ruta_pausas, leer_trozos)

    def armar():
        cfg = cfg_fn()
        t = cfg["http_timeout"]
        carpeta = os.path.dirname(cfg["state_file"])
        return tablero.recolectar(
            cfg, time.time(),
            leer=lambda url: fuentes.leer_impresora(url, t),
            historial=lambda url: fuentes.historial(url, 5, t),
            bobinas=lambda: fuentes.bobinas(cfg["spoolman_url"], t),
            pausa=cache.obtener,
            estado_vigilante=almacen.cargar(cfg["state_file"]),
            eventos=eventos.ultimos(os.path.join(carpeta, "eventos.jsonl"), 50),
            registro=almacen.cargar(os.path.join(carpeta, "descontados.json")),
            cfs_uso=lambda url: cfs.leer_uso(url, t))
    return armar


def elegir_rollo(cfg_fn):
    def rollo(impresora, slot, bobina):
        cfg = cfg_fn()
        t = cfg["http_timeout"]
        if impresora not in {p["name"] for p in cfg["printers"]}:
            return False, f"impresora desconocida: {impresora}"
        return sincro.elegir(impresora, slot, bobina, fuentes.bobinas(cfg["spoolman_url"], t),
                             lambda spool, loc: spoolman.ubicar(cfg["spoolman_url"], spool, loc, t))
    return rollo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=None)
    ap.add_argument("--cache-pausas", default="/var/lib/k2-asistente/pausas.json")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    ruta = config.buscar_ruta(args.config)
    recargable = config.Recargable(ruta)
    cfg = recargable.actual()
    srv = crear_servidor(("0.0.0.0", cfg["port"]), lambda: fuentes.hoja_actual(recargable.actual()),
                         lambda h, p: ollama.preguntar(recargable.actual(), h, p),
                         mapeo.Mapeo(ruta, lambda: fuentes.bobinas(cfg["spoolman_url"], cfg["http_timeout"])),
                         tablero.Memo(armar_tablero(recargable.actual, args.cache_pausas), 4),
                         rollo=elegir_rollo(recargable.actual))
    log.info("asistente en :%d con %s", cfg["port"], cfg["ollama_model"])
    srv.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
