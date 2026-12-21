"""Relevo de bobinas: PLA y PLA+ son la misma familia."""
import unittest

from k2asist import ranuras
from tests.test_ranuras import bobina

# Lo que mostraba /api/tablero el 08-oct antes del trabajo de las 09:04
HOY = [
    bobina(2, "K2 / 1A", 64.73, "FFFFFF", "PLA Basic Blanco"),
    bobina(1, "K2 / 1B", 13.23, "111111", "PLA Basic Negro"),
    bobina(19, "K2 / 1C", 1000.0, "0A0A0A", "PLA+ Negro", "PLA+"),
    bobina(5, "K2 / 1D", 550.0, "D32F2F", "Hyper PLA RFID Rojo"),
]


def por_slot(lista):
    return {r["slot"]: r for r in lista}


class TestFamilia(unittest.TestCase):
    def test_pla_y_pla_mas_son_lo_mismo(self):
        self.assertEqual(ranuras.familia("PLA+"), ranuras.familia("PLA"))
        self.assertEqual(ranuras.familia(" pla + "), "PLA")

    def test_petg_es_otra(self):
        self.assertNotEqual(ranuras.familia("PETG"), ranuras.familia("PLA"))

    def test_sin_material(self):
        self.assertEqual(ranuras.familia(None), "")


class TestRelevo(unittest.TestCase):
    def test_1b_sigue_con_1c(self):
        self.assertEqual(ranuras.relevo(HOY, "K2", 1), {"slot": "1C", "restante": 1000.0})

    def test_el_blanco_no_tiene_relevo(self):
        self.assertIsNone(ranuras.relevo(HOY, "K2", 2))

    def test_petg_negro_no_es_relevo_del_pla_negro(self):
        petg = [b for b in HOY if b["id"] != 19] + [bobina(30, "K2 / 1C", 1000.0, "0A0A0A", "PETG Negro", "PETG")]
        self.assertIsNone(ranuras.relevo(petg, "K2", 1))

    def test_vecina_vacia_no_es_relevo(self):
        vacia = [{**b, "remaining_weight": 0.0} if b["id"] == 19 else b for b in HOY]
        self.assertIsNone(ranuras.relevo(vacia, "K2", 1))

    def test_fuera_del_cfs_no_hay_relevo(self):
        fuera = HOY + [bobina(4, "Estante", 500.0, "111111")]
        self.assertIsNone(ranuras.relevo(fuera, "K2", 4))

    def test_bobina_sin_material_no_se_restringe(self):
        sin = [{**b, "filament": {**b["filament"], "material": ""}} if b["id"] == 19 else b for b in HOY]
        self.assertEqual(ranuras.relevo(sin, "K2", 1), {"slot": "1C", "restante": 1000.0})


class TestDerramePorFamilia(unittest.TestCase):
    def test_el_derrame_no_pasa_a_petg(self):
        petg = [b for b in HOY if b["id"] != 19] + [bobina(30, "K2 / 1C", 1000.0, "0A0A0A", "PETG Negro", "PETG")]
        self.assertEqual(ranuras.derramar(petg, "K2", 1, 50.0), ([(1, 13.23)], 36.77))

    def test_el_derrame_pasa_a_pla_mas(self):
        self.assertEqual(ranuras.derramar(HOY, "K2", 1, 50.0), ([(1, 13.23), (19, 36.77)], 0))


class TestNivel(unittest.TestCase):
    def test_hoy(self):
        r = por_slot(ranuras.ranuras("K2", HOY, {"T0": 1, "T1": 2}))
        self.assertEqual({s: x["nivel"] for s, x in r.items()}, {"1A": "ok", "1B": "bajo", "1C": "ok", "1D": "ok"})
        self.assertEqual(r["1B"]["relevo"], {"slot": "1C", "restante": 1000.0})
        self.assertIsNone(r["1A"]["relevo"])
        self.assertEqual((r["1B"]["familia"], r["1C"]["familia"]), ("PLA", "PLA"))

    def test_umbral_desde_la_config(self):
        r = por_slot(ranuras.ranuras("K2", HOY, {}, umbral=100))
        self.assertEqual(r["1A"]["nivel"], "bajo")

    def test_vacia_y_libre(self):
        lista = [{**b, "remaining_weight": 0.0} if b["id"] == 2 else b for b in HOY if b["id"] != 5]
        r = por_slot(ranuras.ranuras("K2", lista, {}))
        self.assertEqual(r["1A"]["nivel"], "vacio")
        self.assertEqual(r["1D"], {"slot": "1D", "id": None, "herramientas": [], "nivel": None, "relevo": None})

    def test_sin_peso_no_tiene_nivel(self):
        lista = [{**b, "remaining_weight": None} if b["id"] == 2 else b for b in HOY]
        self.assertIsNone(por_slot(ranuras.ranuras("K2", lista, {}))["1A"]["nivel"])


class TestRecolectarUsaElUmbral(unittest.TestCase):
    def test_umbral_de_la_config(self):
        from k2asist import config, tablero
        self.assertEqual(config.DEFAULTS["filamento_bajo_g"], 60)
        cfg = {"unreachable_seconds": 180, "filamento_bajo_g": 100,
               "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        t = tablero.recolectar(cfg, 0.0, leer=lambda u: None, historial=lambda u: [], bobinas=lambda: HOY,
                               pausa=lambda u, l: None, estado_vigilante={}, eventos=[], registro={})
        self.assertEqual(por_slot(t["impresoras"][0]["ranuras"])["1A"]["nivel"], "bajo")


if __name__ == "__main__":
    unittest.main()
