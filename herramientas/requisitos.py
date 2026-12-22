#!/usr/bin/env python3
"""Instala lo que un módulo necesita de una Debian recién instalada.

modulo.json es el dueño de los requisitos; las versiones fijas viven en versiones.json.

Uso:
  python3 herramientas/requisitos.py <modulo> --plan      imprime los comandos, no cambia nada
  python3 herramientas/requisitos.py <modulo> --aplicar   los corre
  python3 herramientas/requisitos.py --docker [--plan]     instala solo Docker (con compose v2) de su repositorio oficial
  python3 herramientas/requisitos.py --orden <modulo>…   los módulos con sus dependencias obligatorias, en orden
  python3 herramientas/requisitos.py --instalar [--plan] [--si] [<modulo>…]
      menú (si no se nombra ninguno), resuelve dependencias obligatorias, instala los
      requisitos de cada módulo y corre su instalar.sh. Termina con INSTALAR_OK <módulos>.

Entorno: RAIZ (prefijo de destino), SIN_SYSTEMCTL=1, SIN_DOCKER=1 (no baja imágenes),
AYUNKA_NODE_TARBALL=<archivo> (usa ese tarball de Node en vez de bajarlo; el sha256 se verifica igual).
Solo biblioteca estándar.
"""
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modulos as _modulos  # noqa: E402


def cargar_versiones(repo: Path = REPO) -> dict:
    return json.loads((Path(repo) / "herramientas" / "versiones.json").read_text(encoding="utf-8"))


def _version(texto):
    nums = re.findall(r"\d+", str(texto or ""))
    return tuple(int(n) for n in nums[:3]) + (0,) * (3 - len(nums[:3]))


