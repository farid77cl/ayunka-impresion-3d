"""Stock, precio, color y tipo de filamento en las tiendas chilenas — una corrida al día, avisos por ntfy.

Avisa al teléfono cuando un color vigilado vuelve a tener stock o baja de precio.

Tiendas y cómo se leen:
- CICLA       Shopify: /products.json trae cada color como variante, con precio y `available`.
- Imperio 3D  WooCommerce Store API pública: productos de la categoría Filamentos y sus variaciones (color).
- Maxi3D      Su API pide sesión: se lee el sitemap de productos y la ficha (JSON-LD + «N disponibles»).
- TodoToner   Jumpseller: el listado de /filamentos trae precio y la etiqueta de cada tarjeta
              («Agotado» / «Llega el DD/MM/AAAA»). Es la tarjeta del propio producto, no «relacionados».
- Mercado Libre queda fuera (fase 2): necesita navegador de verdad (ver ml_buscar.py).

Solo biblioteca estándar: corre en la Raspberry Pi sin instalar nada.

Uso:
    python stock_tiendas.py                     # lee todo, escribe stock.json + historial, SIN avisar
    python stock_tiendas.py --avisar            # además manda los avisos por ntfy (tópico en NTFY_TOPICO)
    python stock_tiendas.py --solo CICLA,Maxi3D --salida /ruta
"""
import argparse
import csv
import html as html_mod
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
AGENTE = "AyunkaStock/1.0 (taller Ayunka, una lectura al dia)"
PAUSA_S = 1.5
RUTA_AVISOS = "/etc/ayunka/avisos/avisos.env"   # configuración de avisos compartida (módulo avisos)
SALIDA_DEFECTO = "/var/lib/stock-tiendas"
SERVIDOR_NTFY = "https://ntfy.sh"
CAMPOS = ["tienda", "marca", "tipo", "acabado", "color", "producto", "precio_clp", "stock", "llega", "url"]

MARCAS = ["eSUN", "Bambu Lab", "Creality", "Elegoo", "Anycubic", "Polymaker", "Panchroma", "iSANMATE", "Winkle",
          "Printalot", "Sunlu", "Flashforge", "Soleyin", "TODOTONER.CL", "CICLA", "GST", "Geeetech", "Kingroon"]
TIPOS = [  # el orden importa: lo más específico primero
    ("PLA+", r"\bpla\s*(\+|pro\b|plus\b)"),
    ("PETG", r"\bpetg\b"), ("ASA", r"\basa\b"), ("ABS", r"\babs\b"), ("TPU", r"\btpu\b|\bflex"),
    ("HIPS", r"\bhips\b"), ("Nylon", r"\bnylon\b"), ("PC", r"\bpc\b|policarbonato"),
    ("PLA", r"\bpla\b"),
]
ACABADOS = [("silk", r"\bsilk\b|\bseda\b"), ("mate", r"\bmatte?\b"),
            ("brillo", r"\bglitter|\bsparkle|\bstarlight\b"), ("madera", r"\bwood\b|\bmadera\b"),
            ("fibra", r"\bcf\b|fibra"), ("multicolor", r"multicolor|\brainbow\b|\bduo\b|tricolor")]
NO_FILAMENTO = r"\b(pack|kit|nozzle|boquilla|pegamento|laca|bolsa|muestrario|mistery|repuesto|impresora|bundle)\b"


# ---- normalización ------------------------------------------------------------------------------

def _sin_tildes(texto):
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def tipo_de(texto):
    t = _sin_tildes(texto)
    return next((tipo for tipo, rx in TIPOS if re.search(rx, t)), "otro")


def acabado_de(texto):
    t = _sin_tildes(texto)
    return next((a for a, rx in ACABADOS if re.search(rx, t)), "")


def marca_de(texto, por_defecto=""):
    t = _sin_tildes(texto)
    return next((m for m in MARCAS if _sin_tildes(m) in t), por_defecto)


def es_filamento(texto):
    t = _sin_tildes(texto)
    return not re.search(NO_FILAMENTO, t) and (tipo_de(texto) != "otro" or "filamento" in t)


