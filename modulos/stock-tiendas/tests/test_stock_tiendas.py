"""Tests del lector de stock de tiendas (sin red: fixtures recortados de las páginas reales)."""
import json
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent))

import stock_tiendas as st  # noqa: E402

FIX = AQUI / "fixtures"


def _texto(nombre):
    return (FIX / nombre).read_text(encoding="utf-8")


def _json(nombre):
    return json.loads(_texto(nombre))


# ---- tipo, marca y color ------------------------------------------------------------------------

def test_tipo_reconoce_pla_pro_como_pla_mas():
    assert st.tipo_de("2x eSUN PLA Pro Negro (Pack 2u)") == "PLA+"
    assert st.tipo_de("Filamento PLA+ blanco") == "PLA+"


def test_tipo_distingue_los_materiales_comunes():
    assert st.tipo_de("Filamento PLA Negro 1kg") == "PLA"
    assert st.tipo_de("Filamento Bambu Lab ASA AERO 1kg") == "ASA"
    assert st.tipo_de("Filamento HIPS Negro 1kg Esun") == "HIPS"
    assert st.tipo_de("eSUN PETG azul") == "PETG"
    assert st.tipo_de("ABS-CF Fibra Carbono") == "ABS"
    assert st.tipo_de("Pegamento Stick 80ml") == "otro"


def test_acabado_silk_y_mate():
    assert st.acabado_de("Winkle PLA Silk Duo") == "silk"
    assert st.acabado_de("Panchroma PLA Matte Cotton White") == "mate"
    assert st.acabado_de("PLA Negro") == ""


# ---- CICLA (Shopify) ----------------------------------------------------------------------------

def test_cicla_solo_filamento_y_un_color_por_variante():
    filas = st.cicla(_json("cicla_products.json"))
    nombres = {f["producto"] for f in filas}
    assert "Filamento 3D Cicla PLA - 1kg" in nombres
    assert not any("nozzle" in f["url"] or "pack" in f["url"] for f in filas)
    marfil = next(f for f in filas if f["color"] == "Marfil")
    assert marfil["tienda"] == "CICLA" and marfil["marca"] == "CICLA"
    assert marfil["precio_clp"] == 14390 and marfil["stock"] is True and marfil["tipo"] == "PLA"
    apricot = next(f for f in filas if f["color"] == "Naranjo apricot")
    assert apricot["stock"] is False


# ---- Imperio 3D (WooCommerce Store API) ---------------------------------------------------------

def test_imperio_variable_toma_el_stock_de_cada_color():
    productos = _json("imperio_productos.json")
    filas = st.imperio(productos, {30578: _json("imperio_variaciones.json")})
    silk = [f for f in filas if f["producto"].startswith("Filamento Winkle PLA Silk")]
    assert {f["color"] for f in silk} == {"Metamorfosis", "Chocolate Dubai", "Aurora Boreal"}
    assert all(f["precio_clp"] == 19990 and f["stock"] is True and f["acabado"] == "silk" for f in silk)
    assert all(f["marca"] == "Winkle" for f in silk)
    asa = next(f for f in filas if "ASA AERO" in f["producto"])
    assert asa["tipo"] == "ASA" and asa["marca"] == "Bambu Lab" and asa["precio_clp"] == 44990


# ---- Maxi3D (sitemap + ficha) -------------------------------------------------------------------

def test_maxi3d_sitemap_deja_solo_fichas_de_producto():
    urls = st.maxi3d_urls(_texto("maxi3d_sitemap.xml"))
    assert "https://www.maxi3d.cl/tienda/" not in urls
    assert "https://www.maxi3d.cl/producto/panchroma-pla-matte-cotton-white/" in urls


def test_maxi3d_ficha_lee_precio_y_stock_del_producto_no_de_relacionados():
    url = "https://www.maxi3d.cl/producto/2x-esun-pla-pro-negro/"
    f = st.maxi3d_ficha(_texto("maxi3d_ficha.html"), url)
    assert f["tienda"] == "Maxi3D" and f["tipo"] == "PLA+" and f["marca"] == "eSUN"
    assert f["precio_clp"] == 25450
    assert f["stock"] == 45          # «45 disponibles», no el «Agotado» de relacionados
    assert f["url"] == url


