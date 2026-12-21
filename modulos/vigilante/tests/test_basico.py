import json
import os
import tempfile
import unittest

from k2asist import config, formato
from k2asist.deteccion import eta_segundos


class TestConfig(unittest.TestCase):
    def _escribir(self, datos):
        fd, ruta = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f)
        self.addCleanup(os.remove, ruta)
        return ruta

    def test_completa_defaults(self):
        ruta = self._escribir({"printers": [{"name": "K2", "moonraker_url": "http://x:4408/"}]})
        cfg = config.cargar_config(ruta, env={}, ruta_avisos="/no/existe/avisos.env")
        self.assertNotIn("ntfy_topic", cfg)
        self.assertEqual(cfg["ntfy_server"], "https://ntfy.sh")
        self.assertEqual(cfg["poll_seconds"], 25)
        self.assertEqual(cfg["progress_minutes"], 30)
        self.assertEqual(cfg["unreachable_seconds"], 180)
        self.assertEqual(cfg["ollama_model"], "gemma3:1b")
        self.assertEqual(cfg["port"], 8090)
        # la barra final se normaliza para armar URLs sin doble barra
        self.assertEqual(cfg["printers"][0]["moonraker_url"], "http://x:4408")

    def test_varias_impresoras(self):
        ruta = self._escribir({"printers": [
            {"name": "K2", "moonraker_url": "http://a:4408"},
            {"name": "K2 bis", "moonraker_url": "http://b:7125"}]})
        self.assertEqual([p["name"] for p in config.cargar_config(ruta)["printers"]], ["K2", "K2 bis"])

    def test_sin_impresoras_falla(self):
        with self.assertRaises(ValueError):
            config.cargar_config(self._escribir({"printers": []}))

    def test_impresora_sin_url_falla(self):
        with self.assertRaises(ValueError):
            config.cargar_config(self._escribir({"printers": [{"name": "K2"}]}))

    def test_nombres_repetidos_fallan(self):
        with self.assertRaises(ValueError):
            config.cargar_config(self._escribir({"printers": [
                {"name": "K2", "moonraker_url": "http://a"}, {"name": "K2", "moonraker_url": "http://b"}]}))


class TestEta(unittest.TestCase):
    def test_mitad(self):
        self.assertEqual(eta_segundos(0.5, 3600), 3600)

    def test_cuarto(self):
        self.assertEqual(eta_segundos(0.25, 1000), 3000)

    def test_muy_poco_progreso_no_hay_eta(self):
        self.assertIsNone(eta_segundos(0.005, 600))

    def test_terminado(self):
        self.assertEqual(eta_segundos(1.0, 600), 0)


class TestFormato(unittest.TestCase):
    def test_horas_y_minutos(self):
        self.assertEqual(formato.duracion(4800), "1 h 20 min")

    def test_solo_minutos(self):
        self.assertEqual(formato.duracion(300), "5 min")

    def test_menos_de_un_minuto(self):
        self.assertEqual(formato.duracion(20), "menos de 1 min")

    def test_horas_justas(self):
        self.assertEqual(formato.duracion(7200), "2 h")
