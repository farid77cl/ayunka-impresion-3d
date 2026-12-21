import copy
import unittest

from k2asist import tablero
from k2asist.deteccion import Lectura
from tests.apoyo import json_k2

CFG = {"unreachable_seconds": 180}
AHORA = 1791390000.0
PAUSA = {"byte": 16396854, "capa": 7, "capas": 15}  # «Piezas Ejemplo 24», medido el 07-oct
TAMANO = 21040874
FRAC = PAUSA["byte"] / TAMANO


def lect(estado="printing", progreso=0.40, duracion=4000.0, fan2=0.0, capa=6, capas=15, tamano=TAMANO,
         archivo="Piezas Ejemplo 24_PLA_9h38m49s.gcode", mensaje=""):
    datos = json_k2(estado=estado, progreso=progreso, duracion=duracion, fan2=fan2, archivo=archivo,
                    mensaje=mensaje)
    vs = datos["result"]["status"]["virtual_sdcard"]
    vs.update(layer=capa, layer_count=capas, file_size=tamano)
    return Lectura.desde_moonraker(datos)


def imp(lectura, pausa=PAUSA, previo=None, eventos=(), trabajos=(), nombre="K2"):
    return tablero.impresora(nombre, lectura, previo, pausa, list(eventos), list(trabajos), AHORA, CFG)


class TestLecturaNueva(unittest.TestCase):
    def test_capa_y_tamano_del_virtual_sdcard(self):
        l = lect(capa=7, capas=15)
        self.assertEqual((l.capa, l.capas, l.tamano), (7, 15, TAMANO))

    def test_capa_de_info_como_respaldo(self):
        datos = json_k2()
        st = datos["result"]["status"]
        st["virtual_sdcard"].update(layer=0, layer_count=0)
        st["print_stats"]["info"] = {"current_layer": 3, "total_layer": 9}
        l = Lectura.desde_moonraker(datos)
        self.assertEqual((l.capa, l.capas), (3, 9))

    def test_sin_capas_es_none(self):
        datos = json_k2()
        datos["result"]["status"]["virtual_sdcard"].update(layer=0, layer_count=0)
        l = Lectura.desde_moonraker(datos)
        self.assertEqual((l.capa, l.capas), (None, None))


class TestEstados(unittest.TestCase):
    def test_imprimiendo_con_eta_y_chip(self):
        p = imp(lect(progreso=0.40, duracion=4000.0))
        self.assertEqual(p["estado"], "printing")
        self.assertAlmostEqual(p["eta_s"], 6000.0)
        self.assertEqual(p["chip"]["estado"], "pendiente")
        self.assertEqual(p["chip"]["capa"], 7)
        self.assertAlmostEqual(p["chip"]["frac"], FRAC)
        self.assertAlmostEqual(p["chip"]["t_s"], 4000.0 * (FRAC - 0.40) / 0.40)
        self.assertEqual((p["capa"], p["capas"]), (6, 15))
        self.assertEqual(p["boquilla"], [lect().extrusor, lect().extrusor_obj])

    def test_chip_calculando_y_sin_pausa(self):
        self.assertEqual(imp(lect(), pausa=None)["chip"], {"estado": "calculando"})
        self.assertEqual(imp(lect(), pausa={"ninguna": True})["chip"], {"estado": "sin"})

    def test_chip_ya_pasado(self):
        p = imp(lect(progreso=0.85))
        self.assertEqual(p["chip"]["estado"], "pasado")
        self.assertIsNone(p["chip"]["t_s"])

    def test_pausa_del_chip(self):
        ev = [{"ts": AHORA - 360, "impresora": "K2", "tipo": "pausa"},
              {"ts": AHORA - 9000, "impresora": "K2", "tipo": "pausa"}]
        p = imp(lect(estado="paused", progreso=FRAC + 0.004), eventos=ev)
        self.assertEqual(p["estado"], "chip")
        self.assertEqual(p["desde"], AHORA - 360)

    def test_otra_pausa(self):
        p = imp(lect(estado="paused", progreso=0.30))
        self.assertEqual(p["estado"], "paused")
        self.assertIsNone(p["desde"])

    def test_pausa_sin_saber_del_chip_es_otra_pausa(self):
        self.assertEqual(imp(lect(estado="paused", progreso=FRAC), pausa=None)["estado"], "paused")

    def test_fan2(self):
        p = imp(lect(fan2=0.4))
        self.assertEqual(p["estado"], "printing")
        self.assertEqual(p["fan2"], 0.4)

    def test_termino_con_trabajo(self):
        trabajos = [{"impresora": "K2", "archivo": "Piezas Ejemplo 24_PLA_9h38m49s.gcode", "estado": "completed",
                     "fin": AHORA - 1620, "duracion": 34000.0, "gramos": 152.0}]
        p = imp(lect(estado="complete", progreso=1.0), trabajos=trabajos)
        self.assertEqual(p["estado"], "complete")
        self.assertEqual(p["termino"], trabajos[0])
        self.assertIsNone(p["chip"])

    def test_cancelada_y_error(self):
        self.assertEqual(imp(lect(estado="cancelled"))["estado"], "cancelled")
        ev = [{"ts": AHORA - 720, "impresora": "K2", "tipo": "error"}]
        p = imp(lect(estado="error", mensaje="MCU shutdown"), eventos=ev)
        self.assertEqual((p["estado"], p["mensaje"], p["desde"]), ("error", "MCU shutdown", AHORA - 720))

    def test_libre_con_el_ultimo_trabajo(self):
        trabajos = [{"impresora": "K1", "archivo": "otro.gcode", "estado": "completed", "fin": 5.0},
                    {"impresora": "K2", "archivo": "porta.gcode", "estado": "completed", "fin": 7.0}]
        p = imp(lect(estado="standby", progreso=0.0), trabajos=trabajos)
        self.assertEqual(p["estado"], "idle")
        self.assertEqual(p["ultimo"], {"archivo": "porta.gcode", "fin": 7.0})

    def test_no_responde_imprimiendo(self):
        previo = {"state": "printing", "filename": "x.gcode", "last_ok": AHORA - 840}
        p = imp(None, previo=previo)
        self.assertEqual(p["estado"], "offline")
        self.assertEqual(p["visto"], AHORA - 840)
        self.assertTrue(p["imprimia"])
        self.assertEqual(p["archivo"], "x.gcode")

    def test_no_responde_sin_historia(self):
        p = imp(None)
        self.assertEqual((p["estado"], p["imprimia"], p["visto"]), ("offline", False, None))


