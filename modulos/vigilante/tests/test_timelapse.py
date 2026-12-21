"""Timelapse de cada trabajo: se cruza la carpeta de k2-timelapse con el historial."""
import os
import shutil
import tempfile
import time
import unittest

from k2asist import tablero, timelapse

INICIO = 1791464662.0  # 08-oct 09:04, «Piezas Ejemplo 24»
FIN = INICIO + 34000
ARCHIVO = "Piezas Ejemplo 24_PLA_9h38m49s.gcode"


def carpeta_de(ts, archivo=ARCHIVO):
    return time.strftime("%Y-%m-%d_%H%M_", time.localtime(ts)) + timelapse.saneado(archivo)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def hacer(self, nombre, fotos, video=False):
        os.makedirs(os.path.join(self.dir, nombre))
        for i in range(fotos):
            open(os.path.join(self.dir, nombre, f"{i:05d}.jpg"), "wb").close()
        if video:
            open(os.path.join(self.dir, nombre + ".mp4"), "wb").close()

    def trabajo(self, **kw):
        t = {"impresora": "K2", "archivo": ARCHIVO, "inicio": INICIO, "fin": FIN, "duracion": 33000.0}
        t.update(kw)
        return t


class TestSaneado(unittest.TestCase):
    def test_igual_que_timelapse_py(self):
        self.assertEqual(timelapse.saneado(ARCHIVO), "Piezas_Ejemplo_24_PLA_9h38m49s")
        self.assertEqual(len(timelapse.saneado("x" * 90 + ".gcode")), 60)


class TestCruce(Base):
    def test_con_video(self):
        nombre = carpeta_de(INICIO + 20)
        self.hacer(nombre, 412, video=True)
        tl = timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/")
        self.assertEqual(tl, {"video": f"/timelapse/{nombre}.mp4", "fotos": f"/timelapse/{nombre}/",
                              "portada": f"/timelapse/{nombre}/00411.jpg", "n_fotos": 412, "dur_video_s": 13.7})

    def test_solo_fotos(self):
        nombre = carpeta_de(INICIO + 20)
        self.hacer(nombre, 3)
        tl = timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/")
        self.assertIsNone(tl["video"])
        self.assertIsNone(tl["dur_video_s"])
        self.assertEqual(tl["n_fotos"], 3)

    def test_otro_dia_mismo_archivo_no_cruza(self):
        self.hacer(carpeta_de(INICIO - 86400), 400, video=True)
        self.assertIsNone(timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/"))

    def test_otro_archivo_no_cruza(self):
        self.hacer(carpeta_de(INICIO + 20, "Llavero.gcode"), 10)
        self.assertIsNone(timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/"))

    def test_dos_carpetas_gana_la_de_mas_fotos(self):
        self.hacer(carpeta_de(INICIO + 20), 5)
        grande = carpeta_de(INICIO + 4000)
        self.hacer(grande, 300)
        tl = timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/")
        self.assertEqual(tl["fotos"], f"/timelapse/{grande}/")

    def test_sin_inicio_usa_fin_menos_duracion(self):
        nombre = carpeta_de(INICIO + 20)
        self.hacer(nombre, 5)
        tl = timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(inicio=None), "/timelapse/")
        self.assertEqual(tl["fotos"], f"/timelapse/{nombre}/")

    def test_carpeta_inexistente_o_vacia(self):
        self.assertEqual(timelapse.indice(os.path.join(self.dir, "no-existe")), [])
        self.hacer(carpeta_de(INICIO + 20), 0)
        self.assertIsNone(timelapse.del_trabajo(timelapse.indice(self.dir), self.trabajo(), "/timelapse/"))

    def test_ignora_lo_que_no_es_de_timelapse(self):
        os.makedirs(os.path.join(self.dir, "otra cosa"))
        open(os.path.join(self.dir, "suelto.mp4"), "wb").close()
        self.assertEqual(timelapse.indice(self.dir), [])


class TestEnElTablero(Base):
    def test_trabajos_llevan_inicio_y_timelapse(self):
        nombre = carpeta_de(INICIO + 20)
        self.hacer(nombre, 30, video=True)
        hist = {"K2": [{"job_id": "1", "status": "completed", "filename": ARCHIVO, "start_time": INICIO,
                        "end_time": FIN, "print_duration": 33000.0}]}
        cfg = {"unreachable_seconds": 180, "timelapse_dir": self.dir, "timelapse_url": "/timelapse/",
               "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        from tests.test_tablero_v2 import lect
        t = tablero.recolectar(cfg, FIN + 60, leer=lambda u: lect(estado="complete", progreso=1.0),
                               historial=lambda u: hist["K2"], bobinas=lambda: [], pausa=lambda u, l: None,
                               estado_vigilante={}, eventos=[], registro={})
        j = t["trabajos"][0]
        self.assertEqual(j["inicio"], INICIO)
        self.assertEqual(j["timelapse"]["video"], f"/timelapse/{nombre}.mp4")
        self.assertEqual(t["timelapse_url"], "/timelapse/")
        self.assertEqual(t["impresoras"][0]["termino"]["timelapse"]["n_fotos"], 30)

    def test_sin_carpeta_todo_null(self):
        cfg = {"unreachable_seconds": 180, "timelapse_dir": os.path.join(self.dir, "nada"),
               "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        hist = [{"job_id": "1", "status": "completed", "filename": ARCHIVO, "end_time": FIN}]
        t = tablero.recolectar(cfg, FIN, leer=lambda u: None, historial=lambda u: hist, bobinas=lambda: [],
                               pausa=lambda u, l: None, estado_vigilante={}, eventos=[], registro={})
        self.assertEqual(t["trabajos"], [])  # offline: no se pide historial
        self.assertEqual(t["timelapse_url"], "/timelapse/")


if __name__ == "__main__":
    unittest.main()
