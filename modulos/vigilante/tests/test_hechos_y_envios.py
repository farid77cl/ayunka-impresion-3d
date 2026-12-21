import json
import os
import tempfile
import time
import unittest

from k2asist import estado, hechos, ntfy, ollama
from k2asist.deteccion import Evento
from tests.apoyo import fixture, lectura

AHORA = time.mktime((2026, 10, 7, 14, 0, 0, 0, 0, -1))


def hoja_k2(lect, **kw):
    trabajos = fixture("k2_historial.json")["result"]["jobs"]
    bobinas = fixture("spoolman_spool.json")
    return hechos.hoja([{"nombre": "K2", "lectura": lect, "trabajos": trabajos}], bobinas, AHORA, **kw)


class TestHoja(unittest.TestCase):
    def test_imprimiendo_trae_lo_esencial(self):
        texto = hoja_k2(lectura(estado="printing", progreso=0.25, duracion=1800, fan2=0.0))
        self.assertIn("Hora actual: 14:00", texto)
        self.assertIn("K2: imprimiendo", texto)
        self.assertIn("Piezas Ejemplo_PLA_40m3s.gcode", texto)
        self.assertIn("25 %", texto)
        self.assertIn("lleva 30 min", texto)
        self.assertIn("faltan 1 h 30 min", texto)
        self.assertIn("15:30", texto)
        self.assertIn("37.3 °C (objetivo 0 °C)", texto)
        self.assertIn("fan2: apagado", texto)

    def test_ultimos_tres_trabajos_con_estado(self):
        texto = hoja_k2(lectura(estado="complete", progreso=1.0))
        self.assertIn("Últimos trabajos", texto)
        self.assertEqual(texto.count("terminado"), 3)
        self.assertIn("Piezas Ejemplo 24_PLA_10h6m40s.gcode", texto)

    def test_en_espera_no_inventa_avance(self):
        texto = hoja_k2(lectura(estado="standby", progreso=0.0))
        self.assertIn("K2: en espera", texto)
        self.assertNotIn("faltan", texto)

    def test_fan2_encendido_se_nota(self):
        self.assertIn("fan2: ENCENDIDO al 60 %", hoja_k2(lectura(estado="printing", fan2=0.6)))

    def test_bobinas_con_gramos_y_alerta(self):
        texto = hoja_k2(lectura(estado="standby"))
        self.assertIn("PLA Basic Negro 150 g (queda poco)", texto)
        self.assertIn("PLA Basic Blanco 80 g (queda poco)", texto)
        self.assertIn("Hyper PLA Azul 500 g", texto)
        linea_k2 = next(l for l in texto.splitlines() if l.startswith("- En la K2"))
        self.assertNotIn("Hyper PLA Piel", linea_k2)  # está en el estante

    def test_bobina_archivada_no_aparece(self):
        bobinas = fixture("spoolman_spool.json")
        bobinas[0]["archived"] = True
        texto = hechos.hoja([], bobinas, AHORA)
        self.assertNotIn("PLA Basic Negro", texto)

    def test_impresora_que_no_responde(self):
        texto = hechos.hoja([{"nombre": "K2", "lectura": None, "trabajos": []}], None, AHORA)
        self.assertIn("K2: no responde", texto)
        self.assertIn("Bobinas: (sin datos de Spoolman)", texto)

    def test_varias_impresoras(self):
        texto = hechos.hoja([{"nombre": "K2", "lectura": lectura(estado="standby"), "trabajos": []},
                             {"nombre": "K2 bis", "lectura": lectura(estado="paused"), "trabajos": []}],
                            [], AHORA)
        self.assertIn("K2: en espera", texto)
        self.assertIn("K2 bis: en pausa", texto)

    def test_es_corta(self):
        texto = hoja_k2(lectura(estado="printing"))
        self.assertLess(len(texto.splitlines()), 15)
        self.assertLess(len(texto), 1500)


class TestEstado(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.ruta = os.path.join(self.dir, "sub", "estado.json")

    def test_ida_y_vuelta(self):
        estado.guardar(self.ruta, {"K2": {"state": "printing"}})
        self.assertEqual(estado.cargar(self.ruta), {"K2": {"state": "printing"}})

    def test_ausente_es_vacio(self):
        self.assertEqual(estado.cargar(self.ruta), {})

    def test_corrupto_es_vacio(self):
        os.makedirs(os.path.dirname(self.ruta))
        with open(self.ruta, "w") as f:
            f.write("{no es json")
        self.assertEqual(estado.cargar(self.ruta), {})


class TestPayloads(unittest.TestCase):
    def test_ntfy(self):
        ev = Evento("K2", "pausa", "K2: impresión en PAUSA", "quedó en pausa", 5, ("warning", "pause_button"))
        p = ntfy.payload({"ntfy_topic": "tu-topico-secreto"}, ev)
        self.assertEqual(p, {"topic": "tu-topico-secreto", "title": "K2: impresión en PAUSA",
                             "message": "quedó en pausa", "priority": 5, "tags": ["warning", "pause_button"]})
        json.dumps(p, ensure_ascii=False)

    def test_ollama_pone_hechos_y_pregunta(self):
        cfg = {"ollama_model": "gemma3:1b"}
        c = ollama.cuerpo(cfg, "K2: imprimiendo", "¿cuánto falta?")
        self.assertEqual(c["model"], "gemma3:1b")
        self.assertFalse(c["stream"])
        self.assertEqual(c["messages"][0]["role"], "system")
        self.assertIn("no sé", c["messages"][0]["content"])
        self.assertIn("K2: imprimiendo", c["messages"][1]["content"])
        self.assertTrue(c["messages"][1]["content"].rstrip().endswith("¿cuánto falta?"))
