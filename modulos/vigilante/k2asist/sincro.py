"""Cambio de rollo: la Pi lee el color que la CFS dice en cada ranura y deja Spoolman igual.

Quien cambia el rollo elige el color en la pantalla de la K2 (no tiene sentido escribir el
mismo dato en dos partes distintas). Si la ranura ya no coincide con la bobina que Spoolman tiene ahí, se busca
en el estante la bobina de ese color: con una sola respuesta clara se mueve sola y se avisa; con dudas, pregunta.
Un cambio por un rollo del mismo color no se ve desde aquí (la K2 dice el mismo color).
"""
import logging
import re
import urllib.parse

from . import ranuras
from .deteccion import Evento
from .red import RedError

log = logging.getLogger(__name__)

ESTANTE = "Estante"
# Distancias en ΔE (CIELAB): parecido al ojo, no a la pantalla. Con RGB el rosado claro de la K2 quedaba más
# cerca del Piel que del Rosado mate.
TOL_MISMO = 12     # la bobina de la ranura sigue siendo la misma (negro de pantalla 000000 vs 111111 = 5)
TOL_CANDIDATO = 30  # más lejos que esto no es «ese color»
TOL_SEGURO = 15    # moverla sola solo si calza casi exacto; si no, se pregunta con botones (paleta corta)
MARGEN = 8         # dos productos distintos a menos de esto de diferencia: se pregunta
TOL_LEJOS = 60     # hasta aquí se ofrecen como botón («¿no era ese?» o los más cercanos)


def _de_otra_ranura(location):
    return bool(re.match(r"^\s*.+?\s*/\s*\d[A-Da-d]\s*$", str(location or "")))


def _restante(b):
    r = b.get("remaining_weight")
    return None if r is None else float(r)


def _nombre(b):
    return (b.get("filament") or {}).get("name") or f"bobina {b['id']}"


def _producto(b):
    return (b.get("filament") or {}).get("id") or ("bobina", b["id"])


