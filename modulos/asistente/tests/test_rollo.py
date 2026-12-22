"""La página «Otro rollo»: lista del estante, búsqueda en el catálogo y alta de un rollo nuevo en la ranura."""
import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

import asistente
from tests.apoyo import servir


def filamento(id_, nombre, color, **extra):
    return {"id": id_, "name": nombre, "material": "PLA", "color_hex": color,
            "vendor": {"id": 1, "name": "Marca X"}, **extra}


def bobina(id_, location, fil, restante=500.0, archived=False):
    return {"id": id_, "location": location, "remaining_weight": restante, "filament": fil, "archived": archived}


EXTERNO = {"id": "marcay_pla_gris_1000_175", "manufacturer": "Marca Y", "name": "Gris Metal", "material": "PLA",
           "density": 1.24, "weight": 1000, "spool_weight": 190, "diameter": 1.75, "color_hex": "9A9A9A",
           "color_hexes": None, "extruder_temp": 210, "bed_temp": 60}


class SpoolmanFalso:
    def __init__(self):
        rojo, blanco, gris = filamento(1, "Rojo", "D32F2F"), filamento(2, "Blanco", "FFFFFF"), \
            filamento(3, "Gris Claro", "C0C0C0")
        sin_color = filamento(4, "Sin Color", None)
        self.filamentos = [rojo, blanco, gris, sin_color]
        self.marcas = [{"id": 1, "name": "Marca X"}, {"id": 2, "name": "Marca YZ"}]
        self.bobinas = [bobina(10, "K2 / 1A", rojo), bobina(11, "Estante", sin_color), bobina(12, "Estante", blanco),
                        bobina(13, "Estante", gris, None), bobina(14, "K2 / 1B", gris),
                        bobina(15, "Estante", gris, 0), bobina(16, "Estante", gris, archived=True)]
        self.externos = [EXTERNO]
        self.externo = "busqueda"  # "busqueda" (/search), "archivo" (Spoolman viejo) o "caido" (todo 404)
        self.escritos = []
        self.pedidas = []       # rutas de los GET
        self.fallos = {}        # (método, ruta) -> código con que Spoolman rechaza
        self.al_crear = None    # algo que pasa en el taller mientras se crea la bobina
        self.cita = None        # barrera: hace coincidir dos pedidos simultáneos

    def responder(self, ruta, q):
        if ruta == "/api/v1/spool":
            return self.bobinas
        if ruta == "/api/v1/filament":
            return [f for f in self.filamentos if "external_id" not in q or f.get("external_id") == q["external_id"]]
        if ruta == "/api/v1/vendor":
            return [m for m in self.marcas if q.get("name", "").lower() in m["name"].lower()]
        if ruta == "/api/v1/external/filament/search" and self.externo == "busqueda":
            return self.externos
        if ruta == "/api/v1/external/filament" and self.externo != "caido":
            return self.externos
        return None

    def handler(self):
        falso = self

        class H(BaseHTTPRequestHandler):
            def _json(self, datos, codigo=200):
                cuerpo = json.dumps(datos).encode()
                self.send_response(codigo)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def _cuerpo(self):
                return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

            def do_GET(self):
                partes = urllib.parse.urlsplit(self.path)
                falso.pedidas.append(partes.path)
                if falso.cita and "external_id" in partes.query:
                    try:
                        falso.cita.wait()
                    except threading.BrokenBarrierError:
                        pass  # el otro pedido no llegó hasta aquí: está esperando su turno
                datos = falso.responder(partes.path, dict(urllib.parse.parse_qsl(partes.query)))
                self._json({}, 404) if datos is None else self._json(datos)

            def do_POST(self):
                datos = self._cuerpo()
                if ("POST", self.path) in falso.fallos:
                    return self._json({"message": "x"}, falso.fallos["POST", self.path])
                falso.escritos.append(("POST", self.path, datos))
                if self.path == "/api/v1/vendor":
                    nuevo = {"id": 50, **datos}
                    falso.marcas.append(nuevo)
                elif self.path == "/api/v1/filament":
                    marca = next((m for m in falso.marcas if m["id"] == datos.get("vendor_id")), None)
                    nuevo = {"id": 60, "vendor": marca, **datos}
                    falso.filamentos.append(nuevo)
                else:
                    fil = next(f for f in falso.filamentos if f["id"] == datos["filament_id"])
                    nuevo = bobina(70 + sum(b["id"] >= 70 for b in falso.bobinas), datos.get("location"), fil)
                    falso.bobinas.append(nuevo)
                    if falso.al_crear:
                        falso.al_crear()
                self._json(nuevo)

            def do_PATCH(self):
                datos = self._cuerpo()
                if ("PATCH", self.path) in falso.fallos:
                    return self._json({}, falso.fallos["PATCH", self.path])
                falso.escritos.append(("PATCH", self.path, datos))
                next(b for b in falso.bobinas if self.path.endswith(f"/{b['id']}")).update(datos)
                self._json({})

            def log_message(self, *a):
                pass
        return H


