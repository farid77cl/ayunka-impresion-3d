import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

import asistente
from k2asist import mapeo
from tests.apoyo import servir

CRUDO = {"printers": [{"name": "K2", "moonraker_url": "http://a", "herramientas": {"T0": 1, "T1": 2}},
                      {"name": "K2 bis", "moonraker_url": "http://b"}],
         "ntfy_topic": "x"}
BOBINAS = [{"id": 1, "filament": {"name": "PLA Basic Negro"}, "remaining_weight": 150.0, "location": "K2 · CFS"},
           {"id": 2, "filament": {"name": "PLA Basic Blanco"}, "remaining_weight": 80.0, "location": "K2 · CFS"},
           {"id": 4, "filament": {"name": "Hyper PLA Azul"}, "remaining_weight": 500.0, "location": "Estante"},
           {"id": 9, "filament": {"name": "Vieja"}, "remaining_weight": 0, "archived": True}]


class TestAplicar(unittest.TestCase):
    def test_cambia_solo_esa_impresora(self):
        nuevo = mapeo.aplicar(CRUDO, "K2", {"T0": 4, "T1": 2}, {1, 2, 4})
        self.assertEqual(nuevo["printers"][0]["herramientas"], {"T0": 4, "T1": 2})
        self.assertNotIn("herramientas", nuevo["printers"][1])
        self.assertEqual(nuevo["ntfy_topic"], "x")
        self.assertEqual(CRUDO["printers"][0]["herramientas"], {"T0": 1, "T1": 2})  # no muta el original

    def test_vacio_quita_la_herramienta(self):
        nuevo = mapeo.aplicar(CRUDO, "K2", {"T0": 1, "T1": None}, {1, 2})
        self.assertEqual(nuevo["printers"][0]["herramientas"], {"T0": 1})

    def test_ids_en_texto_se_aceptan(self):
        nuevo = mapeo.aplicar(CRUDO, "K2", {"T0": "4"}, {4})
        self.assertEqual(nuevo["printers"][0]["herramientas"], {"T0": 4})

    def test_rechazos(self):
        for impresora, herr in [("Nadie", {"T0": 1}), ("K2", {"T0": 77}), ("K2", {"X0": 1}),
                                ("K2", {"T0": "abc"}), ("K2", "no es dict")]:
            with self.subTest(impresora=impresora, herr=herr):
                with self.assertRaises(ValueError):
                    mapeo.aplicar(CRUDO, impresora, herr, {1, 2, 4})


class TestArchivo(unittest.TestCase):
    def test_guardar_y_leer(self):
        d = tempfile.mkdtemp()
        ruta = os.path.join(d, "printers.json")
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(CRUDO, f)
        m = mapeo.Mapeo(ruta, lambda: BOBINAS)
        estado = m.leer()
        self.assertEqual(estado["impresoras"], [{"name": "K2", "herramientas": {"T0": 1, "T1": 2}},
                                                {"name": "K2 bis", "herramientas": {}}])
        self.assertEqual([b["id"] for b in estado["bobinas"]], [1, 2, 4])  # archivadas fuera
        self.assertEqual(estado["bobinas"][0]["nombre"], "PLA Basic Negro")
        m.guardar("K2 bis", {"T0": 4})
        with open(ruta, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["printers"][1]["herramientas"], {"T0": 4})

    def test_spoolman_caido_no_deja_guardar(self):
        d = tempfile.mkdtemp()
        ruta = os.path.join(d, "printers.json")
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(CRUDO, f)
        m = mapeo.Mapeo(ruta, lambda: None)
        with self.assertRaises(ValueError):
            m.guardar("K2", {"T0": 1})


class TestEndpoints(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.ruta = os.path.join(d, "printers.json")
        with open(self.ruta, "w", encoding="utf-8") as f:
            json.dump(CRUDO, f)
        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "hechos", lambda h, p: "r",
                                       mapeo.Mapeo(self.ruta, lambda: BOBINAS))
        self.srv, self.url = servir(app)
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, datos):
        req = urllib.request.Request(self.url + "/api/herramientas", data=json.dumps(datos).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_get(self):
        with urllib.request.urlopen(self.url + "/api/herramientas", timeout=5) as r:
            datos = json.loads(r.read().decode("utf-8"))
        self.assertEqual(datos["impresoras"][0]["herramientas"], {"T0": 1, "T1": 2})

    def test_post_guarda(self):
        datos = self.post({"impresora": "K2", "herramientas": {"T0": 4, "T1": 2}})
        self.assertEqual(datos["impresoras"][0]["herramientas"], {"T0": 4, "T1": 2})
        with open(self.ruta, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["printers"][0]["herramientas"], {"T0": 4, "T1": 2})

    def test_post_invalido_400(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.post({"impresora": "K2", "herramientas": {"T0": 77}})
        self.assertEqual(cm.exception.code, 400)

    def test_pagina_trae_el_formulario(self):
        with urllib.request.urlopen(self.url + "/", timeout=5) as r:
            self.assertIn("Bobina en cada herramienta", r.read().decode("utf-8"))