def _precio(texto):
    t = str(texto or "").strip()
    if re.fullmatch(r"\d+\.\d{1,2}", t):          # «14390.00» o «13843.0»: decimales, no miles
        t = t.split(".")[0]
    digitos = re.sub(r"[^\d]", "", t)               # «$9.690» → 9690
    return int(digitos) if digitos else None


def color_del_nombre(nombre, marca):
    """El color se saca del nombre quitando lo que no es color (Maxi3D y TodoToner no lo tipan)."""
    t = re.sub(r"\(.*?\)", " ", nombre.split("|")[0])
    quitar = [r"\bfilamentos?\b", r"\b\d+([.,]\d+)?\s*(kg|kgs|g|gr|mm)\b", r"\b\d+x\b", r"\b3d\b", r"\bpack\b",
              r"\bpla\s*(\+|pro|plus)?\b", r"\bpetg\b", r"\babs\b", r"\basa\b", r"\btpu\b", r"\bhips\b",
              r"\bmatte?\b", r"\bsilk\b", r"[-–|]"]
    if marca:
        quitar.append(re.escape(marca))
    for rx in quitar:
        t = re.sub(rx, " ", t, flags=re.I)
    return " ".join(t.split()).strip(" .,")


def _fila(**kw):
    f = {c: "" for c in CAMPOS}
    f.update(kw)
    return f


# ---- CICLA (Shopify) ----------------------------------------------------------------------------

def cicla(data):
    filas = []
    for p in data.get("products", []):
        if "filamento" not in _sin_tildes(p.get("product_type")) or not es_filamento(p["title"] + " " + p["handle"]):
            continue
        tipo = tipo_de(p["title"]) if tipo_de(p["title"]) != "otro" else "PLA"
        for v in p.get("variants", []):
            filas.append(_fila(tienda="CICLA", marca="CICLA", tipo=tipo, acabado=acabado_de(p["title"]),
                               color=v.get("title", ""), producto=p["title"], precio_clp=_precio(v.get("price")),
                               stock=bool(v.get("available")), url=f"https://cicla.cl/products/{p['handle']}"))
    return filas


# ---- Imperio 3D (WooCommerce Store API) ---------------------------------------------------------

def _precio_woo(p):
    pr = p.get("prices") or {}
    valor = _precio(pr.get("price"))
    menor = int(pr.get("currency_minor_unit") or 0)
    return valor // (10 ** menor) if valor is not None else None


def imperio(productos, variaciones_por_id):
    filas = []
    for p in productos:
        nombre = html_mod.unescape(p["name"])
        if not es_filamento(nombre):
            continue
        cats = " ".join(c.get("name", "") for c in p.get("categories", []))
        marca = marca_de(nombre + " " + cats)
        base = dict(tienda="Imperio 3D", marca=marca, tipo=tipo_de(nombre), acabado=acabado_de(nombre),
                    producto=nombre, url=p.get("permalink", ""))
        variaciones = variaciones_por_id.get(p["id"]) if p.get("type") == "variable" else None
        if variaciones:
            for v in variaciones:
                color = html_mod.unescape(v.get("variation", "")).split(":", 1)[-1].strip()
                filas.append(_fila(**base, color=color, precio_clp=_precio_woo(v), stock=bool(v.get("is_in_stock"))))
        else:
            filas.append(_fila(**base, color=color_del_nombre(nombre, marca), precio_clp=_precio_woo(p),
                               stock=bool(p.get("is_in_stock"))))
    return filas


# ---- Maxi3D (sitemap + ficha) -------------------------------------------------------------------

def maxi3d_urls(sitemap):
    return [u for u in re.findall(r"<loc>([^<]+)</loc>", sitemap) if "/producto/" in u]


def _productos_ld(html):
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        nodos = d.get("@graph", [d]) if isinstance(d, dict) else d if isinstance(d, list) else []
        for x in nodos:
            if isinstance(x, dict) and x.get("@type") == "Product":
                yield x


