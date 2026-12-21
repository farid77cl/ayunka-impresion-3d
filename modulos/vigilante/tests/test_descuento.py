import unittest

from k2asist import descuento
from k2asist.red import RedError
from tests.apoyo import FIX

with open(f"{FIX}/cola_gcode_piezas_ejemplo.txt", encoding="utf-8") as _f:
    COLA = _f.read()

MAPEO = {"T0": 1, "T1": 2}


def trabajo(job_id, status="completed", filament_used=3891.2, archivo="Piezas Ejemplo_PLA_40m3s.gcode"):
    return {"job_id": job_id, "status": status, "filament_used": filament_used, "filename": archivo,
            "end_time": 1791377891.0}


class Bobinas:
    """Spoolman falso: guarda los gramos y registra cada uso."""

    def __init__(self, restantes=None, fallar_en=None):
        self.restantes = dict(restantes or {1: 150.0, 2: 80.0})
        self.usos = []
        self.fallar_en = fallar_en

    def usar(self, spool_id, gramos):
        if self.fallar_en == spool_id:
            raise RedError("spoolman caído")
        self.usos.append((spool_id, gramos))
        self.restantes[spool_id] -= gramos
        nombres = {1: "PLA Basic Negro", 2: "PLA Basic Blanco"}
        return {"id": spool_id, "remaining_weight": self.restantes[spool_id],
                "filament": {"name": nombres.get(spool_id, f"bobina {spool_id}")}}


class TestLecturaDelGcode(unittest.TestCase):
    def test_gramos_reales(self):
        self.assertEqual(descuento.gramos_por_herramienta(COLA), [9.23, 1.94])

    def test_mm_reales(self):
        self.assertEqual(descuento.mm_por_herramienta(COLA), [3095.08, 651.64])

    def test_no_confunde_el_total(self):
        self.assertEqual(descuento.gramos_por_herramienta("; total filament used [g] = 11.17\n"), None)

    def test_una_herramienta(self):
        self.assertEqual(descuento.gramos_por_herramienta("; filament used [g] = 136.90\n"), [136.9])

    def test_sin_linea(self):
        self.assertIsNone(descuento.gramos_por_herramienta("G1 X10\n"))
        self.assertIsNone(descuento.gramos_por_herramienta(None))


class TestFactor(unittest.TestCase):
    def test_terminado_es_uno(self):
        self.assertEqual(descuento.factor(trabajo("A"), [3095.08, 651.64]), 1.0)

    def test_cancelado_escala_por_lo_extruido(self):
        f = descuento.factor(trabajo("A", "cancelled", filament_used=374.67), [3095.08, 651.64])
        self.assertAlmostEqual(f, 0.1, places=3)

    def test_tope_uno(self):
        self.assertEqual(descuento.factor(trabajo("A", "error", filament_used=99999), [100.0]), 1.0)

    def test_parcial_sin_dato_es_none(self):
        self.assertIsNone(descuento.factor(trabajo("A", "cancelled", filament_used=None), [100.0]))
        self.assertIsNone(descuento.factor(trabajo("A", "cancelled"), None))


class TestRepartir(unittest.TestCase):
    def test_por_herramienta(self):
        asignados, sin = descuento.repartir([9.23, 1.94], 1.0, MAPEO)
        self.assertEqual(asignados, [("T0", 1, 9.23), ("T1", 2, 1.94)])
        self.assertEqual(sin, [])

    def test_escala_y_redondea(self):
        asignados, _ = descuento.repartir([9.23, 1.94], 0.5, MAPEO)
        self.assertEqual(asignados, [("T0", 1, 4.62), ("T1", 2, 0.97)])

    def test_herramienta_sin_bobina_y_ceros(self):
        asignados, sin = descuento.repartir([10.0, 0.0, 3.1], 1.0, {"T0": 1})
        self.assertEqual(asignados, [("T0", 1, 10.0)])
        self.assertEqual(sin, [("T2", 3.1)])


