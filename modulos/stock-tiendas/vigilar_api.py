#!/usr/bin/env python3
"""Servicio pequeño que agrega y quita reglas «Vigilar» desde la página /tiendas/.

Solo biblioteca estándar. Va detrás del nginx de la portada: /tiendas/api/vigilar.
  GET  -> la lista completa {"vigilar": [...]}
  POST -> {"accion": "agregar", "marca": ..., "tipo": ..., "color": ...}
          {"accion": "quitar", "nombre": ...}
El dueño de la lista es un solo archivo JSON; se escribe completo o no se escribe, y si el
archivo existe pero está roto no se pisa.
"""
import argparse
import json
import logging
import os
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stock_tiendas as st  # noqa: E402

log = logging.getLogger("vigilar_api")

RUTA_API = "/tiendas/api/vigilar"
RUTA_POR_DEFECTO = "/etc/ayunka/stock-tiendas/vigilar.json"
PUERTO_POR_DEFECTO = 8093
MAX_CUERPO = 4096
MAX_TEXTO = 80
MAX_NOMBRE = 260  # el nombre de una regla es «marca tipo color»: cada parte puede llegar a MAX_TEXTO
MAX_REGLAS = 50
MAX_LECTURA = 1 << 20  # lo máximo que se lee de un cuerpo enorme antes de rechazarlo
CAMPOS_LISTA = ("marca", "tipo", "color", "tienda")  # si una regla los trae, son listas de textos

_CANDADO = threading.Lock()


class ErrorArchivo(Exception):
    """El archivo de la lista existe pero no se puede entender: no se toca."""


# ---- la lista ------------------------------------------------------------------------------------

