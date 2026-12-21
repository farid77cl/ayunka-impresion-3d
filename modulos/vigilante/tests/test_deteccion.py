import unittest

from k2asist.deteccion import Lectura, evaluar
from tests.apoyo import CFG, fixture, lectura

T0 = 1_791_400_000.0


def tipos(eventos):
    return [e.tipo for e in eventos]


def paso(previo, lect, ahora):
    return evaluar("K2", previo, lect, ahora, CFG)


def en_marcha(ahora=T0, **kw):
    """Estado de una impresora ya vista imprimiendo en `ahora`."""
    estado, _ = paso(None, lectura(estado="printing", **kw), ahora)
    return estado


class TestLectura(unittest.TestCase):
    def test_desde_respuesta_real(self):
        l = Lectura.desde_moonraker(fixture("k2_complete.json"))
        self.assertEqual(l.estado, "complete")
        self.assertEqual(l.archivo, "Piezas Ejemplo_PLA_40m3s.gcode")
        self.assertEqual(l.progreso, 1.0)
        self.assertEqual(l.fan2, 0.0)
        self.assertAlmostEqual(l.extrusor, 37.26)
        self.assertEqual(l.extrusor_obj, 0.0)
        self.assertAlmostEqual(l.cama, 46.72)
        self.assertAlmostEqual(l.duracion, 2212.114265347)

    def test_respuesta_rota_lanza_valueerror(self):
        with self.assertRaises(ValueError):
            Lectura.desde_moonraker({"result": {"status": {}}})
        with self.assertRaises(ValueError):
            Lectura.desde_moonraker({"error": "x"})
        with self.assertRaises(ValueError):
            Lectura.desde_moonraker(None)

    def test_sin_fan2_es_cero(self):
        datos = fixture("k2_complete.json")
        del datos["result"]["status"]["output_pin fan2"]
        self.assertEqual(Lectura.desde_moonraker(datos).fan2, 0.0)


class TestTransiciones(unittest.TestCase):
    def test_primera_lectura_es_linea_base_sin_avisos(self):
        estado, eventos = paso(None, lectura(estado="printing"), T0)
        self.assertEqual(eventos, [])
        self.assertEqual(estado["state"], "printing")

    def test_inicio(self):
        previo, _ = paso(None, lectura(estado="standby"), T0)
        _, eventos = paso(previo, lectura(estado="printing", progreso=0.0), T0 + 25)
        self.assertEqual(tipos(eventos), ["inicio"])
        self.assertIn("Piezas Ejemplo_PLA_40m3s.gcode", eventos[0].mensaje)

    def test_inicio_tras_terminada(self):
        previo, _ = paso(None, lectura(estado="complete"), T0)
        _, eventos = paso(previo, lectura(estado="printing"), T0 + 25)
        self.assertEqual(tipos(eventos), ["inicio"])

    def test_pausa_es_prioridad_alta(self):
        _, eventos = paso(en_marcha(), lectura(estado="paused", progreso=0.42), T0 + 25)
        self.assertEqual(tipos(eventos), ["pausa"])
        self.assertEqual(eventos[0].prioridad, 5)
        self.assertIn("42 %", eventos[0].mensaje)

    def test_reanudo(self):
        pausado, _ = paso(en_marcha(), lectura(estado="paused"), T0 + 25)
        _, eventos = paso(pausado, lectura(estado="printing"), T0 + 50)
        self.assertEqual(tipos(eventos), ["reanudo"])

    def test_fin(self):
        _, eventos = paso(en_marcha(), lectura(estado="complete", progreso=1.0, duracion=2212), T0 + 25)
        self.assertEqual(tipos(eventos), ["fin"])
        self.assertIn("36 min", eventos[0].mensaje)

    def test_error_es_prioridad_alta_y_trae_mensaje(self):
        _, eventos = paso(en_marcha(), lectura(estado="error", mensaje="MCU shutdown"), T0 + 25)
        self.assertEqual(tipos(eventos), ["error"])
        self.assertEqual(eventos[0].prioridad, 5)
        self.assertIn("MCU shutdown", eventos[0].mensaje)

    def test_cancelada(self):
        _, eventos = paso(en_marcha(), lectura(estado="cancelled"), T0 + 25)
        self.assertEqual(tipos(eventos), ["cancelada"])

    def test_pausada_y_cancelada(self):
        pausado, _ = paso(en_marcha(), lectura(estado="paused"), T0 + 25)
        _, eventos = paso(pausado, lectura(estado="cancelled"), T0 + 50)
        self.assertEqual(tipos(eventos), ["cancelada"])

    def test_sin_cambio_no_avisa(self):
        previo, _ = paso(None, lectura(estado="standby"), T0)
        _, eventos = paso(previo, lectura(estado="standby"), T0 + 25)
        self.assertEqual(eventos, [])

    def test_nombre_de_impresora_en_titulo(self):
        _, eventos = evaluar("K2 bis", en_marcha(), lectura(estado="paused"), T0 + 25, CFG)
        self.assertTrue(eventos[0].titulo.startswith("K2 bis"))
        self.assertEqual(eventos[0].impresora, "K2 bis")


