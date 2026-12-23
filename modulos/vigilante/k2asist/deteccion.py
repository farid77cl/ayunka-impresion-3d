"""Lógica pura del vigilante: lecturas, transiciones y ETA. Sin red y sin reloj propio.

`evaluar` recibe el estado guardado de una impresora y su lectura nueva (o None si no respondió)
y devuelve el estado nuevo más la lista de avisos. Todo lo que decide va aquí para poder probarlo
con estados grabados de la K2.
"""
from dataclasses import dataclass

from . import formato
from .config import direccion_pi

PROGRESO_MINIMO = 0.01
ACTIVOS = ("printing", "paused")


def eta_segundos(progreso, duracion_impresion):
    """Tiempo restante por ritmo: lo que tardó el avance hecho, escalado a lo que falta."""
    if progreso >= 1:
        return 0
    if progreso < PROGRESO_MINIMO:
        return None
    return duracion_impresion * (1 - progreso) / progreso


@dataclass
class Lectura:
    estado: str
    archivo: str
    progreso: float
    duracion: float
    fan2: float
    extrusor: float
    extrusor_obj: float
    cama: float
    cama_obj: float
    mensaje: str = ""
    capa: int = None
    capas: int = None
    tamano: int = 0
    modificado: float = None
    ocupada: bool = False

    @classmethod
    def desde_moonraker(cls, datos):
        """Arma la lectura desde /printer/objects/query. Respuesta rara -> ValueError."""
        try:
            st = datos["result"]["status"]
            ps = st["print_stats"]
            ext = st.get("extruder", {})
            cama = st.get("heater_bed", {})
            vs = st.get("virtual_sdcard", {})
            info = ps.get("info") or {}
            capa, capas = vs.get("layer"), vs.get("layer_count")
            if not capas:
                capa, capas = info.get("current_layer"), info.get("total_layer")
            meta = (vs.get("cur_print_data") or {}).get("metadata") or {}
            return cls(
                estado=str(ps["state"]),
                archivo=str(ps.get("filename") or ""),
                progreso=float(st.get("virtual_sdcard", {}).get("progress") or 0.0),
                duracion=float(ps.get("print_duration") or 0.0),
                fan2=float(st.get("output_pin fan2", {}).get("value") or 0.0),
                extrusor=float(ext.get("temperature") or 0.0),
                extrusor_obj=float(ext.get("target") or 0.0),
                cama=float(cama.get("temperature") or 0.0),
                cama_obj=float(cama.get("target") or 0.0),
                mensaje=str(ps.get("message") or ""),
                capa=int(capa or 0) if capas else None,
                capas=int(capas) if capas else None,
                tamano=int(vs.get("file_size") or 0),
                modificado=meta.get("modified"),
                ocupada=(st.get("idle_timeout") or {}).get("state") == "Printing",
            )
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            raise ValueError(f"respuesta de Moonraker inesperada: {e!r}") from e


@dataclass
class Evento:
    impresora: str
    tipo: str
    titulo: str
    mensaje: str
    prioridad: int = 3
    tags: tuple = ()
    nivel: str = None  # "urgente" | "atencion" | "info"; None = lo deduce el tablero por el tipo
    foto: str = None   # URL de una foto para adjuntar en ntfy
    acciones: tuple = ()  # ((etiqueta, url[, "view"]), ...): botones de ntfy: POST a la Pi o abrir una página


def _pct(p):
    return f"{round(p * 100)} %"


def texto_eta(lectura, ahora):
    restante = eta_segundos(lectura.progreso, lectura.duracion)
    if restante is None:
        return "ETA calculando"
    return f"faltan {formato.duracion(restante)} (~{formato.hora(ahora + restante)})"


def _transicion(nombre, antes, l):
    ahora_es = l.estado
    archivo = l.archivo or "(sin nombre)"
    if ahora_es == antes:
        return None
    if ahora_es == "printing" and antes == "paused":
        return Evento(nombre, "reanudo", f"{nombre}: reanudó",
                      f"{archivo} sigue imprimiendo ({_pct(l.progreso)}).", 3, ("arrow_forward",))
    if ahora_es == "printing":
        return Evento(nombre, "inicio", f"{nombre}: empezó a imprimir", f"Archivo: {archivo}", 3, ("printer",))
    if antes not in ACTIVOS:
        return None
    if ahora_es == "paused":
        extra = f" Mensaje: {l.mensaje}" if l.mensaje else ""
        return Evento(nombre, "pausa", f"{nombre}: impresión en PAUSA",
                      f"{archivo} quedó en pausa al {_pct(l.progreso)}. Si es la pausa del chip NFC, "
                      f"pon el chip y reanuda.{extra}", 5, ("warning", "pause_button"))
    if ahora_es == "complete":
        return Evento(nombre, "fin", f"{nombre}: impresión terminada",
                      f"{archivo} terminó en {formato.duracion(l.duracion)}.", 4, ("white_check_mark",))
    if ahora_es == "error":
        return Evento(nombre, "error", f"{nombre}: ERROR en la impresión",
                      f"{archivo} se detuvo con error al {_pct(l.progreso)}. "
                      f"Mensaje: {l.mensaje or '(sin mensaje)'}", 5, ("rotating_light",))
    if ahora_es == "cancelled":
        return Evento(nombre, "cancelada", f"{nombre}: impresión cancelada",
                      f"{archivo} se canceló al {_pct(l.progreso)}.", 4, ("x",))
    return None


