"""Asistente del taller: página «pregúntale a la K2» en :8090, respondida por Gemma con la hoja de hechos.

Uso: python asistente.py [--config printers.json]   (sin --config usa la misma búsqueda que el vigilante)
"""
import argparse
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from k2asist import (cfs, config, estado as almacen, eventos, fuentes, mapeo, ollama, pausas, ranuras, sincro, spoolman,
                     tablero)
from k2asist.red import NoExiste, RedError, get_texto

log = logging.getLogger("asistente")
PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pagina.html")
PAGINA_ROLLO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rollo.html")
MAX_PREGUNTA = 500
MAX_RESULTADOS = 20
CATALOGO_VIVE = 600     # s que se guarda en memoria el catálogo externo entero
MISMO_PEDIDO = 120      # s en que un alta idéntica es el mismo toque repetido, no otra bobina


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, direccion, obtener_hechos, preguntar, mapeo=None, tablero=None, rollo=None, rollos=None):
        super().__init__(direccion, Manejador)
        self.rollo = rollo
        self.rollos = rollos
        self.obtener_hechos = obtener_hechos
        self.preguntar = preguntar
        self.mapeo = mapeo
        self.tablero = tablero
        with open(PAGINA, "rb") as f:
            self.pagina = f.read()
        with open(PAGINA_ROLLO, "rb") as f:
            self.pagina_rollo = f.read()


def crear_servidor(direccion, obtener_hechos, preguntar, mapeo=None, tablero=None, rollo=None,
                   rollos=None):
    return Servidor(direccion, obtener_hechos, preguntar, mapeo, tablero, rollo, rollos)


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
        partes = urllib.parse.urlsplit(self.path)
        if self.server.rollos and partes.path == "/rollo":
            self._responder(200, self.server.pagina_rollo, "text/html; charset=utf-8")
        elif self.server.rollos and partes.path in ("/api/rollos", "/api/catalogo"):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(partes.query).items()}
            if partes.path == "/api/rollos":
                self._spoolman(self.server.rollos.lista, q.get("impresora"), q.get("slot"), q.get("color"))
            else:
                self._spoolman(self.server.rollos.catalogo, q.get("q"))
        elif self.path in ("/", "/index.html"):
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
        if self.path == "/api/rollo/nuevo" and self.server.rollos:
            try:
                datos = self._leer_json()
            except ValueError:
                return self._responder(400, {"ok": False, "mensaje": "pedido ilegible"})
            return self._spoolman(self.server.rollos.nuevo, datos)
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

    def _spoolman(self, funcion, *args):
        """Responde lo que devuelva `funcion` (código, cuerpo); si Spoolman falla, 502 con un mensaje legible."""
        try:
            codigo, cuerpo = funcion(*args)
        except Exception as e:
            log.error("Spoolman falló: %s", e)
            causa = getattr(e.__cause__, "code", None) if isinstance(e.__cause__, urllib.error.HTTPError) else None
            if causa in (400, 422):
                codigo, cuerpo = 400, {"ok": False, "mensaje": f"Spoolman rechazó los datos (error {causa})"}
            else:
                codigo, cuerpo = 502, {"ok": False, "mensaje": "Spoolman no respondió"}
        self._responder(codigo, cuerpo)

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


def _malo(mensaje):
    return 400, {"ok": False, "mensaje": mensaje}


def _coincide(q, *campos):
    texto = " ".join(str(c or "") for c in campos).casefold()
    return all(palabra in texto for palabra in q.casefold().split())