class TestProcesar(unittest.TestCase):
    def setUp(self):
        self.bob = Bobinas()
        self.avisos = []
        self.leidos = []
        self.registro = {}

    def leer(self, archivo):
        self.leidos.append(archivo)
        return COLA

    def correr(self, trabajos, simular=False, herramientas=MAPEO, leer=None):
        return descuento.procesar("K2", {"herramientas": herramientas}, self.registro, trabajos,
                                  leer or self.leer, self.bob.usar, self.avisos.append, simular=simular)

    def test_primera_vez_es_linea_base_sin_descontar(self):
        self.correr([trabajo("11F"), trabajo("11E")])
        self.assertEqual(self.bob.usos, [])
        self.assertEqual(self.avisos, [])
        # y esos trabajos nunca se descuentan después
        self.correr([trabajo("11F"), trabajo("11E")])
        self.assertEqual(self.bob.usos, [])

    def test_trabajo_nuevo_se_descuenta_una_vez(self):
        self.correr([trabajo("11F")])
        self.correr([trabajo("120"), trabajo("11F")])
        self.assertEqual(self.bob.usos, [(1, 9.23), (2, 1.94)])
        self.correr([trabajo("120"), trabajo("11F")])
        self.assertEqual(self.bob.usos, [(1, 9.23), (2, 1.94)])

    def test_aviso_con_descontado_y_restante(self):
        self.bob.restantes = {1: 500.0, 2: 500.0}
        self.correr([trabajo("11F")])
        self.correr([trabajo("120")])
        self.assertEqual(len(self.avisos), 1)
        ev = self.avisos[0]
        self.assertEqual(ev.tipo, "descuento")
        self.assertIn("PLA Basic Negro", ev.mensaje)
        self.assertIn("9.23 g", ev.mensaje)
        self.assertIn("quedan 491 g", ev.mensaje)

    def test_alerta_bajo_60_g(self):
        self.bob.restantes = {1: 65.0, 2: 500.0}
        self.correr([trabajo("11F")])
        self.correr([trabajo("120")])
        alertas = [e for e in self.avisos if e.tipo == "poco_filamento"]
        self.assertEqual(len(alertas), 1)
        self.assertEqual(alertas[0].prioridad, 5)
        self.assertIn("PLA Basic Negro", alertas[0].mensaje)
        self.assertIn("56 g", alertas[0].mensaje)

    def test_in_progress_se_ignora(self):
        self.correr([])
        self.correr([trabajo("10E", "in_progress", filament_used=0)])
        self.assertEqual(self.bob.usos, [])

    def test_cancelado_descuenta_lo_extruido(self):
        self.correr([])
        self.correr([trabajo("121", "cancelled", filament_used=374.67)])
        self.assertEqual(self.bob.usos, [(1, 0.92), (2, 0.19)])

    def test_mas_antiguo_primero(self):
        self.correr([])
        self.correr([trabajo("122", archivo="b.gcode"), trabajo("121", archivo="a.gcode")])
        self.assertEqual(self.leidos, ["a.gcode", "b.gcode"])

    def test_red_caida_al_leer_reintenta_despues(self):
        def roto(archivo):
            raise RedError("k2 no responde")
        self.correr([])
        self.correr([trabajo("120")], leer=roto)
        self.assertEqual(self.bob.usos, [])
        self.correr([trabajo("120")])
        self.assertEqual(self.bob.usos, [(1, 9.23), (2, 1.94)])

    def test_spoolman_cae_a_mitad_no_descuenta_doble(self):
        self.correr([])
        self.bob.fallar_en = 2
        self.correr([trabajo("120")])
        self.assertEqual(self.bob.usos, [(1, 9.23)])
        self.bob.fallar_en = None
        self.correr([trabajo("120")])
        self.assertEqual(self.bob.usos, [(1, 9.23), (2, 1.94)])

    def test_archivo_borrado_avisa_una_vez(self):
        self.correr([])
        self.correr([trabajo("120")], leer=lambda a: None)
        self.correr([trabajo("120")], leer=lambda a: None)
        self.assertEqual([e.tipo for e in self.avisos], ["descuento_fallido"])
        self.assertEqual(self.bob.usos, [])

    def test_sin_mapeo_no_descuenta(self):
        self.correr([])
        self.correr([trabajo("120")], herramientas={})
        self.assertEqual(self.bob.usos, [])

    def test_herramienta_sin_bobina_se_avisa(self):
        self.correr([])
        self.correr([trabajo("120")], herramientas={"T0": 1})
        self.assertEqual(self.bob.usos, [(1, 9.23)])
        self.assertIn("T1", self.avisos[0].mensaje)
        self.assertIn("sin bobina", self.avisos[0].mensaje)

    def test_simular_no_escribe_nada(self):
        self.correr([trabajo("11F")])
        informe = self.correr([trabajo("11F")], simular=True)
        self.assertEqual(self.bob.usos, [])
        self.assertEqual(self.avisos, [])
        self.assertEqual(informe[0]["descontaria"], [("T0", 1, 9.23), ("T1", 2, 1.94)])
        self.assertEqual(informe[0]["job_id"], "11F")


