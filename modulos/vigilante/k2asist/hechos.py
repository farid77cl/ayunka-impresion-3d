"""Hoja de hechos: lo poco y ya digerido que Gemma necesita para contestar."""
import time

from . import formato
from .deteccion import ACTIVOS, eta_segundos

ESTADOS = {
    "standby": "en espera",
    "printing": "imprimiendo",
    "paused": "en pausa",
    "complete": "terminó su última impresión",
    "cancelled": "última impresión cancelada",
    "error": "con error",
}
TRABAJOS = {
    "completed": "terminado",
    "cancelled": "cancelado",
    "error": "con error",
    "klippy_shutdown": "cortado por apagado de Klipper",
    "klippy_disconnect": "cortado por desconexión de Klipper",
    "interrupted": "interrumpido",
    "in_progress": "en curso",
}
POCO = 200  # gramos


def _temp(actual, objetivo):
    return f"{actual:.1f} °C (objetivo {objetivo:.0f} °C)"


def _impresora(p, ahora):
    nombre, l = p["nombre"], p["lectura"]
    if l is None:
        return [f"{nombre}: no responde"]
    lineas = [f"{nombre}: {ESTADOS.get(l.estado, l.estado)}"]
    if l.archivo:
        lineas.append(f"- Archivo: {l.archivo}")
    if l.estado in ACTIVOS:
        avance = f"- Avance: {round(l.progreso * 100)} %, lleva {formato.duracion(l.duracion)}"
        restante = eta_segundos(l.progreso, l.duracion)
        if restante is None:
            avance += ", tiempo restante aún sin calcular"
        else:
            avance += f", faltan {formato.duracion(restante)} (termina ~{formato.hora(ahora + restante)})"
        lineas.append(avance)
    lineas.append(f"- Boquilla {_temp(l.extrusor, l.extrusor_obj)}; cama {_temp(l.cama, l.cama_obj)}")
    lineas.append("- Ventilador lateral fan2: " +
                  (f"ENCENDIDO al {round(l.fan2 * 100)} %" if l.fan2 > 0 else "apagado"))
    if l.mensaje:
        lineas.append(f"- Mensaje de la impresora: {l.mensaje}")
    trabajos = []
    for i, t in enumerate(p.get("trabajos") or [], 1):
        fin = t.get("end_time") or t.get("start_time")
        cuando = time.strftime("%d-%m %H:%M", time.localtime(fin)) if fin else "?"
        trabajos.append(f"{i}) {t.get('filename', '?')}: {TRABAJOS.get(t.get('status'), t.get('status'))}, "
                        f"{formato.duracion(t.get('print_duration') or 0)}, {cuando}")
    if trabajos:
        lineas.append("- Últimos trabajos: " + "; ".join(trabajos))
    return lineas


def _bobinas(bobinas):
    if bobinas is None:
        return ["Bobinas: (sin datos de Spoolman)"]
    en_k2, otras = [], []
    for b in bobinas:
        if b.get("archived"):
            continue
        nombre = (b.get("filament") or {}).get("name") or f"bobina {b.get('id')}"
        gramos = b.get("remaining_weight")
        texto = f"{nombre} {round(gramos)} g" if gramos is not None else f"{nombre} (peso desconocido)"
        if gramos is not None and gramos < POCO:
            texto += " (queda poco)"
        (en_k2 if "K2" in (b.get("location") or "") else otras).append(texto)
    lineas = ["Bobinas (Spoolman, gramos restantes):"]
    lineas.append("- En la K2: " + (", ".join(en_k2) or "ninguna"))
    lineas.append("- En estante: " + (", ".join(otras) or "ninguna"))
    return lineas


def hoja(impresoras, bobinas, ahora):
    lineas = [f"Hora actual: {formato.hora(ahora)}"]
    for p in impresoras:
        lineas += _impresora(p, ahora)
    lineas += _bobinas(bobinas)
    return "\n".join(lineas)
