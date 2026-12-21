import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from privacidad import (  # noqa: E402
    cargar_lista,
    revisar_arbol,
    revisar_historial,
    revisar_texto,
)

SCRIPT = Path(__file__).resolve().parent.parent / "privacidad.py"


# Los positivos se arman concatenando: así la revisión del propio árbol da 0 sin excepciones.
@pytest.mark.parametrize("tipo,texto", [
    ("ip_privada", "host 10." + "1.2.3"),
    ("ip_privada", "host 172." + "20.0.1"),
    ("ip_privada", "host 192." + "168.1.5"),
    ("ip_cgnat", "100." + "80.1.2"),
    ("email", "a@" + "b.com"),
    ("supabase_url", "https://abcdefghijklmnopqrst" + ".supabase.co"),
    ("llave_supabase", "sb_" + "publishable_ABCDEFGHIJKL"),
    ("jwt", "eyJ" + "abcdefghijk.abcdefghijk"),
    ("ntfy_topico", "https://ntfy" + ".sh/mi-topico-123"),
    ("tailnet", "x.tail1234.ts" + ".net"),
    ("ruta_usuario", "C:\\" + "Users\\alguien\\x"),
    ("ruta_usuario", "/ho" + "me/alguien/x"),
])
def test_patron_detecta(tipo, texto):
    assert [h.tipo for h in revisar_texto(texto, "f", [])] == [tipo]


def test_home_generico_de_contenedor():
    # /home/app/ es el hogar genérico de las imágenes (ruta pública de Spoolman); cualquier otro /home/<nombre>/ se marca.
    assert revisar_texto("/ho" + "me/app/.local/share/spoolman", "f", []) == []
    assert [h.tipo for h in revisar_texto("/ho" + "me/application/x", "f", [])] == ["ruta_usuario"]
    assert [h.tipo for h in revisar_texto("/ho" + "me/alguien/x", "f", [])] == ["ruta_usuario"]


def test_ejemplos_permitidos():
    texto = ("192.0.2.10 198.51.100.7 203.0.113.9 127.0.0.1 mi-pi.local "
             "tu-proyecto.supabase.co https://tu-proyecto.supabase.co tu-llave-publica "
             "ntfy.sh/tu-topico-secreto /home/pi/x x@ejemplo.cl 1+x@users.noreply.github.com "
             "https://tu-n8n.ejemplo/webhook/historial 172.32.0.1 11.1.1.1")
    assert revisar_texto(texto, "f", []) == []


def test_version_con_arroba_no_es_email():
    assert revisar_texto("https://cdn.ejemplo/lib@1.0.0.js", "f", []) == []


def test_hallazgo_con_linea_y_sin_valor():
    h = revisar_texto("ok\nhost 10." + "9.9.9\n", "a.txt", [])
    assert h[0].ruta == "a.txt" and h[0].linea == 2
    assert "10." not in repr(h)