class Base(unittest.TestCase):
    def setUp(self):
        self.falso = SpoolmanFalso()
        self.sm, sm_url = servir(self.falso.handler())
        cfg = {"spoolman_url": sm_url + "/api/v1", "http_timeout": 3, "printers": [{"name": "K2"}]}
        app = asistente.crear_servidor(("127.0.0.1", 0), lambda: "", None, rollo=asistente.elegir_rollo(lambda: cfg),
                                       rollos=self.rollos(cfg))
        self.srv, self.url = servir(app)

    def rollos(self, cfg):
        self.alta = asistente.Rollos(lambda: cfg)
        return self.alta

    def tearDown(self):
        for s in (self.srv, self.sm):
            s.shutdown()
            s.server_close()

    def pedir(self, ruta, datos=None, cabeceras=None):
        cuerpo = None if datos is None else json.dumps(datos).encode()
        req = urllib.request.Request(self.url + ruta, data=cuerpo, headers=cabeceras or {})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def pedir_json(self, *a, **kw):
        codigo, texto = self.pedir(*a, **kw)
        return codigo, json.loads(texto)


class TestPaginaYLista(Base):
    def test_la_pagina_es_propia_y_no_usa_alert(self):
        codigo, html = self.pedir("/rollo?impresora=K2&slot=1A&color=%23FFFFFF")
        self.assertEqual(codigo, 200)
        for trozo in ("viewport", 'lang="es"', "/api/rollos", "/api/catalogo", "/api/rollo/nuevo", "Es nuevo"):
            self.assertIn(trozo, html)
        self.assertNotIn("alert(", html)

    def test_el_mas_parecido_primero_y_los_sin_color_al_final(self):
        codigo, d = self.pedir_json("/api/rollos?impresora=K2&slot=1A&color=%23FFFFFF")
        self.assertEqual(codigo, 200)
        # fuera: la de la ranura, la de otra ranura, la vacía y la archivada
        self.assertEqual([r["id"] for r in d["rollos"]], [12, 13, 11])
        self.assertEqual(d["actual"]["id"], 10)

    def test_ranura_o_impresora_desconocida_es_400(self):
        for q in ("impresora=Otra&slot=1A", "impresora=K2&slot=9Z"):
            self.assertEqual(self.pedir("/api/rollos?" + q)[0], 400)

    def test_elegir_uno_existente_usa_el_boton_de_siempre(self):
        codigo, d = self.pedir_json("/api/rollo?impresora=K2&slot=1A&bobina=12", datos={})
        self.assertEqual((codigo, d["ok"]), (200, True))
        self.assertEqual([(e[1], e[2]) for e in self.falso.escritos],
                         [("/api/v1/spool/10", {"location": "Estante"}), ("/api/v1/spool/12", {"location": "K2 / 1A"})])


