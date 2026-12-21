"""Dónde está la pausa del chip dentro de un G-code, y cuánto falta para llegar a ella.

`virtual_sdcard.progress` es posición en el archivo, así que la pausa se ubica por byte: frac = byte / tamaño.
"""
import re

_TOTAL = re.compile(rb"^;\s*total layer number:\s*(\d+)")
_PAUSA = re.compile(rb"^(PAUSE|M600)(\s|$)")


def buscar_pausa(trozos):
    """Primera línea de pausa (sin comentar) en un G-code leído por trozos de bytes.

    Devuelve {"byte": inicio de la línea, "capa": capas empezadas antes, "capas": total} o None.
    Si la cabecera trae el total de capas, deja de leer apenas encuentra la pausa.
    """
    offset = 0
    resto = b""
    capa = 0
    total = None
    hallada = None
    for trozo in trozos:
        datos = resto + trozo
        lineas = datos.split(b"\n")
        resto = lineas.pop()
        for linea in lineas:
            limpia = linea.strip()
            if limpia.startswith(b";"):
                if limpia.startswith(b";LAYER_CHANGE"):
                    capa += 1
                elif total is None:
                    m = _TOTAL.match(limpia)
                    if m:
                        total = int(m.group(1))
            elif hallada is None and _PAUSA.match(limpia):
                hallada = {"byte": offset, "capa": capa}
                if total is not None:
                    return {**hallada, "capas": total}
            offset += len(linea) + 1
    if resto.strip().startswith(b";LAYER_CHANGE"):
        capa += 1
    if hallada is None:
        return None
    return {**hallada, "capas": total if total is not None else capa}


def tiempo_al_chip(progreso, duracion, frac):
    """Segundos hasta la pausa, al ritmo de lo impreso. None si no hay chip, ya pasó o es muy pronto."""
    if frac is None or progreso < 0.01 or progreso >= frac:
        return None
    return duracion * (frac - progreso) / progreso
