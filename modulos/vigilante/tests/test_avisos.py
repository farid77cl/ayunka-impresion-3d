"""Avisos con nivel y pares plegados. Los eventos llegan del más nuevo al más viejo."""
import os
import tempfile
import unittest

from k2asist import eventos as evmod, tablero
from k2asist.deteccion import Evento

# Los eventos reales de /api/tablero del 08-oct (del más nuevo al más viejo)
REALES = [
    {"ts": 1791459436.68, "impresora": "K2", "tipo": "volvio", "titulo": "K2: volvió a responder",
     "mensaje": "Estado actual: standby.", "prioridad": 3},
    {"ts": 1791421939.29, "impresora": "K2", "tipo": "sin_respuesta", "titulo": "K2: no responde",
     "mensaje": "Hace más de 3 min que no contesta (último contacto 22:08).", "prioridad": 4},
    {"ts": 1791413812.65, "impresora": "K2", "tipo": "poco_filamento", "titulo": "K2: queda poco filamento",
     "mensaje": "PLA Basic Negro (bobina 1, T0): quedan 13 g. Ten una bobina de repuesto a mano.", "prioridad": 5},
    {"ts": 1791413812.22, "impresora": "K2", "tipo": "descuento", "titulo": "K2: filamento descontado",
     "mensaje": "Piezas Ejemplo 24_PLA_9h38m49s.gcode (terminado). T0 PLA Basic Negro: −136.77 g, quedan 13 g; "
                "T1 PLA Basic Blanco: −15.27 g, quedan 65 g.", "prioridad": 3},
    {"ts": 1791413811.46, "impresora": "K2", "tipo": "fin", "titulo": "K2: impresión terminada",
     "mensaje": "Piezas Ejemplo 24_PLA_9h38m49s.gcode terminó en 8 h 21 min.", "prioridad": 4},
]
CON_RELEVO = {"K2": [{"slot": "1B", "id": 1, "nivel": "bajo", "relevo": {"slot": "1C", "restante": 1000.0}}]}
SIN_RELEVO = {"K2": [{"slot": "1B", "id": 1, "nivel": "bajo", "relevo": None}]}


def por_tipo(lista):
    return {e["tipo"]: e for e in lista}


class TestNivel(unittest.TestCase):
    def test_por_tipo(self):
        ev = [{"ts": 1, "impresora": "K2", "tipo": t} for t in
              ("error", "ventilador", "pausa", "descuento_fallido", "inicio", "fin", "descuento", "reanudo")]
        n = {e["tipo"]: e["nivel"] for e in tablero.avisos(ev, {})}
        self.assertEqual(n, {"error": "urgente", "ventilador": "urgente", "pausa": "atencion",
                             "descuento_fallido": "atencion", "inicio": "info", "fin": "info", "descuento": "info",
                             "reanudo": "info"})

    def test_el_nivel_guardado_manda(self):
        ev = [{"ts": 1, "impresora": "K2", "tipo": "sin_respuesta", "nivel": "urgente"}]
        self.assertEqual(tablero.avisos(ev, {})[0]["nivel"], "urgente")

    def test_poco_filamento_viejo_se_calma_si_hoy_tiene_relevo(self):
        self.assertEqual(por_tipo(tablero.avisos(REALES, CON_RELEVO))["poco_filamento"]["nivel"], "info")

    def test_poco_filamento_viejo_sin_relevo_es_urgente(self):
        self.assertEqual(por_tipo(tablero.avisos(REALES, SIN_RELEVO))["poco_filamento"]["nivel"], "urgente")


class TestPares(unittest.TestCase):
    def test_reales(self):
        a = por_tipo(tablero.avisos(REALES, CON_RELEVO))
        self.assertEqual(a["sin_respuesta"]["cierra"], 1791459436.68)
        self.assertEqual(a["sin_respuesta"]["nivel"], "info")
        self.assertEqual(a["fin"]["cierra"], 1791413812.22)
        self.assertEqual(a["fin"]["archivo"], "Piezas Ejemplo 24_PLA_9h38m49s.gcode")
        self.assertAlmostEqual(a["fin"]["gramos"], 152.04)
        self.assertNotIn("cierra", a["volvio"])

    def test_pausa_y_reanudo(self):
        ev = [{"ts": 30, "impresora": "K2", "tipo": "reanudo"}, {"ts": 20, "impresora": "K2", "tipo": "pausa"}]
        a = por_tipo(tablero.avisos(ev, {}))
        self.assertEqual((a["pausa"]["cierra"], a["pausa"]["nivel"]), (30, "info"))

    def test_pausa_abierta_sigue_en_atencion(self):
        ev = [{"ts": 40, "impresora": "K2", "tipo": "pausa"}, {"ts": 30, "impresora": "K2", "tipo": "reanudo"},
              {"ts": 20, "impresora": "K2", "tipo": "pausa"}]
        a = tablero.avisos(ev, {})
        self.assertEqual((a[0]["nivel"], a[0].get("cierra")), ("atencion", None))
        self.assertEqual(a[2]["cierra"], 30)

    def test_otra_impresora_no_cierra(self):
        ev = [{"ts": 30, "impresora": "K1", "tipo": "volvio"}, {"ts": 20, "impresora": "K2", "tipo": "sin_respuesta"}]
        self.assertIsNone(tablero.avisos(ev, {})[1].get("cierra"))

    def test_descuento_de_otro_archivo_no_cierra(self):
        ev = [{"ts": 30, "impresora": "K2", "tipo": "descuento", "mensaje": "b.gcode (terminado). T0 x: −3 g"},
              {"ts": 20, "impresora": "K2", "tipo": "fin", "mensaje": "a.gcode terminó en 3 min."}]
        self.assertIsNone(tablero.avisos(ev, {})[1].get("cierra"))

    def test_corta_en_n_sin_tocar_la_entrada(self):
        ev = [dict(e) for e in REALES]
        self.assertEqual(len(tablero.avisos(ev, {}, n=2)), 2)
        self.assertNotIn("nivel", ev[0])


class TestAnotarNivel(unittest.TestCase):
    def test_el_jsonl_guarda_el_nivel(self):
        ruta = os.path.join(tempfile.mkdtemp(), "eventos.jsonl")
        evmod.anotar(ruta, Evento("K2", "sin_respuesta", "t", "m", 4, (), nivel="urgente"), 5.0)
        evmod.anotar(ruta, Evento("K2", "inicio", "t", "m"), 6.0)
        filas = evmod.ultimos(ruta, 5)
        self.assertEqual([f.get("nivel") for f in filas], [None, "urgente"])


class TestRecolectarAvisos(unittest.TestCase):
    def test_manda_12_con_nivel(self):
        ev = [{"ts": float(i), "impresora": "K2", "tipo": "inicio"} for i in range(30, 0, -1)]
        cfg = {"unreachable_seconds": 180, "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}
        t = tablero.recolectar(cfg, 0.0, leer=lambda u: None, historial=lambda u: [], bobinas=lambda: [],
                               pausa=lambda u, l: None, estado_vigilante={}, eventos=ev, registro={})
        self.assertEqual(len(t["eventos"]), 12)
        self.assertTrue(all(e["nivel"] == "info" for e in t["eventos"]))


if __name__ == "__main__":
    unittest.main()
