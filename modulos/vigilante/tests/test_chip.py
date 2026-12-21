import unittest

from k2asist.chip import buscar_pausa, tiempo_al_chip

CABECERA = b"; HEADER_BLOCK_START\n; total layer number: 15\n; HEADER_BLOCK_END\n"
CAPA = b";LAYER_CHANGE\n;Z:0.2\nG1 X1 Y1 E0.1\n"
PAUSA = b";PAUSE_PRINT\nPAUSE\n;TIME_ELAPSED:17244.98\n"
CONFIG = b"; CONFIG_BLOCK_START\n; machine_pause_gcode = PAUSE\n; CONFIG_BLOCK_END\n"


def en_trozos(datos, n):
    return [datos[i:i + n] for i in range(0, len(datos), n)]


class TestBuscarPausa(unittest.TestCase):
    def setUp(self):
        self.antes = CABECERA + CAPA * 7
        self.datos = self.antes + PAUSA + CAPA * 8 + CONFIG

    def test_byte_y_capa(self):
        r = buscar_pausa([self.datos])
        byte_esperado = len(self.antes) + len(b";PAUSE_PRINT\n")
        self.assertEqual(r, {"byte": byte_esperado, "capa": 7, "capas": 15})

    def test_linea_partida_entre_trozos(self):
        for n in (1, 3, 7, 64):
            with self.subTest(n=n):
                self.assertEqual(buscar_pausa(en_trozos(self.datos, n)), buscar_pausa([self.datos]))

    def test_el_comentario_de_config_no_es_pausa(self):
        self.assertIsNone(buscar_pausa([CABECERA + CAPA * 3 + CONFIG]))

    def test_m600_tambien_es_pausa(self):
        r = buscar_pausa([CAPA * 2 + b"M600\n" + CAPA])
        self.assertEqual(r["capa"], 2)

    def test_palabras_parecidas_no_cuentan(self):
        self.assertIsNone(buscar_pausa([CAPA + b"PAUSE_MACRO_X\nM6000\n;PAUSE\n"]))

    def test_sin_cabecera_cuenta_capas(self):
        r = buscar_pausa([CAPA * 2 + PAUSA + CAPA * 3])
        self.assertEqual(r["capas"], 5)

    def test_primera_pausa_si_hay_varias(self):
        r = buscar_pausa([CAPA + PAUSA + CAPA + PAUSA])
        self.assertEqual(r["capa"], 1)

    def test_crlf(self):
        r = buscar_pausa([self.datos.replace(b"\n", b"\r\n")])
        self.assertEqual(r["capa"], 7)


class TestTiempoAlChip(unittest.TestCase):
    def test_mismo_ritmo_que_la_eta(self):
        # 1000 s para el 10 %; el chip al 30 % -> faltan 2000 s
        self.assertAlmostEqual(tiempo_al_chip(0.10, 1000, 0.30), 2000)

    def test_ya_paso(self):
        self.assertIsNone(tiempo_al_chip(0.80, 1000, 0.7793))

    def test_muy_al_principio(self):
        self.assertIsNone(tiempo_al_chip(0.005, 30, 0.5))

    def test_sin_chip(self):
        self.assertIsNone(tiempo_al_chip(0.3, 1000, None))
