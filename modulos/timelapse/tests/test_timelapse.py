"""Pruebas de timelapse.py: configuración desde el .env, nombre de la carpeta y armado del video."""
import os
import re
import sys

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
os.environ["TIMELAPSE_ENV"] = os.path.join(AQUI, "no-existe.env")  # que el import no lea el de esta máquina

import timelapse  # noqa: E402


def test_env_por_defecto(tmp_path):
    cfg = timelapse.leer_config(str(tmp_path / "no-existe.env"), {})
    assert cfg == {
        "MOONRAKER": "http://192.0.2.10:4408",
        "FOTO": "http://localhost:1984/api/frame.jpeg?src=k2",
        "BASE": "/srv/portada/timelapse",
        "CADA": 60,
        "CADA_CAPA1": 15,
    }


def test_env_del_archivo_pisa_el_defecto(tmp_path):
    env = tmp_path / "timelapse.env"
    env.write_text('# comentario\nMOONRAKER=http://192.0.2.99:7125\nBASE="/tmp/fotos"\nCADA=30\n\nruido sin igual\n',
                   encoding="utf-8")
    cfg = timelapse.leer_config(str(env), {})
    assert cfg["MOONRAKER"] == "http://192.0.2.99:7125"
    assert cfg["BASE"] == "/tmp/fotos"
    assert cfg["CADA"] == 30
    assert cfg["CADA_CAPA1"] == 15  # lo que el archivo no dice queda en su valor de siempre


def test_entorno_manda_sobre_el_archivo(tmp_path):
    env = tmp_path / "timelapse.env"
    env.write_text("CADA=30\n", encoding="utf-8")
    assert timelapse.leer_config(str(env), {"CADA": "45"})["CADA"] == 45


def test_numero_malo_cae_al_defecto(tmp_path):
    env = tmp_path / "timelapse.env"
    env.write_text("CADA=mucho\nCADA_CAPA1=0\n", encoding="utf-8")
    cfg = timelapse.leer_config(str(env), {})
    assert cfg["CADA"] == 60 and cfg["CADA_CAPA1"] == 15


def test_nombre_saneado_y_con_fecha():
    n = timelapse.nombre("Mi pieza (v2) ñandú.gcode")
    assert re.match(r"^\d{4}-\d{2}-\d{2}_\d{4}_Mi_pieza_v2_and_.*$", n)
    assert "gcode" not in n and " " not in n
    assert len(timelapse.nombre("x" * 90 + ".gcode")) == len("2026-01-01_0000_") + 60


def test_armar_con_menos_de_5_fotos_no_hace_video(tmp_path, monkeypatch):
    carpeta = tmp_path / "trabajo"
    carpeta.mkdir()
    for i in range(4):
        (carpeta / f"{i:05d}.jpg").write_bytes(b"x")
    monkeypatch.setattr(timelapse.subprocess, "run", lambda *a, **k: pytest.fail("no debía llamar a ffmpeg"))
    timelapse.armar(str(carpeta))
    assert not (tmp_path / "trabajo.mp4").exists()
    assert not (carpeta / "lista.txt").exists()


def test_armar_con_5_fotos_llama_a_ffmpeg_y_limpia_la_lista(tmp_path, monkeypatch):
    carpeta = tmp_path / "trabajo"
    carpeta.mkdir()
    for i in range(5):
        (carpeta / f"{i:05d}.jpg").write_bytes(b"x")
    visto = {}

    def falso(cmd, check=False):
        visto["cmd"] = cmd
        with open(cmd[cmd.index("-i") + 1], encoding="utf-8") as f:
            visto["lista"] = f.read()
        return None

    monkeypatch.setattr(timelapse.subprocess, "run", falso)
    timelapse.armar(str(carpeta))
    assert visto["cmd"][0] == "ffmpeg" and visto["cmd"][-1] == str(carpeta) + ".mp4"
    assert visto["lista"].count("file '") == 5
    assert not (carpeta / "lista.txt").exists()


def test_env_sin_permiso_avisa_y_no_calla(tmp_path, capsys):
    """Si el archivo existe pero no se puede leer (modo 600 sin sudo), lo dice en vez de usar los defectos callado."""
    cfg = timelapse.leer_config(str(tmp_path), {})  # una carpeta: open() falla con un OSError que no es «no existe»
    assert cfg["CADA"] == 60
    err = capsys.readouterr().err
    assert str(tmp_path) in err and "sudo" in err


def test_env_sin_permiso_pero_ya_en_el_entorno_no_avisa(tmp_path, capsys):
    """Como servicio, systemd ya cargó el archivo (EnvironmentFile): no leerlo de nuevo no es un problema."""
    cfg = timelapse.leer_config(str(tmp_path), {"MOONRAKER": "http://192.0.2.99:7125"})
    assert cfg["MOONRAKER"] == "http://192.0.2.99:7125"
    assert capsys.readouterr().err == ""


def test_env_que_no_existe_no_avisa(tmp_path, capsys):
    timelapse.leer_config(str(tmp_path / "no-existe.env"), {})
    assert capsys.readouterr().err == ""
