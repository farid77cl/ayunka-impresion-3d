#!/usr/bin/env python3
"""Revisa que el repo no lleve datos reales: árbol, historial y miembros de .zip/.3mf.

Uso:
  python3 herramientas/privacidad.py [--lista ARCHIVO] [--historial] [--raiz DIR]

Imprime PRIVACIDAD_OK (exit 0) o "N hallazgos" y líneas "ruta:linea tipo" (exit 1).
Nunca imprime el valor encontrado. Si --lista apunta a un archivo que no existe: exit 2.
"""
import argparse
import io
import re
import subprocess
import sys
import zipfile
import zlib
from collections import Counter
from pathlib import Path
from typing import NamedTuple

EXTENSIONES_ZIP = (".3mf", ".zip")
MAX_MIEMBRO = 20_000_000


class Hallazgo(NamedTuple):
    ruta: str
    linea: int
    tipo: str


RE_IP = re.compile(r"(?<![\d.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d])")
RE_EMAIL = re.compile(r"[\w.+-]+@([A-Za-z][A-Za-z0-9-]*(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
EMAILS_OK = ("ejemplo.cl", "users.noreply.github.com")

PATRONES = [
    ("supabase_url", re.compile(r"(?<![a-z0-9])[a-z0-9]{20}\.supabase\.co")),
    ("llave_supabase", re.compile(r"sb_(?:publishable|secret)_\w{10,}")),
    ("jwt", re.compile(r"eyJ[\w-]{10,}\.[\w-]{10,}")),
    ("ntfy_topico", re.compile(r"ntfy\.sh/(?!tu-topico-secreto)")),
    ("tailnet", re.compile(r"\.ts\.net")),
    ("ruta_usuario", re.compile(r"/home/(?!(?:pi|app)/)[A-Za-z0-9_.-]+|C:\\Users\\", re.IGNORECASE)),
]


def _tipo_ip(m) -> str | None:
    a, b, c, d = (int(x) for x in m.groups())
    if max(a, b, c, d) > 255:
        return None
    if a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168):
        return "ip_privada"
    if a == 100 and 64 <= b <= 127:
        return "ip_cgnat"
    return None


def cargar_lista(ruta: Path) -> list[str]:
    valores = []
    for crudo in Path(ruta).read_text(encoding="utf-8").splitlines():
        v = crudo.strip()
        if v and not v.startswith("#"):
            valores.append(v.lower())
    return valores


def _tipos_de_linea(linea: str, lista: list[str]) -> list[str]:
    tipos: list[str] = []
    for m in RE_IP.finditer(linea):
        t = _tipo_ip(m)
        if t:
            tipos.append(t)
    for m in RE_EMAIL.finditer(linea):
        dom = m.group(1).lower()
        if not any(dom == ok or dom.endswith("." + ok) for ok in EMAILS_OK):
            tipos.append("email")
    for tipo, rx in PATRONES:
        tipos.extend(tipo for _ in rx.finditer(linea))
    bajo = linea.lower()
    tipos.extend("lista" for v in lista if v in bajo)
    return tipos


def _sin_escapes(linea: str) -> str:
    return linea.replace("\\.", ".").replace("\\-", "-")


def _es_el_escaner(ruta: str) -> bool:
    # Sus propios patrones llevan formas escapadas: en la pasada de escapes ese archivo se salta.
    return ruta.replace("\\", "/").rstrip("/").endswith("herramientas/privacidad.py")


def revisar_texto(texto: str, ruta: str, lista: list[str]) -> list[Hallazgo]:
    salida: list[Hallazgo] = []
    saltar_escapes = _es_el_escaner(ruta)
    for n, linea in enumerate(texto.splitlines(), 1):
        tipos = _tipos_de_linea(linea, lista)
        plana = _sin_escapes(linea)
        if plana != linea and not saltar_escapes:
            # Una expresión regular escribe el punto escapado: se revisa también sin escapes, sin contar dos veces lo ya visto.
            cuenta = Counter(tipos)
            for t, k in Counter(_tipos_de_linea(plana, lista)).items():
                tipos.extend([t] * max(0, k - cuenta[t]))
        salida.extend(Hallazgo(ruta, n, t) for t in tipos)
    return salida


