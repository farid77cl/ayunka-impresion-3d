"""El ntfy se calma cuando la bobina baja tiene relevo: el teléfono no grita lo que el tablero calmó."""
import unittest

from k2asist import descuento
from k2asist.deteccion import evaluar
from tests.apoyo import CFG, lectura
from tests.test_descuento import COLA, MAPEO, Bobinas, trabajo
from tests.test_ranuras import TALLER


class Base(unittest.TestCase):
    def setUp(self):
        self.bob = Bobinas({1: 65.0, 2: 500.0, 19: 1000.0})
        self.avisos = []
        self.registro = {"base": ["K2"]}
        self.taller = TALLER

    def foto(self):
        return [{**b, "remaining_weight": self.bob.restantes.get(b["id"], b["remaining_weight"])}
                for b in self.taller]

    def correr(self, **kw):
        descuento.procesar("K2", {"herramientas": MAPEO}, self.registro, [trabajo("150")], lambda a: COLA,
                           self.bob.usar, self.avisos.append, bobinas=self.foto, **kw)
        return [e for e in self.avisos if e.tipo == "poco_filamento"]


class TestPocoFilamento(Base):
    def test_con_relevo_es_tranquilo(self):
        bajas = self.correr()
        self.assertEqual(len(bajas), 1)
        ev = bajas[0]
        self.assertEqual((ev.prioridad, ev.nivel), (2, "info"))
        self.assertIn("se acaba pronto", ev.titulo)
        self.assertIn("sigue con 1C", ev.mensaje)
        self.assertNotIn("warning", ev.tags)

    def test_sin_relevo_grita_como_siempre(self):
        self.taller = [b for b in TALLER if b["id"] != 19]
        ev = self.correr()[0]
        self.assertEqual((ev.prioridad, ev.nivel), (5, "urgente"))
        self.assertIn("Ten una bobina de repuesto", ev.mensaje)

    def test_spoolman_sin_lista_al_final_grita(self):
        llamadas = []

        def foto():
            llamadas.append(1)
            return self.foto() if len(llamadas) == 1 else None
        descuento.procesar("K2", {"herramientas": MAPEO}, self.registro, [trabajo("150")], lambda a: COLA,
                           self.bob.usar, self.avisos.append, bobinas=foto)
        ev = [e for e in self.avisos if e.tipo == "poco_filamento"][0]
        self.assertEqual(ev.nivel, "urgente")

    def test_umbral_de_la_config(self):
        self.bob.restantes = {1: 105.0, 2: 500.0, 19: 1000.0}
        self.assertEqual(self.correr(), [])
        self.registro = {"base": ["K2"]}
        self.avisos = []
        self.bob.restantes = {1: 105.0, 2: 500.0, 19: 1000.0}
        self.assertEqual(len(self.correr(umbral=100)), 1)


class TestDescontadorPasaElUmbral(unittest.TestCase):
    def test_vigilante(self):
        from unittest import mock

        import vigilante
        avisos = []
        cfg = {"http_timeout": 1, "spoolman_url": "http://s", "filamento_bajo_g": 600,
               "printers": [{"name": "K2", "moonraker_url": "http://k2", "herramientas": MAPEO}]}
        with mock.patch("k2asist.fuentes.historial", return_value=[trabajo("140")]), \
                mock.patch("k2asist.fuentes.leer_gcode", return_value=COLA), \
                mock.patch("k2asist.fuentes.bobinas", return_value=TALLER), \
                mock.patch("k2asist.spoolman.usar",
                           side_effect=lambda u, s, g, t: {"remaining_weight": 500.0, "filament": {"name": "x"}}):
            vigilante.descontador(lambda: cfg, {"base": ["K2"]}, lambda r: None, avisos.append)(cfg["printers"][0])
        self.assertEqual(len([e for e in avisos if e.tipo == "poco_filamento"]), 2)


class TestSinRespuesta(unittest.TestCase):
    def test_urgente_si_imprimia(self):
        previo = {"state": "printing", "last_ok": 0.0, "unreachable_sent": False}
        _, ev = evaluar("K2", previo, None, 500.0, CFG)
        self.assertEqual(ev[0].nivel, "urgente")

    def test_atencion_si_estaba_libre(self):
        previo = {"state": "standby", "last_ok": 0.0, "unreachable_sent": False}
        _, ev = evaluar("K2", previo, None, 500.0, CFG)
        self.assertEqual(ev[0].nivel, "atencion")

    def test_lectura_sigue_igual(self):
        self.assertEqual(lectura(estado="standby").estado, "standby")


if __name__ == "__main__":
    unittest.main()