def test_cargar_lista(tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("# comentario\n\nSecreto Uno\n  otro  \n", encoding="utf-8")
    assert cargar_lista(f) == ["secreto uno", "otro"]


def test_lista_sin_distinguir_mayusculas():
    h = revisar_texto("hola VALORLISTA aquí", "f", ["valorlista"])
    assert [x.tipo for x in h] == ["lista"]


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@ejemplo.cl",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@ejemplo.cl",
                        "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(cwd)})


def repo(tmp_path):
    git(tmp_path, "init", "-q")
    return tmp_path


def test_lista_privada_sin_mostrar_valor(tmp_path, capsys):
    r = repo(tmp_path)
    (r / "a.txt").write_text("hola ValorSecretoXyz fin\n", encoding="utf-8")
    git(r, "add", "a.txt")
    lista = tmp_path.parent / (tmp_path.name + "_lista.txt")
    lista.write_text("valorsecretoxyz\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), "--raiz", str(r), "--lista", str(lista)],
                       capture_output=True, text=True)
    assert p.returncode == 1
    assert "a.txt:1 lista" in p.stdout and "1 hallazgos" in p.stdout
    assert "secreto" not in (p.stdout + p.stderr).lower()


def test_lista_inexistente_sale_2(tmp_path):
    p = subprocess.run([sys.executable, str(SCRIPT), "--lista", str(tmp_path / "no.txt")],
                       capture_output=True, text=True)
    assert p.returncode == 2 and p.stderr.strip()


def test_ok_imprime_privacidad_ok(tmp_path):
    r = repo(tmp_path)
    (r / "a.txt").write_text("nada\n", encoding="utf-8")
    git(r, "add", "a.txt")
    p = subprocess.run([sys.executable, str(SCRIPT), "--raiz", str(r), "--historial"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.strip() == "PRIVACIDAD_OK"


def test_3mf_con_metadatos_detectado(tmp_path):
    r = repo(tmp_path)
    with zipfile.ZipFile(r / "m.3mf", "w") as z:
        z.writestr("3D/3dmodel.model", '<model><metadata name="Designer">ValorLista</metadata></model>')
        z.writestr("Metadata/x.png", b"\x89PNG\x00\x00binario")
    git(r, "add", "m.3mf")
    h = revisar_arbol(r, ["valorlista"])
    assert [x.tipo for x in h] == ["lista"]
    assert h[0].ruta.startswith("m.3mf")


def test_zip_anidado_en_carpeta(tmp_path):
    r = repo(tmp_path)
    (r / "d").mkdir()
    with zipfile.ZipFile(r / "d" / "a.zip", "w") as z:
        z.writestr("x/y.txt", "C:\\" + "Users\\yo\\z")
    git(r, "add", "d/a.zip")
    assert [x.tipo for x in revisar_arbol(r, [])] == ["ruta_usuario"]


def test_historial_encuentra_valor_borrado(tmp_path):
    r = repo(tmp_path)
    (r / "a.txt").write_text("ip 10." + "0.0.5\n", encoding="utf-8")
    git(r, "add", "a.txt")
    git(r, "commit", "-qm", "uno")
    (r / "a.txt").write_text("limpio\n", encoding="utf-8")
    git(r, "add", "a.txt")
    git(r, "commit", "-qm", "dos")
    assert revisar_arbol(r, []) == []
    h = revisar_historial(r, [])
    assert [x.tipo for x in h] == ["ip_privada"]


def test_zip_falso_se_revisa_como_texto(tmp_path):
    r = repo(tmp_path)
    (r / "x.zip").write_text("ip 10." + "4.4.4\n", encoding="utf-8")
    git(r, "add", "x.zip")
    assert [h.tipo for h in revisar_arbol(r, [])] == ["ip_privada"]


def _zip_bytes(nombre, contenido):
    import io
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nombre, contenido)
    return b.getvalue()


def test_miembro_corrupto_es_ilegible():
    from privacidad import revisar_bytes
    datos = bytearray(_zip_bytes("a.txt", "hola mundo " * 50))
    datos[37:41] = b"\xff" * 4  # daña los datos comprimidos
    h = revisar_bytes(bytes(datos), "m.zip", [])
    assert [x.tipo for x in h] == ["miembro_ilegible"]


def test_miembro_cifrado_es_ilegible():
    from privacidad import revisar_bytes
    datos = bytearray(_zip_bytes("a.txt", "secreto"))
    i = datos.index(b"PK\x01\x02")
    datos[i + 8] |= 1  # bandera de cifrado en el directorio central
    j = datos.index(b"PK\x03\x04")
    datos[j + 6] |= 1
    h = revisar_bytes(bytes(datos), "m.zip", [])
    assert [x.tipo for x in h] == ["miembro_ilegible"]


def test_miembro_grande(monkeypatch):
    import privacidad
    monkeypatch.setattr(privacidad, "MAX_MIEMBRO", 10)
    h = privacidad.revisar_bytes(_zip_bytes("a.txt", "x" * 100), "m.zip", [])
    assert [x.tipo for x in h] == ["miembro_grande"]


# R38: las formas escapadas (\. y \-) también se revisan; los positivos se arman concatenando.
def test_formas_escapadas_se_detectan():
    assert [h.tipo for h in revisar_texto("~^https?://192" + "\\.168\\.1\\.5$", "f", [])] == ["ip_privada"]
    assert [h.tipo for h in revisar_texto("~^foo" + "\\.ts\\.net$", "f", [])] == ["tailnet"]


def test_forma_escapada_de_la_lista():
    assert [h.tipo for h in revisar_texto("mi\\-host\\.local", "f", ["mi-host.local"])] == ["lista"]


def test_linea_con_ejemplos_escapados_pasa():
    assert revisar_texto("~^https?://(mi-pi\\.local|192\\.0\\.2\\.20)$", "f", []) == []


def test_forma_escapada_no_duplica_el_hallazgo():
    assert len(revisar_texto("host 10." + "1.2.3 y 10\\." + "1\\.2\\.3", "f", [])) == 2


def test_las_lineas_propias_del_escaner_no_cuentan_escapadas():
    # Los patrones de privacidad.py llevan puntos escapados: ese archivo se salta solo en la pasada de escapes.
    linea = '    ("tailnet", re.compile(r"\\.ts\\.net")),'
    assert revisar_texto(linea, "herramientas/privacidad.py", []) == []
    assert revisar_texto(linea, "ab12cd34:herramientas/privacidad.py", []) == []
    assert [h.tipo for h in revisar_texto(linea, "otro.py", [])] == ["tailnet"]
