import os
import tempfile
import time
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler

from k2asist import fuentes, pausas
from tests.test_chip import CABECERA, CAPA, PAUSA
from tests.test_procesos import servir
from tests.test_tablero import lect

GCODE = CABECERA + CAPA * 7 + PAUSA + CAPA * 8


class Lector:
    def __init__(self, datos=GCODE, falla=False):
        self.datos, self.falla, self.lecturas = datos, falla, []

    def __call__(self, url, archivo):
        self.lecturas.append((url, archivo))
        if self.falla:
            raise OSError("k2 no responde")
        return [self.datos[i:i + 50] for i in range(0, len(self.datos), 50)]


def sincrono(f):
    f()


class TestPausas(unittest.TestCase):
    def setUp(self):
        self.ruta = os.path.join(tempfile.mkdtemp(), "pausas.json")

    def test_busca_una_vez_y_guarda(self):
        leer = Lector()
        p = pausas.Pausas(self.ruta, leer, lanzar=sincrono)
        r = p.obtener("http://k2", lect())
        self.assertEqual(r["capa"], 7)
        self.assertEqual(r["capas"], 15)
        p.obtener("http://k2", lect())
        self.assertEqual(len(leer.lecturas), 1)
        # otro proceso (reinicio del servicio) lee el disco y no vuelve a bajar el G-code
        otro = Lector()
        self.assertEqual(pausas.Pausas(self.ruta, otro, lanzar=sincrono).obtener("http://k2", lect()), r)
        self.assertEqual(otro.lecturas, [])

    def test_archivo_sin_pausa(self):
        p = pausas.Pausas(self.ruta, Lector(CABECERA + CAPA * 3), lanzar=sincrono)
        self.assertEqual(p.obtener("http://k2", lect()), {"ninguna": True})

    def test_mientras_busca_es_none_y_no_lanza_dos(self):
        pendientes = []
        leer = Lector()
        p = pausas.Pausas(self.ruta, leer, lanzar=pendientes.append)
        self.assertIsNone(p.obtener("http://k2", lect()))
        self.assertIsNone(p.obtener("http://k2", lect()))
        self.assertEqual(len(pendientes), 1)
        pendientes[0]()
        self.assertEqual(p.obtener("http://k2", lect())["capa"], 7)

    def test_mismo_nombre_otro_tamano_es_otro_archivo(self):
        leer = Lector()
        p = pausas.Pausas(self.ruta, leer, lanzar=sincrono)
        p.obtener("http://k2", lect())
        p.obtener("http://k2", lect(tamano=999))
        self.assertEqual(len(leer.lecturas), 2)

    def test_falla_reintenta_mas_tarde(self):
        reloj = [1000.0]
        leer = Lector(falla=True)
        p = pausas.Pausas(self.ruta, leer, lanzar=sincrono, reloj=lambda: reloj[0])
        self.assertIsNone(p.obtener("http://k2", lect()))
        self.assertIsNone(p.obtener("http://k2", lect()))
        self.assertEqual(len(leer.lecturas), 1)
        reloj[0] += 301
        leer.falla = False
        self.assertEqual(p.obtener("http://k2", lect())["capa"], 7)

    def test_cache_corrupta_parte_de_cero(self):
        with open(self.ruta, "w", encoding="utf-8") as f:
            f.write("{roto")
        p = pausas.Pausas(self.ruta, Lector(), lanzar=sincrono)
        self.assertEqual(p.obtener("http://k2", lect())["capa"], 7)


class GcodeEntero(BaseHTTPRequestHandler):
    def do_GET(self):
        nombre = urllib.parse.unquote(self.path).removeprefix("/server/files/gcodes/")
        if nombre != "Piezas Ejemplo 24.gcode":
            self.send_response(404)
            self.end_headers()
            return
        datos = GCODE * 40
        self.send_response(200)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *a):
        pass


class TestTrozosGcode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, cls.url = servir(GcodeEntero)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_lee_por_trozos_y_cierra_al_cortar(self):
        trozos = fuentes.trozos_gcode(self.url, "Piezas Ejemplo 24.gcode", 5, tasa=10_000_000, trozo=64)
        try:
            r = pausas.chip.buscar_pausa(trozos)
        finally:
            trozos.close()
        self.assertEqual(r["capa"], 7)

    def test_respeta_la_tasa(self):
        inicio = time.monotonic()
        total = sum(len(t) for t in fuentes.trozos_gcode(self.url, "Piezas Ejemplo 24.gcode", 5, tasa=20_000,
                                                         trozo=1024))
        self.assertEqual(total, len(GCODE) * 40)
        self.assertGreaterEqual(time.monotonic() - inicio, total / 20_000 * 0.8)


if __name__ == "__main__":
    unittest.main()
