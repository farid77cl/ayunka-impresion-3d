import json
import os
import tempfile
import unittest

import vigilante
from k2asist import eventos
from k2asist.deteccion import Evento
from tests.apoyo import CFG, lectura


def ev(tipo="pausa", impresora="K2"):
    return Evento(impresora, tipo, f"{impresora}: {tipo}", "mensaje", 5, ("warning",))


class TestEventos(unittest.TestCase):
    def setUp(self):
        self.ruta = os.path.join(tempfile.mkdtemp(), "sub", "eventos.jsonl")

    def test_anotar_y_leer(self):
        eventos.anotar(self.ruta, ev("inicio"), 100.0)
        eventos.anotar(self.ruta, ev("pausa"), 200.0)
        ult = eventos.ultimos(self.ruta, 5)
        self.assertEqual([e["tipo"] for e in ult], ["pausa", "inicio"])  # el más nuevo primero
        self.assertEqual(ult[0], {"ts": 200.0, "impresora": "K2", "tipo": "pausa", "titulo": "K2: pausa",
                                  "mensaje": "mensaje", "prioridad": 5})

    def test_n_y_excluye_progreso(self):
        for i, t in enumerate(["inicio", "progreso", "progreso", "pausa", "reanudo", "progreso", "fin"]):
            eventos.anotar(self.ruta, ev(t), float(i))
        self.assertEqual([e["tipo"] for e in eventos.ultimos(self.ruta, 3)], ["fin", "reanudo", "pausa"])

    def test_archivo_ausente(self):
        self.assertEqual(eventos.ultimos(self.ruta, 5), [])

    def test_linea_rota_se_salta(self):
        eventos.anotar(self.ruta, ev("inicio"), 1.0)
        with open(self.ruta, "a", encoding="utf-8") as f:
            f.write("{roto\n")
        eventos.anotar(self.ruta, ev("fin"), 2.0)
        self.assertEqual([e["tipo"] for e in eventos.ultimos(self.ruta, 5)], ["fin", "inicio"])

    def test_poda(self):
        for i in range(30):
            eventos.anotar(self.ruta, ev("inicio"), float(i), maximo=10)
        with open(self.ruta, encoding="utf-8") as f:
            lineas = f.readlines()
        self.assertLessEqual(len(lineas), 20)
        self.assertEqual(json.loads(lineas[-1])["ts"], 29.0)

    def test_acentos(self):
        eventos.anotar(self.ruta, Evento("K2", "pausa", "K2: impresión en PAUSA", "ñandú", 5), 1.0)
        self.assertEqual(eventos.ultimos(self.ruta, 1)[0]["titulo"], "K2: impresión en PAUSA")


class TestVigilanteAnota(unittest.TestCase):
    def test_el_envio_tambien_anota(self):
        ruta = os.path.join(tempfile.mkdtemp(), "eventos.jsonl")
        enviados = []
        enviar = vigilante.enviar_y_anotar(enviados.append, ruta, lambda: 50.0)
        cfg = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://a"}]}
        est = vigilante.ciclo(cfg, {}, 1.0, lambda u: lectura(estado="standby"), enviar)
        vigilante.ciclo(cfg, est, 26.0, lambda u: lectura(estado="printing"), enviar)
        self.assertEqual([e.tipo for e in enviados], ["inicio"])
        self.assertEqual([e["tipo"] for e in eventos.ultimos(ruta, 5)], ["inicio"])

    def test_si_falla_el_disco_igual_envia(self):
        enviados = []
        enviar = vigilante.enviar_y_anotar(enviados.append, "/no/existe/\0/eventos.jsonl", lambda: 1.0)
        enviar(ev("pausa"))
        self.assertEqual(len(enviados), 1)
