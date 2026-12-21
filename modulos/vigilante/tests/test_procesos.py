import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import vigilante
from k2asist import fuentes
from tests.apoyo import CFG, fixture, lectura

T0 = 1_791_400_000.0


class FalsoMoonraker(BaseHTTPRequestHandler):
    """Sirve las respuestas grabadas de la K2; /roto responde 500."""

    def do_GET(self):
        if self.path.startswith("/roto"):
            self.send_response(500)
            self.end_headers()
            return
        if self.path.startswith("/basura/"):
            cuerpo = b"<html>no soy json</html>"
        elif "history" in self.path:
            cuerpo = json.dumps(fixture("k2_historial.json")).encode()
        else:
            cuerpo = json.dumps(fixture("k2_complete.json")).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_POST(self):
        self.send_response(405)
        self.end_headers()

    def log_message(self, *a):
        pass


def servir(handler_o_servidor):
    srv = handler_o_servidor if hasattr(handler_o_servidor, "serve_forever") else \
        ThreadingHTTPServer(("127.0.0.1", 0), handler_o_servidor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


class TestFuentes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, cls.url = servir(FalsoMoonraker)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_lee_estado(self):
        l = fuentes.leer_impresora(self.url, 2)
        self.assertEqual(l.estado, "complete")

    def test_error_http_es_none(self):
        self.assertIsNone(fuentes.leer_impresora(self.url + "/roto", 2))

    def test_respuesta_no_json_es_none(self):
        self.assertIsNone(fuentes.leer_impresora(self.url + "/basura", 2))

    def test_host_caido_es_none(self):
        self.assertIsNone(fuentes.leer_impresora("http://127.0.0.1:9", 1))

    def test_historial(self):
        trabajos = fuentes.historial(self.url, 3, 2)
        self.assertEqual(len(trabajos), 3)
        self.assertEqual(trabajos[0]["status"], "completed")

    def test_historial_caido_es_lista_vacia(self):
        self.assertEqual(fuentes.historial(self.url + "/roto", 3, 2), [])

    def test_consulta_solo_lectura(self):
        # el vigilante solo hace GET: el falso Moonraker rechaza POST y nada se rompe
        self.assertIn("/printer/objects/query?", fuentes.url_consulta("http://k2:4408"))
        self.assertIn("output_pin%20fan2", fuentes.url_consulta("http://k2:4408"))


class TestCiclo(unittest.TestCase):
    def setUp(self):
        self.cfg = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://a"},
                                        {"name": "K2 bis", "moonraker_url": "http://b"}]}
        self.enviados = []

    def ciclo(self, estado, ahora, lecturas):
        def leer(url):
            valor = lecturas[url]
            if isinstance(valor, Exception):
                raise valor
            return valor
        return vigilante.ciclo(self.cfg, estado, ahora, leer, self.enviados.append)

    def test_cada_impresora_por_separado(self):
        est = self.ciclo({}, T0, {"http://a": lectura(estado="standby"), "http://b": lectura(estado="printing")})
        est = self.ciclo(est, T0 + 25, {"http://a": lectura(estado="printing"), "http://b": lectura(estado="paused")})
        self.assertEqual(sorted((e.impresora, e.tipo) for e in self.enviados),
                         [("K2", "inicio"), ("K2 bis", "pausa")])
        self.assertEqual(est["K2"]["state"], "printing")

    def test_excepcion_inesperada_cuenta_como_sin_respuesta(self):
        est = self.ciclo({}, T0, {"http://a": lectura(estado="printing"), "http://b": lectura(estado="standby")})
        est = self.ciclo(est, T0 + 200, {"http://a": RuntimeError("boom"), "http://b": lectura(estado="standby")})
        self.assertEqual([(e.impresora, e.tipo) for e in self.enviados], [("K2", "sin_respuesta")])

    def test_impresora_quitada_de_la_config_se_olvida(self):
        est = self.ciclo({"Vieja": {"state": "printing"}}, T0,
                         {"http://a": lectura(estado="standby"), "http://b": lectura(estado="standby")})
        self.assertNotIn("Vieja", est)

    def test_falla_al_enviar_no_tumba_el_ciclo(self):
        def enviar_roto(ev):
            raise OSError("sin red")
        est = vigilante.ciclo(self.cfg, {"K2": {"state": "standby", "last_ok": T0}}, T0 + 25,
                              lambda url: lectura(estado="printing"), enviar_roto)
        self.assertEqual(est["K2"]["state"], "printing")


class TestMemo(unittest.TestCase):
    def test_reusa_unos_segundos(self):
        from k2asist.tablero import Memo
        reloj = [0.0]
        cuentas = []
        m = Memo(lambda: cuentas.append(1) or len(cuentas), 4, reloj=lambda: reloj[0])
        self.assertEqual((m(), m()), (1, 1))
        reloj[0] = 4.5
        self.assertEqual(m(), 2)
