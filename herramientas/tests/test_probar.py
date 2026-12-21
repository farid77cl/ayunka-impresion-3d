"""Pruebas de las dos herramientas de verificación, sobre módulos y páginas de ejemplo."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
HERR = RAIZ / "herramientas"
FIX = HERR / "tests" / "fixtures"

hay_docker = os.path.exists("/var/run/docker.sock")
sin_docker = pytest.mark.skipif(not hay_docker, reason="no hay socket de Docker (/var/run/docker.sock)")
hay_node = shutil.which("node") is not None
sin_node = pytest.mark.skipif(not hay_node, reason="no hay node en el PATH")


def instalacion(ruta):
    return subprocess.run(["bash", str(HERR / "probar_instalacion.sh"), str(ruta)],
                          capture_output=True, text=True, timeout=600)


def navegador(modulo, raiz, vista="-"):
    return subprocess.run(["node", str(HERR / "probar_navegador.mjs"), modulo, vista, "--raiz", str(raiz)],
                          capture_output=True, text=True, timeout=120)


def copia(tmp_path):
    destino = tmp_path / "modulo_prueba"
    shutil.copytree(FIX / "modulo_prueba", destino)
    return destino


@sin_docker
def test_instalacion_limpia_ok():
    r = instalacion(FIX / "modulo_prueba")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "INSTALACION_OK modulo_prueba" in r.stdout


@sin_docker
def test_instalador_que_pisa_la_configuracion_falla(tmp_path):
    m = copia(tmp_path)
    s = m / "instalar.sh"
    s.write_text(s.read_text().replace('[ -e "$CONF/config.env" ] || cp', "cp"))
    r = instalacion(m)
    assert r.returncode != 0
    assert "pisó la configuración" in r.stdout + r.stderr
    assert "INSTALACION_OK" not in r.stdout


def copia_con_tests(tmp_path, nombre, contenido):
    m = copia(tmp_path)
    shutil.rmtree(m / "tests")
    (m / "tests").mkdir()
    (m / "tests" / nombre).write_text(contenido)
    return m


@sin_docker
def test_test_de_bash_se_corre_dentro_del_contenedor(tmp_path):
    m = copia_con_tests(tmp_path, "uno.test.sh", 'echo "BASH_TEST_CORRIO"\npython3 -c "print(1)" && command -v curl >/dev/null\n')
    r = instalacion(m)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "INSTALACION_OK modulo_prueba" in r.stdout
    assert "no tiene tests" not in r.stdout + r.stderr


@sin_docker
def test_test_de_bash_que_falla_hace_fallar_la_instalacion(tmp_path):
    m = copia_con_tests(tmp_path, "uno.test.sh", "echo ROJO_DE_BASH\nexit 1\n")
    r = instalacion(m)
    assert r.returncode != 0
    assert "falla el test de bash tests/uno.test.sh" in r.stdout + r.stderr
    assert "INSTALACION_OK" not in r.stdout


@sin_docker
def test_archivo_de_tests_que_no_se_reconoce_falla_en_voz_alta(tmp_path):
    m = copia_con_tests(tmp_path, "prueba.rb", "puts 1\n")
    r = instalacion(m)
    assert r.returncode != 0
    assert "no sabe correr" in r.stdout + r.stderr
    assert "INSTALACION_OK" not in r.stdout


@sin_docker
def test_desinstalador_que_deja_archivos_falla(tmp_path):
    m = copia(tmp_path)
    s = m / "desinstalar.sh"
    s.write_text(s.read_text().replace('rm -rf "$RAIZ/opt/ayunka/modulo_prueba"\n', ""))
    r = instalacion(m)
    assert r.returncode != 0
    assert "desinstalar.sh --todo dejó archivos" in r.stdout + r.stderr
    assert "INSTALACION_OK" not in r.stdout


@sin_node
def test_navegador_ok():
    r = navegador("pagina_ok", FIX / "navegador_ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NAVEGADOR_OK pagina_ok" in r.stdout


@sin_node
def test_navegador_con_error_de_consola_falla():
    r = navegador("pagina_mal", FIX / "navegador_mal")
    assert r.returncode != 0
    assert "NAVEGADOR_OK" not in r.stdout
    assert "error de consola" in r.stdout + r.stderr


@sin_node
def test_navegador_sin_config_js_arranca():
    r = navegador("pagina_cfg", FIX / "navegador_ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NAVEGADOR_OK pagina_cfg" in r.stdout


def capturas(modulo, raiz):
    return subprocess.run(["node", str(HERR / "capturas.mjs"), modulo, "--raiz", str(raiz)],
                          capture_output=True, text=True, timeout=120)


def tamano_png(ruta):
    cab = ruta.read_bytes()[:24]
    assert cab[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(cab[16:20], "big"), int.from_bytes(cab[20:24], "big")


def copia_capturas(tmp_path):
    destino = tmp_path / "modulos"
    shutil.copytree(FIX / "capturas_ok", destino)
    return destino


@sin_node
def test_captura_escribe_png_de_2560_por_1600_con_fecha_fija(tmp_path):
    raiz = copia_capturas(tmp_path)
    r = capturas("pagina_fecha", raiz)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CAPTURA_OK pagina_fecha" in r.stdout
    assert tamano_png(raiz / "pagina_fecha" / "docs" / "captura.png") == (2560, 1600)


@sin_node
def test_captura_corre_datos_de_ejemplo_antes_de_cargar(tmp_path):
    raiz = copia_capturas(tmp_path)
    r = capturas("pagina_datos", raiz)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CAPTURA_OK pagina_datos" in r.stdout


@sin_node
def test_captura_se_niega_con_config_js_real(tmp_path):
    raiz = copia_capturas(tmp_path)
    (raiz / "pagina_fecha" / "config.js").write_text("window.CONFIG = {};\n", encoding="utf-8")
    r = capturas("pagina_fecha", raiz)
    assert r.returncode != 0
    assert "CAPTURA_OK" not in r.stdout
    assert "config.js" in r.stdout + r.stderr
    assert not (raiz / "pagina_fecha" / "docs" / "captura.png").exists()


@sin_docker
def test_instalacion_con_descargas_reales_node_pip_y_compose():
    """Node 22 y pip bajados de verdad, Docker de su repositorio oficial con compose v2 o más nuevo."""
    r = instalacion(FIX / "modulo_descargas")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "INSTALACION_OK modulo_descargas" in r.stdout


@sin_docker
def test_instalacion_como_usuario_normal_con_sudo():
    """Una persona de verdad no es root: la calculadora se instala igual (el instalador del módulo va con sudo)."""
    r = subprocess.run(["bash", str(HERR / "probar_instalacion.sh"), "calculadora", "--sin-root"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "INSTALACION_OK calculadora" in r.stdout and "usuario 'prueba'" in r.stdout


@sin_node
def test_captura_espera_a_captura_lista(tmp_path):
    raiz = copia_capturas(tmp_path)
    r = capturas("pagina_lista", raiz)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CAPTURA_OK pagina_lista" in r.stdout


@sin_node
def test_captura_falla_si_captura_lista_nunca_se_cumple(tmp_path):
    raiz = copia_capturas(tmp_path)
    r = capturas("pagina_nunca_lista", raiz)
    assert r.returncode != 0
    assert "CAPTURA_LISTA" in r.stdout
    assert "CAPTURA_OK" not in r.stdout
    assert not (raiz / "pagina_nunca_lista" / "docs" / "captura.png").exists()
