import json
import unittest
import urllib.error
import urllib.parse
import urllib.request

import asistente
from k2asist import sincro
from tests.apoyo import servir


class TestAsistente(unittest.TestCase):
    def setUp(self):
        self.preguntas = []

        def preguntar(hechos, pregunta):
            self.preguntas.append((hechos, pregunta))
            return "Faltan 1 h 30 min."

        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "K2: imprimiendo", preguntar)
        self.srv, self.url = servir(app)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def post(self, datos):
        req = urllib.request.Request(self.url + "/api/preguntar", data=json.dumps(datos).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def test_pagina(self):
        with urllib.request.urlopen(self.url + "/", timeout=5) as r:
            html = r.read().decode("utf-8")
            self.assertEqual(r.status, 200)
            self.assertIn("text/html", r.headers["Content-Type"])
        self.assertIn("pregúntale a la K2", html)
        self.assertIn("pensando", html)
        self.assertIn("viewport", html)

    def test_pregunta(self):
        status, datos = self.post({"pregunta": "¿cuánto falta?"})
        self.assertEqual(status, 200)
        self.assertEqual(datos["respuesta"], "Faltan 1 h 30 min.")
        self.assertEqual(datos["hechos"], "K2: imprimiendo")
        self.assertGreaterEqual(datos["segundos"], 0)
        self.assertEqual(self.preguntas, [("K2: imprimiendo", "¿cuánto falta?")])

    def test_pregunta_vacia_es_400(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.post({"pregunta": "  "})
        self.assertEqual(cm.exception.code, 400)

    def test_pregunta_larguisima_es_400(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.post({"pregunta": "x" * 2000})
        self.assertEqual(cm.exception.code, 400)

    def test_ollama_caido_devuelve_502_con_hechos(self):
        def roto(h, p):
            raise OSError("ollama caído")
        self.srv.preguntar = roto
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.post({"pregunta": "hola"})
        self.assertEqual(cm.exception.code, 502)
        cuerpo = json.loads(cm.exception.read().decode("utf-8"))
        self.assertEqual(cuerpo["hechos"], "K2: imprimiendo")

    def test_hechos_solos(self):
        with urllib.request.urlopen(self.url + "/api/hechos", timeout=5) as r:
            self.assertEqual(json.loads(r.read().decode())["hechos"], "K2: imprimiendo")

    def test_ruta_desconocida_404(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(self.url + "/nada", timeout=5)
        self.assertEqual(cm.exception.code, 404)


class TestApiTablero(unittest.TestCase):
    def setUp(self):
        self.llamadas = 0

        def tablero():
            self.llamadas += 1
            return {"generado": 1.0, "impresoras": [{"nombre": "K2", "estado": "printing"}]}

        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "", lambda h, p: "", tablero=tablero)
        self.srv, self.url = servir(app)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_entrega_el_json(self):
        with urllib.request.urlopen(self.url + "/api/tablero", timeout=5) as r:
            self.assertEqual(r.status, 200)
            self.assertIn("application/json", r.headers["Content-Type"])
            self.assertEqual(r.headers["Cache-Control"], "no-store")
            datos = json.loads(r.read().decode("utf-8"))
        self.assertEqual(datos["impresoras"][0]["estado"], "printing")

    def test_falla_es_500_sin_tumbar_el_servidor(self):
        def roto():
            raise RuntimeError("raro")
        self.srv.tablero = roto
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(self.url + "/api/tablero", timeout=5)
        self.assertEqual(cm.exception.code, 500)
        cm.exception.close()
        with urllib.request.urlopen(self.url + "/api/hechos", timeout=5) as r:
            self.assertEqual(r.status, 200)



def bobina(id_, location, color, nombre):
    return {"id": id_, "location": location, "remaining_weight": 500.0, "archived": False,
            "filament": {"id": id_, "name": nombre, "material": "PLA", "color_hex": color, "weight": 1000.0}}


AMARILLOS = [bobina(5, "K2 / 1D", "D32F2F", "Hyper PLA Rojo"), bobina(8, "Estante", "FFD600", "Hyper PLA Amarillo"),
             bobina(30, "Estante", "FFD000", "Otro Amarillo")]


class TestBotonEnLaPi(unittest.TestCase):
    """El POST que hace el botón de ntfy al asistente (:8090)."""

    def setUp(self):

        
        self.escritos = []
        rollo = lambda imp, slot, bobina: sincro.elegir(imp, slot, bobina, AMARILLOS,
                                                        lambda i, loc: self.escritos.append((i, loc)))
        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "", lambda h, p: "", rollo=rollo)
        self.srv, self.url = servir(app)
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, query):
        import json
        import urllib.error
        import urllib.request
        req = urllib.request.Request(self.url + "/api/rollo?" + query, data=b"", method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_boton_elige(self):
        codigo, datos = self.post("impresora=K2&slot=1D&bobina=30")
        self.assertEqual(codigo, 200)
        self.assertEqual(self.escritos, [(5, "Estante"), (30, "K2 / 1D")])
        self.assertIn("Otro Amarillo", datos["mensaje"])

    def test_boton_raro_400(self):
        codigo, _ = self.post("impresora=K2&slot=1D&bobina=999")
        self.assertEqual(codigo, 400)
        codigo, _ = self.post("slot=1D")
        self.assertEqual(codigo, 400)
        self.assertEqual(self.escritos, [])




class TestOrigen(unittest.TestCase):
    """M6: un POST que trae Origin de otro sitio se rechaza; sin Origin (curl, ntfy) o del mismo sitio, pasa."""

    def setUp(self):
        self.rollos = []
        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "", lambda h, p: "ok",
                                       rollo=lambda i, s, b: (self.rollos.append((i, s, b)) or (True, "listo")))
        self.srv, self.url = servir(app)
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, ruta, origen=None, datos=b"{}"):
        cabeceras = {"Content-Type": "application/json"}
        if origen is not None:
            cabeceras["Origin"] = origen
        req = urllib.request.Request(self.url + ruta, data=datos, headers=cabeceras, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_origen_ajeno_es_403_en_cada_post(self):
        for ruta in ("/api/preguntar", "/api/herramientas", "/api/rollo?impresora=K2&slot=1D&bobina=3"):
            self.assertEqual(self.post(ruta, "http://pagina-ajena.example"), 403, ruta)
        self.assertEqual(self.rollos, [])

    def test_origen_propio_pasa(self):
        propio = self.url.rstrip("/")
        self.assertEqual(self.post("/api/preguntar", propio, json.dumps({"pregunta": "hola"}).encode()), 200)

    def test_mismo_nombre_otro_puerto_es_403(self):
        host = urllib.parse.urlsplit(self.url).hostname
        self.assertEqual(self.post("/api/preguntar", f"http://{host}:1", b'{"pregunta": "hola"}'), 403)

    def test_rollo_sin_origen_pasa(self):
        self.assertEqual(self.post("/api/rollo?impresora=K2&slot=1D&bobina=3"), 200)
        self.assertEqual(self.rollos, [("K2", "1D", "3")])

    def test_origen_null_es_403(self):
        self.assertEqual(self.post("/api/preguntar", "null", b'{"pregunta": "hola"}'), 403)
