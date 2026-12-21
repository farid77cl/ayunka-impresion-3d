"""El tablero del taller: todo lo que pinta http://mi-pi.local, calculado aquí. La página solo dibuja.

Estados de una tarjeta: printing, chip, paused, complete, cancelled, error, offline, idle.
"""
import logging
import re
import threading
import time

from . import chip as chipmod
from . import ranuras as ranmod
from . import timelapse as tlmod
from .deteccion import ACTIVOS, eta_segundos

log = logging.getLogger(__name__)

TOLERANCIA_CHIP = 0.01
RANGO = {"chip": 0, "error": 1, "fan": 1.5, "offline_activa": 2, "complete": 3, "cancelled": 3.5, "paused": 4,
         "calentando": 4.5, "printing": 5, "idle": 6, "offline": 9}
MARGEN_CONSIGNA = 5  # °C: más lejos que esto de la consigna, todavía calienta
PROGRESO_INICIO = 0.01
NECESITA = {"chip": "amber", "error": "red", "fan": "red", "offline_activa": "red", "complete": "green",
            "paused": "amber"}
DESDE = {"chip": "pausa", "paused": "pausa", "error": "error", "cancelled": "cancelada"}
CONOCIDOS = ("printing", "paused", "complete", "cancelled", "error")


def _clave(p):
    """Qué le pasa a una impresora, para ordenar y para el veredicto."""
    e = p["estado"]
    if e == "printing" and (p.get("fan2") or 0) > 0:
        return "fan"
    if p.get("fase") == "calentando":
        return "calentando"
    if e == "offline" and p.get("imprimia"):
        return "offline_activa"
    return e if e in RANGO else "idle"


def _chip(lectura, pausa):
    if pausa is None:
        return {"estado": "calculando"}
    if pausa.get("ninguna") or not lectura.tamano:
        return {"estado": "sin"}
    frac = pausa["byte"] / lectura.tamano
    estado = "pasado" if lectura.progreso > frac else "pendiente"
    t = chipmod.tiempo_al_chip(lectura.progreso, lectura.duracion, frac) if estado == "pendiente" else None
    return {"estado": estado, "frac": frac, "capa": pausa.get("capa"), "capas": pausa.get("capas"), "t_s": t}


def _ultimo_evento(eventos, nombre, tipo):
    tss = [e.get("ts") for e in eventos if e.get("impresora") == nombre and e.get("tipo") == tipo]
    tss = [t for t in tss if isinstance(t, (int, float))]
    return max(tss) if tss else None


def fase(estado, lectura):
    """«calentando» antes de la primera capa, o None.

    Además de la regla base (algún calentador a más de 5 °C de su consigna), cuenta la preparación de la K2 medida
    el 08-oct: `standby` sin archivo, ya en consigna, pero con `idle_timeout` en «Printing».
    """
    if estado not in ("printing", "idle"):
        return None
    if lectura.progreso >= PROGRESO_INICIO and (lectura.capa is None or lectura.capa > 0):
        return None
    calentadores = [(lectura.extrusor, lectura.extrusor_obj), (lectura.cama, lectura.cama_obj)]
    if not any(obj > 0 for _, obj in calentadores):
        return None
    lejos = any(obj > 0 and abs(t - obj) > MARGEN_CONSIGNA for t, obj in calentadores)
    if lejos or (estado == "idle" and lectura.ocupada):
        return "calentando"
    return None


def impresora(nombre, lectura, previo, pausa, eventos, trabajos, ahora, cfg):
    """Una tarjeta. `previo` = estado del vigilante; `pausa` = None (calculando), {"ninguna"} o {"byte",…}."""
    propios = [t for t in trabajos if t.get("impresora") == nombre]
    if lectura is None:
        previo = previo or {}
        return {"nombre": nombre, "estado": "offline", "visto": previo.get("last_ok"),
                "imprimia": previo.get("state") in ACTIVOS, "archivo": previo.get("filename") or "",
                "fan2": 0.0, "eta_s": None, "chip": None, "fase": None, "primera_capa": False}
    estado = lectura.estado
    chip = _chip(lectura, pausa) if estado in ACTIVOS else None
    if estado == "paused" and chip and chip.get("frac") is not None \
            and abs(lectura.progreso - chip["frac"]) <= TOLERANCIA_CHIP:
        estado = "chip"
    elif estado not in CONOCIDOS:
        estado = "idle"
    activa = estado in ("printing", "paused", "chip")
    p = {"nombre": nombre, "estado": estado, "archivo": lectura.archivo, "progreso": lectura.progreso,
         "duracion": lectura.duracion, "eta_s": eta_segundos(lectura.progreso, lectura.duracion) if activa else None,
         "capa": lectura.capa, "capas": lectura.capas, "chip": chip,
         "boquilla": [lectura.extrusor, lectura.extrusor_obj], "cama": [lectura.cama, lectura.cama_obj],
         "fan2": lectura.fan2, "mensaje": lectura.mensaje,
         "desde": _ultimo_evento(eventos, nombre, DESDE[estado]) if estado in DESDE else None,
         "fase": fase(estado, lectura), "ocupada": lectura.ocupada}
    p["primera_capa"] = (estado == "printing" and p["fase"] is None and bool(lectura.capas)
                         and lectura.capa is not None and lectura.capa <= 1)
    if estado in ("complete", "cancelled", "error"):
        p["termino"] = propios[0] if propios else None
    if estado == "idle":
        p["ultimo"] = {"archivo": propios[0]["archivo"], "fin": propios[0].get("fin")} if propios else None
    return p


