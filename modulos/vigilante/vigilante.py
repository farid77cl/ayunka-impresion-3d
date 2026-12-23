"""Vigilante de impresoras: sondea Moonraker (solo GET), avisa por ntfy y descuenta filamento en Spoolman. Sin LLM.

Uso: python vigilante.py [--config printers.json] [--prueba | --simular-descuento | --una-vuelta]

Sin --config busca /etc/ayunka/vigilante/printers.json y, si no está, /etc/k2-asistente/printers.json.
"""
import argparse
import logging
import os
import sys
import time

from k2asist import cfs, config, descuento, sincro, estado as almacen, eventos, fuentes, ntfy, spoolman
from k2asist.deteccion import Evento, evaluar

log = logging.getLogger("vigilante")


def ciclo(cfg, estado, ahora, leer, enviar, descontar=None, cambio_rollo=None):
    """Una vuelta por todas las impresoras. Nada de lo que pase con una tumba a las otras."""
    nuevo = {}
    for p in cfg["printers"]:
        nombre = p["name"]
        try:
            lect = leer(p["moonraker_url"])
        except Exception:
            log.exception("lectura de %s falló de forma inesperada", nombre)
            lect = None
        try:
            nuevo[nombre], eventos = evaluar(nombre, estado.get(nombre), lect, ahora, cfg)
        except Exception:
            log.exception("estado de %s ilegible; parte de cero", nombre)
            nuevo[nombre], eventos = evaluar(nombre, None, lect, ahora, cfg)
        for ev in eventos:
            try:
                enviar(ev)
            except Exception:
                log.exception("envío de aviso falló: %s", ev.titulo)
        if descontar and lect is not None:
            try:
                descontar(p)
            except Exception:
                log.exception("descuento de filamento de %s falló; reintento la vuelta siguiente", nombre)
        if cambio_rollo and lect is not None:
            try:
                cambio_rollo(p)
            except Exception:
                log.exception("cambio de rollo de %s falló; reintento la vuelta siguiente", nombre)
    return nuevo


def enviar_y_anotar(enviar, ruta, reloj=time.time):
    """Envía el aviso y lo deja en eventos.jsonl para el tablero. Un disco con problemas no frena el aviso."""
    def envio(ev):
        try:
            eventos.anotar(ruta, ev, reloj())
        except (OSError, ValueError) as e:
            log.error("no pude anotar el evento %r: %s", ev.titulo, e)
        enviar(ev)
    return envio


def ruta_eventos(cfg):
    return os.path.join(os.path.dirname(cfg["state_file"]), "eventos.jsonl")


def ruta_registro(cfg):
    return os.path.join(os.path.dirname(cfg["state_file"]), "descontados.json")


def descontador(cfg_fn, registro, guardar, enviar, simular=False):
    """Arma la función que descuenta los trabajos nuevos de una impresora."""
    def descontar(p):
        cfg = cfg_fn()
        t = cfg["http_timeout"]
        trabajos = fuentes.historial(p["moonraker_url"], 5, t)
        informe = descuento.procesar(
            p["name"], p, registro, trabajos,
            lambda nombre: fuentes.leer_gcode(p["moonraker_url"], nombre, t),
            lambda spool, g: spoolman.usar(cfg["spoolman_url"], spool, g, t * 2),
            enviar, simular=simular, bobinas=lambda: fuentes.bobinas(cfg["spoolman_url"], t),
            umbral=cfg.get("filamento_bajo_g", descuento.UMBRAL_BAJO))
        if not simular:
            guardar(registro)
        return informe
    return descontar


def ruta_rollos(cfg):
    return os.path.join(os.path.dirname(cfg["state_file"]), "rollos.json")


def vigia_de_rollos(cfg_fn, enviar, memoria=None, guardar=None):
    """Arma la función que deja Spoolman igual a lo que la CFS dice de cada ranura (sincro.py).

    `guardar(memoria)` se llama solo cuando cambian las ranuras atendidas (no se escribe la SD cada vuelta).
    """
    memoria = {} if memoria is None else memoria

    def revisar(p):
        cfg = cfg_fn()
        t = cfg["http_timeout"]
        antes = dict((memoria.get(p["name"]) or {}).get("atendidos") or {})
        sincro.sincronizar(p["name"], cfs.leer(p["moonraker_url"], t), fuentes.bobinas(cfg["spoolman_url"], t),
                           memoria, lambda spool, loc: spoolman.ubicar(cfg["spoolman_url"], spool, loc, t), enviar,
                           api=config.direccion_pi(cfg))
        if guardar and ((memoria.get(p["name"]) or {}).get("atendidos") or {}) != antes:
            guardar(memoria)
    return revisar


