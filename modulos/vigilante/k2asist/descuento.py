"""Descuento de filamento en Spoolman a partir del historial de Moonraker y la cola del G-code.

La K2 (su Moonraker) no tiene el componente [spoolman]: la Pi lee el trabajo terminado,
saca los gramos por herramienta del G-code y descuenta cada uno de su bobina, una sola vez.
Todo el I/O entra inyectado (leer_texto, usar_bobina, enviar) para probarlo sin red.
"""
import logging
import re

from . import ranuras
from .deteccion import Evento
from .red import RedError

log = logging.getLogger(__name__)

TERMINALES = {"completed", "cancelled", "error", "klippy_shutdown", "klippy_disconnect", "interrupted"}
UMBRAL_BAJO = ranuras.UMBRAL_BAJO  # gramos; el vigilante pasa `filamento_bajo_g` de la config
MAX_REGISTRO = 300
_RE = {
    "g": re.compile(r"^;\s*filament used \[g\]\s*=\s*(.+)$", re.M),
    "mm": re.compile(r"^;\s*filament used \[mm\]\s*=\s*(.+)$", re.M),
}
_RE_COLORES = re.compile(r"^;\s*filament_colour\s*=\s*(.+)$", re.M)
TOL_COLOR = 100  # igual que el cambio de rollo (sincro.TOL_CANDIDATO)
ESTADOS = {"completed": "terminado", "cancelled": "cancelado", "error": "con error"}


def _valores(texto, clave):
    if not texto:
        return None
    m = _RE[clave].search(texto)
    if not m:
        return None
    try:
        return [float(v) for v in m.group(1).split(",") if v.strip()]
    except ValueError:
        return None


def gramos_por_herramienta(texto):
    return _valores(texto, "g")


def mm_por_herramienta(texto):
    return _valores(texto, "mm")


def colores_por_herramienta(texto):
    """«; filament_colour = #111111;#FFFFFF» -> ["#111111", "#FFFFFF"]; sin la línea, None."""
    m = _RE_COLORES.search(texto or "")
    if not m:
        return None
    colores = [c.strip().upper() for c in m.group(1).split(";")]
    return colores if all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in colores) else None


def por_color(nombre, colores, lista, tol=TOL_COLOR):
    """{herramienta: id} con la bobina de la ranura de la CFS más cercana al color de cada herramienta.

    Spoolman sabe qué hay en cada ranura porque el cambio de rollo lo sincroniza (sincro.py); así el descuento
    sigue al rollo que está hoy en la máquina y no a un mapeo fijo de printers.json.
    """
    if not colores or not lista:
        return {}
    en_ranura = ranuras._por_slot(nombre, [b for b in lista if not b.get("archived")])
    salida = {}
    for i, color in enumerate(colores):
        cands = sorted((ranuras._distancia(color, ranuras._color(b)), slot, b["id"])
                       for slot, b in en_ranura.items() if ranuras._color(b))
        if cands and cands[0][0] <= tol:
            salida[f"T{i}"] = cands[0][2]
    return salida


def factor(trabajo, mm_total):
    """1 si terminó; si quedó a medias, lo extruido de verdad sobre lo que pedía el G-code (tope 1)."""
    if trabajo.get("status") == "completed":
        return 1.0
    usado = trabajo.get("filament_used")
    total = sum(mm_total) if mm_total else 0
    if usado is None or total <= 0:
        return None
    return min(1.0, max(0.0, float(usado) / total))


def repartir(gramos, fac, herramientas):
    asignados, sin_bobina = [], []
    for i, g in enumerate(gramos):
        g = round(g * fac, 2)
        if g <= 0:
            continue
        herramienta = f"T{i}"
        spool = herramientas.get(herramienta)
        if spool is None:
            sin_bobina.append((herramienta, g))
        else:
            asignados.append((herramienta, int(spool), g))
    return asignados, sin_bobina


def _clave(nombre, trabajo):
    return f"{nombre}:{trabajo.get('job_id')}"


def _marcar(registro, clave, **datos):
    hechos = registro.setdefault("hechos", {})
    hechos.setdefault(clave, {}).update(datos)
    while len(hechos) > MAX_REGISTRO:
        hechos.pop(next(iter(hechos)))


