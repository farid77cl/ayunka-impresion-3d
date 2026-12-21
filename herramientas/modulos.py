#!/usr/bin/env python3
"""Genera y verifica las tablas de dependencias de los módulos.

modulo.json es el dueño de las dependencias de cada módulo. Este script:
  - valida los modulo.json y los README de cada módulo;
  - escribe la tabla bajo '## Depende de' de cada README de módulo;
  - escribe la tabla de módulos y la de puertos en el README raíz.

Uso:
  python3 herramientas/modulos.py            escribe los README
  python3 herramientas/modulos.py --check    imprime MODULOS_OK (exit 0) o los errores (exit 1)
"""
import json
import re
import sys
from pathlib import Path

ENCABEZADOS = [
    "## Qué hace", "## Qué NO hace", "## Dónde corre", "## Depende de", "## Instalar",
    "## Configurar", "## Probar que funciona", "## Desinstalar", "## Problemas conocidos",
]
CORRE_EN = {"navegador", "pi", "pc-o-pi", "supabase", "celular"}
CAMPOS = ["nombre", "resumen", "corre_en", "solo_k2", "depende_de", "runtimes", "apt", "pip",
          "npm", "docker", "cdn", "servicios", "puertos", "systemd", "secretos"]
LISTAS = ["depende_de", "runtimes", "apt", "pip", "npm", "docker", "cdn", "servicios", "puertos",
          "systemd", "secretos"]
