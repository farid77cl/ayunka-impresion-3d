"""Ranuras del CFS: qué bobina de Spoolman está en cada una, y adónde va el filamento cuando una se acaba.

Convención de la location en Spoolman: «<impresora> / <unidad><letra>», p. ej. «K2 / 1A».
El CFS rellena solo: si la bobina de una herramienta se acaba, sigue con otra del mismo color.
"""
import re

LETRAS = "ABCD"
DISTANCIA_COLOR = 48  # RGB euclidiana: #111111 y #0A0A0A quedan a 12
UMBRAL_BAJO = 60  # gramos; el valor real sale de la config (`filamento_bajo_g`)


def familia(material):
    """«PLA+» y «PLA» son la misma familia: el CFS sigue de una a la otra."""
    return re.sub(r"[\s+]+", "", str(material or "")).upper()


def slot_de(location, impresora):
    """«K2 / 1A» -> «1A» si la location es de esa impresora; si no, None."""
    m = re.match(r"^\s*(.+?)\s*/\s*(\d)([A-Da-d])\s*$", str(location or ""))
    if not m or m.group(1).casefold() != impresora.casefold():
        return None
    return m.group(2) + m.group(3).upper()


def _vivas(bobinas):
    return [b for b in (bobinas or []) if not b.get("archived")]


def _color(b):
    hexa = str((b.get("filament") or {}).get("color_hex") or "").lstrip("#")
    return "#" + hexa.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", hexa) else None


def _ficha(b, slot, herramientas):
    fil = b.get("filament") or {}
    return {"slot": slot, "id": b["id"], "nombre": fil.get("name") or f"bobina {b['id']}",
            "material": fil.get("material") or "", "marca": (fil.get("vendor") or {}).get("name") or "",
            "color": _color(b), "restante": b.get("remaining_weight"), "total": fil.get("weight"),
            "herramientas": sorted((h for h, s in herramientas.items() if s == b["id"]), key=lambda h: int(h[1:]))}


def _por_slot(impresora, bobinas):
    salida = {}
    for b in _vivas(bobinas):
        slot = slot_de(b.get("location"), impresora)
        if slot and slot not in salida:
            salida[slot] = b
    return salida


def _nivel(b, umbral):
    r = b.get("remaining_weight")
    if r is None:
        return None
    r = float(r)
    return "vacio" if r <= 0 else "bajo" if r < umbral else "ok"


def ranuras(impresora, bobinas, herramientas, umbral=UMBRAL_BAJO):
    """Las ranuras de una impresora en orden, con las vacías de cada unidad presente.

    Sin ninguna location con la convención, cae a las bobinas mapeadas por herramienta (slot = «T0»).
    """
    herramientas = herramientas or {}
    ocupadas = _por_slot(impresora, bobinas)
    if not ocupadas:
        por_id = {b["id"]: b for b in _vivas(bobinas)}
        return [{**_ficha(por_id[s], h, herramientas), "nivel": _nivel(por_id[s], umbral), "relevo": None,
                 "familia": familia((por_id[s].get("filament") or {}).get("material"))}
                for h, s in sorted(herramientas.items(), key=lambda kv: int(kv[0][1:])) if s in por_id]
    unidades = sorted({s[0] for s in ocupadas})
    salida = []
    for u in unidades:
        for letra in LETRAS:
            slot = u + letra
            b = ocupadas.get(slot)
            if b:
                salida.append({**_ficha(b, slot, herramientas), "nivel": _nivel(b, umbral),
                               "relevo": relevo(bobinas, impresora, b["id"]),
                               "familia": familia((b.get("filament") or {}).get("material"))})
            else:
                salida.append({"slot": slot, "id": None, "herramientas": [], "nivel": None, "relevo": None})
    return salida


def _distancia(c1, c2):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def _restante(b):
    r = b.get("remaining_weight")
    return None if r is None else max(0.0, float(r))


def _misma_familia(a, b):
    fa, fb = (familia((x.get("filament") or {}).get("material")) for x in (a, b))
    return not fa or not fb or fa == fb


def _vecinas(bobinas, impresora, propia):
    """Las ranuras con las que el CFS sigue cuando `propia` se acaba, en su orden: misma impresora, color cercano,
    misma familia de material y con filamento. La usan el derrame del descuento y el relevo del tablero."""
    ocupadas = _por_slot(impresora, bobinas)
    mio = slot_de(propia.get("location"), impresora)
    color = _color(propia)
    if not mio or not color or mio not in ocupadas:
        return
    orden = sorted(ocupadas)
    i = orden.index(mio)
    for slot in orden[i + 1:] + orden[:i]:
        b = ocupadas[slot]
        otro = _color(b)
        r = _restante(b)
        if not otro or r is None or r <= 0 or _distancia(color, otro) > DISTANCIA_COLOR or not _misma_familia(propia, b):
            continue
        yield slot, b


def relevo(bobinas, impresora, spool_id):
    """{"slot", "restante"} de la ranura con la que sigue el CFS si `spool_id` se acaba, o None."""
    propia = {b["id"]: b for b in _vivas(bobinas)}.get(spool_id)
    if propia is None:
        return None
    for slot, b in _vecinas(bobinas, impresora, propia):
        return {"slot": slot, "restante": _restante(b)}
    return None


def derramar(bobinas, impresora, spool_id, gramos):
    """Reparte `gramos` sin dejar ninguna bobina bajo cero. Devuelve ([(id, g)], sobra).

    Lo que la bobina no alcanza va a las otras ranuras de la misma impresora con color cercano, en el orden
    del CFS a partir de la suya. Lo que ni así cabe vuelve como `sobra` para avisarlo, nunca se inventa.
    """
    gramos = round(float(gramos), 2)
    por_id = {b["id"]: b for b in _vivas(bobinas)}
    propia = por_id.get(spool_id)
    if propia is None or _restante(propia) is None:
        return [(spool_id, gramos)], 0
    partes = []
    falta = gramos
    toma = min(falta, _restante(propia))
    if toma > 0:
        partes.append((spool_id, round(toma, 2)))
        falta = round(falta - toma, 2)
    if falta > 0:
        for _, b in _vecinas(bobinas, impresora, propia):
            toma = min(falta, _restante(b))
            partes.append((b["id"], round(toma, 2)))
            falta = round(falta - toma, 2)
            if falta <= 0:
                break
    return partes, (falta if falta > 0 else 0)