def estado_inicial(ahora):
    return {"state": None, "filename": "", "last_ok": ahora, "unreachable_sent": False,
            "fan_sent": False, "last_progress": ahora, "capa1_sent": False}


MARGEN_CONSIGNA = 5  # °C


def foto_camara(cfg, nombre):
    """URL de la foto de go2rtc para adjuntar en ntfy, desde el `camara_url` de la impresora (o None)."""
    imp = next((p for p in cfg.get("printers") or [] if p.get("name") == nombre), {})
    cam = str(imp.get("camara_url") or "")
    if cam.startswith(("http://", "https://")):
        return cam
    if cam.startswith("/camara/"):
        return cfg.get("go2rtc_url", "http://localhost:1984").rstrip("/") + "/api/" + cam[len("/camara/"):]
    return None


def evaluar(nombre, previo, lectura, ahora, cfg):
    """Devuelve (estado_nuevo, eventos). `previo` vacío/None = primera vez (línea base)."""
    estado = {**estado_inicial(ahora), **previo} if previo else estado_inicial(ahora)
    eventos = []

    if lectura is None:
        if not estado["unreachable_sent"] and ahora - estado["last_ok"] > cfg["unreachable_seconds"]:
            eventos.append(Evento(nombre, "sin_respuesta", f"{nombre}: no responde",
                                  f"Hace más de {formato.duracion(cfg['unreachable_seconds'])} que no contesta "
                                  f"(último contacto {formato.hora(estado['last_ok'])}).", 4, ("warning",),
                                  nivel="urgente" if estado["state"] in ACTIVOS else "atencion"))
            estado["unreachable_sent"] = True
        return estado, eventos

    if estado["unreachable_sent"]:
        eventos.append(Evento(nombre, "volvio", f"{nombre}: volvió a responder",
                              f"Estado actual: {lectura.estado}.", 3, ("electric_plug",)))
        estado["unreachable_sent"] = False
    estado["last_ok"] = ahora

    antes = estado["state"]
    if antes is None:
        estado["last_progress"] = ahora
    else:
        ev = _transicion(nombre, antes, lectura)
        if ev:
            eventos.append(ev)
            if ev.tipo == "inicio":
                estado["last_progress"] = ahora
                estado["fan_sent"] = False
                estado["capa1_sent"] = False

    if lectura.fan2 <= 0:
        estado["fan_sent"] = False
    elif lectura.estado == "printing" and not estado["fan_sent"]:
        eventos.append(Evento(nombre, "ventilador", f"{nombre}: ventilador lateral ENCENDIDO",
                              f"fan2 (ventilador auxiliar) está al {_pct(lectura.fan2)} mientras imprime "
                              f"{lectura.archivo}. En nuestras placas debe estar en 0.", 5, ("warning", "cyclone")))
        estado["fan_sent"] = True

    if (lectura.estado == "printing" and lectura.capa == 1 and not estado["capa1_sent"]
            and lectura.extrusor_obj > 0 and abs(lectura.extrusor - lectura.extrusor_obj) <= MARGEN_CONSIGNA):
        eventos.append(Evento(nombre, "primera_capa", f"Primera capa en {nombre}: mírala",
                              f"{lectura.archivo} empezó la primera capa. Mira la cámara en {direccion_pi(cfg)}/.", 4,
                              ("eyes",), nivel="info", foto=foto_camara(cfg, nombre)))
        estado["capa1_sent"] = True

    if (lectura.estado == "printing" and antes == "printing"
            and ahora - estado["last_progress"] >= cfg["progress_minutes"] * 60):
        eventos.append(Evento(nombre, "progreso",
                              f"{nombre}: {_pct(lectura.progreso)} · {texto_eta(lectura, ahora)}",
                              f"{lectura.archivo}: {_pct(lectura.progreso)} en "
                              f"{formato.duracion(lectura.duracion)} de impresión.", 2, ("hourglass_flowing_sand",)))
        estado["last_progress"] = ahora

    estado["state"] = lectura.estado
    estado["filename"] = lectura.archivo
    return estado, eventos