def simular_descuento(cfg):
    """Toma el último trabajo terminado de cada impresora y dice qué descontaría. No escribe nada."""
    t = cfg["http_timeout"]
    for p in cfg["printers"]:
        trabajos = [j for j in fuentes.historial(p["moonraker_url"], 20, t) if j.get("status") == "completed"][:1]
        if not trabajos:
            print(f"{p['name']}: sin trabajos terminados en el historial")
            continue
        informe = descuento.procesar(p["name"], p, {}, trabajos,
                                     lambda n: fuentes.leer_gcode(p["moonraker_url"], n, t),
                                     None, None, simular=True)
        bobinas = {b["id"]: b for b in (fuentes.bobinas(cfg["spoolman_url"], t) or [])}
        for item in informe:
            print(f"{p['name']} · trabajo {item['job_id']} · {item['archivo']} ({item['estado']}, factor {item['factor']})")
            for herramienta, spool, g in item["descontaria"]:
                b = bobinas.get(spool, {})
                nombre = (b.get("filament") or {}).get("name", "¿bobina inexistente?")
                resto = b.get("remaining_weight")
                queda = f", quedaría {round(resto - g, 1)} g" if resto is not None else ""
                print(f"  {herramienta} -> bobina {spool} {nombre}: descontaría {g} g (hoy {resto} g{queda})")
            for herramienta, g in item["sin_bobina"]:
                print(f"  {herramienta}: {g} g SIN bobina asignada")
        if not informe:
            print(f"{p['name']}: no pude calcular el descuento (sin mapeo, archivo borrado o G-code sin gramos)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=None)
    ap.add_argument("--prueba", action="store_true", help="manda un aviso de prueba y sale")
    ap.add_argument("--simular-descuento", action="store_true",
                    help="dice qué descontaría del último trabajo terminado, sin escribir nada")
    ap.add_argument("--una-vuelta", action="store_true", help="hace una sola vuelta de vigilancia y sale")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", stream=sys.stdout)

    recargable = config.Recargable(config.buscar_ruta(args.config))
    cfg = recargable.actual()
    if args.prueba:
        nombres = ", ".join(p["name"] for p in cfg["printers"])
        ok = ntfy.enviar(cfg, Evento("prueba", "prueba", "Prueba del vigilante",
                                     f"El vigilante del taller Ayünka está despierto. Vigila: {nombres}.",
                                     3, ("white_check_mark",)))
        return 0 if ok else 1
    if args.simular_descuento:
        return simular_descuento(cfg)

    log.info("vigilando %d impresora(s) cada %d s", len(cfg["printers"]), cfg["poll_seconds"])
    if not cfg.get("ntfy_topic"):
        log.warning("avisos apagados: falta ntfy_topic")
    estado = almacen.cargar(cfg["state_file"])
    registro = almacen.cargar(ruta_registro(cfg))
    enviar = enviar_y_anotar(lambda ev: ntfy.enviar(recargable.actual(), ev), ruta_eventos(cfg))
    descontar = descontador(recargable.actual, registro,
                            lambda r: almacen.guardar(ruta_registro(cfg), r), enviar)
    cambio_rollo = vigia_de_rollos(recargable.actual, enviar, almacen.cargar(ruta_rollos(cfg)),
                                   lambda m: almacen.guardar(ruta_rollos(cfg), m))
    while True:
        inicio = time.time()
        try:
            cfg = recargable.actual()
            estado = ciclo(cfg, estado, inicio, lambda url: fuentes.leer_impresora(url, cfg["http_timeout"]),
                           enviar, descontar, cambio_rollo)
            almacen.guardar(cfg["state_file"], estado)
        except Exception:
            log.exception("vuelta del vigilante falló; sigo")
        if args.una_vuelta:
            return 0
        time.sleep(max(1.0, cfg["poll_seconds"] - (time.time() - inicio)))


if __name__ == "__main__":
    sys.exit(main())
