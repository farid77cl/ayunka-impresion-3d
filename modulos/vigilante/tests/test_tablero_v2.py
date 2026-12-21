"""Tablero v2: fase calentando, primera capa y veredictos nuevos.

Los casos de la preparación salen de lo medido en la K2 el 08-oct al empezar «Piezas Ejemplo 24» (solo GET):
standby + idle_timeout «Printing» con 140/140 y 60/60, luego printing en la capa 0 con la boquilla subiendo a 220.
"""
import unittest

from k2asist import tablero
from k2asist.deteccion import Lectura
from tests.apoyo import json_k2

AHORA = 1791460000.0
CFG = {"unreachable_seconds": 180}


def lect(estado="printing", progreso=0.0, capa=0, capas=15, boquilla=(220.0, 220.0), cama=(60.0, 60.0),
         ocupada=None, archivo="Piezas Ejemplo 24_PLA_9h38m49s.gcode"):
    datos = json_k2(estado=estado, progreso=progreso, archivo=archivo)
    st = datos["result"]["status"]
    st["virtual_sdcard"].update(layer=capa, layer_count=capas, file_size=21040874)
    st["extruder"].update(temperature=boquilla[0], target=boquilla[1])
    st["heater_bed"].update(temperature=cama[0], target=cama[1])
    if ocupada is not None:
        st["idle_timeout"] = {"state": "Printing" if ocupada else "Ready"}
    return Lectura.desde_moonraker(datos)


def imp(lectura, trabajos=(), nombre="K2"):
    return tablero.impresora(nombre, lectura, None, {"ninguna": True}, [], list(trabajos), AHORA, CFG)


class TestOcupada(unittest.TestCase):
    def test_idle_timeout_printing_es_ocupada(self):
        self.assertTrue(lect(estado="standby", ocupada=True).ocupada)
        self.assertFalse(lect(estado="standby", ocupada=False).ocupada)

    def test_la_consulta_pide_idle_timeout(self):
        from k2asist import fuentes
        self.assertIn("idle_timeout", fuentes.url_consulta("http://k2:4408"))

    def test_sin_idle_timeout_no_esta_ocupada(self):
        self.assertFalse(lect(estado="standby").ocupada)


class TestFase(unittest.TestCase):
    def test_preparacion_medida_el_08_oct(self):
        p = imp(lect(estado="standby", archivo="", capas=0, boquilla=(140.0, 140.0), cama=(60.0, 60.0),
                     ocupada=True))
        self.assertEqual((p["estado"], p["fase"], p["ocupada"]), ("idle", "calentando", True))
        self.assertFalse(p["primera_capa"])

    def test_imprimiendo_en_la_capa_0_con_la_boquilla_subiendo(self):
        p = imp(lect(progreso=0.0032, capa=0, boquilla=(146.0, 220.0), ocupada=True))
        self.assertEqual((p["estado"], p["fase"]), ("printing", "calentando"))
        self.assertFalse(p["primera_capa"])

    def test_capa_0_en_consigna_es_primera_capa(self):
        p = imp(lect(progreso=0.0032, capa=0, boquilla=(222.0, 220.0), ocupada=True))
        self.assertIsNone(p["fase"])
        self.assertTrue(p["primera_capa"])

    def test_capa_1_es_primera_capa_y_la_2_no(self):
        self.assertTrue(imp(lect(progreso=0.02, capa=1))["primera_capa"])
        self.assertFalse(imp(lect(progreso=0.10, capa=2))["primera_capa"])

    def test_capa_desconocida_no_es_primera_capa(self):
        self.assertFalse(imp(lect(progreso=0.02, capa=0, capas=0))["primera_capa"])

    def test_a_media_impresion_no_calienta_aunque_baje_la_temperatura(self):
        self.assertIsNone(imp(lect(progreso=0.40, capa=6, boquilla=(200.0, 220.0)))["fase"])

    def test_libre_en_frio_no_calienta(self):
        p = imp(lect(estado="standby", archivo="", capas=0, boquilla=(25.0, 0.0), cama=(26.0, 0.0), ocupada=False))
        self.assertIsNone(p["fase"])

    def test_precalentado_a_mano_ya_en_consigna_no_calienta(self):
        p = imp(lect(estado="standby", archivo="", capas=0, boquilla=(140.0, 140.0), ocupada=False))
        self.assertIsNone(p["fase"])

    def test_precalentando_a_mano_si_calienta(self):
        p = imp(lect(estado="standby", archivo="", capas=0, cama=(30.0, 60.0), ocupada=False))
        self.assertEqual(p["fase"], "calentando")

    def test_terminada_no_calienta(self):
        self.assertIsNone(imp(lect(estado="complete", progreso=1.0, boquilla=(100.0, 220.0)))["fase"])