def con(nombre, estado, **kw):
    base = {"nombre": nombre, "estado": estado, "fan2": 0.0, "eta_s": None, "chip": None, "imprimia": False}
    base.update(kw)
    return base


class TestArmar(unittest.TestCase):
    def test_orden_por_urgencia(self):
        ps = [con("libre", "idle"), con("imp", "printing", eta_s=900), con("fin", "complete"),
              con("chip", "chip"), con("err", "error"), con("fan", "printing", fan2=0.3),
              con("off", "offline", imprimia=True), con("pausa", "paused"), con("offl", "offline"),
              con("imp2", "printing", eta_s=100)]
        t = tablero.armar(ps, True, [], [], AHORA)
        self.assertEqual([p["nombre"] for p in t["impresoras"]],
                         ["chip", "err", "fan", "off", "fin", "pausa", "imp2", "imp", "libre", "offl"])

    def test_el_hito_mas_cercano_ordena_las_que_imprimen(self):
        ps = [con("a", "printing", eta_s=900), con("b", "printing", eta_s=5000,
                                                    chip={"estado": "pendiente", "t_s": 60})]
        t = tablero.armar(ps, True, [], [], AHORA)
        self.assertEqual([p["nombre"] for p in t["impresoras"]], ["b", "a"])
        self.assertEqual(t["veredicto"], {"tipo": "calma", "proximo": {"que": "chip", "nombre": "b", "en_s": 60}})

    def test_variante_b_compacta_solo_con_varias(self):
        uno = tablero.armar([con("K2", "idle")], True, [], [], AHORA)
        self.assertFalse(uno["impresoras"][0]["compacta"])
        varias = tablero.armar([con("K2", "printing"), con("K1", "idle"), con("A1", "offline"),
                                con("E3", "offline", imprimia=True)], True, [], [], AHORA)
        self.assertEqual({p["nombre"]: p["compacta"] for p in varias["impresoras"]},
                         {"K2": False, "K1": True, "A1": True, "E3": False})

    def test_veredicto_una(self):
        t = tablero.armar([con("K2", "chip")], True, [], [], AHORA)
        self.assertEqual(t["veredicto"]["tipo"], "necesita")
        self.assertEqual(t["veredicto"]["items"], [{"nombre": "K2", "clave": "chip", "color": "amber"}])

    def test_veredicto_varias_en_orden(self):
        t = tablero.armar([con("B", "complete"), con("A", "printing", fan2=0.5), con("C", "chip")],
                          True, [], [], AHORA)
        self.assertEqual([(i["nombre"], i["clave"], i["color"]) for i in t["veredicto"]["items"]],
                         [("C", "chip", "amber"), ("A", "fan", "red"), ("B", "complete", "green")])

    def test_veredicto_libre(self):
        t = tablero.armar([con("K2", "idle"), con("K1", "offline")], True, [], [], AHORA)
        self.assertEqual(t["veredicto"], {"tipo": "libre", "sin_responder": 1, "ultimo": None, "proximo": None})

    def test_sin_impresoras(self):
        t = tablero.armar([], True, [], [], AHORA)
        self.assertEqual(t["impresoras"], [])
        self.assertEqual(t["veredicto"], {"tipo": "vacio"})

    def test_lleva_lo_demas(self):
        t = tablero.armar([con("K2", "idle")], False, [{"tipo": "inicio"}], [{"archivo": "a"}], AHORA)
        self.assertEqual((t["generado"], t["bobinas_ok"], t["eventos"], t["trabajos"]),
                         (AHORA, False, [{"tipo": "inicio"}], [{"archivo": "a"}]))