class Rollos:
    """La página «Otro rollo»: elegir cualquier bobina del estante o registrar una nueva en la ranura."""

    def __init__(self, cfg_fn):
        self.cfg_fn = cfg_fn
        self._turno = threading.Lock()          # las altas, de a una
        self._turno_archivo = threading.Lock()  # el catálogo entero se baja una sola vez
        self._archivo = None                    # (cuándo, catálogo externo entero)
        self._ultima = {}                       # (impresora, slot) -> (pedido, bobina, cuándo)

    def _catalogo_entero(self):
        with self._turno_archivo:
            if not self._archivo or time.monotonic() - self._archivo[0] > CATALOGO_VIVE:
                self._archivo = (time.monotonic(), self._leer("/external/filament", lento=5))
            return self._archivo[1]

    def _leer(self, ruta, lento=1):
        """GET a Spoolman. Levanta RedError (NoExiste si es 404)."""
        cfg = self.cfg_fn()
        texto = get_texto(cfg["spoolman_url"].rstrip("/") + ruta, cfg["http_timeout"] * lento)
        try:
            return json.loads(texto)
        except ValueError as e:
            raise RedError(f"GET {ruta}: {e}") from e

    def _crear(self, recurso, datos):
        cfg = self.cfg_fn()
        return spoolman.crear(cfg["spoolman_url"], recurso, datos, cfg["http_timeout"])

    def _ranura_mala(self, impresora, slot):
        if impresora not in {p["name"] for p in self.cfg_fn()["printers"]}:
            return f"impresora desconocida: {impresora}"
        if not re.fullmatch(r"\d[A-D]", str(slot or "")):
            return f"ranura desconocida: {slot}"
        return None

    def lista(self, impresora, slot, color):
        error = self._ranura_mala(impresora, slot)
        if error:
            return _malo(error)
        color = "#" + str(color or "").lstrip("#").upper()
        color = color if re.fullmatch(r"#[0-9A-F]{6}", color) else None
        bobinas = self._leer("/spool")
        actual = ranuras._por_slot(impresora, bobinas).get(slot)

        def ficha(b):
            fil = b.get("filament") or {}
            return {"id": b["id"], "nombre": fil.get("name") or f"bobina {b['id']}",
                    "marca": (fil.get("vendor") or {}).get("name") or "", "material": fil.get("material") or "",
                    "color": ranuras._color(b), "restante": b.get("remaining_weight")}

        def parecido(b):
            c = ranuras._color(b)
            return (c is None, sincro._dist(color, c) if color and c else 0, sincro._orden_abierto(b))

        rollos = [ficha(b) for b in sorted(sincro.en_estante(bobinas), key=parecido)]
        return 200, {"ok": True, "color": color, "actual": ficha(actual) if actual else None, "rollos": rollos}

    def catalogo(self, q):
        q = str(q or "").strip()[:80]
        if len(q) < 2:
            return _malo("escribe al menos 2 letras")
        mios = []
        for f in self._leer("/filament"):
            marca = (f.get("vendor") or {}).get("name")
            if _coincide(q, marca, f.get("name"), f.get("material")):
                mios.append({"id": f["id"], "nombre": f.get("name") or "", "marca": marca or "",
                             "material": f.get("material") or "", "color": f.get("color_hex")})
        aviso, externos = None, []
        try:
            externos = self._buscar_externo(q)
        except RedError as e:
            log.warning("sin catálogo externo: %s", e)
            aviso = "El catálogo externo no responde; solo aparecen tus filamentos."
        return 200, {"ok": True, "mios": mios[:MAX_RESULTADOS], "aviso": aviso, "externos": [
            {"id": e["id"], "nombre": e.get("name") or "", "marca": e.get("manufacturer") or "",
             "material": e.get("material") or "", "color": e.get("color_hex") or (e.get("color_hexes") or [None])[0],
             "peso": e.get("weight")} for e in externos[:MAX_RESULTADOS]]}

    def _buscar_externo(self, q):
        try:
            return self._leer("/external/filament/search?" + urllib.parse.urlencode(
                {"query": q, "limit": MAX_RESULTADOS}), lento=3)
        except NoExiste:  # Spoolman sin /search: llega el archivo entero y se filtra aquí
            return [e for e in self._catalogo_entero()
                    if _coincide(q, e.get("manufacturer"), e.get("name"), e.get("material"))]

    def nuevo(self, datos):
        with self._turno:
            return self._alta(datos)

    def _alta(self, datos):
        """Valida todo antes de escribir; crea marca y filamento si faltan, la bobina, y la deja en la ranura."""
        impresora, slot = str(datos.get("impresora") or ""), str(datos.get("slot") or "")
        filamento_id, externo_id = datos.get("filamento_id"), datos.get("externo_id")
        error = self._ranura_mala(impresora, slot)
        if error:
            return _malo(error)
        if bool(filamento_id) == bool(externo_id):
            return _malo("elige un filamento")
        pedido = (str(filamento_id or ""), str(externo_id or ""))
        anterior = self._ultima.get((impresora, slot))
        bobinas = self._leer("/spool")
        if anterior and anterior[0] == pedido and time.monotonic() - anterior[2] < MISMO_PEDIDO:
            puesta = ranuras._por_slot(impresora, bobinas).get(slot)
            if puesta and puesta["id"] == anterior[1]:
                return 200, {"ok": True, "mensaje": f"Ese rollo ya quedó registrado en {slot}"}
        if filamento_id:
            filamento = next((f for f in self._leer("/filament") if str(f["id"]) == str(filamento_id)), None)
            if filamento is None:
                return _malo(f"no existe el filamento {filamento_id}")
        else:
            filamento = self._filamento_externo(str(externo_id))
            if filamento is None:
                return _malo("ese filamento no está en el catálogo, o le falta la densidad o el diámetro")
        bobina = {"filament_id": filamento["id"], "location": sincro.ESTANTE}
        if filamento.get("weight"):
            bobina["initial_weight"] = filamento["weight"]
        creada = self._crear("spool", bobina)
        nueva = {"id": creada["id"], "location": sincro.ESTANTE, "filament": filamento}
        cfg = self.cfg_fn()
        try:
            # mientras se creaba, un botón del aviso o el vigilante pudieron llenar la ranura: se mira de nuevo
            otras = [b for b in self._leer("/spool") if b["id"] != nueva["id"]]
            ok, mensaje = sincro.elegir(
                impresora, slot, nueva["id"], otras + [nueva],
                lambda spool, loc: spoolman.ubicar(cfg["spoolman_url"], spool, loc, cfg["http_timeout"]))
        except RedError as e:
            log.error("bobina %s creada pero no quedó en %s: %s", nueva["id"], slot, e)
            return 502, {"ok": False, "mensaje": f"La bobina {nueva['id']} quedó registrada en el {sincro.ESTANTE}, "
                                                 f"pero no pude ponerla en {slot}: elígela en la lista."}
        log.info("rollo nuevo: bobina %s en %s %s", nueva["id"], impresora, slot)
        if ok:
            self._ultima[impresora, slot] = (pedido, nueva["id"], time.monotonic())
        return 200 if ok else 400, {"ok": ok, "mensaje": mensaje}

    def _filamento_externo(self, externo_id):
        """El filamento de Spoolman para ese ítem del catálogo externo; lo crea (y su marca) si falta."""
        ya = self._leer("/filament?" + urllib.parse.urlencode({"external_id": externo_id}))
        ya = next((f for f in ya if f.get("external_id") == externo_id), None)
        if ya:
            return ya
        e = next((x for x in self._catalogo_entero() if x.get("id") == externo_id), None)
        if not e or not e.get("density") or not e.get("diameter"):
            return None
        marca = str(e.get("manufacturer") or "").strip()
        vendor = None
        if marca:
            parecidas = self._leer("/vendor?" + urllib.parse.urlencode({"name": marca}))
            vendor = next((v for v in parecidas if str(v.get("name") or "").casefold() == marca.casefold()), None)
            vendor = vendor or self._crear("vendor", {"name": marca})
        datos = {"name": e.get("name"), "vendor_id": (vendor or {}).get("id"), "material": e.get("material"),
                 "density": e["density"], "diameter": e["diameter"], "weight": e.get("weight"),
                 "spool_weight": e.get("spool_weight"),
                 "color_hex": e.get("color_hex") or (e.get("color_hexes") or [None])[0], "external_id": externo_id,
                 "settings_extruder_temp": e.get("extruder_temp"), "settings_bed_temp": e.get("bed_temp")}
        return self._crear("filament", {k: v for k, v in datos.items() if v is not None})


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
                         rollo=elegir_rollo(recargable.actual), rollos=Rollos(recargable.actual))
    log.info("asistente en :%d con %s", cfg["port"], cfg["ollama_model"])
    srv.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