GCODE_200 = "; filament used [mm] = 66000.00, 3300.00\n; filament used [g] = 200.00, 10.00\n"


class TestDerrameDelAutorrelleno(unittest.TestCase):
    """La B negra se acaba a mitad de trabajo y el CFS sigue con la C negra (07-oct-2026)."""

    def setUp(self):
        from tests.test_ranuras import TALLER
        self.bob = Bobinas({1: 150.0, 2: 80.0, 19: 1000.0})
        self.avisos = []
        self.registro = {}
        self.taller = TALLER

    def foto(self):
        # lo que respondería Spoolman ahora mismo
        return [{**b, "remaining_weight": self.bob.restantes.get(b["id"], b["remaining_weight"])}
                for b in self.taller]

    def correr(self, trabajos, bobinas="foto"):
        listar = self.foto if bobinas == "foto" else bobinas
        return descuento.procesar("K2", {"herramientas": MAPEO}, self.registro, trabajos,
                                  lambda a: GCODE_200, self.bob.usar, self.avisos.append, bobinas=listar)

    def test_nunca_bajo_cero_y_el_resto_a_la_vecina(self):
        self.correr([])
        self.correr([trabajo("130")])
        self.assertEqual(self.bob.usos, [(1, 150.0), (19, 50.0), (2, 10.0)])
        self.assertEqual(self.bob.restantes[1], 0.0)
        ev = [e for e in self.avisos if e.tipo == "descuento"][0]
        self.assertIn("autorrelleno", ev.mensaje)
        self.assertIn("bobina 19", ev.mensaje)

    def test_spoolman_cae_en_la_vecina_no_descuenta_doble(self):
        self.correr([])
        self.bob.fallar_en = 19
        self.correr([trabajo("130")])
        self.assertEqual(self.bob.usos, [(1, 150.0)])
        self.bob.fallar_en = None
        # la foto nueva ya dice 0 g en la 1: el reparto guardado manda, no se recalcula
        self.correr([trabajo("130")])
        self.assertEqual(self.bob.usos, [(1, 150.0), (19, 50.0), (2, 10.0)])
        self.correr([trabajo("130")])
        self.assertEqual(len(self.bob.usos), 3)

    def test_sin_vecina_avisa_lo_que_sobra(self):
        self.taller = [b for b in self.taller if b["id"] != 19]
        self.correr([])
        self.correr([trabajo("130")])
        self.assertEqual(self.bob.usos, [(1, 150.0), (2, 10.0)])
        ev = [e for e in self.avisos if e.tipo == "descuento"][0]
        self.assertIn("50.0 g", ev.mensaje)
        self.assertIn("ninguna bobina", ev.mensaje)

    def test_spoolman_sin_lista_espera_la_vuelta_siguiente(self):
        self.correr([])
        self.correr([trabajo("130")], bobinas=lambda: None)
        self.assertEqual(self.bob.usos, [])
        self.correr([trabajo("130")])
        self.assertEqual(self.bob.usos, [(1, 150.0), (19, 50.0), (2, 10.0)])