class TestTrabajos(unittest.TestCase):
    def test_de_historial_con_gramos_descontados(self):
        hist = {"K2": [{"job_id": "120", "status": "in_progress", "filename": "en_curso.gcode"},
                       {"job_id": "11F", "status": "completed", "filename": "a.gcode", "end_time": 10.0,
                        "print_duration": 2212.1},
                       {"job_id": "11E", "status": "cancelled", "filename": "b.gcode", "end_time": 5.0,
                        "print_duration": 100.0}]}
        registro = {"hechos": {"K2:11F": {"completo": True, "bobinas": {"T0": 9.23, "T1": 1.94, "T0!": 3.0}},
                               "K2:11E": {"completo": True, "linea_base": True}}}
        t = tablero.trabajos(hist, registro, 5)
        self.assertEqual(t, [
            {"impresora": "K2", "archivo": "a.gcode", "estado": "completed", "inicio": None, "fin": 10.0, "duracion": 2212.1,
             "gramos": 11.17},
            {"impresora": "K2", "archivo": "b.gcode", "estado": "cancelled", "inicio": None, "fin": 5.0, "duracion": 100.0,
             "gramos": None}])

    def test_mezcla_impresoras_por_fecha_y_corta(self):
        hist = {"A": [{"job_id": "1", "status": "completed", "filename": "a", "end_time": 1.0}],
                "B": [{"job_id": "2", "status": "completed", "filename": "b", "end_time": 3.0},
                      {"job_id": "3", "status": "completed", "filename": "c", "end_time": 2.0}]}
        self.assertEqual([t["archivo"] for t in tablero.trabajos(hist, {}, 2)], ["b", "c"])


class TestRecolectar(unittest.TestCase):
    """Todo junto, con las fuentes inyectadas: lo que arma /api/tablero."""

    def test_k2_imprimiendo_hoy(self):
        cfg = {**CFG, "ntfy_server": "https://ntfy.ejemplo/", "ntfy_topic": "tu-topico-secreto",
               "printers": [{"name": "K2", "moonraker_url": "http://k2", "herramientas": {"T0": 1, "T1": 2}}]}
        from tests.test_ranuras import TALLER
        pedidas = []

        def pausa(url, lectura):
            pedidas.append((url, lectura.archivo))
            return PAUSA

        t = tablero.recolectar(
            cfg, AHORA,
            leer=lambda url: lect(progreso=0.10, duracion=2500.0),
            historial=lambda url: [], bobinas=lambda: copy.deepcopy(TALLER), pausa=pausa,
            estado_vigilante={"K2": {"state": "printing", "last_ok": AHORA - 20}},
            eventos=[{"ts": 1.0, "impresora": "K2", "tipo": "inicio"}], registro={})
        k2 = t["impresoras"][0]
        self.assertEqual(k2["estado"], "printing")
        self.assertEqual(k2["chip"]["estado"], "pendiente")
        self.assertEqual([r["slot"] for r in k2["ranuras"]], ["1A", "1B", "1C", "1D"])
        self.assertEqual(pedidas, [("http://k2", "Piezas Ejemplo 24_PLA_9h38m49s.gcode")])
        self.assertTrue(t["bobinas_ok"])
        self.assertEqual(t["veredicto"]["tipo"], "calma")
        self.assertEqual(k2["fluidd"], "http://k2")
        self.assertEqual(t["ntfy"], "https://ntfy.ejemplo/tu-topico-secreto")

    def test_una_impresora_rota_no_tumba_las_otras(self):
        cfg = {**CFG, "printers": [{"name": "A", "moonraker_url": "http://a"},
                                   {"name": "B", "moonraker_url": "http://b"}]}

        def leer(url):
            if url == "http://a":
                raise RuntimeError("raro")
            return lect(estado="standby", progreso=0.0)

        t = tablero.recolectar(cfg, AHORA, leer=leer, historial=lambda u: [], bobinas=lambda: None,
                               pausa=lambda u, l: None, estado_vigilante={}, eventos=[], registro={})
        self.assertEqual({p["nombre"]: p["estado"] for p in t["impresoras"]}, {"A": "offline", "B": "idle"})
        self.assertFalse(t["bobinas_ok"])
        self.assertEqual(t["impresoras"][0]["ranuras"], [])
        self.assertIsNone(t["ntfy"])

    def test_fluidd_propio_si_la_config_lo_trae(self):
        cfg = {**CFG, "printers": [{"name": "A", "moonraker_url": "http://a:7125", "fluidd_url": "http://a"}]}
        t = tablero.recolectar(cfg, AHORA, leer=lambda u: None, historial=lambda u: [], bobinas=lambda: [],
                               pausa=lambda u, l: None, estado_vigilante={}, eventos=[], registro={})
        self.assertEqual(t["impresoras"][0]["fluidd"], "http://a")


if __name__ == "__main__":
    unittest.main()
