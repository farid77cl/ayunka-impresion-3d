"""Carga printers.json y completa los valores por defecto."""
import json
import logging
import os
import socket

log = logging.getLogger(__name__)

# Dónde se busca printers.json, en este orden: la ruta de ahora y la de las instalaciones anteriores.
RUTAS = ("/etc/ayunka/vigilante/printers.json", "/etc/k2-asistente/printers.json")
# Configuración de avisos compartida (módulo avisos). Solo se lee si el servicio no la recibió por el entorno.
RUTA_AVISOS = "/etc/ayunka/avisos/avisos.env"
VARIABLES_NTFY = {"ntfy_server": "NTFY_SERVIDOR", "ntfy_topic": "NTFY_TOPICO"}

DEFAULTS = {
    "ntfy_server": "https://ntfy.sh",
    "poll_seconds": 25,
    "progress_minutes": 30,
    "unreachable_seconds": 180,
    "http_timeout": 8,
    "ollama_url": "http://localhost:11434",
    "ollama_model": "gemma3:1b",
    "spoolman_url": "http://localhost:7912/api/v1",
    "port": 8090,
    "api_botones": None,  # la dirección de la Pi para los avisos; sin ella se adivina (direccion_pi)
    "state_file": "/var/lib/k2-vigilante/estado.json",
    "filamento_bajo_g": 60,
    "timelapse_dir": "/srv/portada/timelapse",
    "timelapse_url": "/timelapse/",
    "go2rtc_url": "http://localhost:1984",
}


def buscar_ruta(explicita=None, rutas=None):
    """La ruta de printers.json: la que se pidió, o la primera de RUTAS que exista."""
    if explicita:
        return explicita
    rutas = RUTAS if rutas is None else rutas
    for r in rutas:
        if os.path.isfile(r):
            return r
    raise FileNotFoundError("no encuentro printers.json; busqué en: " + ", ".join(rutas))


def leer_env(ruta):
    """Lee un archivo CLAVE=valor. Si no existe o no se puede leer (es de root, modo 600), devuelve {}."""
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        return {}
    datos = {}
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        datos[clave.strip()] = valor.strip().strip("\"'")
    return datos


def _completar_ntfy(cfg, datos, env, ruta_avisos):
    """Servidor y tópico de ntfy: printers.json, si no el entorno, si no avisos.env; sin tópico, avisos apagados."""
    archivo = None
    for clave, variable in VARIABLES_NTFY.items():
        valor = datos.get(clave) or env.get(variable)
        if not valor:
            if archivo is None:
                archivo = leer_env(ruta_avisos)
            valor = archivo.get(variable)
        if valor:
            cfg[clave] = valor


def _ip_lan():
    """La IP de esta Pi en la red local (la de la salida por defecto), o None. No manda ningún paquete."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 1))  # red de documentación: solo elige la salida
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith("127.") else ip


def direccion_pi(cfg, ip=_ip_lan, nombre=socket.gethostname):
    """«http://<la Pi>»: adonde apuntan los botones y enlaces de los avisos (la portada, puerto 80).

    Manda `api_botones` si alguien lo puso; la dirección de ejemplo (192.0.2.x, red de documentación) cuenta como
    no puesta. Si no, la IP de la red local, y si tampoco, «<nombre del equipo>.local».
    """
    puesta = str(cfg.get("api_botones") or "").strip().rstrip("/")
    if puesta and "//192.0.2." not in puesta:
        return puesta
    propia = ip()
    return f"http://{propia}" if propia else f"http://{nombre()}.local"


def cargar_config(ruta, env=None, ruta_avisos=None):
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    cfg = dict(DEFAULTS)
    cfg.update(datos)
    _completar_ntfy(cfg, datos, os.environ if env is None else env, ruta_avisos or RUTA_AVISOS)
    impresoras = cfg.get("printers") or []
    if not impresoras:
        raise ValueError("printers.json no trae ninguna impresora")
    vistos = set()
    normalizadas = []
    for p in impresoras:
        nombre = p.get("name")
        url = p.get("moonraker_url")
        if not nombre or not url:
            raise ValueError(f"impresora incompleta (falta name o moonraker_url): {p}")
        if nombre in vistos:
            raise ValueError(f"nombre de impresora repetido: {nombre}")
        vistos.add(nombre)
        normalizadas.append({**p, "moonraker_url": url.rstrip("/")})
    cfg["printers"] = normalizadas
    return cfg


class Recargable:
    """Relee printers.json cuando cambia su mtime; si la versión nueva está rota, sigue con la anterior."""

    def __init__(self, ruta):
        self.ruta = ruta
        self._mtime = os.stat(ruta).st_mtime
        self._cfg = cargar_config(ruta)

    def actual(self):
        try:
            mtime = os.stat(self.ruta).st_mtime
            if mtime != self._mtime:
                self._mtime = mtime
                self._cfg = cargar_config(self.ruta)
                log.info("config recargada desde %s", self.ruta)
        except (OSError, ValueError) as e:
            log.error("config nueva ilegible (%s); sigo con la anterior", e)
        return self._cfg
