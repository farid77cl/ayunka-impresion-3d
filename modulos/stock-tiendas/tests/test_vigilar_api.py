"""Tests del servicio vigilar_api (servidor real en 127.0.0.1, puerto libre, sobre una carpeta temporal)."""
import http.client
import json
import sys
import threading
from pathlib import Path

import pytest

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent))

import vigilar_api as va  # noqa: E402

RUTA_API = "/tiendas/api/vigilar"


class Servidor:
    def __init__(self, ruta):
        self.ruta = ruta
        self.httpd = va.crear_servidor(("127.0.0.1", 0), ruta)
        self.puerto = self.httpd.server_address[1]
        self.hilo = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.hilo.start()

    def pedir(self, metodo, cuerpo=None, cabeceras=None, ruta=RUTA_API):
        """Devuelve (estado, cabeceras, json)."""
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo).encode("utf-8")
        elif isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        try:
            con.request(metodo, ruta, body=cuerpo, headers=cabeceras or {})
            r = con.getresponse()
            crudo = r.read()
            return r.status, r, json.loads(crudo.decode("utf-8"))
        finally:
            con.close()

    def post(self, datos, cabeceras=None):
        return self.pedir("POST", datos, cabeceras)

    def cerrar(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.hilo.join(timeout=10)


@pytest.fixture
def servidor(tmp_path):
    s = Servidor(tmp_path / "vigilar.json")
    yield s
    s.cerrar()


def _agregar(marca="eSUN", tipo="PLA+", color="Black"):
    return {"accion": "agregar", "marca": marca, "tipo": tipo, "color": color}


def test_get_lista_vacia_si_no_hay_archivo(servidor):
    estado, resp, datos = servidor.pedir("GET")
    assert estado == 200
    assert datos == {"vigilar": []}
    assert resp.getheader("Cache-Control") == "no-store"


def test_agregar_y_quitar(servidor):
    estado, resp, datos = servidor.post(_agregar())
    assert estado == 200
    assert resp.getheader("Cache-Control") == "no-store"
    assert len(datos["vigilar"]) == 1
    regla = datos["vigilar"][0]
    assert regla["origen"] == "pagina"
    assert regla["marca"] == ["eSUN"] and regla["tipo"] == ["PLA+"]
    assert json.loads(servidor.ruta.read_text(encoding="utf-8")) == datos
    estado, _, datos2 = servidor.post({"accion": "quitar", "nombre": regla["nombre"]})
    assert estado == 200
    assert datos2["vigilar"] == []
    assert json.loads(servidor.ruta.read_text(encoding="utf-8"))["vigilar"] == []


def test_agregar_dos_veces_no_duplica(servidor):
    servidor.post(_agregar())
    _, _, datos = servidor.post(_agregar())
    assert len(datos["vigilar"]) == 1
    # misma marca sin tildes ni mayúsculas, mismo color normalizado (acabado fuera, EN -> ES)
    _, _, datos = servidor.post(_agregar(marca="ESUN", color="Negro Mate"))
    assert len(datos["vigilar"]) == 1


def test_conserva_reglas_a_mano_y_nota(servidor):
    inicial = {"_nota": "una nota mía", "vigilar": [{"nombre": "rosado en CICLA", "tienda": ["CICLA"], "color": ["rosad"]}]}
    servidor.ruta.write_text(json.dumps(inicial), encoding="utf-8")
    _, _, datos = servidor.post(_agregar())
    assert datos["vigilar"][0] == inicial["vigilar"][0]
    assert len(datos["vigilar"]) == 2
    nombre = datos["vigilar"][1]["nombre"]
    servidor.post({"accion": "quitar", "nombre": nombre})
    assert json.loads(servidor.ruta.read_text(encoding="utf-8")) == inicial


@pytest.mark.parametrize("cuerpo", [
    "x" * 5000,
    {"accion": "agregar", "marca": "", "tipo": "PLA", "color": "Black"},
    {"accion": "agregar", "marca": "a" * 81, "tipo": "PLA", "color": "Black"},
    {"accion": "agregar", "marca": "eSUN", "tipo": "otro", "color": "Black"},
    {"accion": "agregar", "marca": "eSUN", "tipo": "PLA", "color": "---"},  # el color queda vacío al normalizar
    {"accion": "borrar", "nombre": "x"},
    "{esto no es json",
])
def test_validaciones(servidor, cuerpo):
    estado, _, datos = servidor.post(cuerpo)
    assert estado == 400
    assert datos["error"].strip()
    assert not servidor.ruta.exists()


def test_regla_51_se_rechaza(servidor):
    for i in range(50):
        estado, _, _ = servidor.post(_agregar(color=f"Color{i}"))
        assert estado == 200
    estado, _, datos = servidor.post(_agregar(color="Una mas"))
    assert estado == 400 and datos["error"]
    assert len(json.loads(servidor.ruta.read_text(encoding="utf-8"))["vigilar"]) == 50


def test_origin_ajeno_403(servidor):
    estado, _, datos = servidor.post(_agregar(), {"Origin": "http://otro.example", "Host": "mi-pi.local"})
    assert estado == 403 and datos["error"]
    estado, _, _ = servidor.post(_agregar(), {"Origin": "http://mi-pi.local", "Host": "mi-pi.local"})
    assert estado == 200
    estado, _, _ = servidor.post(_agregar(color="Red"), {"Origin": "http://192.0.2.20:8080", "Host": "192.0.2.20:8080"})
    assert estado == 200
    estado, _, _ = servidor.post(_agregar(color="Blue"))
    assert estado == 200


def test_archivo_invalido_no_se_pisa(servidor):
    servidor.ruta.write_bytes(b'{"vigilar": [')
    estado, _, datos = servidor.post(_agregar())
    assert estado == 500
    assert str(servidor.ruta) in datos["error"]
    assert servidor.ruta.read_bytes() == b'{"vigilar": ['
    estado, _, datos = servidor.pedir("GET")
    assert estado == 500 and str(servidor.ruta) in datos["error"]


def test_bom_y_crlf_se_leen(servidor):
    texto = json.dumps({"vigilar": [{"nombre": "a"}]}, indent=2).replace("\n", "\r\n")
    servidor.ruta.write_bytes(b"\xef\xbb\xbf" + texto.encode("utf-8"))
    estado, _, datos = servidor.pedir("GET")
    assert estado == 200
    assert datos == {"vigilar": [{"nombre": "a"}]}


def test_ruta_desconocida_404(servidor):
    estado, _, datos = servidor.pedir("GET", ruta="/otra")
    assert estado == 404 and datos["error"]
    estado, _, _ = servidor.pedir("POST", {}, ruta="/otra")
    assert estado == 404


def test_dos_agregados_a_la_vez(servidor):
    resultados = []

    def uno(i):
        resultados.append(servidor.post(_agregar(color=f"Color{i}"))[0])

    hilos = [threading.Thread(target=uno, args=(i,)) for i in range(10)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=20)
    assert resultados == [200] * 10
    assert len(json.loads(servidor.ruta.read_text(encoding="utf-8"))["vigilar"]) == 10


def test_leer_con_vigilar_que_no_es_lista(tmp_path):
    ruta = tmp_path / "v.json"
    ruta.write_text('{"vigilar": 3}', encoding="utf-8")
    with pytest.raises(va.ErrorArchivo) as e:
        va.leer(ruta)
    assert str(ruta) in str(e.value)


def test_quitar_una_regla_escrita_a_mano(servidor):
    mano = {"nombre": "rosado en CICLA", "tienda": ["CICLA"], "color": ["rosad"]}
    otra = {"nombre": "negro a mano", "color": ["negro"]}
    servidor.ruta.write_text(json.dumps({"_nota": "n", "vigilar": [mano, otra]}), encoding="utf-8")
    estado, _, datos = servidor.post({"accion": "quitar", "nombre": "rosado en CICLA"})
    assert estado == 200
    assert datos["vigilar"] == [otra]
    assert json.loads(servidor.ruta.read_text(encoding="utf-8")) == {"_nota": "n", "vigilar": [otra]}


@pytest.mark.parametrize("vigilar", [
    ["no soy una regla"],
    [3],
    [None],
    [{"nombre": "x", "color": "negro"}],
    [{"nombre": "x", "marca": ["eSUN", 3]}],
    [{"nombre": "x", "tipo": "PLA"}],
    [{"nombre": "x", "tienda": {"a": 1}}],
])
def test_leer_regla_mal_formada(tmp_path, vigilar):
    ruta = tmp_path / "v.json"
    ruta.write_text(json.dumps({"vigilar": vigilar}), encoding="utf-8")
    with pytest.raises(va.ErrorArchivo) as e:
        va.leer(ruta)
    assert str(ruta) in str(e.value)


def test_regla_mal_formada_da_500_con_el_archivo_y_no_se_pisa(servidor):
    crudo = json.dumps({"vigilar": [{"nombre": "x", "color": "negro"}]})
    servidor.ruta.write_text(crudo, encoding="utf-8")
    estado, _, datos = servidor.pedir("GET")
    assert estado == 500 and str(servidor.ruta) in datos["error"]
    estado, _, datos = servidor.post(_agregar())
    assert estado == 500 and str(servidor.ruta) in datos["error"]
    assert servidor.ruta.read_text(encoding="utf-8") == crudo


def test_ejemplo_parte_vacio_y_con_nota():
    ejemplo = json.loads((AQUI.parent / "vigilar.example.json").read_text(encoding="utf-8"))
    assert ejemplo["vigilar"] == []
    assert ejemplo["_nota"]


def test_main_defaults():
    args = va._argumentos([])
    assert args.puerto == 8093
    assert args.ruta == "/etc/ayunka/stock-tiendas/vigilar.json"