class TestCatalogo(Base):
    def buscar(self):
        codigo, d = self.pedir_json("/api/catalogo?q=marca+gris")
        self.assertEqual(codigo, 200)
        self.assertEqual([f["id"] for f in d["mios"]], [3])
        return d

    def test_busca_en_los_mios_y_en_el_externo(self):
        d = self.buscar()
        self.assertEqual([f["id"] for f in d["externos"]], [EXTERNO["id"]])
        self.assertFalse(d["aviso"])

    def test_spoolman_viejo_filtra_el_archivo_entero(self):
        self.falso.externo = "archivo"
        self.falso.externos = [EXTERNO, dict(EXTERNO, id="otro", name="Azul")]
        self.assertEqual([f["id"] for f in self.buscar()["externos"]], [EXTERNO["id"]])

    def test_el_catalogo_entero_se_baja_una_vez_cada_diez_minutos(self):
        self.falso.externo = "archivo"
        bajadas = lambda: self.falso.pedidas.count("/api/v1/external/filament")
        self.buscar()
        self.buscar()
        self.assertEqual(bajadas(), 1)
        cuando, lista = self.alta._archivo
        self.alta._archivo = (cuando - 601, lista)
        self.buscar()
        self.assertEqual(bajadas(), 2)

    def test_sin_catalogo_externo_devuelve_los_mios_y_lo_dice(self):
        self.falso.externo = "caido"
        d = self.buscar()
        self.assertEqual(d["externos"], [])
        self.assertIn("externo", d["aviso"])