class TestSinRespuesta(unittest.TestCase):
    def test_avisa_una_vez_pasados_180s_y_luego_volvio(self):
        estado = en_marcha()
        estado, ev = paso(estado, None, T0 + 100)
        self.assertEqual(ev, [])
        estado, ev = paso(estado, None, T0 + 181)
        self.assertEqual(tipos(ev), ["sin_respuesta"])
        estado, ev = paso(estado, None, T0 + 400)
        self.assertEqual(ev, [])
        estado, ev = paso(estado, lectura(estado="printing"), T0 + 425)
        self.assertEqual(tipos(ev), ["volvio"])

    def test_corte_breve_no_avisa(self):
        estado = en_marcha()
        estado, ev = paso(estado, None, T0 + 60)
        estado, ev = paso(estado, lectura(estado="printing"), T0 + 85)
        self.assertEqual(ev, [])

    def test_termino_mientras_no_respondia(self):
        estado = en_marcha()
        estado, _ = paso(estado, None, T0 + 200)
        _, ev = paso(estado, lectura(estado="complete", progreso=1.0), T0 + 600)
        self.assertEqual(tipos(ev), ["volvio", "fin"])

    def test_sin_respuesta_desde_el_arranque(self):
        estado, ev = paso(None, None, T0)
        self.assertEqual(ev, [])
        estado, ev = paso(estado, None, T0 + 200)
        self.assertEqual(tipos(ev), ["sin_respuesta"])
        # al volver, la primera lectura real es línea base: avisa que volvió, sin inventar un inicio
        _, ev = paso(estado, lectura(estado="printing"), T0 + 225)
        self.assertEqual(tipos(ev), ["volvio"])


class TestVentilador(unittest.TestCase):
    def test_fan2_encendido_imprimiendo_avisa_una_vez(self):
        estado, ev = paso(en_marcha(), lectura(estado="printing", fan2=0.6), T0 + 25)
        self.assertEqual(tipos(ev), ["ventilador"])
        self.assertEqual(ev[0].prioridad, 5)
        self.assertIn("60 %", ev[0].mensaje)
        estado, ev = paso(estado, lectura(estado="printing", fan2=0.6), T0 + 50)
        self.assertEqual(ev, [])

    def test_se_rearma_si_vuelve_a_cero(self):
        estado, _ = paso(en_marcha(), lectura(estado="printing", fan2=1.0), T0 + 25)
        estado, _ = paso(estado, lectura(estado="printing", fan2=0.0), T0 + 50)
        _, ev = paso(estado, lectura(estado="printing", fan2=1.0), T0 + 75)
        self.assertEqual(tipos(ev), ["ventilador"])

    def test_fan2_sin_imprimir_no_avisa(self):
        previo, _ = paso(None, lectura(estado="standby"), T0)
        _, ev = paso(previo, lectura(estado="standby", fan2=1.0), T0 + 25)
        self.assertEqual(ev, [])

    def test_fan2_ya_encendido_al_arrancar_avisa(self):
        _, ev = paso(None, lectura(estado="printing", fan2=1.0), T0)
        self.assertEqual(tipos(ev), ["ventilador"])


class TestProgreso(unittest.TestCase):
    def test_nada_antes_de_30_min(self):
        _, ev = paso(en_marcha(), lectura(estado="printing"), T0 + 29 * 60)
        self.assertEqual(ev, [])

    def test_nota_a_los_30_min_con_porcentaje_y_eta(self):
        estado, ev = paso(en_marcha(), lectura(estado="printing", progreso=0.25, duracion=1800),
                          T0 + 30 * 60)
        self.assertEqual(tipos(ev), ["progreso"])
        self.assertIn("25 %", ev[0].titulo)
        self.assertIn("1 h 30 min", ev[0].titulo)  # 1800 s * 0.75 / 0.25 = 5400 s
        # la siguiente nota espera otros 30 min
        _, ev = paso(estado, lectura(estado="printing", progreso=0.3), T0 + 45 * 60)
        self.assertEqual(ev, [])

    def test_sin_eta_si_casi_no_avanzo(self):
        _, ev = paso(en_marcha(), lectura(estado="printing", progreso=0.0, duracion=1800), T0 + 1800)
        self.assertIn("calculando", ev[0].titulo)

    def test_pausada_no_manda_progreso(self):
        pausado, _ = paso(en_marcha(), lectura(estado="paused"), T0 + 25)
        _, ev = paso(pausado, lectura(estado="paused"), T0 + 3600)
        self.assertEqual(ev, [])

    def test_el_inicio_reinicia_el_reloj(self):
        previo, _ = paso(None, lectura(estado="standby"), T0)
        estado, _ = paso(previo, lectura(estado="printing"), T0 + 3600)
        _, ev = paso(estado, lectura(estado="printing"), T0 + 3600 + 25)
        self.assertEqual(ev, [])
