"""Los scripts de copia y borrado de los módulos web (instalar.sh / desinstalar.sh de calculadora)."""
import subprocess
from pathlib import Path

MODULOS = Path(__file__).resolve().parents[2] / "modulos"


def sh(script, *args):
    return subprocess.run(["bash", str(MODULOS / "calculadora" / script), *args],
                          capture_output=True, text=True)


def test_copia_hermanas_y_repite_igual(tmp_path):
    d = tmp_path / "srv"
    assert sh("instalar.sh", str(d)).returncode == 0
    assert (d / "calculadora" / "index.html").is_file() and (d / "_comun" / "ui.js").is_file()
    assert not (d / "calculadora" / "tests").exists()
    antes = sorted(p.relative_to(d) for p in d.rglob("*") if p.is_file())
    assert sh("instalar.sh", str(d)).returncode == 0
    assert antes == sorted(p.relative_to(d) for p in d.rglob("*") if p.is_file())


def test_no_pisa_config_js_existente(tmp_path):
    d = tmp_path / "srv"
    sh("instalar.sh", str(d))
    (d / "calculadora" / "config.js").write_text("// del dueño\n")
    assert sh("instalar.sh", str(d)).returncode == 0
    assert (d / "calculadora" / "config.js").read_text() == "// del dueño\n"


def test_desinstala_deja_config_salvo_todo(tmp_path):
    d = tmp_path / "srv"
    sh("instalar.sh", str(d))
    (d / "calculadora" / "config.js").write_text("// del dueño\n")
    assert sh("desinstalar.sh", str(d)).returncode == 0
    assert [p.name for p in d.rglob("*") if p.is_file()] == ["config.js"]
    assert sh("desinstalar.sh", str(d), "--todo").returncode == 0
    assert not [p for p in d.rglob("*") if p.is_file()]


def test_comun_se_queda_si_otro_modulo_la_usa(tmp_path):
    d = tmp_path / "srv"
    sh("instalar.sh", str(d))
    (d / "otro").mkdir()
    (d / "otro" / "index.html").write_text('<script src="../_comun/ui.js"></script>')
    assert sh("desinstalar.sh", str(d)).returncode == 0
    assert not (d / "calculadora").exists() and (d / "_comun" / "ui.js").is_file()
    (d / "otro" / "index.html").unlink()
    assert sh("desinstalar.sh", str(d)).returncode == 0
    assert not (d / "_comun").exists()