def maxi3d_ficha(html, url):
    producto = next(_productos_ld(html), None)
    if producto is None:
        return None
    nombre = html_mod.unescape(producto.get("name", "")).split(" - Maxi3D")[0].strip()
    categoria = html_mod.unescape(str(producto.get("category", "")))
    if "filament" not in _sin_tildes(categoria) or not es_filamento(nombre.replace("Pack", "")):
        return None
    oferta = producto.get("offers") or {}
    oferta = oferta[0] if isinstance(oferta, list) else oferta
    # el stock del producto es el PRIMER <p class="stock"> de la página, antes de «relacionados»
    m = re.search(r'<p class="stock ([^"]*)">([^<]+)</p>', html)
    cuantos = re.search(r"(\d+)\s+disponible", m.group(2)) if m else None
    if cuantos:
        stock = int(cuantos.group(1))
    elif m:
        stock = "out-of-stock" not in m.group(1)
    else:
        stock = "InStock" in str(oferta.get("availability", ""))
    marca = marca_de(nombre)
    return _fila(tienda="Maxi3D", marca=marca, tipo=tipo_de(nombre + " " + categoria), acabado=acabado_de(nombre),
                 color=color_del_nombre(nombre, marca), producto=nombre, precio_clp=_precio(oferta.get("price")),
                 stock=stock, url=url)


# ---- TodoToner (Jumpseller, listado de /filamentos) ----------------------------------------------

def todotoner_listado(html):
    filas = []
    for a in re.findall(r"<article.*?</article>", html, re.S):
        nm = re.search(r'href="([^"]+)" class="product-block__name"[^>]*>([^<]+)<', a)
        if not nm:
            continue
        nombre = html_mod.unescape(nm.group(2)).strip()
        if "filamento" not in _sin_tildes(nombre) or not es_filamento(nombre.split("|")[0]):
            continue
        precio = re.search(r"product-block__price--new[^>]*>\s*([^<]+?)\s*<", a) or \
            re.search(r"product-block__price[^>]*>\s*([^<]+?)\s*<", a)
        etiqueta = re.search(r"product-block__label--status[^>]*>([^<]+)<", a)
        etiqueta = etiqueta.group(1).strip() if etiqueta else ""
        f = re.search(r"(\d{2})/(\d{2})/(\d{4})", etiqueta)
        marca_m = re.search(r"product-block__brand[^>]*>([^<]*)<", a)
        marca = marca_de((marca_m.group(1) if marca_m else "") + " " + nombre)
        filas.append(_fila(tienda="TodoToner", marca=marca, tipo=tipo_de(nombre), acabado=acabado_de(nombre),
                           color=color_del_nombre(nombre, marca), producto=nombre,
                           precio_clp=_precio(precio.group(1)) if precio else None, stock=not etiqueta,
                           llega=f"{f.group(3)}-{f.group(2)}-{f.group(1)}" if f else "",
                           url="https://www.todotoner.cl" + nm.group(1)))
    return filas


def todotoner_paginas(html):
    paginas = [int(n) for n in re.findall(r"page=(\d+)", html)]
    return max(paginas) if paginas else 1


# ---- red ----------------------------------------------------------------------------------------

def _get(url, timeout=40, intentos=3):
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "es-CL"})
    for n in range(intentos):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except OSError:              # TodoToner corta la conexión a veces a mitad del listado
            if n == intentos - 1:
                raise
            time.sleep(5 * (n + 1))


def leer_cicla():
    return cicla(json.loads(_get("https://cicla.cl/products.json?limit=250")))


def leer_imperio():
    base = "https://imperio3d.com/wp-json/wc/store/v1/products"
    productos, pagina = [], 1
    while True:
        lote = json.loads(_get(f"{base}?category=251&per_page=100&page={pagina}"))
        productos += lote
        if len(lote) < 100:
            break
        pagina += 1
    variaciones = {}
    for p in productos:
        if p.get("type") == "variable":
            time.sleep(PAUSA_S)
            variaciones[p["id"]] = json.loads(_get(f"{base}?type=variation&parent={p['id']}&per_page=100"))
    return imperio(productos, variaciones)


def leer_maxi3d():
    filas = []
    for url in maxi3d_urls(_get("https://www.maxi3d.cl/product-sitemap.xml")):
        if not re.search(r"pla|petg|abs|asa|tpu|hips|nylon|silk|filament|esun|isanmate|panchroma|polymaker", url):
            continue
        time.sleep(PAUSA_S)
        try:
            f = maxi3d_ficha(_get(url), url)
        except OSError:
            continue
        if f:
            filas.append(f)
    return filas


