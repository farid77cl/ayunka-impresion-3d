import unittest

from k2asist import sincro


def b(id_, location, color, nombre, restante=500.0, material="PLA", total=1000.0, filamento=None, archived=False):
    return {"id": id_, "location": location, "remaining_weight": restante, "archived": archived,
            "filament": {"id": filamento or id_, "name": nombre, "material": material, "color_hex": color,
                         "weight": total}}


# Spoolman real del taller, recortado.
TALLER = [
    b(1, "K2 / 1B", "111111", "PLA Basic Negro", 13),
    b(2, "K2 / 1A", "FFFFFF", "PLA Basic Blanco", 65),
    b(3, "Estante", "F5F5F5", "Hyper PLA Blanco", 1000),
    b(5, "K2 / 1D", "D32F2F", "Hyper PLA RFID Rojo", 550),
    b(6, "Estante", "BE3455", "Hyper PLA RFID Viva Magenta"),
    b(7, "Estante", "B0127F", "Hyper PLA Purple", 600),
    b(8, "Estante", "FFD600", "Hyper PLA Amarillo"),
    b(9, "Estante", "FF7A00", "Hyper PLA RFID Naranjo", 1000),
    b(19, "K2 / 1C", "0A0A0A", "PLA+ Negro", 1000, "PLA+", filamento=19),
    b(20, "Estante", "0A0A0A", "PLA+ Negro", 1000, "PLA+", filamento=19),
]

# Lo que la K2 informa hoy (colores de la pantalla y del chip del rojo).
K2_HOY = {"1A": {"color": "#FFFFFF", "rfid": False}, "1B": {"color": "#000000", "rfid": False},
          "1C": {"color": "#000000", "rfid": False}, "1D": {"color": "#C12E1F", "rfid": True}}


def con(**cambios):
    k2 = {s: dict(v) for s, v in K2_HOY.items()}
    for slot, color in cambios.items():
        k2[slot] = {"color": color, "rfid": False}
    return k2


def mem():
    """Memoria del vigilante con la CFS de hoy ya atendida (el punto de partida)."""
    return {"K2": {"atendidos": {s: v["color"] for s, v in K2_HOY.items()}}}