def _fallo(nombre, registro, clave, trabajo, motivo, enviar):
    _marcar(registro, clave, completo=True, error=motivo)
    enviar(Evento(nombre, "descuento_fallido", f"{nombre}: no pude descontar filamento",
                  f"{trabajo.get('filename')}: {motivo}. Descuéntalo a mano en Spoolman.", 4, ("warning",)))


def _planear(nombre, asignados, bobinas):
    """{herramienta: {"partes": [[id, g]], "sobra": g}}; None si hacía falta la lista y Spoolman no la dio."""
    if bobinas is None:
        return {}
    lista = bobinas()
    if lista is None:
        return None
    plan = {}
    for herramienta, spool, g in asignados:
        partes, sobra = ranuras.derramar(lista, nombre, spool, g)
        plan[herramienta] = {"partes": [list(p) for p in partes], "sobra": sobra}
        if sobra:
            log.warning("%s: %s pide %s g y a la bobina %s y sus vecinas les faltan %s g", nombre, herramienta,
                        g, spool, sobra)
    return plan


def _avisos_bajas(nombre, bajas, bobinas):
    """Con relevo en el CFS, un aviso tranquilo (prioridad 2); sin relevo, el de siempre (prioridad 5)."""
    if not bajas:
        return []
    lista = bobinas() if bobinas else None
    salida = []
    for id_parte, texto, fil in bajas:
        sigue = ranuras.relevo(lista, nombre, id_parte) if lista else None
        if sigue:
            salida.append(Evento(nombre, "poco_filamento", f"{nombre}: {fil} se acaba pronto",
                                 f"{texto}. Se acaba pronto, sigue con {sigue['slot']} "
                                 f"({round(sigue['restante'] or 0)} g): no hay que hacer nada.", 2,
                                 ("arrows_counterclockwise",), nivel="info"))
        else:
            salida.append(Evento(nombre, "poco_filamento", f"{nombre}: queda poco filamento",
                                 f"{texto}. Ten una bobina de repuesto a mano.", 5, ("warning", "rotating_light"),
                                 nivel="urgente"))
    return salida