def leer_todotoner():
    primera = _get("https://www.todotoner.cl/filamentos?page=1")
    filas = todotoner_listado(primera)
    for n in range(2, todotoner_paginas(primera) + 1):
        time.sleep(PAUSA_S)
        try:
            filas += todotoner_listado(_get(f"https://www.todotoner.cl/filamentos?page={n}"))
        except OSError:
            continue                 # una página perdida no borra las otras 28
    vistos, unicas = set(), []
    for f in filas:
        if f["url"] not in vistos:
            vistos.add(f["url"])
            unicas.append(f)
    return unicas


TIENDAS = {"CICLA": leer_cicla, "Imperio 3D": leer_imperio, "Maxi3D": leer_maxi3d, "TodoToner": leer_todotoner}


def correr_tiendas(tiendas):
    filas, errores = [], {}
    for nombre, leer in tiendas.items():
        try:
            filas += leer()
        except Exception as e:  # noqa: BLE001 — una tienda caída no tumba las otras
            errores[nombre] = f"{type(e).__name__}: {e}"
    return filas, errores


# ---- comparar el mismo filamento entre tiendas ---------------------------------------------------

COLORES_EN = {"black": "negro", "white": "blanco", "red": "rojo", "blue": "azul", "green": "verde",
              "pink": "rosado", "rosa": "rosado", "grey": "gris", "gray": "gris", "yellow": "amarillo",
              "orange": "naranjo", "naranja": "naranjo", "purple": "morado", "violet": "violeta",
              "silver": "plata", "gold": "dorado", "transparent": "transparente", "clear": "transparente",
              "brown": "cafe", "beige": "beige", "soft": "suave", "light": "claro", "dark": "oscuro",
              "cold": "frio", "cool": "frio", "warm": "calido", "sky": "cielo", "navy": "marino"}


def color_base(color):
    palabras = re.findall(r"[a-z0-9]+", _sin_tildes(color))
    return " ".join(sorted(COLORES_EN.get(w, w) for w in palabras))


# Palabras de acabado que no cuentan al vigilar por color: las de ACABADOS más estas.
# modulos/tablero/tiendas/vigilar.js espeja ACABADOS y ACABADOS_SUELTOS: cambian juntos.
ACABADOS_SUELTOS = [r"^mate$", r"^matte$", r"^brillante$", r"^glossy$"]


def _es_acabado(palabra):
    return any(re.search(rx, palabra) for _, rx in ACABADOS) or any(re.search(rx, palabra) for rx in ACABADOS_SUELTOS)


def color_vigilable(color):
    """Como color_base, pero sin las palabras de acabado («Negro Mate» y «Negro» son el mismo color).
    Si el color es solo acabado («Rainbow», «Wood»), se queda con esas palabras: no se puede quedar vacío."""
    todas = re.findall(r"[a-z0-9]+", _sin_tildes(color))
    palabras = [w for w in todas if not _es_acabado(w)] or todas
    return " ".join(sorted(COLORES_EN.get(w, w) for w in palabras))


def peso_g(nombre):
    t = _sin_tildes(nombre)
    kg = re.search(r"(\d+(?:[.,]\d+)?)\s*kgs?\b", t)
    g = re.search(r"\b(\d{3,4})\s*(?:g|gr|grs)\b", t)
    unidades = re.search(r"\b(\d+)\s*x\b|pack\s*(\d+)", t)
    n = int(next(x for x in unidades.groups() if x)) if unidades else 1
    if kg:
        base = float(kg.group(1).replace(",", ".")) * 1000
    elif g:
        base = int(g.group(1))
    else:
        base = 1000                       # sin dato: el carrete estándar de 1 kg
    return int(base * n)


def _clave_filamento(f):
    return (_sin_tildes(f["marca"]), f["tipo"], f["acabado"], color_base(f["color"]))


def _orden_oferta(o):
    return (not _hay(o["stock"]), o["precio_kg"] or 10 ** 9)


