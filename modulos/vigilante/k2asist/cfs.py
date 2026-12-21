"""Lo que la CFS de la K2 dice de cada ranura: el color que se elige en la pantalla (o el del chip RFID).

Lectura pura del objeto `box` de Moonraker (solo GET). Ranuras con el nombre de Spoolman: «1A».. «4D».
"""
import re

from .red import RedError, get_json

LETRAS = "ABCD"


def _color(valor):
    """«0C12E1F» (la K2 antepone una cifra) o «C12E1F» -> «#C12E1F»; lo demás -> None."""
    v = str(valor or "").strip()
    if len(v) == 7:
        v = v[1:]
    return "#" + v.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", v) else None


def desde_box(box):
    """{"1A": {"color": "#FFFFFF", "rfid": False}, ...} solo con las ranuras que tienen color."""
    salida = {}
    if not isinstance(box, dict):
        return salida
    for unidad in range(1, 5):
        u = box.get(f"T{unidad}")
        if not isinstance(u, dict) or u.get("state") != "connect":
            continue
        colores = u.get("color_value")
        if not isinstance(colores, list):
            continue
        vender = u.get("vender") if isinstance(u.get("vender"), list) else []
        for i, valor in enumerate(colores[:4]):
            color = _color(valor)
            if not color:
                continue
            chip = str(vender[i]) if i < len(vender) else ""
            salida[f"{unidad}{LETRAS[i]}"] = {"color": color, "rfid": chip not in ("", "unknown", "-1", "None")}
    return salida


def en_uso(box):
    """La ranura que está tirando filamento ahora («1C»), según el campo `filament` de cada unidad; o None."""
    if not isinstance(box, dict):
        return None
    for unidad in range(1, 5):
        u = box.get(f"T{unidad}")
        if isinstance(u, dict) and u.get("state") == "connect" and str(u.get("filament")) in tuple(LETRAS):
            return f"{unidad}{u['filament']}"
    return None


def leer_uso(base, timeout):
    try:
        datos = get_json(f"{base}/printer/objects/query?box", timeout)
        return en_uso(datos["result"]["status"].get("box"))
    except (RedError, KeyError, TypeError, AttributeError):
        return None


def leer(base, timeout):
    """Ranuras de la CFS de una impresora, o None si no responde o no tiene CFS."""
    try:
        datos = get_json(f"{base}/printer/objects/query?box", timeout)
        return desde_box(datos["result"]["status"].get("box"))
    except (RedError, KeyError, TypeError, AttributeError):
        return None