def test_maxi3d_ficha_que_no_es_filamento_se_descarta():
    html = _texto("maxi3d_ficha.html").replace("+Filamentos &gt; PLA+", "Repuestos")
    assert st.maxi3d_ficha(html, "https://www.maxi3d.cl/producto/x/") is None


# ---- TodoToner (Jumpseller, listado) -------------------------------------------------------------

def test_todotoner_listado_lee_agotado_y_fecha_de_llegada_de_cada_tarjeta():
    filas = st.todotoner_listado(_texto("todotoner_listado.html"))
    assert not any("Pegamento" in f["producto"] for f in filas)   # no es filamento
    negro = next(f for f in filas if f["producto"].startswith("Filamento PLA Negro 1kg"))
    assert negro["precio_clp"] == 9690 and negro["stock"] is True and negro["llega"] == ""
    hips = next(f for f in filas if "HIPS" in f["producto"])
    assert hips["stock"] is False and hips["llega"] == "2026-10-26" and hips["marca"] == "eSUN"
    assert hips["url"].startswith("https://www.todotoner.cl/")


def test_todotoner_cuenta_paginas():
    assert st.todotoner_paginas(_texto("todotoner_listado.html")) == 29


# ---- vigilar y avisos ---------------------------------------------------------------------------

def _fila(**kw):
    base = {"tienda": "CICLA", "marca": "CICLA", "tipo": "PLA", "acabado": "", "color": "Marfil",
            "producto": "Filamento 3D Cicla PLA - 1kg", "precio_clp": 14390, "stock": True, "llega": "",
            "url": "https://cicla.cl/products/cicla-pla"}
    base.update(kw)
    return base


def test_vigilar_calza_sin_tildes_ni_mayusculas():
    regla = {"nombre": "rosado", "color": ["rosad", "rosa"], "tipo": ["PLA", "PLA+"]}
    assert st.calza(_fila(color="Rosaditto"), regla)
    assert not st.calza(_fila(color="Negro"), regla)
    assert not st.calza(_fila(color="Rosado", tipo="PETG"), regla)
    assert st.calza(_fila(color="Limón", producto="x"), {"nombre": "l", "color": ["limon"]})


def test_aviso_cuando_vuelve_el_stock():
    regla = {"nombre": "marfil", "color": ["marfil"]}
    antes = [_fila(stock=False)]
    ahora = [_fila(stock=True)]
    avisos = st.avisos(antes, ahora, [regla])
    assert len(avisos) == 1 and "volvió" in avisos[0]["titulo"].lower()


def test_aviso_cuando_baja_el_precio_y_silencio_si_nada_cambia():
    regla = {"nombre": "marfil", "color": ["marfil"]}
    assert st.avisos([_fila()], [_fila()], [regla]) == []
    bajo = st.avisos([_fila(precio_clp=14390)], [_fila(precio_clp=12990)], [regla])
    assert len(bajo) == 1 and "12.990" in bajo[0]["texto"]


def test_no_avisa_lo_que_no_se_vigila():
    assert st.avisos([_fila(stock=False)], [_fila(stock=True)], [{"nombre": "x", "color": ["verde"]}]) == []


def test_una_tienda_que_falla_no_tumba_las_otras():
    def mala():
        raise RuntimeError("se cayó")

    def buena():
        return [_fila()]

    filas, errores = st.correr_tiendas({"Mala": mala, "Buena": buena})
    assert len(filas) == 1 and "Mala" in errores and "se cayó" in errores["Mala"]


def test_precio_entiende_miles_con_punto_y_decimales():
    assert st._precio("$9.690") == 9690
    assert st._precio("14390.00") == 14390
    assert st._precio("13843.0") == 13843
    assert st._precio("25450") == 25450


# ---- comparar el mismo filamento entre tiendas ---------------------------------------------------

def test_peso_del_nombre():
    assert st.peso_g("Filamento PLA Negro 1kg") == 1000
    assert st.peso_g("Winkle PLA Silk 1.75mm 700g") == 700
    assert st.peso_g("2x eSUN PLA Pro Negro (Pack 2u)") == 2000
    assert st.peso_g("eSUN PLA+ Rosado") == 1000          # sin dato: el carrete estándar


