import unittest

from k2asist import cfs

# Respuesta real del objeto `box` de la K2, recortada a la unidad 1 y una vacía.
BOX = {
    "state": "connect", "auto_refill": 1,
    "T1": {"state": "connect", "filament": "C",
           "vender": ["unknown", "unknown", "unknown", "1C6260276A21010010C12E1F0330000001000000"],
           "remain_len": ["0", "0", "0", "81"],
           "color_value": ["0ffffff", "0000000", "0000000", "0C12E1F"],
           "material_type": ["000001", "000001", "000001", "101001"], "type": "CFS"},
    "T2": {"state": "None", "vender": ["-1"] * 4, "color_value": ["-1"] * 4, "material_type": ["-1"] * 4,
           "type": "None"},
}


class TestDesdeBox(unittest.TestCase):
    def test_lee_las_cuatro_ranuras_de_la_unidad_conectada(self):
        r = cfs.desde_box(BOX)
        self.assertEqual(sorted(r), ["1A", "1B", "1C", "1D"])
        self.assertEqual(r["1A"]["color"], "#FFFFFF")
        self.assertEqual(r["1B"]["color"], "#000000")
        self.assertEqual(r["1D"]["color"], "#C12E1F")

    def test_marca_el_chip_rfid(self):
        r = cfs.desde_box(BOX)
        self.assertTrue(r["1D"]["rfid"])
        self.assertFalse(r["1A"]["rfid"])

    def test_ranura_sin_color_no_aparece(self):
        box = {"T1": {**BOX["T1"], "state": "connect", "color_value": ["0ffffff", "-1", "", "0C12E1F"]}}
        self.assertEqual(sorted(cfs.desde_box(box)), ["1A", "1D"])

    def test_unidad_desconectada_o_basura(self):
        self.assertEqual(cfs.desde_box(None), {})
        self.assertEqual(cfs.desde_box({"T2": BOX["T2"]}), {})
        self.assertEqual(cfs.desde_box({"T1": {"state": "connect", "color_value": "raro"}}), {})

    def test_color_de_seis_cifras_tambien_sirve(self):
        box = {"T1": {"state": "connect", "color_value": ["ffd600"], "vender": ["unknown"]}}
        self.assertEqual(cfs.desde_box(box)["1A"]["color"], "#FFD600")


class TestEnUso(unittest.TestCase):
    def test_la_ranura_que_esta_tirando(self):
        self.assertEqual(cfs.en_uso(BOX), "1C")

    def test_sin_dato(self):
        self.assertIsNone(cfs.en_uso(None))
        self.assertIsNone(cfs.en_uso({"T1": {**BOX["T1"], "filament": "None"}}))
        self.assertIsNone(cfs.en_uso({"T2": BOX["T2"]}))


class TestTableroMarcaEnUso(unittest.TestCase):
    def setUp(self):
        from tests.test_sincro import TALLER
        self.taller = TALLER

    def correr(self, estado):
        from k2asist import tablero
        from tests.apoyo import lectura
        cfg = {"unreachable_seconds": 180, "progress_minutes": 30,
               "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        t = tablero.recolectar(cfg, 0.0, leer=lambda u: lectura(estado=estado), historial=lambda u: [],
                               bobinas=lambda: self.taller, pausa=lambda u, l: None, estado_vigilante={},
                               eventos=[], registro={}, cfs_uso=lambda u: "1C")
        return {r["slot"]: r.get("en_uso") for r in t["impresoras"][0]["ranuras"]}

    def test_imprimiendo_marca_la_ranura(self):
        r = self.correr("printing")
        self.assertTrue(r["1C"])
        self.assertFalse(r["1B"])

    def test_quieta_no_marca_nada(self):
        self.assertFalse(any(self.correr("standby").values()))


if __name__ == "__main__":
    unittest.main()
