"""Formatos en español para avisos y hoja de hechos."""
import time


def duracion(segundos):
    minutos_totales = int(segundos) // 60
    if minutos_totales < 1:
        return "menos de 1 min"
    horas, minutos = divmod(minutos_totales, 60)
    if horas and minutos:
        return f"{horas} h {minutos} min"
    if horas:
        return f"{horas} h"
    return f"{minutos} min"


def hora(ts):
    return time.strftime("%H:%M", time.localtime(ts))
