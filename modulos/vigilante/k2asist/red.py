"""HTTP mínimo con la stdlib. Toda falla de red o de JSON sale como RedError."""
import json
import urllib.error
import urllib.request


class RedError(Exception):
    pass


def get_json(url, timeout):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RedError(f"GET {url}: {e}") from e


def post_json(url, datos, timeout):
    cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=cuerpo, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RedError(f"POST {url}: {e}") from e


class NoExiste(RedError):
    """El servidor respondió 404."""


def get_texto(url, timeout, cabeceras=None, limite=None):
    """Texto de una URL; `limite` corta la lectura aunque el servidor ignore el Range."""
    req = urllib.request.Request(url, headers=cabeceras or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(limite).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NoExiste(f"GET {url}: 404") from e
        raise RedError(f"GET {url}: {e}") from e
    except (urllib.error.URLError, OSError) as e:
        raise RedError(f"GET {url}: {e}") from e


def put_json(url, datos, timeout):
    cuerpo = json.dumps(datos).encode("utf-8")
    req = urllib.request.Request(url, data=cuerpo, method="PUT",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RedError(f"PUT {url}: {e}") from e


def patch_json(url, datos, timeout):
    cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=cuerpo, method="PATCH",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RedError(f"PATCH {url}: {e}") from e


def get_bytes(url, timeout, limite=5_000_000):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read(limite)
    except (urllib.error.URLError, OSError) as e:
        raise RedError(f"GET {url}: {e}") from e


def put_binario(url, cuerpo, cabeceras, timeout):
    req = urllib.request.Request(url, data=cuerpo, method="PUT", headers=cabeceras)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except (urllib.error.URLError, OSError) as e:
        raise RedError(f"PUT {url}: {e}") from e


def urlopen_get(url, timeout):
    """Respuesta abierta de un GET, para leerla por partes (úsala con `with`)."""
    return urllib.request.urlopen(urllib.request.Request(url), timeout=timeout)
