"""Pruebas del instalador raíz (instalar.sh + requisitos.py --instalar)."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERR = Path(__file__).resolve().parent.parent
RAIZ = HERR.parent
sys.path.insert(0, str(HERR))

import requisitos  # noqa: E402


def arbol(base):
    res = {}
    for p in sorted(Path(base).rglob("*")):
        if ".git" in p.parts or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
            continue
        res[str(p.relative_to(base))] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
    return res


def mod(nombre, deps=()):
    return {"nombre": nombre, "resumen": f"resumen de {nombre}", "corre_en": "pi", "solo_k2": False,
            "depende_de": [{"modulo": d, "obligatorio": o, "para_que": "x"} for d, o in deps],
            "runtimes": [], "apt": [], "pip": [], "npm": [], "docker": [], "cdn": [],
            "servicios": [], "puertos": [], "systemd": [], "secretos": []}


def test_orden_resuelve_obligatorias_primero():
    mods = {"a": mod("a", [("b", True), ("d", False)]), "b": mod("b", [("c", True)]),
            "c": mod("c"), "d": mod("d")}
    assert requisitos.orden(mods, ["a"]) == ["c", "b", "a"]
    assert requisitos.orden(mods, ["a", "d"]) == ["c", "b", "a", "d"]
    assert requisitos.orden(mods, ["b", "a"]) == ["c", "b", "a"]


def test_orden_modulo_inexistente():
    try:
        requisitos.orden({"a": mod("a")}, ["zzz"])
    except SystemExit as e:
        assert "no existe el módulo 'zzz'" in str(e.code)
    else:
        raise AssertionError("debió fallar")


def test_instalar_modulo_inexistente_sale_con_error(tmp_path):
    r = subprocess.run(["bash", str(RAIZ / "instalar.sh"), "--si", "nadie"],
                       capture_output=True, text=True, env={**os.environ, "RAIZ": str(tmp_path)})
    assert r.returncode != 0 and "no existe el módulo 'nadie'" in r.stderr


def test_plan_no_cambia_nada(tmp_path):
    antes_repo, antes_raiz = arbol(RAIZ), arbol(tmp_path)
    r = subprocess.run(["bash", str(RAIZ / "instalar.sh"), "--plan", "calculadora"],
                       capture_output=True, text=True, env={**os.environ, "RAIZ": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert "bash modulos/calculadora/instalar.sh" in r.stdout
    assert arbol(RAIZ) == antes_repo and arbol(tmp_path) == antes_raiz


def test_instala_calculadora_en_una_raiz(tmp_path):
    r = subprocess.run(["bash", str(RAIZ / "instalar.sh"), "--si", "calculadora"],
                       capture_output=True, text=True, env={**os.environ, "RAIZ": str(tmp_path)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "INSTALAR_OK calculadora" in r.stdout
    assert (tmp_path / "srv/portada/calculadora/index.html").is_file()
    assert "Configurar" in r.stdout and "Desinstalar" in r.stdout


def test_menu_lista_modulos_y_pide_confirmar(tmp_path):
    r = subprocess.run(["bash", str(RAIZ / "instalar.sh")], input="1\nn\n",
                       capture_output=True, text=True, env={**os.environ, "RAIZ": str(tmp_path)})
    assert "calculadora" in r.stdout and "navegador" in r.stdout
    assert "INSTALAR_OK" not in r.stdout
    assert not (tmp_path / "srv").exists()


def test_servicio_sin_pagina_falla_el_check(tmp_path):
    import modulos
    m = mod("a")
    m["servicios"] = [{"nombre": "fantasma", "obligatorio": False, "para_que": "x"}]
    errores = modulos.validar({"a": m}, tmp_path)
    assert "a: servicio sin página: fantasma" in errores


def test_bloque_a_mano_se_genera_dentro_de_instalar():
    import modulos
    mods = modulos.cargar(RAIZ)
    bloque = modulos.bloque_instalar(mods["calculadora"], mods)
    assert "sudo bash modulos/calculadora/instalar.sh" in bloque
    texto = (RAIZ / "modulos/calculadora/README.md").read_text(encoding="utf-8")
    assert bloque in texto and texto.index("## Instalar") < texto.index(modulos.MARC_INST[0]) < texto.index("## Configurar")


def test_scripts_de_docker_de_servicios(tmp_path):
    for s in ("spoolman", "ollama", "ntfy"):
        script = RAIZ / "docs" / "servicios" / s / "instalar.sh"
        assert (RAIZ / "docs" / "servicios" / f"{s}.md").is_file()
        assert ":latest" not in script.read_text(encoding="utf-8")
        env = {**os.environ, "RAIZ": str(tmp_path), "SIN_DOCKER": "1"}
        r1 = subprocess.run(["bash", str(script)], capture_output=True, text=True, env=env)
        assert r1.returncode == 0, r1.stderr
        assert "docker run -d --name " + s in r1.stdout and "--restart unless-stopped" in r1.stdout
        antes = arbol(tmp_path)
        assert subprocess.run(["bash", str(script)], capture_output=True, env=env).returncode == 0
        assert arbol(tmp_path) == antes
        q = subprocess.run(["bash", str(script), "--quitar", "--todo"], capture_output=True, text=True, env=env)
        assert q.returncode == 0 and "quitado" in q.stdout
        assert not any(p.is_file() for p in tmp_path.rglob("*"))
