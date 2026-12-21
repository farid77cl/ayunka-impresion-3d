"""Lecturas de solo lectura: Moonraker (GET) y Spoolman. Nunca lanzan: devuelven None o []."""
import logging
import urllib.parse
import time

from . import hechos
from .deteccion import Lectura
from .red import NoExiste, RedError, get_json, get_texto, urlopen_get

log = logging.getLogger(__name__)

OBJETOS = "print_stats&virtual_sdcard&output_pin%20fan2&extruder&heater_bed&idle_timeout"


def url_consulta(base):
    return f"{base}/printer/objects/query?{OBJETOS}"


def leer_impresora(base, timeout):
    try:
        return Lectura.desde_moonraker(get_json(url_consulta(base), timeout))
    except (RedError, ValueError) as e:
        log.warning("sin lectura de %s: %s", base, e)
        return None


def historial(base, n, timeout):
    try:
        trabajos = get_json(f"{base}/server/history/list?limit={n}&order=desc", timeout)["result"]["jobs"]
        return list(trabajos)[:n]
    except (RedError, KeyError, TypeError) as e:
        log.warning("sin historial de %s: %s", base, e)
        return []


def bobinas(spoolman_url, timeout):
    try:
        datos = get_json(spoolman_url.rstrip("/") + "/spool", timeout)
        return datos if isinstance(datos, list) else None
    except RedError as e:
        log.warning("sin datos de Spoolman: %s", e)
        return None


def hoja_actual(cfg):
    t = cfg.get("http_timeout", 8)
    impresoras = []
    for p in cfg["printers"]:
        lect = leer_impresora(p["moonraker_url"], t)
        trabajos = historial(p["moonraker_url"], 3, t) if lect else []
        impresoras.append({"nombre": p["name"], "lectura": lect, "trabajos": trabajos})
    return hechos.hoja(impresoras, bobinas(cfg["spoolman_url"], t), time.time())


TROZO = 204800
LINEA_GRAMOS = "filament used [g]"


def leer_gcode(base, nombre, timeout):
    """Cola del G-code (ahí lo deja el laminador) y, si no está, la cabecera.

    Devuelve el texto leído, None si el archivo ya no existe, o lanza RedError para reintentar.
    """
    url = f"{base}/server/files/gcodes/{urllib.parse.quote(nombre, safe='/')}"
    try:
        cola = get_texto(url, timeout * 3, {"Range": f"bytes=-{TROZO}"}, TROZO)
        if LINEA_GRAMOS in cola:
            return cola
        return get_texto(url, timeout * 3, {"Range": f"bytes=0-{TROZO - 1}"}, TROZO) + cola
    except NoExiste:
        return None


def trozos_gcode(base, nombre, timeout, tasa=2_000_000, trozo=65536):
    """El G-code entero por trozos de bytes, sin pasar de `tasa` bytes/s (la impresora puede estar imprimiendo).

    Es un generador: si se corta antes del final hay que llamar a .close() para soltar la conexión.
    """
    url = f"{base}/server/files/gcodes/{urllib.parse.quote(nombre, safe='/')}"
    inicio = time.monotonic()
    leidos = 0
    with urlopen_get(url, timeout) as r:
        while True:
            datos = r.read(trozo)
            if not datos:
                return
            leidos += len(datos)
            espera = leidos / tasa - (time.monotonic() - inicio)
            if espera > 0:
                time.sleep(espera)
            yield datos