def test_color_base_traduce_ingles_y_quita_tildes():
    assert st.color_base("Black") == st.color_base("Negro") == "negro"
    assert st.color_base("Soft Pink") == "rosado suave"
    assert st.color_base("Limón") == "limon"


def test_comparar_junta_el_mismo_filamento_y_ordena_por_precio_por_kilo():
    filas = [
        _fila(tienda="TodoToner", marca="eSUN", tipo="PLA+", color="Negro", producto="eSUN PLA+ Negro 1kg",
              precio_clp=15990, stock=True, url="t"),
        _fila(tienda="Maxi3D", marca="eSUN", tipo="PLA+", color="Black", producto="2x eSUN PLA Pro Black",
              precio_clp=25450, stock=45, url="m"),
        _fila(tienda="Imperio 3D", marca="eSUN", tipo="PLA+", color="Negro", producto="eSUN PLA+ Negro 1kg",
              precio_clp=13000, stock=False, url="i"),
        _fila(tienda="CICLA", marca="CICLA", tipo="PLA", color="Negro", precio_clp=14390, url="c"),
    ]
    grupos = st.comparar(filas)
    esun = next(g for g in grupos if g["marca"] == "eSUN")
    assert [o["tienda"] for o in esun["ofertas"]] == ["Maxi3D", "TodoToner", "Imperio 3D"]  # con stock primero
    assert esun["ofertas"][0]["precio_kg"] == 12725
    assert all(g["marca"] != "CICLA" for g in grupos)   # una sola tienda: no hay qué comparar


def test_el_aviso_dice_donde_esta_mas_barato():
    regla = {"nombre": "negro", "color": ["negro"]}
    antes = [_fila(tienda="TodoToner", marca="eSUN", tipo="PLA+", color="Negro", precio_clp=15990, stock=False,
                   url="t")]
    ahora = [_fila(tienda="TodoToner", marca="eSUN", tipo="PLA+", color="Negro", precio_clp=15990, stock=True,
                   url="t"),
             _fila(tienda="Maxi3D", marca="eSUN", tipo="PLA+", color="Negro", precio_clp=14450, stock=True, url="m")]
    av = st.avisos(antes, ahora, [regla])
    assert len(av) == 1 and "Maxi3D $14.450" in av[0]["texto"] and "TodoToner $15.990" in av[0]["texto"]


def test_ntfy_va_en_json_para_que_las_tildes_lleguen_bien(monkeypatch):
    # un título en cabecera HTTP llega con las tildes rotas («VolviÃ³»); el vigilante manda JSON al raíz de ntfy
    enviados = []

    class Resp:
        def read(self):
            return b"{}"

    def falso(req, timeout=None):
        enviados.append((req.full_url, json.loads(req.data.decode("utf-8"))))
        return Resp()
    monkeypatch.setattr(st.urllib.request, "urlopen", falso)
    st.mandar_ntfy({"titulo": "Volvió el stock: eSUN PLA+ rosado", "texto": "Maxi3D · $14.450", "url": "https://x"}, "tu-topico-secreto")
    url, cuerpo = enviados[0]
    assert url == st.SERVIDOR_NTFY + "/"
    assert cuerpo["topic"] == "tu-topico-secreto" and cuerpo["title"] == "Volvió el stock: eSUN PLA+ rosado"
    assert cuerpo["message"] == "Maxi3D · $14.450" and cuerpo["click"] == "https://x"


def test_cada_fila_trae_su_precio_por_kilo_para_la_pagina_tiendas(monkeypatch, tmp_path):
    # la página «Tiendas» de tu Pi ordena por $/kg; se calcula aquí una sola vez (peso_g), no en el navegador
    filas = [st._fila(tienda="Maxi3D", marca="eSUN", tipo="PLA+", color="Negro", producto="2x eSUN PLA Pro Negro (Pack 2u)",
                      precio_clp=25450, stock=41, url="u1"),
             st._fila(tienda="CICLA", marca="CICLA", tipo="PLA", color="Rosado", producto="Cicla PLA sin precio",
                      precio_clp=None, stock=True, url="u2")]
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: (filas, {}))
    st.main(["--salida", str(tmp_path), "--vigilar", str(tmp_path / "no.json")])
    escritas = json.loads((tmp_path / "stock.json").read_text(encoding="utf-8"))["filas"]
    assert escritas[0]["precio_kg"] == 12725
    assert escritas[1]["precio_kg"] is None