class TestPlan(unittest.TestCase):
    def test_hoy_todo_coincide_y_no_se_mueve_nada(self):
        self.assertEqual(sincro.planear("K2", K2_HOY, TALLER), [])

    def test_saca_el_rojo_y_pone_el_amarillo(self):
        acciones = sincro.planear("K2", con(**{"1D": "#FFD800"}), TALLER)
        self.assertEqual(len(acciones), 1)
        a = acciones[0]
        self.assertEqual(a["tipo"], "mover")
        self.assertEqual(a["slot"], "1D")
        self.assertEqual(a["entra"]["id"], 8)
        self.assertEqual(a["sale"]["id"], 5)

    def test_colores_vecinos_magenta_a_purpura(self):
        taller = [x for x in TALLER if x["id"] != 5] + [b(6, "K2 / 1D", "BE3455", "Hyper PLA RFID Viva Magenta")]
        taller = [x for x in taller if not (x["id"] == 6 and x["location"] == "Estante")]
        acciones = sincro.planear("K2", con(**{"1D": "#B0127F"}), taller)
        self.assertEqual([(a["tipo"], a["entra"]["id"], a["sale"]["id"]) for a in acciones], [("mover", 7, 6)])

    def test_negro_de_pantalla_no_confunde_dos_negros(self):
        # 1B dice 000000: el 1 (111111) queda a 29 y el 20 (0A0A0A) a 17. No hay que moverlo.
        self.assertEqual(sincro.planear("K2", K2_HOY, TALLER), [])

    def test_mismo_producto_repetido_elige_uno_sin_preguntar(self):
        # sale el blanco de 1A y entra un negro: en el estante solo queda el PLA+ Negro 20
        acciones = sincro.planear("K2", con(**{"1A": "#000000"}), TALLER)
        self.assertEqual([(a["tipo"], a["entra"]["id"], a["sale"]["id"]) for a in acciones], [("mover", 20, 2)])

    def test_dos_productos_iguales_en_el_estante_prefiere_el_abierto(self):
        taller = TALLER + [b(21, "Estante", "FFD600", "Hyper PLA Amarillo", 300, filamento=8)]
        taller = [{**x, "filament": {**x["filament"], "id": 8}} if x["id"] == 8 else x for x in taller]
        acciones = sincro.planear("K2", con(**{"1D": "#FFD800"}), taller)
        self.assertEqual(acciones[0]["entra"]["id"], 21)

    def test_color_sin_rollo_en_spoolman_pregunta(self):
        acciones = sincro.planear("K2", con(**{"1D": "#00FF00"}), TALLER)
        self.assertEqual(acciones[0]["tipo"], "preguntar")
        self.assertEqual(acciones[0]["slot"], "1D")
        self.assertEqual(acciones[0]["candidatos"], [])

    def test_dos_rollos_distintos_casi_iguales_pregunta(self):
        taller = TALLER + [b(30, "Estante", "FFD000", "Otro Amarillo")]
        acciones = sincro.planear("K2", con(**{"1D": "#FFD300"}), taller)
        self.assertEqual(acciones[0]["tipo"], "preguntar")
        ids = [c["id"] for c in acciones[0]["candidatos"]]
        self.assertEqual(sorted(ids[:2]), [8, 30])

    def test_ranura_que_spoolman_no_tenia(self):
        taller = [x for x in TALLER if x["id"] != 5]
        taller.append(b(5, "Estante", "D32F2F", "Hyper PLA RFID Rojo", 550))
        acciones = sincro.planear("K2", K2_HOY, taller)
        self.assertEqual([(a["tipo"], a["slot"], a["entra"]["id"], a["sale"]) for a in acciones],
                         [("mover", "1D", 5, None)])

    def test_no_toma_rollos_vacios_archivados_ni_de_otra_ranura(self):
        taller = [x for x in TALLER if x["id"] != 8] + [b(8, "Estante", "FFD600", "Amarillo", 0),
                                                         b(31, "Estante", "FFD600", "Amarillo", archived=True)]
        acciones = sincro.planear("K2", con(**{"1D": "#FFD800"}), taller)
        self.assertEqual(acciones[0]["tipo"], "preguntar")

    def test_otra_impresora_no_se_mezcla(self):
        taller = TALLER + [b(40, "K3 / 1A", "FFFF00", "Amarillo de la K3")]
        acciones = sincro.planear("K2", con(**{"1D": "#FFD800"}), taller)
        self.assertEqual(acciones[0]["entra"]["id"], 8)

    def test_dos_ranuras_cambian_a_la_vez_sin_usar_el_mismo_rollo(self):
        acciones = sincro.planear("K2", con(**{"1A": "#000000", "1D": "#000000"}), TALLER)
        entran = [a["entra"]["id"] for a in acciones if a["tipo"] == "mover"]
        self.assertEqual(entran.count(20), 1)


class TestLejos(unittest.TestCase):
    def test_sin_nada_a_menos_de_30_ofrece_los_mas_cercanos(self):
        a = sincro.planear("K2", con(**{"1D": "#7FFFD4"}), TALLER)[0]
        self.assertEqual((a["tipo"], a["lejos"]), ("preguntar", True))
        self.assertIn("más cercanos", sincro._aviso_preguntar("K2", a, "http://pi").mensaje)


class TestAplicar(unittest.TestCase):
    def test_mueve_y_avisa_una_vez(self):
        escritos, avisos = [], []
        memoria = mem()
        lectura = con(**{"1D": "#FFD800"})
        # primera vuelta: solo anota la lectura (puede que aún se esté eligiendo el color)
        sincro.sincronizar("K2", lectura, TALLER, memoria, lambda i, loc: escritos.append((i, loc)), avisos.append)
        self.assertEqual(escritos, [])
        sincro.sincronizar("K2", lectura, TALLER, memoria, lambda i, loc: escritos.append((i, loc)), avisos.append)
        self.assertEqual(escritos, [(5, "Estante"), (8, "K2 / 1D")])
        self.assertEqual(len(avisos), 1)
        self.assertIn("Hyper PLA Amarillo", avisos[0].mensaje)
        self.assertIn("1D", avisos[0].titulo)

    def test_pregunta_una_sola_vez_por_el_mismo_color(self):
        avisos, memoria = [], mem()
        lectura = con(**{"1D": "#00FF00"})
        for _ in range(5):
            sincro.sincronizar("K2", lectura, TALLER, memoria, lambda i, loc: None, avisos.append)
        self.assertEqual(len(avisos), 1)
        self.assertIn("Spoolman", avisos[0].mensaje)

    def test_lectura_que_cambia_no_actua(self):
        escritos, memoria = [], {}
        for color in ("#FFD800", "#00FF00", "#FFD800"):
            sincro.sincronizar("K2", con(**{"1D": color}), TALLER, memoria, lambda i, loc: escritos.append(i),
                               lambda ev: None)
        self.assertEqual(escritos, [])

    def test_sin_spoolman_o_sin_k2_no_hace_nada(self):
        memoria = {}
        for _ in range(2):
            sincro.sincronizar("K2", con(**{"1D": "#FFD800"}), None, memoria, self.fail, self.fail)
            sincro.sincronizar("K2", {}, TALLER, memoria, self.fail, self.fail)