RE_EXACTA = re.compile(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?$")
RE_CAPTURA = re.compile(r"(\]\(|src=\")docs/captura\.png")
MARC_DEP = ("<!-- dependencias:inicio -->", "<!-- dependencias:fin -->")
MARC_INST = ("<!-- instalacion:inicio -->", "<!-- instalacion:fin -->")
MARC_RAIZ = ("<!-- modulos:inicio -->", "<!-- modulos:fin -->")


def cargar(raiz: Path) -> dict:
    """Lee modulos/<m>/modulo.json de cada módulo (las carpetas que empiezan con _ no son módulos)."""
    mods = {}
    base = Path(raiz) / "modulos"
    if not base.is_dir():
        return mods
    for d in sorted(base.iterdir()):
        f = d / "modulo.json"
        if d.is_dir() and not d.name.startswith("_") and f.is_file():
            mods[d.name] = json.loads(f.read_text(encoding="utf-8"))
    return mods


def _encabezados(texto: str) -> list:
    fuera, res = True, []
    for linea in texto.splitlines():
        if linea.startswith("```"):
            fuera = not fuera
        elif fuera and linea.startswith("## "):
            res.append(linea.rstrip())
    return res


def _partes(texto: str):
    """Devuelve (cabecera, sección 'Qué hace'): lo que va antes del primer '## Qué hace' y su cuerpo.
    Los '## ' dentro de un bloque de código no cortan nada. None si falta el encabezado."""
    fuera, cabecera, seccion, estado = True, [], [], 0
    for linea in texto.splitlines():
        if linea.startswith("```"):
            fuera = not fuera
        if fuera and linea.startswith("## "):
            if estado == 1:
                break
            if estado == 0 and linea.rstrip() == ENCABEZADOS[0]:
                estado = 1
                continue
        (cabecera if estado == 0 else seccion).append(linea)
    if estado == 0:
        return None
    return "\n".join(cabecera), "\n".join(seccion)


def _imagen(seccion: str, carpeta: Path) -> bool:
    """La captura citada y presente en la carpeta del módulo, o un bloque mermaid."""
    if any(l.startswith("```mermaid") for l in seccion.splitlines()):
        return True
    return bool(RE_CAPTURA.search(seccion)) and (carpeta / "docs" / "captura.png").is_file()


def _ciclos(mods: dict) -> list:
    # Solo cuentan las dependencias obligatorias: son las que fijan el orden de instalación (requisitos.orden);
    # dos módulos que se muestran el uno al otro de forma opcional no son un ciclo.
    grafo = {k: [d["modulo"] for d in m.get("depende_de", []) if d.get("modulo") in mods and d.get("obligatorio")]
             for k, m in mods.items()}
    errores, estado = [], {}

    def visita(n, camino):
        estado[n] = 1
        for v in grafo[n]:
            if estado.get(v) == 1:
                ciclo = camino[camino.index(v):] + [v]
                errores.append("ciclo de dependencias: " + " -> ".join(ciclo))
            elif v not in estado:
                visita(v, camino + [v])
        estado[n] = 2

    for n in grafo:
        if n not in estado:
            visita(n, [n])
    return errores


def validar(modulos: dict, raiz: Path) -> list:
    errores = []
    raiz = Path(raiz)
    for k, m in modulos.items():
        for c in CAMPOS:
            if c not in m:
                errores.append(f"{k}: falta el campo '{c}' en modulo.json")
        if m.get("nombre") not in (None, k):
            errores.append(f"{k}: 'nombre' ({m.get('nombre')}) no coincide con la carpeta")
        if m.get("corre_en") not in CORRE_EN:
            errores.append(f"{k}: corre_en '{m.get('corre_en')}' no es válido")
        if not isinstance(m.get("solo_k2"), bool):
            errores.append(f"{k}: solo_k2 debe ser true o false")
        for c in LISTAS:
            if not isinstance(m.get(c, []), list):
                errores.append(f"{k}: '{c}' debe ser una lista")
        for d in m.get("depende_de", []):
            if "modulo" not in d:
                errores.append(f"{k}: una entrada de depende_de no tiene 'modulo'")
            elif d["modulo"] not in modulos:
                errores.append(f"{k}: depende de '{d.get('modulo')}', que no existe")
        for r in m.get("runtimes", []):
            for c in ("nombre", "minimo"):
                if c not in r:
                    errores.append(f"{k}: un runtime no tiene '{c}'")
        for lista, claves in (("apt", ("paquete",)), ("pip", ("paquete", "version")), ("npm", ("paquete", "version")),
                              ("docker", ("imagen", "version")), ("cdn", ("nombre", "version", "sri")),
                              ("servicios", ("nombre", "obligatorio", "para_que")), ("puertos", ("puerto", "protocolo"))):
            for e in m.get(lista, []):
                for c in claves:
                    if c not in e:
                        errores.append(f"{k}: una entrada de {lista} no tiene '{c}'")
        for sv in m.get("servicios", []):
            if sv.get("nombre") and not (raiz / "docs" / "servicios" / f"{sv['nombre']}.md").is_file():
                errores.append(f"{k}: servicio sin página: {sv['nombre']}")
        for d in m.get("docker", []):
            if str(d.get("version", "")).strip() in ("", "latest") or str(d.get("imagen", "")).endswith(":latest"):
                errores.append(f"{k}: la imagen docker '{d.get('imagen')}' usa latest; fija una etiqueta")
        for n in m.get("npm", []):
            if not RE_EXACTA.match(str(n.get("version", ""))):
                errores.append(f"{k}: npm '{n.get('paquete')}' necesita versión exacta, no '{n.get('version')}'")
        for c in m.get("cdn", []):
            if not str(c.get("sri", "")).startswith("sha384-"):
                errores.append(f"{k}: cdn '{c.get('nombre')}' necesita sri sha384")
            if not str(c.get("version", "")).strip():
                errores.append(f"{k}: cdn '{c.get('nombre')}' necesita versión")
        readme = raiz / "modulos" / k / "README.md"
        if not readme.is_file():
            errores.append(f"{k}: falta README.md")
            continue
        texto = readme.read_text(encoding="utf-8")
        hallados = _encabezados(texto)
        for e in ENCABEZADOS:
            if e not in hallados:
                errores.append(f"{k}: README falta '{e}'")
        presentes = [h for h in hallados if h in ENCABEZADOS]
        if all(e in hallados for e in ENCABEZADOS) and presentes != ENCABEZADOS:
            errores.append(f"{k}: README tiene los encabezados en otro orden")
        for h in hallados:
            if h not in ENCABEZADOS:
                errores.append(f"{k}: README tiene un encabezado que no es de la forma fija: '{h}'")
        partes = _partes(texto)
        if partes is not None:
            cabecera, seccion = partes
            ruta_icono = f"docs/imagenes/iconos/{k}.svg"
            if ruta_icono not in cabecera or not (raiz / ruta_icono).is_file():
                errores.append(f"{k}: sin ícono: la cabecera del README debe citar {ruta_icono} y el archivo debe existir")
            if not _imagen(seccion, raiz / "modulos" / k):
                errores.append(f"{k}: sin imagen en Qué hace: falta modulos/{k}/docs/captura.png citada o un bloque mermaid")
        if not all(x in texto for x in MARC_DEP):
            errores.append(f"{k}: README sin marcadores de dependencias")
        if not all(x in texto for x in MARC_INST):
            errores.append(f"{k}: README sin marcadores del bloque «A mano, paso a paso» en Instalar")
    errores += _ciclos(modulos)
    return errores


def _si(v) -> str:
    return "sí" if v else "no"


def tabla_modulo(m: dict) -> str:
    filas = ["| Qué | Tipo | Obligatorio | Versión | Para qué |", "|---|---|---|---|---|"]
    for d in m.get("depende_de", []):
        filas.append(f"| {d['modulo']} | módulo | {_si(d.get('obligatorio'))} | — | {d.get('para_que', '')} |")
    for r in m.get("runtimes", []):
        filas.append(f"| {r['nombre']} | runtime | sí | ≥ {r['minimo']} | {r.get('para_que', '')} |")
    for a in m.get("apt", []):
        filas.append(f"| {a['paquete']} | apt | {_si(a.get('obligatorio'))} | — | {a.get('para_que', '')} |")
    for p in m.get("pip", []):
        filas.append(f"| {p['paquete']} | pip | sí | {p['version']} | {p.get('para_que', '')} |")
    for n in m.get("npm", []):
        filas.append(f"| {n['paquete']} | npm | sí | {n['version']} | {n.get('para_que', '')} |")
    for d in m.get("docker", []):
        filas.append(f"| {d['imagen']} | docker | sí | {d['version']} | {d.get('para_que', '')} |")
    for c in m.get("cdn", []):
        filas.append(f"| {c['nombre']} | cdn | sí | {c['version']} | {c.get('url', '')} |")
    for s in m.get("servicios", []):
        para = s.get("para_que", "")
        if s.get("costo"):
            para += f" (costo: {s['costo']})"
        filas.append(f"| {s['nombre']} | servicio | {_si(s.get('obligatorio'))} | — | {para} |")
    if len(filas) == 2:
        filas.append("| (nada) | — | — | — | No depende de nada externo. |")
    return "\n".join(filas)


def bloque_instalar(m: dict, modulos: dict) -> str:
    """Bloque «A mano, paso a paso»: lo mismo que hace `bash instalar.sh <m>`, comando por comando."""
    import requisitos  # import tardío: requisitos importa este módulo
    k = m["nombre"]
    vers = requisitos.cargar_versiones(Path(__file__).resolve().parent.parent)
    previos = requisitos.orden(modulos, [k])[:-1]
    ln = ["**A mano, paso a paso** (es lo que hace `bash instalar.sh " + k + "`, sobre una Debian 13 recién instalada):", ""]
    cmds = []
    for p in previos:
        cmds += [f"# Primero el módulo '{p}', que este necesita:", f"bash instalar.sh {p}"]
    ps = requisitos.pasos(k, m, vers, arch="x64", sudo=True, node_actual=None,
                          env={"SIN_SYSTEMCTL": "0"}, usuario="$USER")
    for p in ps:
        cmds += [f"# {p['tipo']}", p["comando"]]
    cmds += ["# el instalador del módulo", f"sudo bash modulos/{k}/instalar.sh"]
    ln += ["```bash"] + cmds + ["```"]
    if not ps and not previos:
        ln += ["", "Este módulo no necesita instalar nada antes."]
    for s in m.get("servicios", []):
        ln += ["", f"Servicio externo {'obligatorio' if s.get('obligatorio') else 'opcional'}: "
                   f"[{s['nombre']}](../../docs/servicios/{s['nombre']}.md): {s.get('para_que', '')}."]
    return "\n".join(ln)


def tabla_raiz(modulos: dict) -> str:
    filas = ["| | Módulo | Qué hace | Corre en | Solo K2 | Depende de |", "|---|---|---|---|---|---|"]
    for k, m in modulos.items():
        deps = ", ".join(d["modulo"] + ("" if d.get("obligatorio") else " (opcional)")
                         for d in m.get("depende_de", [])) or "—"
        icono = f'<img src="docs/imagenes/iconos/{k}.svg" alt="" width="32" height="32">'
        filas.append(f"| {icono} | [{k}](modulos/{k}/README.md) | {m['resumen']} | {m['corre_en']} | {_si(m['solo_k2'])} | {deps} |")
    puertos = ["", "| Puerto | Protocolo | Módulo | Para qué |", "|---|---|---|---|"]
    hay = False
    for k, m in modulos.items():
        for p in m.get("puertos", []):
            hay = True
            puertos.append(f"| {p['puerto']} | {p['protocolo']} | {k} | {p.get('para_que', '')} |")
    if not hay:
        puertos.append("| — | — | — | Ningún módulo abre puertos. |")
    return "\n".join(filas + puertos)


def _entre(texto: str, marcas: tuple, cuerpo: str):
    ini, fin = marcas
    i, j = texto.find(ini), texto.find(fin)
    if i < 0 or j < i:
        return None
    return texto[: i + len(ini)] + "\n" + cuerpo + "\n" + texto[j:]


def renderizar(raiz: Path) -> dict:
    """Devuelve {ruta: texto esperado} de cada README con marcadores."""
    raiz = Path(raiz)
    mods = cargar(raiz)
    res = {}
    for k, m in mods.items():
        ruta = raiz / "modulos" / k / "README.md"
        if ruta.is_file():
            nuevo = _entre(ruta.read_text(encoding="utf-8"), MARC_DEP, tabla_modulo(m))
            if nuevo is not None:
                res[ruta] = _entre(nuevo, MARC_INST, bloque_instalar(m, mods)) or nuevo
    ruta = raiz / "README.md"
    if ruta.is_file():
        nuevo = _entre(ruta.read_text(encoding="utf-8"), MARC_RAIZ, tabla_raiz(mods))
        if nuevo is not None:
            res[ruta] = nuevo
    return res


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raiz = Path(__file__).resolve().parent.parent
    for a in args:
        if a.startswith("--raiz="):
            raiz = Path(a.split("=", 1)[1]).resolve()
    errores = validar(cargar(raiz), raiz)
    if errores:
        print("\n".join(errores))
        return 1
    esperado = renderizar(raiz)
    if "--check" in args:
        for ruta, texto in esperado.items():
            if ruta.read_text(encoding="utf-8") != texto:
                errores.append(f"{ruta.relative_to(raiz)}: tabla desfasada; corre herramientas/modulos.py")
        if errores:
            print("\n".join(errores))
            return 1
        print("MODULOS_OK")
        return 0
    for ruta, texto in esperado.items():
        if ruta.read_text(encoding="utf-8") != texto:
            ruta.write_text(texto, encoding="utf-8", newline="\n")
            print("escrito", ruta.relative_to(raiz))
    return 0


if __name__ == "__main__":
    sys.exit(main())