def procesar(nombre, cfg_imp, registro, trabajos, leer_texto, usar_bobina, enviar, simular=False, bobinas=None,
             umbral=UMBRAL_BAJO):
    """Descuenta los trabajos terminales nuevos de una impresora. Devuelve un informe por trabajo.

    `registro` se modifica en el lugar: {"base": [impresoras], "hechos": {"impresora:job": {...}}}.
    `simular=True` no escribe nada (ni Spoolman, ni registro, ni avisos) e ignora la línea base.
    `bobinas` (opcional) devuelve la lista de Spoolman: con ella ninguna bobina baja de 0 y lo que falta va a la
    vecina del mismo color (autorrelleno del CFS). El reparto se guarda la primera vez y no se recalcula.
    """
    if not simular and nombre not in registro.setdefault("base", []):
        for t in trabajos:
            _marcar(registro, _clave(nombre, t), completo=True, linea_base=True)
        registro["base"].append(nombre)
        log.info("%s: línea base de descuentos con %d trabajos (no se descuentan)", nombre, len(trabajos))
        return []

    herramientas = cfg_imp.get("herramientas") or {}
    informe = []
    for t in reversed(trabajos):
        if t.get("status") not in TERMINALES:
            continue
        clave = _clave(nombre, t)
        hecho = registro.get("hechos", {}).get(clave, {})
        if hecho.get("completo") and not simular:
            continue
        if not herramientas and bobinas is None:
            if not simular:
                log.info("%s: sin mapeo de herramientas; %s no se descuenta", nombre, t.get("filename"))
                _marcar(registro, clave, completo=True, sin_mapeo=True)
            continue
        try:
            texto = leer_texto(t.get("filename", ""))
        except RedError as e:
            log.warning("%s: no pude leer el G-code de %s (%s); reintento después", nombre, t.get("filename"), e)
            continue
        if texto is None:
            if not simular:
                _fallo(nombre, registro, clave, t, "el archivo ya no está en la impresora", enviar)
            continue
        gramos = gramos_por_herramienta(texto)
        fac = factor(t, mm_por_herramienta(texto))
        if gramos is None or fac is None:
            if not simular:
                _fallo(nombre, registro, clave, t, "el G-code no dice cuántos gramos usa", enviar)
            continue
        mapa = dict(herramientas)
        colores = colores_por_herramienta(texto)
        if colores and bobinas is not None and hecho.get("plan") is None:
            lista = bobinas()
            if lista is None:
                log.warning("%s: Spoolman no dio la lista de bobinas; %s espera a la vuelta siguiente",
                            nombre, t.get("filename"))
                continue
            mapa.update(por_color(nombre, colores, lista))
        if not mapa:
            if not simular:
                log.info("%s: sin mapeo de herramientas; %s no se descuenta", nombre, t.get("filename"))
                _marcar(registro, clave, completo=True, sin_mapeo=True)
            continue
        asignados, sin_bobina = repartir(gramos, fac, mapa)
        if simular:
            informe.append({"job_id": t.get("job_id"), "archivo": t.get("filename"), "estado": t.get("status"),
                            "factor": round(fac, 3), "descontaria": asignados, "sin_bobina": sin_bobina})
            continue

        hechas = hecho.get("bobinas", {})
        plan = hecho.get("plan")
        anterior = plan is None and bool(hechas)  # a medias desde antes del derrame
        if plan is None:
            plan = _planear(nombre, asignados, bobinas)
            if plan is None:
                log.warning("%s: Spoolman no dio la lista de bobinas; %s espera a la vuelta siguiente",
                            nombre, t.get("filename"))
                continue
            _marcar(registro, clave, plan=plan)
        lineas, bajas, completo = [], [], True
        for herramienta, spool, g in asignados:
            if anterior and herramienta in hechas:
                continue  # registro anterior al derrame: la herramienta entera ya está hecha
            partes = plan.get(herramienta, {}).get("partes") or [[spool, g]]
            textos = []
            for i, (id_parte, g_parte) in enumerate(partes):
                marca = herramienta if i == 0 else f"{herramienta}>{id_parte}"
                if marca in hechas:
                    continue
                try:
                    bobina = usar_bobina(id_parte, g_parte)
                except RedError as e:
                    log.warning("%s: Spoolman no aceptó %s g en la bobina %s (%s); reintento", nombre, g_parte,
                                id_parte, e)
                    completo = False
                    break
                hechas[marca] = g_parte
                _marcar(registro, clave, bobinas=hechas)
                resto = float((bobina or {}).get("remaining_weight") or 0)
                fil = ((bobina or {}).get("filament") or {}).get("name") or f"bobina {id_parte}"
                if i == 0:
                    textos.append(f"{herramienta} {fil}: −{g_parte} g, quedan {round(resto)} g")
                else:
                    log.info("%s: autorrelleno de %s, %s g pasan a la bobina %s", nombre, herramienta, g_parte,
                             id_parte)
                    textos.append(f"se acabó y el CFS siguió por autorrelleno con la bobina {id_parte} {fil}: "
                                  f"−{g_parte} g, quedan {round(resto)} g")
                if resto < umbral:
                    bajas.append((id_parte, f"{fil} (bobina {id_parte}, {herramienta}): quedan {round(resto)} g", fil))
            if not completo:
                if textos:
                    lineas.append(", ".join(textos))
                break
            sobra = plan.get(herramienta, {}).get("sobra") or 0
            if sobra and herramienta + "!" not in hechas:
                textos.append(f"{sobra} g no caben en ninguna bobina de ese color: corrígelo a mano en Spoolman")
                hechas[herramienta + "!"] = sobra
                _marcar(registro, clave, bobinas=hechas)
            if textos:
                lineas.append(", ".join(textos))
        for herramienta, g in sin_bobina:
            lineas.append(f"{herramienta}: {g} g sin bobina asignada en printers.json")
        if completo:
            _marcar(registro, clave, completo=True)
        if lineas:
            estado = ESTADOS.get(t.get("status"), t.get("status"))
            enviar(Evento(nombre, "descuento", f"{nombre}: filamento descontado",
                          f"{t.get('filename')} ({estado}). " + "; ".join(lineas) + ".", 3, ("scales",)))
        for ev in _avisos_bajas(nombre, bajas, bobinas):
            enviar(ev)
        informe.append({"job_id": t.get("job_id"), "archivo": t.get("filename"), "descontado": asignados,
                        "completo": completo})
    return informe
