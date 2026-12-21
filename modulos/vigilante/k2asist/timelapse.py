"""Timelapses que deja k2-timelapse (mods/camara/timelapse.py), cruzados con el historial de trabajos.

Carpetas: <timelapse_dir>/<AAAA-MM-DD_HHMM>_<archivo saneado>/NNNNN.jpg y, al terminar, <carpeta>.mp4 a 30 fps con
una foto por cuadro. La hora de la carpeta es la hora local de la Pi cuando el trabajo empezó a imprimir.
"""
import os
import re
import time

_CARPETA = re.compile(r"^(\d{4}-\d{2}-\d{2}_\d{4})_(.+)$")
FPS = 30
ANTES = 600      # s: la carpeta puede nacer un poco antes del start_time que guarda Moonraker
SIN_INICIO = 1800  # s de holgura cuando el trabajo no trae start_time


def saneado(archivo):
    """La misma regla que `nombre()` de timelapse.py."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(str(archivo or ""))[0])[:60]


def indice(carpeta):
    """Las carpetas de timelapse que hay: [{carpeta, ts, base, n_fotos, ultima, video}]. Sin carpeta: []."""
    try:
        entradas = list(os.scandir(carpeta))
    except OSError:
        return []
    videos = {e.name for e in entradas if e.is_file() and e.name.endswith(".mp4")}
    salida = []
    for e in entradas:
        m = _CARPETA.match(e.name)
        if not m or not e.is_dir():
            continue
        try:
            ts = time.mktime(time.strptime(m.group(1), "%Y-%m-%d_%H%M"))
            fotos = sorted(f.name for f in os.scandir(e.path) if f.name.endswith(".jpg"))
        except (OSError, ValueError):
            continue
        salida.append({"carpeta": e.name, "ts": ts, "base": m.group(2), "n_fotos": len(fotos),
                       "ultima": fotos[-1] if fotos else None, "video": e.name + ".mp4" in videos})
    return salida


def del_trabajo(indice_, trabajo, url_base):
    """El timelapse de un trabajo del historial, o None. Si hay varias carpetas (un reinicio), la de más fotos."""
    base = saneado(trabajo.get("archivo"))
    fin = trabajo.get("fin")
    inicio = trabajo.get("inicio")
    if inicio is None and fin is not None:
        inicio = fin - (trabajo.get("duracion") or 0) - SIN_INICIO + ANTES
    candidatas = [c for c in indice_ if c["base"] == base and c["n_fotos"] > 0
                  and (inicio is None or c["ts"] >= inicio - ANTES) and (fin is None or c["ts"] <= fin)]
    if not candidatas:
        return None
    c = max(candidatas, key=lambda c: c["n_fotos"])
    url = url_base.rstrip("/") + "/" + c["carpeta"]
    return {"video": url + ".mp4" if c["video"] else None, "fotos": url + "/",
            "portada": f"{url}/{c['ultima']}", "n_fotos": c["n_fotos"],
            "dur_video_s": round(c["n_fotos"] / FPS, 1) if c["video"] else None}