NIVEL = {"error": "urgente", "ventilador": "urgente", "poco_filamento": "urgente", "sin_respuesta": "atencion",
         "pausa": "atencion", "descuento_fallido": "atencion", "cancelada": "atencion"}
CIERRA = {"sin_respuesta": "volvio", "pausa": "reanudo", "fin": "descuento"}
N_AVISOS = 12
_RE_BOBINA = re.compile(r"\bbobina (\d+)")
_RE_GRAMOS = re.compile(r"[−-]\s*([\d.]+) g")
_RE_FIN = re.compile(r"^(.*?) terminó en ")


def _nivel(e, ranuras_por_impresora):
    if e.get("nivel"):
        return e["nivel"]
    if e.get("tipo") == "poco_filamento":  # líneas de antes del 08-oct: se mira el relevo de hoy
        m = _RE_BOBINA.search(str(e.get("mensaje") or ""))
        ids = {r.get("id"): r for r in ranuras_por_impresora.get(e.get("impresora")) or []}
        if m and (ids.get(int(m.group(1))) or {}).get("relevo"):
            return "info"
    return NIVEL.get(e.get("tipo"), "info")


def _cierra(abre, cierre):
    if cierre.get("impresora") != abre.get("impresora") or cierre.get("tipo") != CIERRA[abre["tipo"]]:
        return False
    if abre["tipo"] != "fin":
        return True
    m = _RE_FIN.match(str(abre.get("mensaje") or ""))
    return bool(m) and str(cierre.get("mensaje") or "").startswith(m.group(1) + " (")


def avisos(eventos, ranuras_por_impresora, n=N_AVISOS):
    """Copias de los eventos (del más nuevo al más viejo) con `nivel` y, en los pares resueltos, `cierra` = ts del
    evento que lo resuelve. Un par cerrado baja a «info». `fin` cerrado lleva `archivo` y `gramos` del descuento."""
    salida = [{**e, "nivel": _nivel(e, ranuras_por_impresora)} for e in eventos]
    cronologico = list(reversed(salida))
    for i, e in enumerate(cronologico):
        if e.get("tipo") not in CIERRA:
            continue
        for otro in cronologico[i + 1:]:
            if otro.get("impresora") == e.get("impresora") and otro.get("tipo") == e["tipo"]:
                break
            if _cierra(e, otro):
                e["cierra"], e["nivel"] = otro.get("ts"), "info"
                if e["tipo"] == "fin":
                    e["archivo"] = _RE_FIN.match(e["mensaje"]).group(1)
                    e["gramos"] = round(sum(float(g) for g in _RE_GRAMOS.findall(str(otro.get("mensaje")))), 2)
                break
    return salida[:n]


def _hito(p):
    if p["estado"] != "printing":
        return None
    vals = [v for v in ((p.get("chip") or {}).get("t_s"), p.get("eta_s")) if v is not None]
    return min(vals) if vals else None


def _proximo(p):
    t_chip = (p.get("chip") or {}).get("t_s")
    if t_chip is not None and (p.get("eta_s") is None or t_chip <= p["eta_s"]):
        return {"que": "chip", "nombre": p["nombre"], "en_s": t_chip}
    return {"que": "termina", "nombre": p["nombre"], "en_s": p["eta_s"]}


def armar(impresoras, bobinas_ok, eventos, trabajos, ahora):
    """Ordena por urgencia (variante B: las que no piden nada, en fila corta) y arma el veredicto."""
    inf = float("inf")
    orden = sorted(impresoras, key=lambda p: (RANGO[_clave(p)], _hito(p) if _hito(p) is not None else inf))
    varias = len(orden) > 1
    salida = [{**p, "compacta": varias and _clave(p) in ("idle", "offline")} for p in orden]
    necesitan = [{"nombre": p["nombre"], "clave": _clave(p), "color": NECESITA[_clave(p)]}
                 for p in orden if _clave(p) in NECESITA]
    con_hito = [p for p in orden if _hito(p) is not None]
    proximo = _proximo(min(con_hito, key=_hito)) if con_hito else None
    sin_relevo = [(p, r) for p in orden for r in p.get("ranuras") or []
                  if r.get("nivel") == "bajo" and not r.get("relevo")]
    if not orden:
        veredicto = {"tipo": "vacio"}
    elif necesitan:
        veredicto = {"tipo": "necesita", "items": necesitan}
    elif sin_relevo:
        p, r = sin_relevo[0]
        veredicto = {"tipo": "filamento", "impresora": p["nombre"], "slot": r.get("slot"), "nombre": r.get("nombre"),
                     "color": r.get("color"), "restante": r.get("restante")}
    elif any(p.get("primera_capa") for p in orden):
        veredicto = {"tipo": "primera_capa", "nombre": next(p["nombre"] for p in orden if p.get("primera_capa"))}
    elif any(p.get("fase") == "calentando" for p in orden):
        p = next(p for p in orden if p.get("fase") == "calentando")
        veredicto = {"tipo": "calentando", "nombre": p["nombre"], "archivo": p.get("archivo") or ""}
    elif any(p["estado"] == "printing" for p in orden):
        veredicto = {"tipo": "calma"}
    else:
        ultimo = trabajos[0] if trabajos else None
        veredicto = {"tipo": "libre", "sin_responder": sum(1 for p in orden if p["estado"] == "offline"),
                     "ultimo": {k: ultimo.get(k) for k in ("impresora", "archivo", "fin", "timelapse")}
                     if ultimo else None}
    if orden:
        veredicto["proximo"] = proximo
    return {"generado": ahora, "impresoras": salida, "veredicto": veredicto, "bobinas_ok": bobinas_ok,
            "eventos": eventos, "trabajos": trabajos}


