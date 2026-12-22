# -*- coding: utf-8 -*-
"""Timelapse de la impresora desde la Pi: una foto por capa (y una cada 60 s como respaldo) mientras imprime,
y un video al terminar. Solo lee: Moonraker por GET y la cámara por go2rtc (:1984). No toca la impresora.

Fotos:  <BASE>/<trabajo>/NNNNN.jpg
Video:  <BASE>/<trabajo>.mp4  (se ve en http://mi-pi.local/timelapse/)
Primera capa: además guarda una foto cada 15 s mientras la capa es 1 (para mirar cómo pega la primera capa).

Configuración: /etc/ayunka/timelapse/timelapse.env (clave=valor). El servicio la recibe por EnvironmentFile; a mano,
este script la lee solo. Si una clave no está, vale su valor por defecto. Otro archivo: variable TIMELAPSE_ENV.
"""
import json, os, re, subprocess, sys, time, urllib.request, datetime, glob

ARCHIVO_ENV = "/etc/ayunka/timelapse/timelapse.env"
DEFECTOS = {
    "MOONRAKER": "http://192.0.2.10:4408",   # ejemplo: pon la dirección de tu impresora
    "FOTO": "http://localhost:1984/api/frame.jpeg?src=k2",
    "BASE": "/srv/portada/timelapse",
    "CADA": 60,        # s entre fotos de respaldo
    "CADA_CAPA1": 15,  # s entre fotos durante la primera capa
}


def leer_config(archivo=None, entorno=None):
    """Valores del timelapse: el entorno manda sobre el archivo y el archivo sobre el valor por defecto."""
    entorno = os.environ if entorno is None else entorno
    archivo = archivo or entorno.get("TIMELAPSE_ENV") or ARCHIVO_ENV
    delarchivo = {}
    try:
        with open(archivo, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea or linea.startswith("#") or "=" not in linea:
                    continue
                clave, valor = linea.split("=", 1)
                delarchivo[clave.strip()] = valor.strip().strip("\"'")
    except FileNotFoundError:
        pass
    except OSError as e:
        # Como servicio, systemd ya cargó el archivo con EnvironmentFile (como root) y sus valores vienen en el
        # entorno: que el usuario del servicio no pueda volver a leerlo es lo esperado y no merece aviso.
        if not any(entorno.get(clave) for clave in DEFECTOS):
            print(f"No puedo leer {archivo} ({e.strerror}): uso los valores por defecto. "
                  "Lo guarda el administrador (modo 600); córrelo con sudo.", file=sys.stderr)
    cfg = {}
    for clave, defecto in DEFECTOS.items():
        valor = entorno.get(clave) or delarchivo.get(clave)
        if isinstance(defecto, int):
            try:
                valor = int(valor)
                if valor <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                valor = defecto
        elif not valor:
            valor = defecto
        cfg[clave] = valor
    return cfg


CFG = leer_config()
K2 = CFG["MOONRAKER"]
FOTO = CFG["FOTO"]
BASE = CFG["BASE"]
CADA = CFG["CADA"]
CADA_CAPA1 = CFG["CADA_CAPA1"]


def leer():
    with urllib.request.urlopen(K2 + "/printer/objects/query?print_stats", timeout=8) as r:
        return json.load(r)["result"]["status"]["print_stats"]


def foto(dest):
    try:
        with urllib.request.urlopen(FOTO, timeout=20) as r:
            data = r.read()
        if len(data) > 5000:
            with open(dest, "wb") as f:
                f.write(data)
            return True
    except Exception:
        pass
    return False


def armar(carpeta):
    fotos = sorted(glob.glob(os.path.join(carpeta, "*.jpg")))
    if len(fotos) < 5:
        return
    salida = carpeta + ".mp4"
    lista = carpeta + "/lista.txt"
    with open(lista, "w") as f:
        for p in fotos:
            f.write(f"file '{p}'\nduration 0.0333\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista,
                    "-vf", "scale=1280:-2,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-r", "30", salida], check=False)
    os.remove(lista)
    print("video", salida, len(fotos), "fotos", flush=True)


def nombre(fn):
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(fn)[0])[:60]
    return datetime.datetime.now().strftime("%Y-%m-%d_%H%M_") + base


def main():
    os.makedirs(BASE, exist_ok=True)
    actual = None; carpeta = None; n = 0; ult = 0; capa_ult = None
    while True:
        try:
            st = leer()
        except Exception:
            time.sleep(10); continue
        estado = st.get("state"); fn = st.get("filename") or ""
        capa = (st.get("info") or {}).get("current_layer")
        if estado in ("printing", "paused"):
            if actual != fn:
                actual = fn; carpeta = os.path.join(BASE, nombre(fn)); os.makedirs(carpeta, exist_ok=True)
                n = 0; ult = 0; capa_ult = None
                print("empieza", carpeta, flush=True)
            ahora = time.time()
            cambio_capa = capa is not None and capa != capa_ult
            intervalo = CADA_CAPA1 if (capa in (None, 0, 1)) else CADA
            if estado == "printing" and (cambio_capa or ahora - ult >= intervalo):
                if foto(os.path.join(carpeta, f"{n:05d}.jpg")):
                    n += 1; ult = ahora
                capa_ult = capa
        else:
            if actual and carpeta:
                armar(carpeta)
            actual = None; carpeta = None
        time.sleep(5)


if __name__ == "__main__":
    main()