# ---- tópico y servidor de ntfy: entorno, respaldo y avisos.env ---------------------------------------

def _avisos_env(tmp_path, texto):
    ruta = tmp_path / "avisos.env"
    ruta.write_text(texto, encoding="utf-8")
    return str(ruta)


def test_topico_desde_avisos_env(tmp_path):
    ruta = _avisos_env(tmp_path, "NTFY_SERVIDOR=https://ntfy.ejemplo\nNTFY_TOPICO=\"tu-topico-secreto\"\n")
    # 1º el entorno NTFY_TOPICO, 2º NTFY_TOPIC (el nombre de antes), 3º el archivo; el servidor sigue la misma suerte
    assert st.ntfy_config({"NTFY_TOPICO": "del-entorno", "NTFY_TOPIC": "viejo"}, ruta) == ("https://ntfy.ejemplo", "del-entorno")
    assert st.ntfy_config({"NTFY_TOPIC": "viejo"}, ruta)[1] == "viejo"
    assert st.ntfy_config({}, ruta) == ("https://ntfy.ejemplo", "tu-topico-secreto")
    assert st.ntfy_config({"NTFY_SERVIDOR": "https://otro.ejemplo"}, ruta) == ("https://otro.ejemplo", "tu-topico-secreto")


def test_sin_avisos_env_ni_variables_no_hay_topico_y_el_servidor_es_ntfy_sh(tmp_path):
    assert st.ntfy_config({}, str(tmp_path / "no_existe.env")) == ("https://ntfy.sh", "")


def test_mandar_ntfy_usa_el_servidor_pedido(monkeypatch):
    vistos = []

    class Resp:
        def read(self):
            return b"{}"
    monkeypatch.setattr(st.urllib.request, "urlopen", lambda req, timeout=None: vistos.append(req.full_url) or Resp())
    st.mandar_ntfy({"titulo": "t", "texto": "x", "url": "https://x"}, "tu-topico-secreto", "https://ntfy.ejemplo/")
    assert vistos == ["https://ntfy.ejemplo/"]


def test_avisar_sin_topico_no_manda_nada(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: ([], {}))
    monkeypatch.setattr(st, "RUTA_AVISOS", str(tmp_path / "no_existe.env"))
    for v in ("NTFY_TOPICO", "NTFY_TOPIC", "NTFY_SERVIDOR"):
        monkeypatch.delenv(v, raising=False)
    enviados = []
    monkeypatch.setattr(st, "mandar_ntfy", lambda *a: enviados.append(a))
    st.main(["--avisar", "--salida", str(tmp_path), "--vigilar", str(tmp_path / "no.json")])
    assert enviados == [] and "sin NTFY_TOPICO" in capsys.readouterr().out


def test_avisar_con_topico_del_entorno_manda_al_servidor_del_entorno(monkeypatch, tmp_path):
    antes = [st._fila(tienda="CICLA", marca="CICLA", tipo="PLA", color="Rosado", producto="p", precio_clp=9000,
                      stock=False, url="u")]
    ahora = [st._fila(tienda="CICLA", marca="CICLA", tipo="PLA", color="Rosado", producto="p", precio_clp=9000,
                      stock=True, url="u")]
    (tmp_path / "stock.json").write_text(json.dumps({"filas": antes}), encoding="utf-8")
    (tmp_path / "vigilar.json").write_text(json.dumps({"vigilar": [{"nombre": "rosado", "color": ["rosad"]}]}), encoding="utf-8")
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: (ahora, {}))
    monkeypatch.setenv("NTFY_TOPICO", "tu-topico-secreto")
    monkeypatch.setenv("NTFY_SERVIDOR", "https://ntfy.ejemplo")
    enviados = []
    monkeypatch.setattr(st, "mandar_ntfy", lambda av, topico, servidor: enviados.append((topico, servidor)))
    st.main(["--avisar", "--salida", str(tmp_path), "--vigilar", str(tmp_path / "vigilar.json")])
    assert enviados == [("tu-topico-secreto", "https://ntfy.ejemplo")]