def comparar(filas):
    """El mismo filamento (marca, tipo, acabado y color) en dos o más tiendas, el más barato por kilo primero,
    con stock antes que sin stock."""
    grupos = {}
    for f in filas:
        if not f.get("marca") or not f.get("color") or not f.get("precio_clp"):
            continue
        grupos.setdefault(_clave_filamento(f), []).append(f)
    out = []
    for (marca, tipo, acabado, color), fs in grupos.items():
        if len({f["tienda"] for f in fs}) < 2:
            continue
        ofertas = sorted(({"tienda": f["tienda"], "precio_clp": f["precio_clp"],
                           "precio_kg": round(f["precio_clp"] * 1000 / peso_g(f["producto"] or "")),
                           "stock": f["stock"], "llega": f["llega"], "url": f["url"]} for f in fs), key=_orden_oferta)
        out.append({"marca": fs[0]["marca"], "tipo": tipo, "acabado": acabado, "color": fs[0]["color"],
                    "ofertas": ofertas})
    return sorted(out, key=lambda g: (g["marca"], g["tipo"], g["color"]))


def _donde(f, grupos):
    g = next((g for g in grupos if (_sin_tildes(g["marca"]), g["tipo"], g["acabado"], color_base(g["color"]))
              == _clave_filamento(f)), None)
    if not g:
        return ""
    con = [o for o in g["ofertas"] if _hay(o["stock"])]
    return " · dónde: " + ", ".join(f"{o['tienda']} {_pesos(o['precio_clp'])}" for o in con) if con else ""


# ---- vigilar y avisos ---------------------------------------------------------------------------

def calza(fila, regla):
    def alguno(valores, texto):
        return not valores or any(_sin_tildes(v) in _sin_tildes(texto) for v in valores)
    if "color_vigilable" in regla:
        color_ok = bool(regla["color_vigilable"]) and color_vigilable(fila.get("color", "")) == regla["color_vigilable"]
    else:
        color_ok = alguno(regla.get("color"), f"{fila.get('color', '')} {fila.get('producto', '')}")
    return (color_ok
            and (not regla.get("tipo") or fila.get("tipo") in regla["tipo"])
            and alguno(regla.get("tienda"), fila.get("tienda", ""))
            and alguno(regla.get("marca"), fila.get("marca", "")))


def regla_de_pagina(marca, tipo, color):
    """La regla que crea el botón «Vigilar» de la página: marca, tipo y color, en cualquier tienda y acabado."""
    return {"nombre": f"{marca} {tipo} {color}", "marca": [marca], "tipo": [tipo],
            "color_vigilable": color_vigilable(color), "origen": "pagina"}


def _clave(f):
    return (f["tienda"], f["url"], f["color"])


def _hay(stock):
    return stock is True or (type(stock) is int and stock > 0)


def _pesos(n):
    return f"${n:,.0f}".replace(",", ".")


def avisos(anteriores, actuales, reglas):
    previo = {_clave(f): f for f in anteriores}
    grupos = comparar(actuales)
    out = []
    for f in actuales:
        regla = next((r for r in reglas if calza(f, r)), None)
        antes = previo.get(_clave(f))
        if regla is None or antes is None:
            continue
        nombre = f"{f['marca']} {f['tipo']} {f['color']}".strip()
        if _hay(f["stock"]) and not _hay(antes["stock"]):
            out.append({"titulo": f"Volvió el stock: {nombre}", "url": f["url"],
                        "texto": f"{f['tienda']} · {_pesos(f['precio_clp'] or 0)} · vigilado: {regla['nombre']}" + _donde(f, grupos)})
        elif f["precio_clp"] and antes.get("precio_clp") and f["precio_clp"] < antes["precio_clp"]:
            out.append({"titulo": f"Bajó de precio: {nombre}", "url": f["url"],
                        "texto": f"{f['tienda']} · {_pesos(antes['precio_clp'])} → {_pesos(f['precio_clp'])}"
                        + _donde(f, grupos)})
    return out


def _leer_env(ruta):
    """Un archivo CLAVE=valor; si no existe o no se puede leer (es de root, modo 600), devuelve {}."""
    try:
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    datos = {}
    for linea in lineas:
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, _, valor = linea.partition("=")
            datos[clave.strip()] = valor.strip().strip("\"'")
    return datos


