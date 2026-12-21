"""Dónde se busca printers.json y de dónde sale el tópico de ntfy (printers.json, entorno, avisos.env, nada)."""
import json
import logging
import os
import tempfile
import unittest
from unittest import mock

import vigilante
from k2asist import config, ntfy
from k2asist.deteccion import Evento
from tests.test_procesos import FalsoMoonraker, servir

IMPRESORAS = [{"name": "K2", "moonraker_url": "http://192.0.2.10:4408"}]


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.dir))

    def escribir(self, nombre, contenido, como_json=True):
        ruta = os.path.join(self.dir, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            if como_json:
                json.dump(contenido, f)
            else:
                f.write(contenido)
        return ruta


class TestRutas(Base):
    def test_config_busca_ruta_vieja(self):
        vieja = self.escribir("vieja.json", {"printers": IMPRESORAS})
        nueva = os.path.join(self.dir, "no-existe", "printers.json")
        self.assertEqual(config.buscar_ruta(rutas=(nueva, vieja)), vieja)
        self.assertEqual(config.cargar_config(config.buscar_ruta(rutas=(nueva, vieja)), env={},
                                              ruta_avisos=nueva)["printers"][0]["name"], "K2")

    def test_la_ruta_nueva_gana_a_la_vieja(self):
        vieja = self.escribir("vieja.json", {"printers": IMPRESORAS})
        nueva = self.escribir("nueva.json", {"printers": IMPRESORAS})
        self.assertEqual(config.buscar_ruta(rutas=(nueva, vieja)), nueva)

    def test_una_ruta_pedida_se_respeta(self):
        self.assertEqual(config.buscar_ruta("/algun/printers.json", rutas=()), "/algun/printers.json")

    def test_sin_ninguna_ruta_avisa_donde_busco(self):
        with self.assertRaises(FileNotFoundError) as cm:
            config.buscar_ruta(rutas=("/a/uno.json", "/b/dos.json"))
        self.assertIn("/b/dos.json", str(cm.exception))

    def test_las_rutas_de_fabrica(self):
        self.assertEqual(config.RUTAS, ("/etc/ayunka/vigilante/printers.json", "/etc/k2-asistente/printers.json"))


class TestTopico(Base):
    def cargar(self, datos, env, avisos=None):
        ruta = self.escribir("printers.json", {"printers": IMPRESORAS, **datos})
        ruta_avisos = self.escribir("avisos.env", avisos, como_json=False) if avisos is not None \
            else os.path.join(self.dir, "no-hay", "avisos.env")
        return config.cargar_config(ruta, env=env, ruta_avisos=ruta_avisos)

    def test_1_gana_printers_json(self):
        cfg = self.cargar({"ntfy_server": "https://uno.ejemplo", "ntfy_topic": "del-json"},
                          {"NTFY_SERVIDOR": "https://dos.ejemplo", "NTFY_TOPICO": "del-entorno"},
                          "NTFY_SERVIDOR=https://tres.ejemplo\nNTFY_TOPICO=del-archivo\n")
        self.assertEqual((cfg["ntfy_server"], cfg["ntfy_topic"]), ("https://uno.ejemplo", "del-json"))

    def test_2_sin_json_gana_el_entorno(self):
        cfg = self.cargar({}, {"NTFY_SERVIDOR": "https://dos.ejemplo", "NTFY_TOPICO": "del-entorno"},
                          "NTFY_TOPICO=del-archivo\n")
        self.assertEqual((cfg["ntfy_server"], cfg["ntfy_topic"]), ("https://dos.ejemplo", "del-entorno"))

    def test_3_sin_json_ni_entorno_se_lee_avisos_env(self):
        cfg = self.cargar({}, {}, '# avisos\nNTFY_SERVIDOR=https://tres.ejemplo\nNTFY_TOPICO="tu-topico-secreto"\n')
        self.assertEqual((cfg["ntfy_server"], cfg["ntfy_topic"]), ("https://tres.ejemplo", "tu-topico-secreto"))

    def test_3b_un_avisos_env_ilegible_cuenta_como_ausente(self):
        ruta = self.escribir("printers.json", {"printers": IMPRESORAS})
        cfg = config.cargar_config(ruta, env={}, ruta_avisos=self.dir)  # un directorio no se puede leer como archivo
        self.assertNotIn("ntfy_topic", cfg)

    def test_4_sin_nada_no_hay_topico_y_el_servidor_es_el_publico(self):
        cfg = self.cargar({}, {})
        self.assertNotIn("ntfy_topic", cfg)
        self.assertEqual(cfg["ntfy_server"], "https://ntfy.sh")

    def test_el_entorno_real_se_lee_si_no_se_pasa_env(self):
        ruta = self.escribir("printers.json", {"printers": IMPRESORAS})
        with mock.patch.dict(os.environ, {"NTFY_TOPICO": "desde-systemd"}):
            cfg = config.cargar_config(ruta, ruta_avisos=os.path.join(self.dir, "no-hay"))
        self.assertEqual(cfg["ntfy_topic"], "desde-systemd")

    def test_sin_topico_enviar_no_toca_la_red(self):
        with mock.patch.object(ntfy, "post_json") as post:
            self.assertFalse(ntfy.enviar({"ntfy_server": "https://ntfy.sh"}, Evento("K2", "a", "t", "m")))
        post.assert_not_called()


class TestSinTopico(Base):
    def test_sin_topico_no_cae(self):
        """Config sin ntfy_topic y sin avisos.env: una vuelta corre, se avisa que los avisos están apagados, sin excepción."""
        logging.disable(logging.NOTSET)  # tests/__init__.py apaga el log; aquí es justo lo que se mira
        self.addCleanup(logging.disable, logging.CRITICAL)
        srv, url = servir(FalsoMoonraker)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        ruta = self.escribir("printers.json", {
            "printers": [{"name": "K2", "moonraker_url": url}],
            "state_file": os.path.join(self.dir, "estado.json"),
            "spoolman_url": url + "/spoolman"})
        with mock.patch.dict(os.environ, {}, clear=False) as entorno:
            entorno.pop("NTFY_TOPICO", None)
            entorno.pop("NTFY_SERVIDOR", None)
            with mock.patch.object(config, "RUTA_AVISOS", os.path.join(self.dir, "no-hay", "avisos.env")):
                with self.assertLogs("vigilante", level="WARNING") as registro:
                    salida = vigilante.main(["--config", ruta, "--una-vuelta"])
        self.assertEqual(salida, 0)
        self.assertTrue(any("avisos apagados: falta ntfy_topic" in l for l in registro.output), registro.output)
        with open(os.path.join(self.dir, "estado.json"), encoding="utf-8") as f:
            self.assertIn("K2", json.load(f))  # la vuelta de vigilancia sí corrió


if __name__ == "__main__":
    unittest.main()