def test_main_lee_vigilar_json_con_bom(monkeypatch, tmp_path):
    """Un vigilar.json guardado con BOM (algunos editores de Windows lo agregan) se lee igual que la API."""
    antes = [st._fila(tienda="CICLA", marca="CICLA", tipo="PLA", color="Rosado", producto="p", precio_clp=9000,
                      stock=False, url="u")]
    ahora = [dict(antes[0], stock=True)]
    (tmp_path / "stock.json").write_text(json.dumps({"filas": antes}), encoding="utf-8")
    (tmp_path / "vigilar.json").write_text(json.dumps({"vigilar": [{"nombre": "rosado", "color": ["rosad"]}]}),
                                           encoding="utf-8-sig")
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: (ahora, {}))
    monkeypatch.setenv("NTFY_TOPICO", "tu-topico-secreto")
    enviados = []
    monkeypatch.setattr(st, "mandar_ntfy", lambda av, topico, servidor: enviados.append(av))
    st.main(["--avisar", "--salida", str(tmp_path), "--vigilar", str(tmp_path / "vigilar.json")])
    assert len(enviados) == 1


def test_la_salida_por_defecto_es_la_carpeta_de_estado_del_servicio():
    assert st.SALIDA_DEFECTO == "/var/lib/stock-tiendas"


def test_main_sin_salida_escribe_en_la_carpeta_por_defecto(monkeypatch, tmp_path):
    monkeypatch.setattr(st, "SALIDA_DEFECTO", str(tmp_path / "estado"))
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: ([], {}))
    # el valor por defecto se lee al armar el parser, así que main debe leer la constante en cada llamada
    st.main(["--vigilar", str(tmp_path / "no.json")])
    assert (tmp_path / "estado" / "stock.json").exists()


def test_un_aviso_que_no_se_puede_mandar_no_tumba_a_los_demas(monkeypatch, tmp_path, capsys):
    def fila(color, stock):
        return st._fila(tienda="CICLA", marca="CICLA", tipo="PLA", color=color, producto="p", precio_clp=9000,
                        stock=stock, url="u")
    antes = [fila("Rosado", False), fila("Celeste", False)]
    ahora = [fila("Rosado", True), fila("Celeste", True)]
    (tmp_path / "stock.json").write_text(json.dumps({"filas": antes}), encoding="utf-8")
    (tmp_path / "vigilar.json").write_text(json.dumps({"vigilar": [{"nombre": "pastel", "color": ["rosad", "celest"]}]}),
                                           encoding="utf-8")
    monkeypatch.setattr(st, "correr_tiendas", lambda tiendas: (ahora, {}))
    monkeypatch.setenv("NTFY_TOPICO", "tu-topico-secreto")
    llamadas = []

    def mandar(av, topico, servidor):
        llamadas.append(av["titulo"])
        if len(llamadas) == 1:
            raise st.urllib.error.URLError("sin red")
    monkeypatch.setattr(st, "mandar_ntfy", mandar)
    assert st.main(["--avisar", "--salida", str(tmp_path), "--vigilar", str(tmp_path / "vigilar.json")]) == 0
    assert len(llamadas) == 2
    assert "no se pudo mandar el aviso" in capsys.readouterr().out


def test_desinstalar_quita_los_dos_archivos_que_el_servicio_copia_a_la_portada(tmp_path):
    """El servicio deja stock.json y vigilar.json en /srv/portada/tiendas/; desinstalar no puede dejarlos."""
    tiendas = tmp_path / "srv/portada/tiendas"
    tiendas.mkdir(parents=True)
    for n in ("stock.json", "vigilar.json", "index.html"):
        (tiendas / n).write_text("{}", encoding="utf-8")
    env = {**os.environ, "RAIZ": str(tmp_path), "SIN_SYSTEMCTL": "1", "SIN_DOCKER": "1"}
    r = subprocess.run(["bash", str(Path(__file__).resolve().parents[1] / "desinstalar.sh")],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert not (tiendas / "stock.json").exists()
    assert not (tiendas / "vigilar.json").exists()
    assert (tiendas / "index.html").exists()   # la página es del tablero, no de este módulo


def _correr(script, raiz):
    env = {**os.environ, "RAIZ": str(raiz), "SIN_SYSTEMCTL": "1", "SIN_DOCKER": "1"}
    return subprocess.run(["bash", str(Path(__file__).resolve().parents[1] / script)],
                          env=env, capture_output=True, text=True)


def test_instalar_deja_servicio_api_y_unidad(tmp_path):
    r = _correr("instalar.sh", tmp_path)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "opt/ayunka/stock-tiendas/vigilar_api.py").is_file()
    texto = (tmp_path / "etc/systemd/system/stock-tiendas-vigilar.service").read_text(encoding="utf-8")
    assert "User=ayunka-tiendas" in texto
    assert "ReadWritePaths=/etc/ayunka/stock-tiendas" in texto
    assert "ExecStart=/usr/bin/python3 /opt/ayunka/stock-tiendas/vigilar_api.py" in texto


