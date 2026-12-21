import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modulos import cargar, renderizar, tabla_modulo, tabla_raiz, validar  # noqa: E402

AQUI = Path(__file__).resolve().parent
OK = AQUI / "fixtures" / "modulos_ok"
MAL = AQUI / "fixtures" / "modulos_mal"
SCRIPT = AQUI.parent / "modulos.py"


def errores_mal():
    return validar(cargar(MAL), MAL)


def test_fixture_ok_no_tiene_errores():
    assert validar(cargar(OK), OK) == []


def test_dependencia_desconocida():
    assert any("depende de 'fantasma'" in e for e in errores_mal())


def test_ciclo_detectado():
    assert any("ciclo" in e for e in errores_mal())


def test_readme_sin_encabezado():
    assert any("falta '## Desinstalar'" in e for e in errores_mal())


def test_docker_latest_prohibido():
    assert any("latest" in e for e in errores_mal())


def test_npm_con_rango_prohibido():
    assert any("versión exacta" in e for e in errores_mal())


def test_tabla_modulo_lista_obligatorio_y_para_que():
    t = tabla_modulo(cargar(OK)["uno"])
    assert "| avisos | módulo | sí |" in t and "para recibir" in t


def test_tabla_raiz_lista_modulos_y_puertos():
    t = tabla_raiz(cargar(OK))
    assert "| | Módulo | Qué hace | Corre en | Solo K2 | Depende de |" in t
    assert '| <img src="docs/imagenes/iconos/uno.svg" alt="" width="32" height="32"> | [uno](modulos/uno/README.md) |' in t
    assert "| 8090 | tcp | uno |" in t


def test_renderizar_fixture_ok_ya_esta_al_dia():
    for ruta, texto in renderizar(OK).items():
        assert ruta.read_text(encoding="utf-8") == texto


def _cli(raiz, *args):
    return subprocess.run([sys.executable, str(SCRIPT), f"--raiz={raiz}", *args],
                          capture_output=True, text=True)


def test_check_ok(tmp_path):
    copia = tmp_path / "r"
    shutil.copytree(OK, copia)
    r = _cli(copia, "--check")
    assert r.returncode == 0 and "MODULOS_OK" in r.stdout


def test_check_detecta_readme_desfasado(tmp_path):
    copia = tmp_path / "r"
    shutil.copytree(OK, copia)
    readme = copia / "modulos" / "uno" / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").replace("| avisos | módulo | sí |", "| avisos | módulo | no |"),
                      encoding="utf-8")
    r = _cli(copia, "--check")
    assert r.returncode == 1 and "desfasada" in r.stdout


def test_check_con_errores_sale_1():
    r = _cli(MAL, "--check")
    assert r.returncode == 1 and "MODULOS_OK" not in r.stdout


def test_check_con_campos_faltantes_lista_errores_sin_traceback():
    incompleto = AQUI / "fixtures" / "modulos_incompleto"
    r = _cli(incompleto, "--check")
    assert r.returncode == 1
    assert "falta el campo 'resumen'" in r.stdout
    assert "falta el campo 'solo_k2'" in r.stdout
    assert "no tiene 'minimo'" in r.stdout and "no tiene 'modulo'" in r.stdout
    assert "Traceback" not in r.stderr


def _copia_ok(tmp_path):
    copia = tmp_path / "r"
    shutil.copytree(OK, copia)
    return copia


def _errores(copia):
    return validar(cargar(copia), copia)


def test_modulo_con_captura_y_con_mermaid_pasan(tmp_path):
    assert _errores(_copia_ok(tmp_path)) == []


def test_modulo_sin_icono_en_disco_falla(tmp_path):
    copia = _copia_ok(tmp_path)
    (copia / "docs" / "imagenes" / "iconos" / "uno.svg").unlink()
    assert any(e.startswith("uno: sin ícono") for e in _errores(copia))


def test_modulo_sin_icono_en_cabecera_falla(tmp_path):
    copia = _copia_ok(tmp_path)
    readme = copia / "modulos" / "avisos" / "README.md"
    texto = readme.read_text(encoding="utf-8").replace("iconos/avisos.svg", "iconos/otro.svg")
    readme.write_text(texto, encoding="utf-8")
    assert any(e.startswith("avisos: sin ícono") for e in _errores(copia))


def test_icono_despues_de_que_hace_no_cuenta(tmp_path):
    copia = _copia_ok(tmp_path)
    readme = copia / "modulos" / "avisos" / "README.md"
    texto = readme.read_text(encoding="utf-8").replace("iconos/avisos.svg", "iconos/otro.svg")
    texto += "\n![](../../docs/imagenes/iconos/avisos.svg)\n"
    readme.write_text(texto, encoding="utf-8")
    assert any(e.startswith("avisos: sin ícono") for e in _errores(copia))


def test_captura_citada_pero_ausente_falla(tmp_path):
    copia = _copia_ok(tmp_path)
    (copia / "modulos" / "uno" / "docs" / "captura.png").unlink()
    assert any(e.startswith("uno: sin imagen en Qué hace") for e in _errores(copia))


def test_que_hace_sin_imagen_falla(tmp_path):
    copia = _copia_ok(tmp_path)
    readme = copia / "modulos" / "avisos" / "README.md"
    texto = readme.read_text(encoding="utf-8")
    ini = texto.index("```mermaid")
    fin = texto.index("```\n", ini + 5) + 4
    readme.write_text(texto[:ini] + texto[fin:], encoding="utf-8")
    assert any(e.startswith("avisos: sin imagen en Qué hace") for e in _errores(copia))


def test_mermaid_fuera_de_que_hace_no_cuenta(tmp_path):
    copia = _copia_ok(tmp_path)
    readme = copia / "modulos" / "avisos" / "README.md"
    texto = readme.read_text(encoding="utf-8").replace("```mermaid", "```text")
    texto += "\n```mermaid\nflowchart LR\n```\n"
    readme.write_text(texto, encoding="utf-8")
    assert any(e.startswith("avisos: sin imagen en Qué hace") for e in _errores(copia))


def test_check_ok_sin_modulos(tmp_path):
    r = _cli(tmp_path, "--check")
    assert r.returncode == 0 and "MODULOS_OK" in r.stdout
