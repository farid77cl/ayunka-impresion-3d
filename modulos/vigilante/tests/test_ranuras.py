import unittest

from k2asist import ranuras


def bobina(id_, location, restante, color, nombre="PLA", material="PLA", total=1000.0):
    return {"id": id_, "location": location, "remaining_weight": restante, "archived": False,
            "filament": {"name": nombre, "color_hex": color, "material": material, "weight": total,
                         "vendor": {"name": "Marca A"}}}


# Lo que hay hoy en la K2 (07-oct): A blanco, B negro viejo casi vacío, C negro nuevo, D rojo
TALLER = [
    bobina(2, "K2 / 1A", 80.0, "FFFFFF", "PLA Basic Blanco"),
    bobina(1, "K2 / 1B", 150.0, "111111", "PLA Basic Negro"),
    bobina(19, "K2 / 1C", 1000.0, "0A0A0A", "PLA+ Negro", "PLA+"),
    bobina(5, "K2 / 1D", 550.0, "D32F2F", "Hyper PLA RFID Rojo"),
    bobina(4, "Estante", 500.0, "3A7BD5", "Hyper PLA Azul"),
]


class TestSlotDe(unittest.TestCase):
    def test_convencion(self):
        self.assertEqual(ranuras.slot_de("K2 / 1A", "K2"), "1A")
        self.assertEqual(ranuras.slot_de("k2/2d", "K2"), "2D")
        self.assertEqual(ranuras.slot_de("  K1 Max /  1C ", "K1 Max"), "1C")

    def test_otra_impresora_o_texto_libre(self):
        self.assertIsNone(ranuras.slot_de("K2 / 1A", "K2 bis"))
        self.assertIsNone(ranuras.slot_de("K2 · CFS", "K2"))
        self.assertIsNone(ranuras.slot_de("Estante", "K2"))
        self.assertIsNone(ranuras.slot_de(None, "K2"))


class TestRanuras(unittest.TestCase):
    def test_ordenadas_con_herramientas(self):
        r = ranuras.ranuras("K2", TALLER, {"T0": 1, "T1": 2})
        self.assertEqual([x["slot"] for x in r], ["1A", "1B", "1C", "1D"])
        self.assertEqual(r[0]["herramientas"], ["T1"])
        self.assertEqual(r[1]["herramientas"], ["T0"])
        self.assertEqual(r[1], {"slot": "1B", "id": 1, "nombre": "PLA Basic Negro", "material": "PLA",
                                "marca": "Marca A", "color": "#111111", "restante": 150.0, "total": 1000.0,
                                "herramientas": ["T0"], "nivel": "ok", "relevo": {"slot": "1C", "restante": 1000.0},
                                "familia": "PLA"})

    def test_ranura_vacia_dentro_de_la_unidad(self):
        sin_c = [b for b in TALLER if b["id"] != 19]
        r = ranuras.ranuras("K2", sin_c, {})
        self.assertEqual(r[2], {"slot": "1C", "id": None, "herramientas": [], "nivel": None, "relevo": None})

    def test_sin_locations_muestra_las_mapeadas_por_herramienta(self):
        viejas = [{**b, "location": "K2 · CFS"} for b in TALLER]
        r = ranuras.ranuras("K2", viejas, {"T0": 1, "T1": 2})
        self.assertEqual([(x["slot"], x["id"]) for x in r], [("T0", 1), ("T1", 2)])

    def test_otra_impresora_no_ve_nada(self):
        self.assertEqual(ranuras.ranuras("K1 Max", TALLER, {}), [])

    def test_archivadas_no_cuentan(self):
        r = ranuras.ranuras("K2", [{**TALLER[0], "archived": True}], {})
        self.assertEqual(r, [])


class TestDerramar(unittest.TestCase):
    def test_alcanza(self):
        self.assertEqual(ranuras.derramar(TALLER, "K2", 1, 100.0), ([(1, 100.0)], 0))

    def test_autorrelleno_pasa_a_la_negra_de_al_lado(self):
        # B tiene 150 g, el trabajo pide 200 g de negro: 150 de la 1 y 50 de la 19
        self.assertEqual(ranuras.derramar(TALLER, "K2", 1, 200.0), ([(1, 150.0), (19, 50.0)], 0))

    def test_ya_vacia_va_entera_a_la_vecina(self):
        vacia = [{**b, "remaining_weight": 0.0} if b["id"] == 1 else b for b in TALLER]
        self.assertEqual(ranuras.derramar(vacia, "K2", 1, 30.0), ([(19, 30.0)], 0))

    def test_negativa_no_aporta(self):
        rara = [{**b, "remaining_weight": -5.0} if b["id"] == 1 else b for b in TALLER]
        self.assertEqual(ranuras.derramar(rara, "K2", 1, 30.0), ([(19, 30.0)], 0))

    def test_sin_vecina_del_mismo_color_sobra(self):
        # el blanco de A no tiene pareja: se descuenta lo que tiene y el resto se avisa
        self.assertEqual(ranuras.derramar(TALLER, "K2", 2, 100.0), ([(2, 80.0)], 20.0))

    def test_rojo_no_es_vecino_del_negro(self):
        sin_c = [b for b in TALLER if b["id"] != 19]
        self.assertEqual(ranuras.derramar(sin_c, "K2", 1, 200.0), ([(1, 150.0)], 50.0))

    def test_la_vecina_tampoco_alcanza(self):
        poca = [{**b, "remaining_weight": 20.0} if b["id"] == 19 else b for b in TALLER]
        self.assertEqual(ranuras.derramar(poca, "K2", 1, 200.0), ([(1, 150.0), (19, 20.0)], 30.0))

    def test_bobina_desconocida_o_sin_peso(self):
        self.assertEqual(ranuras.derramar(TALLER, "K2", 99, 10.0), ([(99, 10.0)], 0))
        sin_peso = [{**b, "remaining_weight": None} if b["id"] == 1 else b for b in TALLER]
        self.assertEqual(ranuras.derramar(sin_peso, "K2", 1, 200.0), ([(1, 200.0)], 0))
        self.assertEqual(ranuras.derramar(None, "K2", 1, 200.0), ([(1, 200.0)], 0))

    def test_fuera_del_cfs_no_busca_vecina(self):
        self.assertEqual(ranuras.derramar(TALLER, "K2", 4, 600.0), ([(4, 500.0)], 100.0))

    def test_vuelta_completa_por_las_ranuras(self):
        # la vecina puede estar antes: D negro que se acaba, B negro con peso
        orden = [bobina(1, "K2 / 1B", 500.0, "111111"), bobina(7, "K2 / 1D", 10.0, "101010")]
        self.assertEqual(ranuras.derramar(orden, "K2", 7, 40.0), ([(7, 10.0), (1, 30.0)], 0))


if __name__ == "__main__":
    unittest.main()
