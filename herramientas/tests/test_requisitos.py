"""Pruebas de requisitos.py: los pasos que instalan lo que un módulo necesita."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERR = Path(__file__).resolve().parent.parent
RAIZ = HERR.parent
sys.path.insert(0, str(HERR))

import requisitos  # noqa: E402

VERS = json.loads((HERR / "versiones.json").read_text(encoding="utf-8"))

COMPLETO = {
    "nombre": "demo", "resumen": "x", "corre_en": "pi", "solo_k2": False, "depende_de": [],
    "runtimes": [{"nombre": "node", "minimo": "22", "para_que": "puente"}],
    "apt": [{"paquete": "curl", "obligatorio": True, "para_que": "x"},
            {"paquete": "cowsay", "obligatorio": False, "para_que": "opcional"}],
    "pip": [{"paquete": "requests", "version": "2.32.3", "para_que": "x"}],
    "npm": [{"paquete": "ws", "version": "8.18.0", "para_que": "x"}],
    "docker": [{"imagen": "nginx", "version": "1.27.3", "para_que": "x"}],
    "cdn": [], "servicios": [], "puertos": [], "systemd": [], "secretos": [],
}


def pasos(m=COMPLETO, **kw):
    kw.setdefault("arch", "x64")
    kw.setdefault("sudo", False)
    kw.setdefault("node_actual", None)
    kw.setdefault("env", {})
    return requisitos.pasos("demo", m, VERS, **kw)


def test_orden_de_los_tipos():
    assert [p["tipo"] for p in pasos()] == ["apt", "node", "docker", "pip", "npm", "imagen"]


def test_versiones_salen_de_versiones_json():
    p = {x["tipo"]: x["comando"] for x in pasos()}
    n = VERS["node"]
    assert n["version"] in p["node"]
    assert n["archivos"]["x64"]["sha256"] in p["node"]
    assert n["archivos"]["arm64"]["sha256"] in p["node"]
    assert "requests==2.32.3" in p["pip"] and "/opt/ayunka/demo/venv" in p["pip"]
    assert "npm ci" in p["npm"] and "modulos/demo" in p["npm"]
    assert p["imagen"] == "docker pull nginx:1.27.3"
    d = VERS["docker"]
    assert d["huella"] in p["docker"] and "download.docker.com" in p["docker"]
    assert all(x in p["docker"] for x in ("docker-ce", "docker-ce-cli", "containerd.io", "docker-compose-plugin"))
    assert "docker.io" not in p["docker"] and "docker-compose " not in p["docker"]
    assert "version v?[2-9]" in p["docker"]
    assert "cowsay" not in p["apt"] and "curl" in p["apt"]


def test_sin_requisitos_lista_vacia():
    m = dict(COMPLETO, runtimes=[], apt=[], pip=[], npm=[], docker=[])
    assert pasos(m) == []


def test_node_ya_instalado_se_omite_y_viejo_se_instala():
    assert "node" not in [p["tipo"] for p in pasos(node_actual="22.23.5")]
    assert "node" in [p["tipo"] for p in pasos(node_actual="20.19.0")]


def test_sudo_y_raiz_en_los_comandos():
    p = pasos(sudo=True, env={"RAIZ": "/tmp/r"})
    assert all(x["comando"].startswith("sudo ") or x["tipo"] in ("pip", "npm", "imagen", "node", "docker")
               for x in p)
    assert "/tmp/r/opt/ayunka/demo/venv" in [x for x in p if x["tipo"] == "pip"][0]["comando"]


def test_systemctl_y_usuario_en_docker():
    sin = [x for x in pasos(env={"SIN_SYSTEMCTL": "1"}) if x["tipo"] == "docker"][0]["comando"]
    assert "systemctl" not in sin
    con = [x for x in pasos(sudo=True, usuario="ana") if x["tipo"] == "docker"][0]["comando"]
    assert "systemctl enable --now docker" in con and "usermod -aG docker ana" in con
    como_root = [x for x in pasos(sudo=False, usuario="root") if x["tipo"] == "docker"][0]["comando"]
    assert "usermod" not in como_root


def test_tarball_local_sigue_verificando_el_sha():
    c = [x for x in pasos(env={"AYUNKA_NODE_TARBALL": "/tmp/n.tar.xz"}) if x["tipo"] == "node"][0]["comando"]
    assert "/tmp/n.tar.xz" in c and "sha256sum -c" in c and "curl" not in c


def test_versiones_json_coherente():
    for arq, a in VERS["node"]["archivos"].items():
        assert re.fullmatch(r"[0-9a-f]{64}", a["sha256"])
        assert VERS["node"]["version"] in a["archivo"] and arq in a["archivo"]


def test_plan_no_toca_el_disco(tmp_path):
    antes = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    r = subprocess.run([sys.executable, str(HERR / "requisitos.py"), "calculadora", "--plan"],
                       capture_output=True, text=True, env={"RAIZ": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == antes


def test_plan_dice_el_paquete_opcional_sin_instalarlo():
    r = subprocess.run([sys.executable, str(HERR / "requisitos.py"), "--instalar", "avisos", "--plan"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "# paquete opcional, no se instala solo: qrencode" in r.stdout
    assert "sudo apt-get install -y qrencode" in r.stdout
    assert not any("apt-get install" in l and "qrencode" in l for l in r.stdout.splitlines() if not l.startswith("#"))


@pytest.mark.parametrize("args", [["avisos", "--si"], ["avisos"]])
def test_con_si_el_instalador_del_modulo_tampoco_pregunta(monkeypatch, args):
    corridos = []
    monkeypatch.setattr(requisitos, "exigir_sudo", lambda: None)
    monkeypatch.setattr(requisitos, "_aplicar", lambda ps: None)
    monkeypatch.setattr("builtins.input", lambda _: "s")
    monkeypatch.setattr(requisitos.subprocess, "run",
                        lambda cmd, **kw: corridos.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
    assert requisitos.instalar(args) == 0
    cmd = next(c for c in corridos if "modulos/avisos/instalar.sh" in c)
    assert ("AYUNKA_SI=1" in cmd) == ("--si" in args)
    if "--si" in args:  # después de sudo (que limpia el entorno), por eso va con env y no heredado
        assert cmd[cmd.index("AYUNKA_SI=1") - 1] == "env"


def test_modulo_inexistente_falla_claro():
    r = subprocess.run([sys.executable, str(HERR / "requisitos.py"), "nadie", "--plan"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "no existe el módulo 'nadie'" in r.stderr


# ---------------------------------------------------------------- ronda de corrección 2
import os  # noqa: E402
import shutil  # noqa: E402
import stat  # noqa: E402
import tarfile  # noqa: E402


def test_node_con_sha_malo_no_extrae_nada(tmp_path):
    malo = tmp_path / "node.tar.xz"
    with tarfile.open(malo, "w:xz") as t:
        (tmp_path / "x").write_text("no verificado")
        t.add(tmp_path / "x", arcname="node-v0/bin/node")
    raiz = tmp_path / "raiz"
    c = [x for x in pasos(env={"RAIZ": str(raiz), "AYUNKA_NODE_TARBALL": str(malo)})
         if x["tipo"] == "node"][0]["comando"]
    assert "exit" not in c, "el bloque pegado no puede cerrar la terminal de quien lo pega"
    r = subprocess.run(["bash", "-c", c + "\necho SIGUE_VIVO"], capture_output=True, text=True)
    assert r.returncode == 0 and "SIGUE_VIVO" in r.stdout          # la terminal sigue viva
    assert "FAILED" in r.stdout + r.stderr and "No se instaló Node" in r.stderr
    assert not (raiz / "usr").exists() or not any(p.is_file() for p in (raiz / "usr").rglob("*"))
    r2 = subprocess.run(["bash", "-c", c], capture_output=True, text=True)
    assert r2.returncode != 0                                      # y el paso falla para quien lo corre


def _clave(home, nombre):
    subprocess.run(["gpg", "--batch", "--homedir", str(home), "--passphrase", "", "--quick-generate-key",
                    f"{nombre} <{nombre}@ejemplo.invalid>", "rsa2048", "sign", "never"],
                   capture_output=True, check=True)
    fpr = subprocess.run(["gpg", "--homedir", str(home), "--with-colons", "--list-keys", nombre],
                         capture_output=True, text=True, check=True).stdout
    return [l.split(":")[9] for l in fpr.splitlines() if l.startswith("fpr:")][0]


def _armadas(home, *fprs):
    return "".join(subprocess.run(["gpg", "--homedir", str(home), "--armor", "--export", f],
                                  capture_output=True, text=True, check=True).stdout for f in fprs)


def test_clave_docker_solo_instala_la_clave_fijada(tmp_path):
    if shutil.which("gpg") is None:
        import pytest
        pytest.skip("no hay gpg")
    h = tmp_path / "h"
    h.mkdir(mode=0o700)
    a, b = _clave(h, "uno"), _clave(h, "dos")
    k = tmp_path / "dos_claves.asc"
    k.write_text(_armadas(h, a, b))                     # dos claves en el mismo archivo
    for fijada in (a, b):                               # sea la primera o la segunda la fijada
        k2 = tmp_path / f"k_{fijada[:6]}"
        k2.write_bytes(k.read_bytes())
        r = subprocess.run(["bash", "-c", requisitos.comprobar_clave(fijada)], capture_output=True, text=True,
                           env={**os.environ, "K": str(k2)})
        assert r.returncode == 0, r.stderr
        sal = subprocess.run(["gpg", "--show-keys", "--with-colons", f"{k2}.gpg"], capture_output=True, text=True).stdout
        assert sal.count("\npub:") + sal.startswith("pub:") == 1
        assert [l for l in sal.splitlines() if l.startswith("fpr:")][0].split(":")[9] == fijada
    ajena = "A" * 40                                    # una huella que no está en el archivo: se rechaza
    r = subprocess.run(["bash", "-c", requisitos.comprobar_clave(ajena)], capture_output=True, text=True,
                       env={**os.environ, "K": str(k)})
    assert r.returncode != 0


def test_sin_sudo_para_con_mensaje_claro():
    for f in (lambda: requisitos.exigir_sudo(1000, lambda _: None),):
        try:
            f()
        except SystemExit as e:
            m = str(e.code)
            assert "sudo" in m and "su -" in m and "usermod -aG sudo" in m
        else:
            raise AssertionError("debió parar")
    requisitos.exigir_sudo(0, lambda _: None)                  # root no necesita sudo
    requisitos.exigir_sudo(1000, lambda _: "/usr/bin/sudo")    # con sudo, sigue


def test_instalador_del_modulo_va_con_sudo_si_no_eres_root(monkeypatch, capsys):
    monkeypatch.setattr(requisitos, "_sudo", lambda: True)
    monkeypatch.setattr(requisitos, "node_instalado", lambda: None)
    requisitos.instalar(["--plan", "calculadora"], RAIZ)
    salida = capsys.readouterr().out
    assert "sudo --preserve-env=RAIZ,SIN_SYSTEMCTL,SIN_DOCKER," in salida
    assert "bash modulos/calculadora/instalar.sh" in salida
    assert "sudo -E" not in salida   # sudo-rs (Ubuntu 26.04) ignora -E y el instalador pierde RAIZ


def test_el_instalador_real_conserva_raiz_con_sudo(monkeypatch, tmp_path):
    """Lo que corre de verdad nombra las variables: con -E, sudo-rs las borraba y calculadora caía fuera de RAIZ."""
    llamadas = []
    monkeypatch.setattr(requisitos, "_sudo", lambda: True)
    monkeypatch.setattr(requisitos, "exigir_sudo", lambda *a, **k: None)
    monkeypatch.setattr(requisitos, "node_instalado", lambda: None)
    monkeypatch.setattr(requisitos, "_aplicar", lambda ps: None)
    monkeypatch.setattr(requisitos.subprocess, "run",
                        lambda cmd, **kw: llamadas.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(requisitos, "_secciones", lambda repo, k: [])
    requisitos.instalar(["--si", "calculadora"], RAIZ)
    cmd = [c for c in llamadas if "modulos/calculadora/instalar.sh" in c][0]
    assert cmd[0] == "sudo" and "-E" not in cmd
    assert any(a.startswith("--preserve-env=") and "RAIZ" in a.split("=", 1)[1].split(",") for a in cmd)


def test_una_bandera_desconocida_se_rechaza_y_no_instala(monkeypatch, capsys):
    """`--plna` mal escrito no puede pasar por un nombre de módulo ni instalar de verdad."""
    monkeypatch.setattr(requisitos, "node_instalado", lambda: None)
    for mala in ("--plna", "--yes", "--raiz"):
        try:
            requisitos.instalar([mala, "--si", "calculadora"], RAIZ)
        except SystemExit as e:
            assert mala in str(e)
        else:
            raise AssertionError(f"debió rechazar {mala}")
    assert capsys.readouterr().out == ""   # ni siquiera imprimió un plan


def test_bloque_pegado_en_orden_llega_al_instalador_del_modulo(tmp_path):
    """Pega el bloque «A mano» entero en un solo bash y comprueba que llega hasta el instalador (con stubs)."""
    import modulos
    repo = tmp_path / "repo"
    (repo / "modulos" / "uno").mkdir(parents=True)
    m = json.loads((RAIZ / "herramientas/tests/fixtures/modulos_ok/modulos/uno/modulo.json").read_text(encoding="utf-8"))
    m.update(nombre="uno", depende_de=[], pip=[], docker=[], apt=[], runtimes=[], servicios=[],
             npm=[{"paquete": "ws", "version": "8.18.0", "para_que": "x"}])
    (repo / "modulos" / "uno" / "instalar.sh").write_text('#!/usr/bin/env bash\necho llego > "$RAIZ/marca"\n')
    bloque = modulos.bloque_instalar(m, {"uno": m})
    codigo = bloque.split("```bash\n")[1].split("```")[0]
    assert "(cd modulos/uno && npm ci)" in codigo and "sudo bash modulos/uno/instalar.sh" in codigo
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for nombre, cuerpo in {"sudo": 'exec "$@"', "apt-get": "true", "sha256sum": "cat >/dev/null",
                           "curl": 'while [ $# -gt 0 ]; do [ "$1" = -o ] && : > "$2"; shift; done',
                           "tar": "true", "mkdir": "true", "npm": 'pwd > "$RAIZ/npm_en"'}.items():
        f = stubs / nombre
        f.write_text("#!/bin/sh\n" + cuerpo + "\n")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    raiz = tmp_path / "raiz"
    raiz.mkdir()
    r = subprocess.run(["bash", "-c", codigo], cwd=repo, capture_output=True, text=True,
                       env={**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}", "RAIZ": str(raiz)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert (raiz / "marca").read_text().strip() == "llego"
    assert (raiz / "npm_en").read_text().strip().endswith("modulos/uno")


def _repo_con_readme(tmp_path, cuerpo):
    mod = tmp_path / "modulos" / "demo"
    mod.mkdir(parents=True)
    (tmp_path / "herramientas").mkdir()
    (tmp_path / "herramientas" / "versiones.json").write_text(json.dumps(VERS), encoding="utf-8")
    vacio = dict(COMPLETO, runtimes=[], apt=[], pip=[], npm=[], docker=[])
    (mod / "modulo.json").write_text(json.dumps(vacio), encoding="utf-8")
    (mod / "README.md").write_text(cuerpo, encoding="utf-8")
    return tmp_path


def test_el_resumen_final_no_corta_un_bloque_de_codigo(tmp_path, monkeypatch, capsys):
    bloque = "\n".join(["```json"] + [f'  "clave{i}": {i},' for i in range(30)] + ["```"])
    repo = _repo_con_readme(tmp_path, f"# demo\n\n## Configurar\n\nEdita:\n\n{bloque}\n\nDespués del bloque.\n")
    monkeypatch.setattr(requisitos, "exigir_sudo", lambda: None)
    requisitos.instalar(["--si", "demo"], repo)
    resumen = capsys.readouterr().out.split("--- demo: Configurar\n", 1)[1]
    assert resumen.rstrip().endswith('"clave29": 29,\n```')
    assert "Después del bloque." not in resumen


def test_la_salida_a_un_archivo_queda_en_orden(tmp_path):
    repo = _repo_con_readme(tmp_path, "# demo\n")
    salida = tmp_path / "salida.txt"
    codigo = ("import subprocess, sys; sys.path.insert(0, sys.argv[1]); import requisitos; "
              "requisitos.main(['--orden', 'demo', '--raiz=' + sys.argv[2]]); subprocess.run(['echo', 'despues'])")
    env = {"PATH": "/usr/bin:/bin"}
    with salida.open("w") as f:
        subprocess.run([sys.executable, "-c", codigo, str(HERR), str(repo)], stdout=f, check=True, env=env)
    assert salida.read_text().split() == ["demo", "despues"]
