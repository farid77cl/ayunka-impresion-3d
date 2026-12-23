"""La dirección de la Pi que llevan los avisos (botones y enlaces): se adivina sola si no se configuró."""
import unittest

from k2asist.config import direccion_pi
from k2asist.deteccion import evaluar
from tests.test_primera_capa import CFG, lect


class TestDireccionPi(unittest.TestCase):
    def test_la_configurada_manda(self):
        self.assertEqual(direccion_pi({"api_botones": "http://198.51.100.5/"}, ip=lambda: "203.0.113.7"),
                         "http://198.51.100.5")

    def test_sin_configurar_usa_la_ip_de_la_red_local(self):
        self.assertEqual(direccion_pi({}, ip=lambda: "203.0.113.7"), "http://203.0.113.7")
        self.assertEqual(direccion_pi({"api_botones": None}, ip=lambda: "203.0.113.7"), "http://203.0.113.7")

    def test_la_direccion_de_ejemplo_cuenta_como_sin_configurar(self):
        # 192.0.2.x es la red de documentación: si quedó copiada del ejemplo, nadie la configuró.
        self.assertEqual(direccion_pi({"api_botones": "http://192.0.2.20:8090"}, ip=lambda: "203.0.113.7"),
                         "http://203.0.113.7")

    def test_sin_ip_usa_el_nombre_del_equipo(self):
        self.assertEqual(direccion_pi({}, ip=lambda: None, nombre=lambda: "taller"), "http://taller.local")


class TestEnlaceDePrimeraCapa(unittest.TestCase):
    def test_el_aviso_apunta_a_la_pi_y_no_a_un_nombre_de_ejemplo(self):
        cfg = {**CFG, "api_botones": "http://198.51.100.5"}
        est, _ = evaluar("K2", None, lect(0), 100.0, cfg)
        _, evs = evaluar("K2", est, lect(1), 125.0, cfg)
        self.assertIn("http://198.51.100.5/", evs[0].mensaje)
        self.assertNotIn("mi-pi.local", evs[0].mensaje)
