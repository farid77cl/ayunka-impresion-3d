"""Aviso «Primera capa en K2: mírala» con la foto. Medido el 08-oct: la K2 pasa por la capa 0
(purga, a 240 °C) y la primera capa real es `layer 1` a 220 °C."""
import os
import tempfile
import unittest
from unittest import mock

import vigilante
from k2asist import estado as almacen, ntfy
from k2asist.deteccion import Evento, Lectura, evaluar
from k2asist.red import RedError
from tests.apoyo import json_k2

CFG = {"progress_minutes": 30, "unreachable_seconds": 180, "go2rtc_url": "http://localhost:1984",
       "ntfy_server": "https://ntfy.sh", "ntfy_topic": "tu-topico-secreto",
       "printers": [{"name": "K2", "moonraker_url": "http://k2", "camara_url": "/camara/frame.jpeg?src=k2"}]}


def lect(capa, boquilla=(220.0, 220.0), estado="printing", progreso=0.005):
    datos = json_k2(estado=estado, progreso=progreso, archivo="Piezas Ejemplo 24_PLA_9h38m49s.gcode")
    st = datos["result"]["status"]
    st["virtual_sdcard"].update(layer=capa, layer_count=15)
    st["extruder"].update(temperature=boquilla[0], target=boquilla[1])
    return Lectura.desde_moonraker(datos)


def tipos(evs):
    return [e.tipo for e in evs]


class TestDeteccion(unittest.TestCase):
    def test_la_secuencia_medida(self):
        est = None
        vistos = []
        for t, l in enumerate([lect(0, estado="standby", progreso=0.0), lect(0, (146.0, 220.0)), lect(0, (237.0, 220.0)),
                               lect(0), lect(1), lect(1), lect(2)]):
            est, evs = evaluar("K2", est, l, 100.0 + t * 25, CFG)
            vistos += tipos(evs)
        self.assertEqual(vistos, ["inicio", "primera_capa"])

    def test_el_aviso_lleva_la_foto_y_es_info(self):
        est, _ = evaluar("K2", None, lect(0), 100.0, CFG)
        _, evs = evaluar("K2", est, lect(1), 125.0, CFG)
        ev = evs[0]
        self.assertEqual(ev.titulo, "Primera capa en K2: mírala")
        self.assertEqual(ev.foto, "http://localhost:1984/api/frame.jpeg?src=k2")
        self.assertEqual(ev.nivel, "info")

    def test_sin_camara_va_sin_foto(self):
        cfg = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        est, _ = evaluar("K2", None, lect(0), 100.0, cfg)
        _, evs = evaluar("K2", est, lect(1), 125.0, cfg)
        self.assertIsNone(evs[0].foto)

    def test_trabajo_nuevo_vuelve_a_avisar(self):
        est = None
        vistos = []
        for t, l in enumerate([lect(0), lect(1), lect(2, estado="complete", progreso=1.0), lect(0), lect(1)]):
            est, evs = evaluar("K2", est, l, 100.0 + t * 25, CFG)
            vistos += tipos(evs)
        self.assertEqual(vistos.count("primera_capa"), 2)


class TestReinicio(unittest.TestCase):
    def test_reiniciar_en_la_primera_capa_no_repite(self):
        ruta = os.path.join(tempfile.mkdtemp(), "estado.json")
        enviados = []

        def vuelta(ahora, l):
            est = vigilante.ciclo(CFG, almacen.cargar(ruta), ahora, lambda u: l, enviados.append)
            almacen.guardar(ruta, est)

        vuelta(1.0, lect(0))
        vuelta(26.0, lect(1))
        vuelta(60.0, lect(1))   # proceso nuevo, solo con el disco
        vuelta(85.0, lect(1))
        self.assertEqual(tipos(enviados).count("primera_capa"), 1)


class TestNtfyConFoto(unittest.TestCase):
    EV = Evento("K2", "primera_capa", "Primera capa en K2: mírala", "Piezas Ejemplo 24 empezó.", 4, ("eyes",),
                nivel="info", foto="http://localhost:1984/api/frame.jpeg?src=k2")

    def test_adjunta_la_foto(self):
        with mock.patch("k2asist.ntfy.get_bytes", return_value=b"\xff\xd8jpeg") as g, \
                mock.patch("k2asist.ntfy.put_binario") as put, mock.patch("k2asist.ntfy.post_json") as post:
            self.assertTrue(ntfy.enviar(CFG, self.EV))
        g.assert_called_once()
        url, cuerpo, cabeceras = put.call_args[0][:3]
        self.assertEqual(url, "https://ntfy.sh/tu-topico-secreto")
        self.assertEqual(cuerpo, b"\xff\xd8jpeg")
        self.assertEqual(cabeceras["Filename"], "k2.jpg")
        self.assertEqual(cabeceras["Priority"], "4")
        self.assertTrue(cabeceras["Title"].startswith("=?UTF-8?B?"))
        cabeceras["Title"].encode("latin-1")  # las cabeceras HTTP no aceptan la «í» cruda
        post.assert_not_called()

    def test_si_la_foto_falla_va_sin_foto(self):
        with mock.patch("k2asist.ntfy.get_bytes", side_effect=RedError("go2rtc caído")), \
                mock.patch("k2asist.ntfy.put_binario") as put, mock.patch("k2asist.ntfy.post_json") as post:
            self.assertTrue(ntfy.enviar(CFG, self.EV))
        put.assert_not_called()
        self.assertEqual(post.call_args[0][1]["title"], "Primera capa en K2: mírala")

    def test_si_el_put_falla_va_sin_foto(self):
        with mock.patch("k2asist.ntfy.get_bytes", return_value=b"jpeg"),                 mock.patch("k2asist.ntfy.put_binario", side_effect=RedError("413")),                 mock.patch("k2asist.ntfy.post_json") as post:
            self.assertTrue(ntfy.enviar(CFG, self.EV))
        post.assert_called_once()

    def test_sin_foto_es_como_siempre(self):
        ev = Evento("K2", "inicio", "t", "m")
        with mock.patch("k2asist.ntfy.get_bytes") as g, mock.patch("k2asist.ntfy.post_json") as post:
            ntfy.enviar(CFG, ev)
        g.assert_not_called()
        post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
