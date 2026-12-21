"""Reiniciar los servicios en mitad de una impresión (07-oct-2026, K2 con 24 placas): ni se pierde el trabajo
ni se descuenta doble. Prueba de caracterización: fija lo que ya hace el vigilante con su estado en disco."""
import os
import tempfile
import unittest

import vigilante
from k2asist import descuento, estado as almacen
from tests.apoyo import CFG, lectura
from tests.test_descuento import GCODE_200, MAPEO, Bobinas, trabajo

CFG1 = {**CFG, "printers": [{"name": "K2", "moonraker_url": "http://k2"}]}


class TestReinicio(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.estado, self.registro = os.path.join(d, "estado.json"), os.path.join(d, "descontados.json")

    def vuelta(self, ahora, lect, enviados):
        est = vigilante.ciclo(CFG1, almacen.cargar(self.estado), ahora, lambda u: lect, enviados.append)
        almacen.guardar(self.estado, est)

    def test_no_vuelve_a_avisar_el_inicio(self):
        enviados = []
        self.vuelta(1.0, lectura(estado="standby"), enviados)
        self.vuelta(26.0, lectura(estado="printing", progreso=0.1), enviados)
        # reinicio: el proceso nuevo solo tiene el disco
        self.vuelta(60.0, lectura(estado="printing", progreso=0.11), enviados)
        self.vuelta(85.0, lectura(estado="printing", progreso=0.12), enviados)
        self.assertEqual([e.tipo for e in enviados], ["inicio"])

    def test_descuenta_una_sola_vez_aunque_reinicie(self):
        bob = Bobinas({1: 500.0, 2: 500.0, 19: 1000.0})

        def proceso_nuevo(trabajos):
            reg = almacen.cargar(self.registro)
            descuento.procesar("K2", {"herramientas": MAPEO}, reg, trabajos, lambda a: GCODE_200, bob.usar,
                               lambda ev: None)
            almacen.guardar(self.registro, reg)

        proceso_nuevo([trabajo("11F")])                        # línea base
        proceso_nuevo([trabajo("120", "in_progress"), trabajo("11F")])
        proceso_nuevo([trabajo("120"), trabajo("11F")])        # terminó
        proceso_nuevo([trabajo("120"), trabajo("11F")])        # reinicio
        self.assertEqual(bob.usos, [(1, 200.0), (2, 10.0)])