AMARILLOS = TALLER + [b(30, "Estante", "FFD000", "Otro Amarillo")]


class TestBotones(unittest.TestCase):
    def test_la_pregunta_trae_un_boton_por_rollo(self):
        avisos, memoria = [], mem()
        for _ in range(2):
            sincro.sincronizar("K2", con(**{"1D": "#FFD300"}), AMARILLOS, memoria, lambda i, loc: None,
                               avisos.append, api="http://192.0.2.20:8090")
        acciones = avisos[0].acciones
        self.assertLessEqual(len(acciones), 3)
        etiquetas = [a[0] for a in acciones]
        self.assertIn("Hyper PLA Amarillo", etiquetas)
        self.assertIn("http://192.0.2.20:8090/api/rollo?impresora=K2&slot=1D&bobina=30",
                      [a[1] for a in acciones])

    def test_sin_api_o_sin_candidatos_no_hay_botones(self):
        avisos, memoria = [], mem()
        for _ in range(2):
            sincro.sincronizar("K2", con(**{"1D": "#FFD300"}), AMARILLOS, memoria, lambda i, loc: None, avisos.append)
            sincro.sincronizar("K3", {"1A": {"color": "#00FF00"}}, AMARILLOS, memoria, lambda i, loc: None,
                               avisos.append, api="http://pi:8090")
        self.assertTrue(all(not a.acciones for a in avisos))

    def test_maximo_tres_botones(self):
        muchos = TALLER + [b(30 + i, "Estante", "FFD000", f"Amarillo {i}") for i in range(4)]
        ev = sincro._aviso_preguntar("K2", sincro.planear("K2", con(**{"1D": "#FFD300"}), muchos)[0], "http://pi")
        self.assertEqual(len(ev.acciones), 3)

    def test_ntfy_manda_los_botones_como_acciones_http(self):
        from k2asist import ntfy
        from k2asist.deteccion import Evento
        ev = Evento("K2", "rollo_dudoso", "t", "m", 3, (), acciones=(("Amarillo", "http://pi/api/rollo?x=1"),))
        p = ntfy.payload({"ntfy_topic": "x"}, ev)
        self.assertEqual(p["actions"], [{"action": "http", "label": "Amarillo", "url": "http://pi/api/rollo?x=1",
                                         "method": "POST", "clear": True}])
        self.assertNotIn("actions", ntfy.payload({"ntfy_topic": "x"}, Evento("K2", "a", "t", "m")))


class TestOtroRollo(unittest.TestCase):
    API = "http://192.0.2.20:8090"
    OTRO = ("Otro rollo", "http://192.0.2.20:8090/rollo?impresora=K2&slot=1D&color=%23FFD300", "view")

    def accion(self, color="#FFD300"):
        return sincro.planear("K2", con(**{"1D": color}), AMARILLOS)[0]

    def test_la_pregunta_trae_dos_rollos_y_otro_rollo(self):
        ev = sincro._aviso_preguntar("K2", self.accion(), self.API + "/")
        self.assertEqual(len(ev.acciones), 3)
        self.assertEqual(ev.acciones[2], self.OTRO)
        self.assertTrue(all("/api/rollo?" in a[1] for a in ev.acciones[:2]))
        self.assertIn("Otro rollo", ev.mensaje)

    def test_sin_candidatos_queda_solo_otro_rollo(self):
        a = dict(self.accion(), candidatos=[])
        ev = sincro._aviso_preguntar("K2", a, self.API)
        self.assertEqual(ev.acciones, (self.OTRO,))
        self.assertIn("Otro rollo", ev.mensaje)

    def test_al_mover_tambien_va_aunque_no_haya_alternativas(self):
        a = sincro.planear("K2", con(**{"1D": "#FFD800"}), TALLER)[0]
        ev = sincro._aviso_mover("K2", dict(a, alternativas=[]), self.API)
        self.assertEqual([x[0] for x in ev.acciones], ["Otro rollo"])
        self.assertIn("Otro rollo", ev.mensaje)
        tres = sincro._aviso_mover("K2", dict(a, alternativas=TALLER[5:8]), self.API)
        self.assertEqual([x[0] for x in tres.acciones], [TALLER[5]["filament"]["name"], TALLER[6]["filament"]["name"],
                                                         "Otro rollo"])

    def test_ntfy_manda_otro_rollo_como_view(self):
        from k2asist import ntfy
        from k2asist.deteccion import Evento
        ev = Evento("K2", "rollo_dudoso", "t", "m", 3, (), acciones=(("A", "http://pi/a"), self.OTRO))
        p = ntfy.payload({"ntfy_topic": "x"}, ev)
        self.assertEqual(p["actions"][0]["action"], "http")
        self.assertEqual(p["actions"][1], {"action": "view", "label": "Otro rollo", "url": self.OTRO[1]})