def test_desinstalar_quita_la_unidad_de_la_api(tmp_path):
    assert _correr("instalar.sh", tmp_path).returncode == 0
    unidad = tmp_path / "etc/systemd/system/stock-tiendas-vigilar.service"
    assert unidad.is_file()
    r = _correr("desinstalar.sh", tmp_path)
    assert r.returncode == 0, r.stderr
    assert not unidad.exists()


def test_desinstalar_todo_borra_el_usuario_del_servicio():
    """instalar.sh crea ayunka-tiendas fuera de RAIZ; desinstalar --todo lo borra, con la misma condición."""
    texto = (Path(__file__).resolve().parents[1] / "desinstalar.sh").read_text(encoding="utf-8")
    todo = texto.split('if [ "${1:-}" = "--todo" ]; then', 1)[1].split("else", 1)[0]
    assert 'if [ -z "$RAIZ" ] && id ayunka-tiendas' in todo
    assert "userdel ayunka-tiendas" in todo


# ---- vigilar por color de la página -------------------------------------------------------------

CASOS = json.loads((AQUI / "casos_color.json").read_text(encoding="utf-8"))


def test_color_vigilable_iguala_los_casos_compartidos():
    for a, b in CASOS["iguales"]:
        assert st.color_vigilable(a) == st.color_vigilable(b), (a, b)
    for a, b in CASOS["distintos"]:
        assert st.color_vigilable(a) != st.color_vigilable(b), (a, b)


def test_regla_de_pagina_calza_en_cualquier_tienda_y_acabado():
    r = st.regla_de_pagina("eSUN", "PLA+", "Black")
    assert r == {"nombre": "eSUN PLA+ Black", "marca": ["eSUN"], "tipo": ["PLA+"],
                 "color_vigilable": "negro", "origen": "pagina"}
    fila = {"tienda": "Otra", "marca": "eSUN", "tipo": "PLA+", "color": "Negro Mate", "producto": "eSUN PLA+ 1kg"}
    assert st.calza(fila, r)
    assert not st.calza(dict(fila, color="Gris Oscuro", producto="eSUN PLA+ negro y gris"), r)
    assert not st.calza(dict(fila, tipo="PETG"), r)


def test_reglas_a_mano_calzan_como_antes():
    r = {"nombre": "x", "color": ["rosad"], "tipo": ["PLA"]}
    assert st.calza({"color": "", "producto": "PLA Rosado 1kg", "tipo": "PLA", "tienda": "T", "marca": "M"}, r)


def test_regla_de_pagina_no_calza_con_otra_marca_ni_sin_color():
    r = st.regla_de_pagina("eSUN", "PLA+", "Black")
    fila = {"tienda": "T", "marca": "eSUN", "tipo": "PLA+", "color": "Negro", "producto": "x"}
    assert st.calza(fila, r)
    assert not st.calza(dict(fila, marca="Sunlu"), r)
    sin_color = {k: v for k, v in fila.items() if k != "color"}
    assert not st.calza(sin_color, r)


def test_color_que_es_solo_acabado_no_queda_vacio_y_regla_vacia_no_calza_nada():
    assert st.color_vigilable("Rainbow") == "rainbow"
    assert st.color_vigilable("") == "" and st.color_vigilable("  ") == ""
    fila = {"tienda": "T", "marca": "eSUN", "tipo": "PLA+", "color": "", "producto": "x"}
    vacia = {"nombre": "x", "marca": ["eSUN"], "tipo": ["PLA+"], "color_vigilable": "", "origen": "pagina"}
    assert not st.calza(fila, vacia)
    assert not st.calza(dict(fila, color="Wood"), st.regla_de_pagina("eSUN", "PLA+", "Rainbow"))