def con(nombre, estado, **kw):
    base = {"nombre": nombre, "estado": estado, "fan2": 0.0, "eta_s": None, "chip": None, "imprimia": False,
            "fase": None, "primera_capa": False, "ranuras": []}
    base.update(kw)
    return base


BAJA_SIN = {"slot": "1A", "id": 2, "nombre": "PLA Basic Blanco", "color": "#FFFFFF", "restante": 38.0,
            "nivel": "bajo", "relevo": None}
BAJA_CON = {"slot": "1B", "id": 1, "nombre": "PLA Basic Negro", "color": "#111111", "restante": 13.0,
            "nivel": "bajo", "relevo": {"slot": "1C", "restante": 1000.0}}


class TestVeredicto(unittest.TestCase):
    def test_calentando(self):
        t = tablero.armar([con("K2", "idle", fase="calentando", archivo="")], True, [], [], AHORA)
        self.assertEqual(t["veredicto"]["tipo"], "calentando")
        self.assertEqual((t["veredicto"]["nombre"], t["veredicto"]["archivo"]), ("K2", ""))

    def test_primera_capa_gana_a_calentando(self):
        t = tablero.armar([con("A", "idle", fase="calentando"), con("K2", "printing", primera_capa=True, eta_s=9000)],
                          True, [], [], AHORA)
        self.assertEqual((t["veredicto"]["tipo"], t["veredicto"]["nombre"]), ("primera_capa", "K2"))

    def test_filamento_sin_relevo_gana_a_la_primera_capa(self):
        t = tablero.armar([con("K2", "printing", primera_capa=True, ranuras=[BAJA_SIN])], True, [], [], AHORA)
        v = t["veredicto"]
        self.assertEqual(v["tipo"], "filamento")
        self.assertEqual((v["impresora"], v["slot"], v["nombre"], v["color"], v["restante"]),
                         ("K2", "1A", "PLA Basic Blanco", "#FFFFFF", 38.0))

    def test_bobina_baja_con_relevo_no_sube_a_la_franja(self):
        t = tablero.armar([con("K2", "idle", ranuras=[BAJA_CON])], True, [], [], AHORA)
        self.assertEqual(t["veredicto"]["tipo"], "libre")

    def test_necesita_gana_a_todo(self):
        t = tablero.armar([con("K2", "chip", ranuras=[BAJA_SIN])], True, [], [], AHORA)
        self.assertEqual(t["veredicto"]["tipo"], "necesita")

    def test_libre_lleva_el_ultimo_trabajo(self):
        trabajos = [{"impresora": "K2", "archivo": "a.gcode", "fin": 10.0, "timelapse": None},
                    {"impresora": "K2", "archivo": "b.gcode", "fin": 5.0, "timelapse": None}]
        t = tablero.armar([con("K2", "idle")], True, [], trabajos, AHORA)
        self.assertEqual(t["veredicto"]["ultimo"],
                         {"impresora": "K2", "archivo": "a.gcode", "fin": 10.0, "timelapse": None})

    def test_libre_sin_trabajos(self):
        t = tablero.armar([con("K2", "idle")], True, [], [], AHORA)
        self.assertIsNone(t["veredicto"]["ultimo"])

    def test_todos_llevan_el_proximo_hito(self):
        ps = [con("K1", "complete"), con("K2", "printing", eta_s=900, chip={"estado": "pendiente", "t_s": 60})]
        t = tablero.armar(ps, True, [], [], AHORA)
        self.assertEqual(t["veredicto"]["tipo"], "necesita")
        self.assertEqual(t["veredicto"]["proximo"], {"que": "chip", "nombre": "K2", "en_s": 60})

    def test_calentando_va_antes_que_las_que_imprimen_y_no_se_compacta(self):
        ps = [con("imp", "printing", eta_s=100), con("cal", "idle", fase="calentando"), con("lib", "idle")]
        t = tablero.armar(ps, True, [], [], AHORA)
        self.assertEqual([p["nombre"] for p in t["impresoras"]], ["cal", "imp", "lib"])
        self.assertEqual([p["compacta"] for p in t["impresoras"]], [False, False, True])


if __name__ == "__main__":
    unittest.main()
