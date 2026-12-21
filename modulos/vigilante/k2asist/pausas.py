"""Caché de la pausa del chip por archivo: el G-code se lee una sola vez, en un hilo aparte.

La clave es impresora + nombre + tamaño + fecha de modificación, así un archivo resubido con el mismo nombre
se vuelve a leer. Se guarda en disco para que un reinicio del servicio no vuelva a bajar 21 MB.
"""
import json
import logging
import os
import threading
import time

from . import chip

log = logging.getLogger(__name__)

REINTENTO = 300  # s tras una lectura fallida
MAXIMO = 60


def _hilo(f):
    threading.Thread(target=f, daemon=True, name="pausa-del-chip").start()


class Pausas:
    def __init__(self, ruta, leer_trozos, lanzar=_hilo, reloj=time.time):
        self.ruta, self.leer_trozos, self.lanzar, self.reloj = ruta, leer_trozos, lanzar, reloj
        self._lock = threading.Lock()
        self._en_curso = set()
        self._fallos = {}
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
            self._cache = datos if isinstance(datos, dict) else {}
        except (OSError, ValueError):
            self._cache = {}

    @staticmethod
    def clave(url, lectura):
        return f"{url}|{lectura.archivo}|{lectura.tamano}|{lectura.modificado}"

    def obtener(self, url, lectura):
        """{"byte", "capa", "capas"}, {"ninguna": True}, o None mientras se busca (o si falló hace poco)."""
        k = self.clave(url, lectura)
        with self._lock:
            if k in self._cache:
                return self._cache[k]
            if k in self._en_curso or self.reloj() - self._fallos.get(k, -REINTENTO) < REINTENTO:
                return None
            self._en_curso.add(k)
        self.lanzar(lambda: self._buscar(k, url, lectura.archivo))
        with self._lock:
            return self._cache.get(k)

    def _buscar(self, k, url, archivo):
        inicio = time.monotonic()
        trozos = None
        try:
            trozos = self.leer_trozos(url, archivo)
            hallada = chip.buscar_pausa(trozos)
        except Exception as e:  # red, disco o lo que sea: se reintenta más tarde, nunca tumba el tablero
            log.warning("no pude buscar la pausa de %s: %s", archivo, e)
            with self._lock:
                self._fallos[k] = self.reloj()
                self._en_curso.discard(k)
            return
        finally:
            if hasattr(trozos, "close"):
                trozos.close()
        valor = hallada or {"ninguna": True}
        log.info("pausa del chip de %s: %s (%.1f s)", archivo, valor, time.monotonic() - inicio)
        with self._lock:
            self._cache[k] = valor
            while len(self._cache) > MAXIMO:
                self._cache.pop(next(iter(self._cache)))
            self._en_curso.discard(k)
            copia = dict(self._cache)
        try:
            os.makedirs(os.path.dirname(self.ruta) or ".", exist_ok=True)
            tmp = self.ruta + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(copia, f, ensure_ascii=False)
            os.replace(tmp, self.ruta)
        except OSError as e:
            log.error("no pude guardar %s: %s", self.ruta, e)