def node_instalado():
    """Versión de Node que hay en la máquina (texto) o None; None también si falta npm."""
    try:
        v = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=20)
        n = subprocess.run(["npm", "--version"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if v.returncode != 0 or n.returncode != 0:
        return None
    return v.stdout.strip().lstrip("v")


def arquitectura():
    return {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine(), "x64")


def _comando_node(vers: dict, sudo: str, raiz: str, env: dict) -> str:
    n = vers["node"]
    destino = shlex.quote(f"{raiz}/usr/local")
    sha = {a: d["sha256"] for a, d in n["archivos"].items()}
    arch = {a: d["archivo"] for a, d in n["archivos"].items()}
    local = env.get("AYUNKA_NODE_TARBALL")
    if local:
        obtener = f'cp {shlex.quote(local)} "$T"'
    else:
        obtener = f'curl -fsSL "{n["url"]}$F" -o "$T"'
    return (
        'case "$(uname -m)" in\n'
        f'  x86_64)  F={arch["x64"]}; S={sha["x64"]} ;;\n'
        f'  aarch64) F={arch["arm64"]}; S={sha["arm64"]} ;;\n'
        '  *) F=; S= ;;\n'
        'esac\n'
        # una sola cadena con &&: si falla algo (arquitectura, descarga o sha256) no corre lo siguiente,
        # y no usa exit para no cerrar la terminal de quien pega el bloque
        f'T="$(mktemp)" && [ -n "$F" ] && {obtener} && echo "$S  $T" | sha256sum -c - '
        f'&& {sudo}mkdir -p {destino} '
        f'&& {sudo}tar -xJf "$T" -C {destino} --strip-components=1 --no-same-owner '
        '&& rm -f "$T" '
        '|| { echo "No se instaló Node: falló la arquitectura, la descarga o el sha256." >&2; rm -f "$T"; false; }'
    )


def comprobar_clave(huella: str) -> str:
    """Shell que lee la clave en $K, la importa a un llavero temporal y deja SOLO la clave fijada,
    sin armadura, en $K.gpg. Falla si esa huella no está o si lo exportado no es exactamente una clave."""
    return (
        'G="$(mktemp -d)" && gpg --batch --quiet --homedir "$G" --import "$K" '
        f'&& gpg --batch --quiet --homedir "$G" --export {huella} > "$K.gpg" '
        '&& [ "$(gpg --show-keys --with-colons "$K.gpg" | grep -c "^pub:")" = 1 ] '
        f'&& [ "$(gpg --show-keys --with-colons "$K.gpg" | awk -F: \'/^fpr:/ {{print $10; exit}}\')" = "{huella}" ]'
    )


def _comando_docker(vers: dict, pre: str, env: dict, usuario, sudo: bool) -> str:
    d = vers["docker"]
    ls = [
        'if docker compose version 2>/dev/null | grep -Eq "version v?[2-9]"; then',
        '  echo "docker compose v2 ya está instalado"',
        'else',
        '  K="$(mktemp)" && ' + f'curl -fsSL {d["clave"]} -o "$K" \\',
        '  && ' + comprobar_clave(d["huella"]) + ' \\',
        f'  && {pre}install -m 0755 -d /etc/apt/keyrings \\',
        f'  && {pre}install -m 0644 "$K.gpg" /etc/apt/keyrings/docker.gpg \\',
        f'  && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] {d["repositorio"]} $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | {pre}tee /etc/apt/sources.list.d/docker.list >/dev/null \\',
        f'  && {pre}apt-get update && {pre}apt-get install -y --no-install-recommends ' + " ".join(d["paquetes"]) + ' \\',
        '  && rm -rf "$K" "$K.gpg" "$G" \\',
        '  || { echo "No se instaló Docker: la clave no coincide con la huella fijada o falló un paso." >&2; rm -rf "$K" "$K.gpg" "$G"; false; }',
        'fi',
    ]
    if env.get("SIN_SYSTEMCTL") != "1":
        ls.append(f"{pre}systemctl enable --now docker")
    if usuario and usuario != "root" and sudo:
        ls.append(f"{pre}usermod -aG docker {usuario}")
    return "\n".join(ls)


def pasos(nombre: str, m: dict, vers: dict, *, arch=None, sudo=False, node_actual="auto",
          env=None, usuario=None) -> list:
    """Lista ordenada de {"tipo", "comando"}: apt, node, docker, pip, npm, imagen."""
    env = os.environ if env is None else env
    pre = "sudo " if sudo else ""
    raiz = env.get("RAIZ", "")
    if node_actual == "auto":
        node_actual = node_instalado()

    runtimes = {r["nombre"]: r for r in m.get("runtimes", [])}
    quiere_node = "node" in runtimes or bool(m.get("npm"))
    minimo = _version(runtimes["node"]["minimo"]) if "node" in runtimes else (0, 0, 0)
    pone_node = quiere_node and (node_actual is None or _version(node_actual) < minimo)
    if pone_node and _version(vers["node"]["version"]) < minimo:
        raise SystemExit(f"versiones.json trae Node {vers['node']['version']}, menos que el mínimo de {nombre}")

    paquetes = [a["paquete"] for a in m.get("apt", []) if a.get("obligatorio", True)]
    for r in runtimes.values():
        p = vers["apt_por_runtime"].get(r["nombre"])
        if p:
            paquetes.append(p)
    if pone_node:
        paquetes += vers["apt_para_node"]
    if m.get("pip"):
        paquetes += vers["apt_para_pip"]
    if m.get("docker"):
        paquetes += vers["docker"]["apt_previos"]
    paquetes = list(dict.fromkeys(paquetes))

    res = []
    if paquetes or m.get("docker"):
        cmd = f"{pre}apt-get update"
        if paquetes:
            cmd += f" && {pre}apt-get install -y --no-install-recommends " + " ".join(paquetes)
        res.append({"tipo": "apt", "comando": cmd})
    if pone_node:
        res.append({"tipo": "node", "comando": _comando_node(vers, pre, raiz, env)})
    if m.get("docker"):
        if usuario is None:
            usuario = os.environ.get("SUDO_USER") or os.environ.get("USER") or ""
        cmd = _comando_docker(vers, pre, env, usuario, sudo)
        res.append({"tipo": "docker", "comando": cmd})
    if m.get("pip"):
        venv = f"{raiz}/opt/ayunka/{nombre}/venv"
        libs = " ".join(f"{p['paquete']}=={p['version']}" for p in m["pip"])
        res.append({"tipo": "pip", "comando":
                    f"{pre}mkdir -p {raiz}/opt/ayunka/{nombre} && {pre}python3 -m venv {venv}"
                    f" && {pre}{venv}/bin/pip install {libs}"})
    if m.get("npm"):
        res.append({"tipo": "npm", "comando": f"(cd modulos/{nombre} && npm ci)"})
    for d in m.get("docker", []):
        res.append({"tipo": "imagen", "comando": f"{pre}docker pull {d['imagen']}:{d['version']}"})
    return res


def orden(mods: dict, pedidos: list) -> list:
    """Los módulos pedidos más sus dependencias obligatorias, cada dependencia antes de quien la usa."""
    res, vistos = [], set()

    def visita(n):
        if n not in mods:
            raise SystemExit(f"no existe el módulo '{n}'. Módulos: {', '.join(mods)}")
        if n in vistos:
            return
        vistos.add(n)
        for d in mods[n].get("depende_de", []):
            if d.get("obligatorio"):
                visita(d["modulo"])
        res.append(n)

    for p in pedidos:
        visita(p)
    return res


def _sudo():
    return hasattr(os, "geteuid") and os.geteuid() != 0


# Lo que los instaladores de los módulos leen del entorno, más el proxy. Se nombra una por una: sudo-rs
# (el sudo de Ubuntu 26.04) ignora `sudo -E` y el instalador perdía RAIZ.
CONSERVAR = ("RAIZ", "SIN_SYSTEMCTL", "SIN_DOCKER",
             "http_proxy", "https_proxy", "no_proxy", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY")


def _con_sudo():
    """El prefijo para correr un instalador de módulo: vacío como root, sudo con las variables nombradas si no."""
    return ["sudo", "--preserve-env=" + ",".join(CONSERVAR)] if _sudo() else []


def exigir_sudo(euid=None, que=None):
    """Si no eres root y no hay sudo, para con un mensaje que dice cómo conseguirlo."""
    euid = os.geteuid() if euid is None else euid
    que = shutil.which if que is None else que
    if euid != 0 and not que("sudo"):
        raise SystemExit(
            "Esto necesita permisos de administrador y no encuentro `sudo` (una Debian instalada con clave de root "
            "no lo trae). Elige una:\n"
            "  a) entra como root con `su -` y repite el comando desde ahí, o\n"
            "  b) instala sudo: `su -c 'apt-get install -y sudo'`, agrega tu usuario con "
            "`su -c 'usermod -aG sudo <tu-usuario>'`, cierra la sesión, vuelve a entrar y repite el comando.")


def _imprimir(nombre, lista, extra):
    print(f"# módulo {nombre}")
    if not lista:
        print("# (no necesita instalar nada antes)")
    for p in lista:
        print(f"# [{p['tipo']}]")
        print(p["comando"])
    print(extra)


def _secciones(repo, nombre):
    """Cuerpo de Configurar, Probar que funciona y Desinstalar del README del módulo."""
    ruta = Path(repo) / "modulos" / nombre / "README.md"
    if not ruta.is_file():
        return []
    res, actual = [], None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            actual = linea[3:].strip() if linea[3:].strip() in ("Configurar", "Probar que funciona", "Desinstalar") else None
            if actual:
                res.append((actual, []))
        elif actual:
            res[-1][1].append(linea)
    return [(t, "\n".join(c).strip()) for t, c in res]


def _recorte(cuerpo, tope=14):
    """Las primeras `tope` líneas; si el corte cae dentro de un bloque de código, sigue hasta cerrarlo."""
    res, abierto = [], False
    for linea in cuerpo.splitlines():
        if len(res) >= tope and not abierto:
            break
        res.append(linea)
        if linea.lstrip().startswith("```"):
            abierto = not abierto
    return "\n".join(res)


def _aplicar(lista):
    for p in lista:
        if p["tipo"] == "imagen" and os.environ.get("SIN_DOCKER") == "1":
            print(f"(SIN_DOCKER=1) no se corre: {p['comando']}")
            continue
        print(f"+ [{p['tipo']}]")
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", p["comando"]], cwd=REPO)
        if r.returncode != 0:
            raise SystemExit(f"falló el paso {p['tipo']}: {p['comando'].splitlines()[0]}")


def menu(mods, entrada=input):
    print("Módulos disponibles:")
    nombres = list(mods)
    for i, k in enumerate(nombres, 1):
        print(f"  {i}) {k}: {mods[k]['resumen']} [corre en: {mods[k]['corre_en']}]")
    try:
        resp = entrada("Escribe los números de los que quieres, separados por espacios: ")
    except EOFError:
        raise SystemExit("no hay respuesta; di los módulos: bash instalar.sh <módulo>…")
    elegidos = []
    for t in resp.split():
        if not t.isdigit() or not 1 <= int(t) <= len(nombres):
            raise SystemExit(f"'{t}' no es un número de la lista")
        elegidos.append(nombres[int(t) - 1])
    if not elegidos:
        raise SystemExit("no elegiste ningún módulo")
    return elegidos


def instalar(args, repo=REPO):
    for a in args:
        if a.startswith("--") and a not in ("--plan", "--si"):
            raise SystemExit(f"bandera desconocida: {a} (las que hay: --plan, --si, --raiz=)")
    plan, si = "--plan" in args, "--si" in args
    pedidos = [a for a in args if not a.startswith("--")]
    mods = _modulos.cargar(repo)
    if not pedidos:
        if si:
            raise SystemExit("con --si hay que nombrar los módulos: bash instalar.sh --si <módulo>…")
        pedidos = menu(mods)
    lista = orden(mods, pedidos)
    vers = cargar_versiones(repo)
    print("Plan: " + " → ".join(lista))
    node = node_instalado()
    todos = []
    for k in lista:
        ps = pasos(k, mods[k], vers, arch=arquitectura(), sudo=_sudo(), node_actual=node)
        if any(p["tipo"] == "node" for p in ps):
            node = vers["node"]["version"]
        propio = Path(repo) / "modulos" / k / "instalar.sh"
        extra = " ".join(_con_sudo() + ["bash", f"modulos/{k}/instalar.sh"]) if propio.is_file() else f"# {k} no trae instalar.sh: sigue su README"
        _imprimir(k, ps, extra)
        for a in mods[k].get("apt", []):
            if not a.get("obligatorio", True):
                print(f"# paquete opcional, no se instala solo: {a['paquete']} ({a.get('para_que', '')}); "
                      f"sudo apt-get install -y {a['paquete']}")
        for s in mods[k].get("servicios", []):
            print(f"# servicio externo {'obligatorio' if s.get('obligatorio') else 'opcional'}: "
                  f"{s['nombre']} ({s.get('para_que', '')}); ver docs/servicios/{s['nombre']}.md")
        todos.append((k, ps, propio.is_file()))
    if plan:
        print("PLAN_OK " + " ".join(lista))
        return 0
    exigir_sudo()
    if not si:
        try:
            if input("¿Instalo todo esto? [s/N] ").strip().lower() not in ("s", "si", "sí", "y", "yes"):
                print("No se instaló nada.")
                return 0
        except EOFError:
            raise SystemExit("no hay respuesta; usa --si para no preguntar")
    for k, _, tiene in todos:
        ps = pasos(k, mods[k], vers, arch=arquitectura(), sudo=_sudo())
        print(f"== {k}")
        _aplicar(ps)
        if tiene:
            # Con env y después de sudo, que limpia el entorno; no como argumento: algunos usan $1 de destino.
            sin_preguntas = ["env", "AYUNKA_SI=1"] if si else []
            r = subprocess.run(_con_sudo() + sin_preguntas + ["bash", f"modulos/{k}/instalar.sh"], cwd=repo)
            if r.returncode != 0:
                raise SystemExit(f"falló modulos/{k}/instalar.sh")
    print("INSTALAR_OK " + " ".join(lista))
    for k, _, _ in todos:
        for titulo, cuerpo in _secciones(repo, k):
            print(f"\n--- {k}: {titulo}\n" + _recorte(cuerpo))
    return 0


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # hacia un archivo, el plan no debe salir después de apt
    args = sys.argv[1:] if argv is None else argv
    repo = REPO
    for a in args:
        if a.startswith("--raiz="):
            repo = Path(a.split("=", 1)[1]).resolve()
    args = [a for a in args if not a.startswith("--raiz=")]
    if "--docker" in args:  # solo Docker (para los scripts de docs/servicios/)
        ps = [p for p in pasos("docker", {"docker": [{"imagen": "x", "version": "1"}]}, cargar_versiones(repo),
                               sudo=_sudo()) if p["tipo"] in ("apt", "docker")]
        if "--plan" in args:
            for p in ps:
                print(p["comando"])
        else:
            exigir_sudo()
            _aplicar(ps)
        return 0
    if "--orden" in args:
        print(" ".join(orden(_modulos.cargar(repo), [a for a in args if not a.startswith("--")])))
        return 0
    if "--instalar" in args:
        return instalar([a for a in args if a != "--instalar"], repo)
    nombres = [a for a in args if not a.startswith("--")]
    if len(nombres) != 1 or not ({"--plan", "--aplicar"} & set(args)):
        print(__doc__)
        return 2
    mods = _modulos.cargar(repo)
    if nombres[0] not in mods:
        print(f"no existe el módulo '{nombres[0]}'", file=sys.stderr)
        return 1
    ps = pasos(nombres[0], mods[nombres[0]], cargar_versiones(repo), arch=arquitectura(), sudo=_sudo())
    if "--plan" in args:
        for p in ps:
            print(p["comando"])
    else:
        exigir_sudo()
        _aplicar(ps)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(1)
        raise
