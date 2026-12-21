"""Qué bobina de Spoolman está en cada herramienta (T0, T1…) de cada impresora, guardado en printers.json."""
import copy
import json
import os
import re

_HERRAMIENTA = re.compile(r"^T\d+$")


def aplicar(crudo, impresora, herramientas, ids_validos):
    """Devuelve una copia de la config con el mapeo nuevo de `impresora`. Algo raro -> ValueError."""
    if not isinstance(herramientas, dict):
        raise ValueError("herramientas debe ser un objeto {T0: id}")
    limpio = {}
    for herramienta, spool in herramientas.items():
        if not _HERRAMIENTA.match(str(herramienta)):
            raise ValueError(f"herramienta inválida: {herramienta}")
        if spool in (None, ""):
            continue
        try:
            spool = int(spool)
        except (TypeError, ValueError):
            raise ValueError(f"id de bobina inválido: {spool}") from None
        if spool not in ids_validos:
            raise ValueError(f"la bobina {spool} no existe en Spoolman (o está archivada)")
        limpio[herramienta] = spool
    nuevo = copy.deepcopy(crudo)
    for p in nuevo.get("printers", []):
        if p.get("name") == impresora:
            p["herramientas"] = dict(sorted(limpio.items(), key=lambda kv: int(kv[0][1:])))
            return nuevo
    raise ValueError(f"no conozco la impresora {impresora!r}")


class Mapeo:
    def __init__(self, ruta, listar_bobinas):
        self.ruta = ruta
        self.listar_bobinas = listar_bobinas

    def _crudo(self):
        with open(self.ruta, encoding="utf-8") as f:
            return json.load(f)

    def _bobinas(self):
        bobinas = self.listar_bobinas()
        if bobinas is None:
            return None
        return [{"id": b["id"], "nombre": (b.get("filament") or {}).get("name") or f"bobina {b['id']}",
                 "restante": b.get("remaining_weight"), "ubicacion": b.get("location") or ""}
                for b in bobinas if not b.get("archived")]

    def leer(self):
        crudo = self._crudo()
        return {"impresoras": [{"name": p["name"], "herramientas": p.get("herramientas") or {}}
                               for p in crudo.get("printers", [])],
                "bobinas": self._bobinas() or []}

    def guardar(self, impresora, herramientas):
        bobinas = self._bobinas()
        if bobinas is None:
            raise ValueError("Spoolman no responde; no puedo comprobar las bobinas")
        nuevo = aplicar(self._crudo(), impresora, herramientas, {b["id"] for b in bobinas})
        tmp = self.ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(nuevo, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.ruta)
        return self.leer()
