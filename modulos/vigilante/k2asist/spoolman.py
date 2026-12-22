"""Escritura en Spoolman: descontar gramos, cambiar de ubicación y dar de alta marcas, filamentos y bobinas."""
from .red import patch_json, post_json, put_json


def usar(spoolman_url, spool_id, gramos, timeout):
    return put_json(f"{spoolman_url.rstrip('/')}/spool/{int(spool_id)}/use", {"use_weight": gramos}, timeout)


def ubicar(spoolman_url, spool_id, location, timeout):
    return patch_json(f"{spoolman_url.rstrip('/')}/spool/{int(spool_id)}", {"location": location}, timeout)


def crear(spoolman_url, recurso, datos, timeout):
    """POST a /vendor, /filament o /spool; devuelve lo creado."""
    return post_json(f"{spoolman_url.rstrip('/')}/{recurso}", datos, timeout)