class TestElegir(unittest.TestCase):
    def test_elige_el_rollo_y_el_de_antes_vuelve_al_estante(self):
        escritos = []
        ok, texto = sincro.elegir("K2", "1D", 30, AMARILLOS, lambda i, loc: escritos.append((i, loc)))
        self.assertTrue(ok)
        self.assertEqual(escritos, [(5, "Estante"), (30, "K2 / 1D")])
        self.assertIn("Otro Amarillo", texto)

    def test_la_eleccion_se_respeta_en_la_vuelta_siguiente(self):
        memoria, avisos, escritos = mem(), [], []
        lectura = con(**{"1D": "#FFD300"})
        for _ in range(2):
            sincro.sincronizar("K2", lectura, AMARILLOS, memoria, lambda i, loc: escritos.append(i), avisos.append)
        self.assertEqual([a.tipo for a in avisos], ["rollo_dudoso"])
        # se tocó «Otro Amarillo»: Spoolman ya lo tiene en 1D
        movido = [x for x in AMARILLOS if x["id"] not in (5, 30)] + [b(5, "Estante", "D32F2F", "Rojo"),
                                                                    b(30, "K2 / 1D", "FFD000", "Otro Amarillo")]
        for _ in range(5):
            sincro.sincronizar("K2", lectura, movido, memoria, lambda i, loc: escritos.append(i), avisos.append)
        self.assertEqual(escritos, [])
        self.assertEqual(len(avisos), 1)


class TestPaletaCorta(unittest.TestCase):
    """La pantalla de la K2 tiene pocos colores (no hay más colores): el color dicho es aproximado."""

    def correr(self, lectura, bobinas, memoria=None, api="http://pi:8090"):
        memoria = mem() if memoria is None else memoria
        avisos, escritos = [], []
        for _ in range(2):
            sincro.sincronizar("K2", lectura, bobinas, memoria, lambda i, loc: escritos.append((i, loc)),
                               avisos.append, api=api)
        return avisos, escritos, memoria

    def test_al_mover_solo_ofrece_los_otros_parecidos(self):
        avisos, escritos, _ = self.correr(con(**{"1D": "#FFD800"}), TALLER)
        self.assertEqual(escritos[-1], (8, "K2 / 1D"))
        etiquetas = [a[0] for a in avisos[0].acciones]
        self.assertIn("Hyper PLA RFID Naranjo", etiquetas)
        self.assertNotIn("Hyper PLA Amarillo", etiquetas)
        self.assertIn("No era ese", avisos[0].mensaje)

    def test_amarillo_de_pantalla_lejano_pregunta_con_el_amarillo_primero(self):
        avisos, escritos, _ = self.correr(con(**{"1D": "#FFFF00"}), TALLER)
        self.assertEqual(escritos, [])
        self.assertEqual(avisos[0].acciones[0][0], "Hyper PLA Amarillo")

    def test_sin_parecidos_ofrece_los_mas_cercanos(self):
        # rosado fuerte de pantalla FF69B4: no calza con ninguno; pregunta con los más cercanos
        avisos, escritos, _ = self.correr(con(**{"1A": "#FF69B4"}), TALLER)
        self.assertEqual(escritos, [])
        self.assertEqual(avisos[0].tipo, "rollo_dudoso")
        self.assertTrue(avisos[0].acciones)

    def test_primera_vez_es_punto_de_partida(self):
        avisos, escritos, memoria = self.correr(con(**{"1D": "#FFD800"}), TALLER, memoria={})
        self.assertEqual((avisos, escritos), ([], []))
        self.assertEqual(memoria["K2"]["atendidos"]["1D"], "#FFD800")

    def test_un_cambio_a_mano_en_spoolman_no_se_deshace(self):
        # se puso el Purple en 1D desde Spoolman sin tocar la pantalla (sigue diciendo rojo)
        taller = [x for x in TALLER if x["id"] not in (5, 7)] + [b(5, "Estante", "D32F2F", "Rojo"),
                                                                 b(7, "K2 / 1D", "B0127F", "Hyper PLA Purple")]
        avisos, escritos, _ = self.correr(K2_HOY, taller)
        self.assertEqual((avisos, escritos), ([], []))

    def test_spoolman_caido_al_mover_reintenta(self):
        from k2asist.red import RedError
        memoria, intentos = mem(), []

        def falla(i, loc):
            intentos.append(i)
            raise RedError("caído")
        for _ in range(3):
            sincro.sincronizar("K2", con(**{"1D": "#FFD800"}), TALLER, memoria, falla, lambda ev: None)
        self.assertEqual(len(intentos), 2)

    def test_rechaza_lo_raro(self):
        nada = lambda i, loc: self.fail("no debía escribir")
        for slot, bobina in (("9Z", 30), ("1D", 999), ("1D", 19)):  # ranura mala, no existe, ya está en 1C
            ok, _ = sincro.elegir("K2", slot, bobina, AMARILLOS, nada)
            self.assertFalse(ok)
        ok, _ = sincro.elegir("K2", "1D", 30, None, nada)
        self.assertFalse(ok)

    def test_si_ya_estaba_ahi_no_escribe(self):
        ok, _ = sincro.elegir("K2", "1D", 5, AMARILLOS, lambda i, loc: self.fail("no debía escribir"))
        self.assertTrue(ok)


