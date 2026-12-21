"""Lecturas de prueba armadas a partir de la respuesta real de la K2 (07-oct-2026)."""
import copy
import json
import os

FIX = os.path.join(os.path.dirname(__file__), "fixtures")

CFG = {"progress_minutes": 30, "unreachable_seconds": 180}


def fixture(nombre):
    with open(os.path.join(FIX, nombre), encoding="utf-8") as f:
        return json.load(f)


def json_k2(estado="printing", progreso=0.42, duracion=3000.0, fan2=0.0,
            archivo="Piezas Ejemplo_PLA_40m3s.gcode", mensaje=""):
    datos = copy.deepcopy(fixture("k2_complete.json"))
    st = datos["result"]["status"]
    st["print_stats"].update(state=estado, filename=archivo, print_duration=duracion, message=mensaje)
    st["virtual_sdcard"]["progress"] = progreso
    st["output_pin fan2"]["value"] = fan2
    return datos


def lectura(**kw):
    from k2asist.deteccion import Lectura
    return Lectura.desde_moonraker(json_k2(**kw))