class TestDescontadorDelVigilante(unittest.TestCase):
    def test_el_vigilante_le_pasa_la_lista_de_spoolman(self):
        from unittest import mock

        import vigilante
        from tests.test_ranuras import TALLER
        usos = []
        cfg = {"http_timeout": 1, "spoolman_url": "http://spoolman/api/v1",
               "printers": [{"name": "K2", "moonraker_url": "http://k2", "herramientas": MAPEO}]}
        registro = {"base": ["K2"]}
        with mock.patch("k2asist.fuentes.historial", return_value=[trabajo("140")]), \
                mock.patch("k2asist.fuentes.leer_gcode", return_value=GCODE_200), \
                mock.patch("k2asist.fuentes.bobinas", return_value=TALLER), \
                mock.patch("k2asist.spoolman.usar", side_effect=lambda u, s, g, t: usos.append((s, g)) or {}):
            vigilante.descontador(lambda: cfg, registro, lambda r: None, lambda ev: None)(cfg["printers"][0])
        self.assertEqual(usos, [(1, 150.0), (19, 50.0), (2, 10.0)])


GCODE_COLORES = GCODE_200 + "; filament_colour = #111111;#FFFFFF\n"


class TestHerramientaPorColor(unittest.TestCase):
    """Se cambió el negro de 1B: el descuento va al rollo que está hoy en la ranura de ese color."""

    def setUp(self):
        from tests.test_sincro import TALLER, b
        self.b = b
        # después del cambio: el PLA+ Negro 20 entró a 1B y el 1 volvió al estante
        self.taller = [x for x in TALLER if x["id"] not in (1, 20)] + [b(1, "Estante", "111111", "PLA Basic Negro", 13),
                                                                       b(20, "K2 / 1B", "0A0A0A", "PLA+ Negro", 1000, "PLA+")]
        self.bob = Bobinas({1: 13.0, 2: 80.0, 19: 1000.0, 20: 1000.0})
        self.avisos, self.registro = [], {}

    def correr(self, trabajos, herramientas=MAPEO, gcode=GCODE_COLORES):
        foto = lambda: [{**x, "remaining_weight": self.bob.restantes.get(x["id"], x["remaining_weight"])}
                        for x in self.taller]
        return descuento.procesar("K2", {"herramientas": herramientas}, self.registro, trabajos,
                                  lambda a: gcode, self.bob.usar, self.avisos.append, bobinas=foto)

    def test_el_color_del_gcode_manda_sobre_el_mapeo_fijo(self):
        self.correr([])
        self.correr([trabajo("150")])
        self.assertEqual(self.bob.usos, [(20, 200.0), (2, 10.0)])

    def test_sin_mapeo_fijo_igual_descuenta_por_color(self):
        self.correr([], herramientas={})
        self.correr([trabajo("151")], herramientas={})
        self.assertEqual(self.bob.usos, [(20, 200.0), (2, 10.0)])

    def test_sin_colores_en_el_gcode_usa_el_mapeo_fijo(self):
        self.correr([], gcode=GCODE_200)
        self.correr([trabajo("152")], gcode=GCODE_200)
        self.assertEqual(self.bob.usos[0], (1, 13.0))

    def test_color_que_no_esta_en_la_cfs_usa_el_mapeo_fijo(self):
        gcode = GCODE_200 + "; filament_colour = #00FF00;#FFFFFF\n"
        self.correr([], gcode=gcode)
        self.correr([trabajo("153")], gcode=gcode)
        self.assertEqual(self.bob.usos[0][0], 1)
        self.assertIn((2, 10.0), self.bob.usos)

    def test_lee_los_colores(self):
        self.assertEqual(descuento.colores_por_herramienta(GCODE_COLORES), ["#111111", "#FFFFFF"])
        self.assertIsNone(descuento.colores_por_herramienta(GCODE_200))