def _es_texto(datos: bytes) -> bool:
    return b"\x00" not in datos[:8192]


def revisar_bytes(datos: bytes, ruta: str, lista: list[str]) -> list[Hallazgo]:
    """Revisa un archivo: texto directo, o los miembros de texto si es .zip/.3mf."""
    if ruta.lower().endswith(EXTENSIONES_ZIP):
        try:
            z = zipfile.ZipFile(io.BytesIO(datos))
        except zipfile.BadZipFile:
            z = None  # no es un zip válido: se revisa como texto normal
        if z is not None:
            salida = []
            for info in z.infolist():
                if info.is_dir():
                    continue
                nombre = f"{ruta}!{info.filename}"
                salida.extend(revisar_texto(info.filename, nombre, lista))
                if info.file_size > MAX_MIEMBRO:
                    salida.append(Hallazgo(nombre, 0, "miembro_grande"))
                    continue
                try:
                    miembro = z.read(info)
                except (RuntimeError, NotImplementedError, zlib.error, EOFError,
                        zipfile.BadZipFile, OSError):
                    salida.append(Hallazgo(nombre, 0, "miembro_ilegible"))
                    continue
                if _es_texto(miembro):
                    salida.extend(revisar_texto(miembro.decode("utf-8", "replace"), nombre, lista))
            return salida
    if not _es_texto(datos):
        return []
    return revisar_texto(datos.decode("utf-8", "replace"), ruta, lista)


def _git(raiz: Path, *args: str, entrada: bytes | None = None) -> bytes:
    p = subprocess.run(["git", *args], cwd=raiz, input=entrada, capture_output=True, check=True)
    return p.stdout


def revisar_arbol(raiz: Path, lista: list[str]) -> list[Hallazgo]:
    raiz = Path(raiz)
    salida: list[Hallazgo] = []
    for rel in _git(raiz, "ls-files", "-z").decode("utf-8").split("\0"):
        f = raiz / rel
        if not rel or not f.is_file():
            continue
        salida.extend(revisar_texto(rel, rel, lista))  # el nombre del archivo también cuenta
        salida.extend(revisar_bytes(f.read_bytes(), rel, lista))
    return salida


def revisar_historial(raiz: Path, lista: list[str]) -> list[Hallazgo]:
    raiz = Path(raiz)
    objetos = _git(raiz, "rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines()
    salida: list[Hallazgo] = []
    vistos = set()
    for linea in objetos:
        sha, _, ruta = linea.partition(" ")
        if not ruta or sha in vistos:
            continue
        vistos.add(sha)
        tipo = _git(raiz, "cat-file", "-t", sha).decode().strip()
        if tipo != "blob":
            continue
        datos = _git(raiz, "cat-file", "blob", sha)
        etiqueta = f"{sha[:8]}:{ruta}"
        salida.extend(revisar_texto(ruta, etiqueta, lista))
        salida.extend(revisar_bytes(datos, etiqueta, lista))
    return salida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lista", type=Path, help="archivo con valores privados, uno por línea")
    ap.add_argument("--historial", action="store_true", help="revisa también todo el historial de git")
    ap.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parent.parent)
    args = ap.parse_args(argv)
    lista: list[str] = []
    if args.lista is not None:
        if not args.lista.is_file():
            print(f"no existe el archivo de lista: {args.lista}", file=sys.stderr)
            return 2
        lista = cargar_lista(args.lista)
    hallazgos = revisar_arbol(args.raiz, lista)
    if args.historial:
        hallazgos += revisar_historial(args.raiz, lista)
    if not hallazgos:
        print("PRIVACIDAD_OK")
        return 0
    print(f"{len(hallazgos)} hallazgos")
    for h in hallazgos:
        print(f"{h.ruta}:{h.linea} {h.tipo}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
