"""Registro de avisos en JSON por línea: el vigilante escribe, el tablero lee los últimos.

Los avisos de ntfy.sh caducan; este archivo queda en la Pi.
"""
import json
import os


def anotar(ruta, evento, ts, maximo=500):
    """Agrega un evento. Cuando el archivo pasa de 2×maximo líneas, se queda con las últimas `maximo`."""
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    fila = {"ts": ts, "impresora": evento.impresora, "tipo": evento.tipo, "titulo": evento.titulo,
            "mensaje": evento.mensaje, "prioridad": evento.prioridad}
    if getattr(evento, "nivel", None):
        fila["nivel"] = evento.nivel
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    with open(ruta, encoding="utf-8") as f:
        lineas = f.readlines()
    if len(lineas) > 2 * maximo:
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(lineas[-maximo:])
        os.replace(tmp, ruta)


def ultimos(ruta, n, excluir=("progreso",)):
    """Los `n` eventos más nuevos primero, sin los tipos excluidos. Líneas rotas se saltan."""
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.readlines()
    except OSError:
        return []
    salida = []
    for linea in reversed(lineas):
        try:
            fila = json.loads(linea)
        except ValueError:
            continue
        if not isinstance(fila, dict) or fila.get("tipo") in excluir:
            continue
        salida.append(fila)
        if len(salida) >= n:
            break
    return salida