def trabajos(historiales, registro, n):
    """Últimos `n` trabajos terminados de todas las impresoras, con los gramos que se descontaron de verdad."""
    hechos = (registro or {}).get("hechos", {})
    salida = []
    for nombre, jobs in historiales.items():
        for j in jobs or []:
            if j.get("status") == "in_progress" or j.get("end_time") is None:
                continue
            partes = (hechos.get(f"{nombre}:{j.get('job_id')}") or {}).get("bobinas") or {}
            gramos = [g for k, g in partes.items() if not k.endswith("!")]
            salida.append({"impresora": nombre, "archivo": j.get("filename") or "", "estado": j.get("status"),
                           "inicio": j.get("start_time"), "fin": j.get("end_time"), "duracion": j.get("print_duration"),
                           "gramos": round(sum(gramos), 2) if gramos else None})
    salida.sort(key=lambda t: t["fin"], reverse=True)
    return salida[:n]


def recolectar(cfg, ahora, leer, historial, bobinas, pausa, estado_vigilante, eventos, registro, cfs_uso=None):
    """Arma el tablero completo. Toda fuente entra inyectada; una impresora rota no tumba a las otras."""
    lecturas, historiales = {}, {}
    for p in cfg["printers"]:
        try:
            lecturas[p["name"]] = leer(p["moonraker_url"])
        except Exception:
            log.exception("lectura de %s falló", p["name"])
            lecturas[p["name"]] = None
        historiales[p["name"]] = historial(p["moonraker_url"]) if lecturas[p["name"]] is not None else []
    lista = bobinas()
    hechos = trabajos(historiales, registro, 5)
    url_tl = cfg.get("timelapse_url", "/timelapse/")
    idx = tlmod.indice(cfg.get("timelapse_dir", "/srv/portada/timelapse"))
    for j in hechos:
        j["timelapse"] = tlmod.del_trabajo(idx, j, url_tl)
    tarjetas = []
    for p in cfg["printers"]:
        nombre, lect = p["name"], lecturas[p["name"]]
        pz = None
        if lect is not None and lect.estado in ACTIVOS and lect.archivo:
            try:
                pz = pausa(p["moonraker_url"], lect)
            except Exception:
                log.exception("pausa del chip de %s", nombre)
        t = impresora(nombre, lect, (estado_vigilante or {}).get(nombre), pz, eventos, hechos, ahora, cfg)
        t["ranuras"] = ranmod.ranuras(nombre, lista, p.get("herramientas") or {},
                                      cfg.get("filamento_bajo_g", ranmod.UMBRAL_BAJO)) if lista is not None else []
        uso = None
        if cfs_uso and lect is not None and lect.estado in ACTIVOS:
            try:
                uso = cfs_uso(p["moonraker_url"])
            except Exception:
                log.exception("ranura en uso de %s", nombre)
        for r in t["ranuras"]:
            r["en_uso"] = bool(uso) and r.get("slot") == uso
        t["camara"] = p.get("camara_url")
        t["fluidd"] = p.get("fluidd_url") or p["moonraker_url"]
        tarjetas.append(t)
    visibles = avisos([e for e in eventos if e.get("tipo") != "progreso"],
                      {t["nombre"]: t.get("ranuras") or [] for t in tarjetas})
    salida = armar(tarjetas, lista is not None, visibles, hechos, ahora)
    topico = cfg.get("ntfy_topic")
    salida["timelapse_url"] = url_tl
    salida["ntfy"] = f"{cfg.get('ntfy_server', 'https://ntfy.sh').rstrip('/')}/{topico}" if topico else None
    return salida


class Memo:
    """Reusa el último tablero unos segundos: varias pestañas abiertas no multiplican las consultas a Moonraker."""

    def __init__(self, f, segundos, reloj=None):
        self.f, self.segundos, self.reloj = f, segundos, reloj or time.monotonic
        self._lock = threading.Lock()
        self._valor, self._cuando = None, None

    def __call__(self):
        with self._lock:
            ahora = self.reloj()
            if self._cuando is None or ahora - self._cuando >= self.segundos:
                self._valor = self.f()
                self._cuando = ahora
            return self._valor
