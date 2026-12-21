"""Escritura en Spoolman: descontar gramos de una bobina y cambiarla de ubicación."""
from .red import patch_json, put_json


def usar(spoolman_url, spool_id, gramos, timeout):
    return put_json(f"{spoolman_url.rstrip('/')}/spool/{int(spool_id)}/use", {"use_weight": gramos}, timeout)


def ubicar(spoolman_url, spool_id, location, timeout):
    return patch_json(f"{spoolman_url.rstrip('/')}/spool/{int(spool_id)}", {"location": location}, timeout)