class TestVigilante(unittest.TestCase):
    def test_el_vigilante_lee_la_cfs_y_escribe_en_spoolman(self):
        from unittest import mock

        import vigilante
        cfg = {"http_timeout": 1, "spoolman_url": "http://spoolman/api/v1",
               "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        escritos, avisos = [], []
        revisar = vigilante.vigia_de_rollos(lambda: cfg, avisos.append, mem())
        with mock.patch("k2asist.cfs.leer", return_value=con(**{"1D": "#FFD800"})),                 mock.patch("k2asist.fuentes.bobinas", return_value=TALLER),                 mock.patch("k2asist.spoolman.ubicar", side_effect=lambda u, s, loc, t: escritos.append((s, loc))):
            revisar(cfg["printers"][0])
            revisar(cfg["printers"][0])
        self.assertEqual(escritos, [(5, "Estante"), (8, "K2 / 1D")])
        self.assertEqual([a.tipo for a in avisos], ["cambio_rollo"])

    def test_guarda_en_disco_solo_cuando_cambian_las_ranuras(self):
        from unittest import mock

        import vigilante
        cfg = {"http_timeout": 1, "spoolman_url": "http://s", "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        guardados = []
        revisar = vigilante.vigia_de_rollos(lambda: cfg, lambda ev: None, {}, lambda m: guardados.append(
            dict(m["K2"]["atendidos"])))
        with mock.patch("k2asist.fuentes.bobinas", return_value=TALLER),                 mock.patch("k2asist.spoolman.ubicar", return_value={}):
            with mock.patch("k2asist.cfs.leer", return_value=K2_HOY):
                for _ in range(4):
                    revisar(cfg["printers"][0])
            with mock.patch("k2asist.cfs.leer", return_value=con(**{"1D": "#FFD800"})):
                for _ in range(4):
                    revisar(cfg["printers"][0])
        self.assertEqual(len(guardados), 2)  # el punto de partida y el cambio a amarillo
        self.assertEqual(guardados[-1]["1D"], "#FFD800")

    def test_ciclo_llama_al_cambio_de_rollo_solo_con_la_impresora_en_linea(self):
        import vigilante
        from tests.apoyo import lectura
        llamadas = []
        cfg = {"printers": [{"name": "K2", "moonraker_url": "http://k2"}], "progress_minutes": 30,
               "unreachable_seconds": 180}
        vigilante.ciclo(cfg, {}, 1000.0, lambda u: lectura(estado="standby"), lambda ev: None,
                        cambio_rollo=llamadas.append)
        vigilante.ciclo(cfg, {}, 1000.0, lambda u: None, lambda ev: None, cambio_rollo=llamadas.append)
        self.assertEqual(len(llamadas), 1)


if __name__ == "__main__":
    unittest.main()