class TestNuevo(Base):
    def nuevo(self, **datos):
        return self.pedir_json("/api/rollo/nuevo", datos={"impresora": "K2", "slot": "1A", **datos})

    def rutas(self):
        return [(m, r) for m, r, _ in self.falso.escritos]

    def elegido(self, **extra):
        return dict(externo_id=EXTERNO["id"], **extra)

    def test_del_externo_crea_marca_filamento_y_bobina_en_la_ranura(self):
        codigo, d = self.nuevo(**self.elegido())
        self.assertEqual((codigo, d["ok"]), (200, True), d)
        self.assertIn("Gris Metal quedó en 1A", d["mensaje"])
        self.assertEqual(self.rutas(), [("POST", "/api/v1/vendor"), ("POST", "/api/v1/filament"),
                                        ("POST", "/api/v1/spool"), ("PATCH", "/api/v1/spool/10"),
                                        ("PATCH", "/api/v1/spool/70")])
        self.assertEqual(self.falso.escritos[0][2], {"name": "Marca Y"})
        self.assertEqual(self.falso.escritos[1][2], {
            "name": "Gris Metal", "vendor_id": 50, "material": "PLA", "density": 1.24, "diameter": 1.75,
            "weight": 1000, "spool_weight": 190, "color_hex": "9A9A9A", "external_id": EXTERNO["id"],
            "settings_extruder_temp": 210, "settings_bed_temp": 60})
        self.assertEqual(self.falso.escritos[2][2], {"filament_id": 60, "location": "Estante", "initial_weight": 1000})
        self.assertEqual(self.falso.escritos[-1][2], {"location": "K2 / 1A"})

    def test_de_varios_colores_va_solo_el_primero(self):
        self.falso.externos = [dict(EXTERNO, color_hex=None, color_hexes=["112233", "445566"])]
        self.assertEqual(self.nuevo(**self.elegido())[0], 200)
        fil = self.falso.escritos[1][2]
        self.assertEqual(fil["color_hex"], "112233")
        self.assertNotIn("multi_color_hexes", fil)

    def test_la_marca_que_ya_esta_se_reutiliza(self):
        self.falso.externos = [dict(EXTERNO, manufacturer="marca x")]
        self.assertEqual(self.nuevo(**self.elegido())[0], 200)
        self.assertNotIn(("POST", "/api/v1/vendor"), self.rutas())
        self.assertEqual(self.falso.escritos[0][2]["vendor_id"], 1)

    def test_de_uno_mio_solo_crea_la_bobina(self):
        codigo, d = self.nuevo(filamento_id=3)
        self.assertEqual((codigo, d["ok"]), (200, True), d)
        self.assertEqual(self.rutas()[0], ("POST", "/api/v1/spool"))
        self.assertEqual(self.falso.escritos[0][2], {"filament_id": 3, "location": "Estante"})
        self.assertEqual(len([r for r in self.rutas() if r[0] == "POST"]), 1)

    def test_un_externo_ya_registrado_no_se_duplica(self):
        self.falso.filamentos.append(filamento(5, "Gris Metal", "9A9A9A", external_id=EXTERNO["id"]))
        self.assertEqual(self.nuevo(**self.elegido())[0], 200)
        self.assertEqual([r for r in self.rutas() if r[0] == "POST"], [("POST", "/api/v1/spool")])

    def test_pedido_malo_no_escribe_nada(self):
        for datos in ({"filamento_id": 999}, {"externo_id": "no"}, {}, {"filamento_id": 3, "slot": "9Z"},
                      {"filamento_id": 3, "impresora": "Otra"}):
            self.assertEqual(self.nuevo(**datos)[0], 400, datos)
        self.assertEqual(self.falso.escritos, [])

    def en_1a(self):
        return [b["id"] for b in self.falso.bobinas if b["location"] == "K2 / 1A"]

    def test_si_la_ranura_cambia_mientras_se_crea_no_quedan_dos(self):
        def boton_de_ntfy():
            sitio = {10: "Estante", 12: "K2 / 1A"}
            for b in self.falso.bobinas:
                b["location"] = sitio.get(b["id"], b["location"])
        self.falso.al_crear = boton_de_ntfy
        self.assertEqual(self.nuevo(filamento_id=3)[0], 200)
        self.assertEqual(self.en_1a(), [70])

    def test_dos_pedidos_a_la_vez_no_duplican_nada(self):
        self.falso.cita = threading.Barrier(2, timeout=0.5)
        respuestas = []
        hilos = [threading.Thread(target=lambda: respuestas.append(self.nuevo(**self.elegido()))) for _ in range(2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual([c for c, _ in respuestas], [200, 200], respuestas)
        self.assertEqual([r for m, r in self.rutas() if m == "POST"],
                         ["/api/v1/vendor", "/api/v1/filament", "/api/v1/spool"])
        self.assertEqual(self.en_1a(), [70])

    def test_otro_rollo_del_mismo_filamento_mas_tarde_si_se_registra(self):
        self.assertEqual(self.nuevo(filamento_id=3)[0], 200)
        clave, spool, cuando = self.alta._ultima["K2", "1A"]
        self.alta._ultima["K2", "1A"] = (clave, spool, cuando - 121)
        self.assertEqual(self.nuevo(filamento_id=3)[0], 200)
        self.assertEqual(self.en_1a(), [71])

    def test_si_no_puede_ponerla_en_la_ranura_lo_dice(self):
        self.falso.fallos["PATCH", "/api/v1/spool/10"] = 500
        codigo, d = self.nuevo(filamento_id=3)
        self.assertEqual(codigo, 502)
        self.assertIn("La bobina 70 quedó registrada", d["mensaje"])

    def test_datos_rechazados_por_spoolman_no_se_dicen_como_caida(self):
        self.falso.fallos["POST", "/api/v1/filament"] = 422
        codigo, d = self.nuevo(**self.elegido())
        self.assertEqual(codigo, 400)
        self.assertIn("rechazó los datos", d["mensaje"])

    def test_origen_ajeno_es_403(self):
        codigo, _ = self.pedir("/api/rollo/nuevo", datos={"impresora": "K2", "slot": "1A", "filamento_id": 3},
                               cabeceras={"Origin": "http://otra.example"})
        self.assertEqual(codigo, 403)
        self.assertEqual(self.falso.escritos, [])
