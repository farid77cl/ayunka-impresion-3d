import json
import os
import tempfile
import time
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler

import vigilante
from k2asist import config, fuentes, spoolman
from tests.apoyo import CFG, FIX, lectura
from tests.test_procesos import servir

with open(f"{FIX}/cola_gcode_piezas_ejemplo.txt", encoding="utf-8") as _f:
    COLA = _f.read()
RELLENO = "G1 X10 Y10 E0.1\n" * 20000  # ~320 KB: la línea queda fuera de los primeros 200 KB
ARCHIVOS = {
    "Piezas Ejemplo_PLA_40m3s.gcode": ("; HEADER_BLOCK_START\n" + RELLENO + COLA).encode(),
    "Mochila NFC 65 - niña SOFÍA.gcode": ("; filament used [g] = 5.00\n" + RELLENO).encode(),
    "sin gramos.gcode": RELLENO.encode(),
}


class MoonrakerConArchivos(BaseHTTPRequestHandler):
    rangos = []

    def do_GET(self):
        ruta = urllib.parse.unquote(self.path)
        nombre = ruta.removeprefix("/server/files/gcodes/")
        if nombre not in ARCHIVOS:
            self.send_response(404)
            self.end_headers()
            return
        datos = ARCHIVOS[nombre]
        rango = self.headers.get("Range", "")
        MoonrakerConArchivos.rangos.append(rango)
        a, b = rango.removeprefix("bytes=").split("-")
        trozo = datos[-int(b):] if a == "" else datos[int(a):int(b) + 1]
        self.send_response(206)
        self.send_header("Content-Length", str(len(trozo)))
        self.end_headers()
        self.wfile.write(trozo)

    def log_message(self, *a):
        pass


class SpoolmanFalso(BaseHTTPRequestHandler):
    usos = []

    def do_PUT(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        spool = int(self.path.split("/")[-2])
        SpoolmanFalso.usos.append((self.path, cuerpo))
        if spool == 99:
            self.send_response(404)
            self.end_headers()
            return
        datos = json.dumps({"id": spool, "remaining_weight": 140.77,
                            "filament": {"name": "PLA Basic Negro"}}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *a):
        pass


class TestLeerGcode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, cls.url = servir(MoonrakerConArchivos)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_cola_primero(self):
        MoonrakerConArchivos.rangos = []
        texto = fuentes.leer_gcode(self.url, "Piezas Ejemplo_PLA_40m3s.gcode", 5)
        self.assertIn("; filament used [g] = 9.23, 1.94", texto)
        self.assertEqual(MoonrakerConArchivos.rangos, ["bytes=-204800"])

    def test_si_no_esta_en_la_cola_lee_la_cabecera(self):
        texto = fuentes.leer_gcode(self.url, "Mochila NFC 65 - niña SOFÍA.gcode", 5)
        self.assertIn("; filament used [g] = 5.00", texto)

    def test_sin_linea_devuelve_texto_igual(self):
        self.assertNotIn("filament used", fuentes.leer_gcode(self.url, "sin gramos.gcode", 5))

    def test_borrado_es_none(self):
        self.assertIsNone(fuentes.leer_gcode(self.url, "no existe.gcode", 5))


class TestSpoolman(unittest.TestCase):
    def test_usar_bobina(self):
        srv, url = servir(SpoolmanFalso)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        SpoolmanFalso.usos = []
        bobina = spoolman.usar(url + "/api/v1", 1, 9.23, 5)
        self.assertEqual(bobina["remaining_weight"], 140.77)
        self.assertEqual(SpoolmanFalso.usos, [("/api/v1/spool/1/use", {"use_weight": 9.23})])

    def test_bobina_inexistente_es_error_de_red(self):
        from k2asist.red import RedError
        srv, url = servir(SpoolmanFalso)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with self.assertRaises(RedError):
            spoolman.usar(url + "/api/v1", 99, 1.0, 5)


class TestCicloConDescuento(unittest.TestCase):
    def test_descuenta_solo_si_la_impresora_responde(self):
        cfg = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://a"},
                                   {"name": "K2 bis", "moonraker_url": "http://b"}]}
        llamadas = []
        lecturas = {"http://a": lectura(estado="complete"), "http://b": None}
        vigilante.ciclo(cfg, {}, 1.0, lecturas.get, lambda ev: None, descontar=llamadas.append)
        self.assertEqual([p["name"] for p in llamadas], ["K2"])

    def test_falla_del_descuento_no_tumba_el_ciclo(self):
        cfg = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://a"}]}

        def roto(p):
            raise RuntimeError("boom")
        est = vigilante.ciclo(cfg, {}, 1.0, lambda u: lectura(estado="standby"), lambda ev: None,
                              descontar=roto)
        self.assertEqual(est["K2"]["state"], "standby")


class TestRecarga(unittest.TestCase):
    def setUp(self):
        fd, self.ruta = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self.addCleanup(os.remove, self.ruta)
        self.escribir({"printers": [{"name": "K2", "moonraker_url": "http://a", "herramientas": {"T0": 1}}]})

    def escribir(self, datos, mtime=None):
        with open(self.ruta, "w", encoding="utf-8") as f:
            f.write(datos if isinstance(datos, str) else json.dumps(datos))
        if mtime:
            os.utime(self.ruta, (mtime, mtime))

    def test_recarga_si_cambia(self):
        rc = config.Recargable(self.ruta)
        self.assertEqual(rc.actual()["printers"][0]["herramientas"], {"T0": 1})
        self.escribir({"printers": [{"name": "K2", "moonraker_url": "http://a", "herramientas": {"T0": 2}}]},
                      mtime=time.time() + 10)
        self.assertEqual(rc.actual()["printers"][0]["herramientas"], {"T0": 2})

    def test_config_rota_mantiene_la_anterior(self):
        rc = config.Recargable(self.ruta)
        self.escribir("{roto", mtime=time.time() + 10)
        self.assertEqual(rc.actual()["printers"][0]["herramientas"], {"T0": 1})