def leer(ruta):
    """Lee la lista. Sin archivo: lista vacía. Acepta BOM y CRLF. Archivo roto: ErrorArchivo."""
    ruta = Path(ruta)
    try:
        crudo = ruta.read_bytes()
    except FileNotFoundError:
        return {"vigilar": []}
    except OSError as e:
        raise ErrorArchivo(f"No pude abrir {ruta} ({e.strerror or e}). Revisa que exista y que el servicio tenga permiso de leerlo.")
    try:
        datos = json.loads(crudo.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise ErrorArchivo(f"El archivo {ruta} no es un JSON válido. Ábrelo, corrige el error (suele ser una coma, una llave o un corchete) y vuelve a intentar.")
    if not isinstance(datos, dict):
        raise ErrorArchivo(f"El archivo {ruta} debería ser un objeto JSON con la clave \"vigilar\". Revísalo y vuelve a intentar.")
    datos.setdefault("vigilar", [])
    if not isinstance(datos["vigilar"], list):
        raise ErrorArchivo(f"En {ruta} la clave \"vigilar\" debería ser una lista. Revísalo y vuelve a intentar.")
    for i, regla in enumerate(datos["vigilar"], start=1):
        if not isinstance(regla, dict):
            raise ErrorArchivo(f"En {ruta} la regla número {i} de \"vigilar\" no está entre llaves {{ }}. Revísala y vuelve a intentar.")
        for campo in CAMPOS_LISTA:
            if campo in regla and not (isinstance(regla[campo], list) and all(isinstance(v, str) for v in regla[campo])):
                raise ErrorArchivo(f"En {ruta} la regla número {i} tiene \"{campo}\" mal escrito: debería ser una lista de textos entre corchetes, por ejemplo [\"negro\"]. Revísala y vuelve a intentar.")
    return datos


def guardar(ruta, datos):
    """Escribe completo o nada: archivo temporal en la misma carpeta y os.replace."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=ruta.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)  # mkstemp lo crea 0600; stock-tiendas corre con otro usuario y tiene que leerlo
        os.replace(tmp, ruta)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _texto(valor, campo, maximo=MAX_TEXTO):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Falta el campo «{campo}». Escribe un texto y vuelve a intentar.")
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError(f"El campo «{campo}» es muy largo (máximo {maximo} letras). Acórtalo y vuelve a intentar.")
    return valor


def _clave(marca, tipo, color):
    return (st._sin_tildes(marca).strip(), tipo, st.color_vigilable(color))


def _clave_de_regla(regla):
    if not isinstance(regla, dict) or regla.get("origen") != "pagina":
        return None
    marca, tipo = regla.get("marca"), regla.get("tipo")
    if not (isinstance(marca, list) and marca and isinstance(tipo, list) and tipo):
        return None
    return (st._sin_tildes(marca[0]).strip(), tipo[0], regla.get("color_vigilable"))


def agregar(datos, marca, tipo, color):
    """Suma la regla de la página, salvo que ya haya una igual (misma marca, material y color)."""
    marca = _texto(marca, "marca")
    tipo = _texto(tipo, "tipo")
    color = _texto(color, "color")
    if tipo == "otro" or tipo not in {t for t, _ in st.TIPOS}:
        raise ValueError("Ese material no se puede vigilar. Elige uno de la lista (PLA, PETG, ABS…) y vuelve a intentar.")
    if not st.color_vigilable(color):
        raise ValueError("No entiendo ese color: no tiene letras ni números. Escribe el nombre del color (por ejemplo «Negro») y vuelve a intentar.")
    reglas = datos["vigilar"]
    clave = _clave(marca, tipo, color)
    if any(_clave_de_regla(r) == clave for r in reglas):
        return datos
    if len(reglas) >= MAX_REGLAS:
        raise ValueError(f"Ya hay {MAX_REGLAS} reglas, que es el máximo. Quita alguna que ya no uses y vuelve a intentar.")
    reglas.append(st.regla_de_pagina(marca, tipo, color))
    return datos


def quitar(datos, nombre):
    """Quita las reglas con ese nombre, sean de la página o escritas a mano."""
    nombre = _texto(nombre, "nombre", MAX_NOMBRE)
    datos["vigilar"] = [r for r in datos["vigilar"] if not (isinstance(r, dict) and r.get("nombre") == nombre)]
    return datos


# ---- HTTP ----------------------------------------------------------------------------------------

class Manejador(BaseHTTPRequestHandler):
    server_version = "vigilar_api"

    def log_message(self, formato, *args):
        log.info("%s - %s", self.address_string(), formato % args)

    def _responder(self, estado, cuerpo):
        crudo = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(crudo)

    def _origen_ajeno(self):
        """Un navegador manda Origin en todo POST; si viene, su host:puerto tiene que ser el Host llamado.

        Sin Origin pasa: así llegan curl y los scripts, que no son una página de otro sitio.
        """
        origen = self.headers.get("Origin")
        if origen is None:
            return False
        partes = urllib.parse.urlsplit(origen)
        host = (self.headers.get("Host") or "").lower()
        return partes.scheme not in ("http", "https") or not host or partes.netloc.lower() != host

    def _leer_cuerpo_crudo(self):
        grande = f"El pedido es demasiado grande (máximo {MAX_CUERPO} bytes). Manda solo marca, material y color."
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = -1
        if largo < 0 or largo > MAX_LECTURA:
            self.close_connection = True
            raise ValueError(grande)
        crudo = self.rfile.read(largo)
        if len(crudo) > MAX_CUERPO:
            raise ValueError(grande)
        return crudo

    def _interpretar(self, crudo):
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValueError("No pude leer el pedido: no es un JSON válido. Revisa que se mande como JSON y vuelve a intentar.")
        if not isinstance(datos, dict):
            raise ValueError("El pedido debe ser un objeto JSON con la clave «accion». Revísalo y vuelve a intentar.")
        return datos

    def do_GET(self):
        if self.path.split("?")[0] != RUTA_API:
            return self._responder(404, {"error": "Esa dirección no existe. Usa " + RUTA_API + "."})
        try:
            with _CANDADO:
                datos = leer(self.server.ruta)
        except ErrorArchivo as e:
            return self._responder(500, {"error": str(e)})
        self._responder(200, datos)

    def do_POST(self):
        # Se lee el cuerpo antes de contestar, también para rechazar: si no, el cliente
        # puede recibir un reinicio de conexión en vez de la respuesta.
        try:
            crudo = self._leer_cuerpo_crudo()
        except ValueError as e:
            return self._responder(400, {"error": str(e)})
        if self.path.split("?")[0] != RUTA_API:
            return self._responder(404, {"error": "Esa dirección no existe. Usa " + RUTA_API + "."})
        if self._origen_ajeno():
            return self._responder(403, {"error": "Este pedido viene de otra página y no se acepta. Abre la página de tiendas de tu Pi y vuelve a intentar."})
        try:
            pedido = self._interpretar(crudo)
            accion = pedido.get("accion")
            if accion not in ("agregar", "quitar"):
                raise ValueError("La acción no existe. Usa «agregar» o «quitar».")
            with _CANDADO:
                datos = leer(self.server.ruta)
                if accion == "agregar":
                    agregar(datos, pedido.get("marca"), pedido.get("tipo"), pedido.get("color"))
                else:
                    quitar(datos, pedido.get("nombre"))
                guardar(self.server.ruta, datos)
        except ValueError as e:
            return self._responder(400, {"error": str(e)})
        except ErrorArchivo as e:
            return self._responder(500, {"error": str(e)})
        except OSError as e:
            log.exception("no pude guardar la lista")
            return self._responder(500, {"error": f"No pude guardar {self.server.ruta} ({e.strerror or e}). Revisa los permisos de esa carpeta."})
        self._responder(200, datos)


def crear_servidor(direccion, ruta):
    servidor = ThreadingHTTPServer(direccion, Manejador)
    servidor.ruta = Path(ruta)
    return servidor


def _argumentos(argv):
    p = argparse.ArgumentParser(description="Servicio para vigilar filamentos desde la página /tiendas/")
    p.add_argument("--ruta", default=RUTA_POR_DEFECTO, help="archivo vigilar.json que se edita")
    p.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    return p.parse_args(argv)


def main(argv=None):
    args = _argumentos(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # 0.0.0.0: el nginx del tablero corre en Docker y llega por host.docker.internal; filtro-red cierra el 8093 a la LAN.
    servidor = crear_servidor(("0.0.0.0", args.puerto), args.ruta)
    log.info("vigilar_api escuchando en el puerto %s, lista en %s", args.puerto, args.ruta)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
