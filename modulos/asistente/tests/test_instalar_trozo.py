"""El instalador y el desinstalador dejan y quitan el trozo de nginx de la portada (solo si el tablero está instalado)."""
import os
import subprocess
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
NOMBRE = MOD.name


def _correr(script, raiz, log, bin_, **extra):
    env = {**os.environ, "RAIZ": str(raiz), "SIN_SYSTEMCTL": "1", "LOG": str(log), "PATH": f"{bin_}:{os.environ['PATH']}"}
    env.update(extra)
    if "SIN_DOCKER" not in extra:
        env.pop("SIN_DOCKER", None)
    return subprocess.run(["bash", str(MOD / script)], env=env, capture_output=True, text=True)


def _docker_falso(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    d = bin_ / "docker"
    d.write_text('#!/usr/bin/env bash\necho "docker $*" >> "$LOG"\nexit 0\n')
    d.chmod(0o755)
    return bin_


def _preparar(tmp_path):
    raiz, log = tmp_path / "raiz", tmp_path / "docker.log"
    log.write_text("")
    (raiz / "opt/ayunka/vigilante/k2asist").mkdir(parents=True)  # el asistente exige el vigilante instalado
    return raiz, log, _docker_falso(tmp_path)


def test_sin_tablero_no_deja_trozo(tmp_path):
    raiz, log, bin_ = _preparar(tmp_path)
    r = _correr("instalar.sh", raiz, log, bin_)
    assert r.returncode == 0, r.stderr
    assert not (raiz / "etc/ayunka/tablero.d").exists()
    assert "exec portada" not in log.read_text()


def test_con_tablero_deja_el_trozo_y_recarga(tmp_path):
    raiz, log, bin_ = _preparar(tmp_path)
    (raiz / "etc/ayunka/tablero.d").mkdir(parents=True)
    r = _correr("instalar.sh", raiz, log, bin_)
    assert r.returncode == 0, r.stderr
    assert (raiz / f"etc/ayunka/tablero.d/{NOMBRE}.conf").read_text() == (MOD / f"nginx/{NOMBRE}.conf").read_text()
    assert "docker exec portada nginx -s reload" in log.read_text().splitlines()


def test_sin_docker_copia_pero_no_recarga(tmp_path):
    raiz, log, bin_ = _preparar(tmp_path)
    (raiz / "etc/ayunka/tablero.d").mkdir(parents=True)
    r = _correr("instalar.sh", raiz, log, bin_, SIN_DOCKER="1")
    assert r.returncode == 0, r.stderr
    assert (raiz / f"etc/ayunka/tablero.d/{NOMBRE}.conf").exists()
    assert "exec portada" not in log.read_text()


def test_desinstalar_quita_el_trozo_y_recarga(tmp_path):
    raiz, log, bin_ = _preparar(tmp_path)
    (raiz / "etc/ayunka/tablero.d").mkdir(parents=True)
    assert _correr("instalar.sh", raiz, log, bin_).returncode == 0
    log.write_text("")
    r = _correr("desinstalar.sh", raiz, log, bin_)
    assert r.returncode == 0, r.stderr
    assert not (raiz / f"etc/ayunka/tablero.d/{NOMBRE}.conf").exists()
    assert "docker exec portada nginx -s reload" in log.read_text().splitlines()


def test_el_trozo_abre_la_pagina_del_rollo_por_la_portada():
    # El filtro-red cierra el 8090 en el Wi-Fi: el celular llega a /rollo por la portada (puerto 80).
    trozo = (MOD / f"nginx/{NOMBRE}.conf").read_text()
    for ruta in ("location = /rollo", "location = /api/rollo", "location = /api/rollo/nuevo",
                 "location = /api/rollos", "location = /api/catalogo"):
        assert ruta in trozo, ruta
    assert "proxy_set_header Host $http_host;" in trozo