def ntfy_config(env=None, ruta_avisos=None):
    """(servidor, tópico) de ntfy. Tópico: NTFY_TOPICO del entorno, luego NTFY_TOPIC, luego avisos.env. Sin tópico, ''."""
    env = os.environ if env is None else env
    archivo = None
    topico = env.get("NTFY_TOPICO") or env.get("NTFY_TOPIC") or ""
    servidor = env.get("NTFY_SERVIDOR") or ""
    if not topico or not servidor:
        archivo = _leer_env(ruta_avisos or RUTA_AVISOS)
        topico = topico or archivo.get("NTFY_TOPICO") or archivo.get("NTFY_TOPIC") or ""
        servidor = servidor or archivo.get("NTFY_SERVIDOR") or ""
    return servidor or SERVIDOR_NTFY, topico


def mandar_ntfy(aviso, topic, servidor=SERVIDOR_NTFY):
    """JSON al raíz de ntfy, como el vigilante: en una cabecera HTTP las tildes del título llegan rotas."""
    cuerpo = {"topic": topic, "title": aviso["titulo"], "message": aviso["texto"], "click": aviso["url"],
              "tags": ["shopping_cart"]}
    req = urllib.request.Request(servidor.rstrip("/") + "/", data=json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"),
                                 headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    urllib.request.urlopen(req, timeout=20).read()


# ---- programa -----------------------------------------------------------------------------------

def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Stock de filamento en tiendas chilenas")
    ap.add_argument("--salida", default=SALIDA_DEFECTO, help="carpeta de stock.json y el historial")
    ap.add_argument("--vigilar", default=str(AQUI / "vigilar.json"))
    ap.add_argument("--solo", default="", help="tiendas separadas por coma")
    ap.add_argument("--avisar", action="store_true", help="mandar avisos por ntfy (tópico en NTFY_TOPICO)")
    a = ap.parse_args(argv)

    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    elegidas = {k: v for k, v in TIENDAS.items() if not a.solo or k in a.solo.split(",")}
    filas, errores = correr_tiendas(elegidas)
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    ruta = salida / "stock.json"
    anteriores = json.loads(ruta.read_text(encoding="utf-8"))["filas"] if ruta.exists() else []
    vig = Path(a.vigilar)
    reglas = json.loads(vig.read_text(encoding="utf-8-sig"))["vigilar"] if vig.exists() else []
    lista = avisos(anteriores, filas, reglas)

    # una tienda que falló hoy conserva sus filas de ayer, marcadas, para que el tablero no quede vacío
    for tienda in errores:
        filas += [dict(f, desactualizado=True) for f in anteriores if f["tienda"] == tienda]
    # $/kg por fila para la página «Tiendas» de tu Pi (los packs de 2 y los carretes de 700 g, por kilo)
    for f in filas:
        f["precio_kg"] = round(f["precio_clp"] * 1000 / peso_g(f.get("producto") or "")) if f.get("precio_clp") else None
    ruta.write_text(json.dumps({"leido_en": ahora, "errores": errores, "comparacion": comparar(filas), "filas": filas}, ensure_ascii=False,
                               indent=1), encoding="utf-8")
    hist = salida / "stock_historial.csv"
    nuevo = not hist.exists()
    with hist.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(["leido_en"] + CAMPOS)
        for f in filas:
            if not f.get("desactualizado"):
                w.writerow([ahora] + [f[c] for c in CAMPOS])

    por_tienda = {}
    for f in filas:
        por_tienda[f["tienda"]] = por_tienda.get(f["tienda"], 0) + 1
    print("filas:", por_tienda, "| errores:", errores or "ninguno")
    for av in lista:
        print("AVISO", av["titulo"], "·", av["texto"])
    if a.avisar:
        servidor, topic = ntfy_config(ruta_avisos=RUTA_AVISOS)
        if topic:
            for av in lista:
                try:
                    mandar_ntfy(av, topic, servidor)
                except (OSError, ValueError) as e:   # URLError es un OSError; ValueError: dirección de servidor mala
                    print(f'⚠ no se pudo mandar el aviso "{av["titulo"]}": {e}')
        else:
            print("⚠ --avisar sin NTFY_TOPICO: no se mandó nada")
    return 0


if __name__ == "__main__":
    sys.exit(main())