def _lab(color):
    rgb = []
    for i in (1, 3, 5):
        c = int(color[i:i + 2], 16) / 255
        rgb.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = rgb
    xyz = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b,
           (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    fx, fy, fz = (t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in xyz)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _dist(c1, c2):
    """ΔE76 entre dos «#RRGGBB»."""
    return sum((a - b) ** 2 for a, b in zip(_lab(c1), _lab(c2))) ** 0.5


def _uno_por_producto(bobinas):
    """Del mismo producto repetido queda uno: el abierto primero (el que tiene menos), en el orden recibido."""
    vistos, salida = {}, []
    for b in bobinas:
        k = _producto(b)
        if k not in vistos:
            vistos[k] = len(salida)
            salida.append(b)
        elif _orden_abierto(b) < _orden_abierto(salida[vistos[k]]):
            salida[vistos[k]] = b
    return salida


def _orden_abierto(b):
    r = _restante(b)
    return (r if r is not None else 1e9, b["id"])


def en_estante(bobinas):
    """Las que se pueden poner en una ranura: vivas, fuera de otra ranura y con filamento (o sin el dato)."""
    return [b for b in bobinas if not b.get("archived") and not _de_otra_ranura(b.get("location"))
            and (_restante(b) is None or _restante(b) > 0)]


def planear(impresora, k2, bobinas, solo=None, tol_mismo=TOL_MISMO, tol=TOL_CANDIDATO, margen=MARGEN,
            tol_lejos=TOL_LEJOS, tol_seguro=TOL_SEGURO):
    """Acciones para dejar Spoolman como dice la CFS: [{"tipo": "mover"|"preguntar", "slot", ...}].

    `solo`: las ranuras a mirar (las que cambiaron de color); sin él, todas.
    La paleta de la pantalla de la K2 es corta (no hay más colores): el color dicho es aproximado. Por eso un «mover»
    lleva `alternativas` (los otros parecidos, para el botón «¿no era ese?») y un «preguntar» sin parecidos
    ofrece igual los más cercanos.
    """
    if not k2 or bobinas is None:
        return []
    vivas = [b for b in bobinas if not b.get("archived")]
    en_ranura = ranuras._por_slot(impresora, vivas)
    estante = [b for b in en_estante(vivas) if ranuras._color(b)]
    usadas = set()
    acciones = []
    for slot in sorted(k2 if solo is None else [s for s in k2 if s in solo]):
        color = k2[slot].get("color")
        actual = en_ranura.get(slot)
        c_actual = ranuras._color(actual) if actual else None
        if not color or (c_actual and _dist(color, c_actual) <= tol_mismo):
            continue
        cands = sorted(((_dist(color, ranuras._color(b)), b) for b in estante if b["id"] not in usadas),
                       key=lambda par: par[0])
        cerca_todo = [(d, b) for d, b in cands if d <= tol]
        lejos = _uno_por_producto([b for d, b in cands if d <= tol_lejos])
        if not cerca_todo:
            acciones.append({"tipo": "preguntar", "slot": slot, "color": color, "actual": actual,
                             "candidatos": lejos[:3], "lejos": True})
            continue
        mejor = cerca_todo[0][0]
        cerca = [b for d, b in cerca_todo if d <= mejor + margen]
        if len({_producto(b) for b in cerca}) > 1 or mejor > tol_seguro:
            acciones.append({"tipo": "preguntar", "slot": slot, "color": color, "actual": actual,
                             "candidatos": (_uno_por_producto(cerca) + [b for b in lejos if _producto(b) not in
                                                                         {_producto(c) for c in cerca}])[:3],
                             "lejos": False})
            continue
        entra = min(cerca, key=_orden_abierto)
        usadas.add(entra["id"])
        otras = [b for b in lejos if _producto(b) != _producto(entra)][:2]
        acciones.append({"tipo": "mover", "slot": slot, "color": color, "entra": entra, "sale": actual,
                         "alternativas": otras})
    return acciones


def _botones(impresora, slot, color, bobinas, api):
    """Hasta dos rollos parecidos y «Otro rollo», que abre la página para elegir o registrar cualquiera."""
    if not api:
        return ()
    api = api.rstrip("/")
    rollos = tuple((_nombre(b)[:40], f"{api}/api/rollo?" + urllib.parse.urlencode(
        {"impresora": impresora, "slot": slot, "bobina": b["id"]})) for b in bobinas[:2])
    otro = f"{api}/rollo?" + urllib.parse.urlencode({"impresora": impresora, "slot": slot, "color": color})
    return rollos + (("Otro rollo", otro, "view"),)


def _aviso_mover(impresora, a, api=None):
    entra, sale = a["entra"], a["sale"]
    resto = _restante(entra)
    texto = f"{_nombre(entra)}" + (f" ({round(resto)} g)" if resto is not None else "") + f" quedó en {a['slot']}"
    if sale:
        texto += f"; {_nombre(sale)} volvió al {ESTANTE}"
    botones = _botones(impresora, a["slot"], a["color"], a.get("alternativas") or [], api)
    if not botones:
        texto += ". Si era otro rollo, cámbialo en Spoolman."
    elif len(botones) > 1:
        texto += ". ¿No era ese? Toca el correcto, u «Otro rollo» para ver todos."
    else:
        texto += ". ¿No era ese? Toca «Otro rollo»."
    return Evento(impresora, "cambio_rollo", f"{impresora}: rollo nuevo en {a['slot']}", texto, 2,
                  ("arrows_counterclockwise",), nivel="info", acciones=botones)


def _aviso_preguntar(impresora, a, api=None):
    destino = f"«{impresora} / {a['slot']}»"
    botones = _botones(impresora, a["slot"], a["color"], a["candidatos"], api)
    if a["candidatos"]:
        nombres = ", ".join(f"{_nombre(b)} (bobina {b['id']})" for b in a["candidatos"])
        cuales = "los más cercanos son" if a.get("lejos") else "hay rollos parecidos:"
        texto = f"La K2 dice {a['color']} en {a['slot']}; {cuales} {nombres}. "
        if botones:
            texto += "¿Cuál pusiste? Si no está en los botones, toca «Otro rollo»."
        else:
            texto += f"En Spoolman, ponle {destino} al que pusiste."
    else:
        texto = f"La K2 dice {a['color']} en {a['slot']} y en el {ESTANTE} de Spoolman no hay un rollo de ese color. "
        texto += ("Toca «Otro rollo» para elegirlo o registrarlo." if botones else
                  f"Agrégalo en Spoolman con la ubicación {destino}.")
    return Evento(impresora, "rollo_dudoso", f"{impresora}: ¿qué rollo pusiste en {a['slot']}?", texto, 3,
                  ("question",), nivel="atencion", acciones=botones)


def elegir(impresora, slot, bobina_id, bobinas, mover):
    """El botón del aviso: deja `bobina_id` en la ranura y la que estaba ahí vuelve al estante. -> (ok, texto)."""
    if bobinas is None:
        return False, "Spoolman no responde"
    if not re.fullmatch(r"\d[A-D]", str(slot or "")):
        return False, f"ranura desconocida: {slot}"
    vivas = {b["id"]: b for b in bobinas if not b.get("archived")}
    try:
        elegida = vivas.get(int(bobina_id))
    except (TypeError, ValueError):
        elegida = None
    if elegida is None:
        return False, f"no existe la bobina {bobina_id}"
    destino = f"{impresora} / {slot}"
    if ranuras.slot_de(elegida.get("location"), impresora) == slot:
        return True, f"{_nombre(elegida)} ya estaba en {slot}"
    if _de_otra_ranura(elegida.get("location")):
        return False, f"{_nombre(elegida)} está en {elegida.get('location')}, no en el estante"
    actual = ranuras._por_slot(impresora, list(vivas.values())).get(slot)
    if actual:
        mover(actual["id"], ESTANTE)
    mover(elegida["id"], destino)
    log.info("%s: elegida a mano %s en %s (sale %s)", impresora, elegida["id"], slot, (actual or {}).get("id"))
    return True, f"{_nombre(elegida)} quedó en {slot}" + (f"; {_nombre(actual)} volvió al {ESTANTE}" if actual else "")


def sincronizar(impresora, k2, bobinas, memoria, mover, avisar, api=None):
    """Una vuelta. La Pi reacciona solo cuando quien usa la K2 cambia el color de una ranura en la pantalla.

    Actúa si la CFS dijo lo mismo dos vueltas seguidas (puede estar eligiendo). Lo que se eligió después con un
    botón o a mano en Spoolman no se vuelve a tocar mientras el color de la ranura no cambie.
    `memoria`: {impresora: {"lectura": [...], "atendidos": {slot: color}}}; el vigilante la guarda en disco.
    La primera vez (sin memoria) toma la CFS de ese momento como punto de partida y no mueve nada.
    """
    if not k2 or bobinas is None:
        return
    mem = memoria.setdefault(impresora, {})
    firma = sorted([s, v.get("color")] for s, v in k2.items())
    anterior, mem["lectura"] = mem.get("lectura"), firma
    if anterior != firma:
        return
    colores = {s: v.get("color") for s, v in k2.items()}
    if "atendidos" not in mem:
        mem["atendidos"] = colores
        log.info("%s: punto de partida de las ranuras %s", impresora, colores)
        return
    atendidos = mem["atendidos"]
    cambiadas = {s for s, c in colores.items() if atendidos.get(s) != c}
    if not cambiadas:
        return
    hechas = set(cambiadas)
    for a in planear(impresora, k2, bobinas, solo=cambiadas):
        if a["tipo"] == "mover":
            try:
                if a["sale"]:
                    mover(a["sale"]["id"], ESTANTE)
                mover(a["entra"]["id"], f"{impresora} / {a['slot']}")
            except RedError as e:
                log.warning("%s: Spoolman no aceptó el cambio de %s (%s); reintento", impresora, a["slot"], e)
                hechas.discard(a["slot"])
                continue
            log.info("%s: %s -> %s (sale %s)", impresora, a["slot"], a["entra"]["id"], (a["sale"] or {}).get("id"))
            avisar(_aviso_mover(impresora, a, api))
        else:
            avisar(_aviso_preguntar(impresora, a, api))
    for s in hechas:
        atendidos[s] = colores[s]
