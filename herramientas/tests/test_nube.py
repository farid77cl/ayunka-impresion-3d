"""Revisa esquema.sql del módulo nube sin necesitar Postgres."""
import re
from pathlib import Path

SQL = (Path(__file__).resolve().parents[2] / "modulos" / "nube" / "esquema.sql").read_text(encoding="utf-8")
# Se quitan los comentarios de línea para no confundirse con el texto de la cabecera.
CODIGO = "\n".join(l.split("--")[0] for l in SQL.splitlines())


def test_cada_politica_borra_la_anterior():
    creadas = re.findall(r"create policy (\w+) on ([\w.]+)", CODIGO)
    borradas = re.findall(r"drop policy if exists (\w+) on ([\w.]+)", CODIGO)
    assert creadas, "no hay políticas"
    for nombre, tabla in creadas:
        assert (nombre, tabla) in borradas, f"{nombre} no repite drop policy if exists"


def test_cada_tabla_es_idempotente_y_con_rls():
    nuevas = re.findall(r"create table (if not exists )?(ayunka\.\w+)", CODIGO)
    assert len(nuevas) == 12
    assert all(c for c, _ in nuevas), "create table sin if not exists"
    con_rls = set(re.findall(r"alter table (ayunka\.\w+)\s+enable row level security", CODIGO))
    assert con_rls == {t for _, t in nuevas}


def test_esquema_bucket_y_sin_destructivos():
    assert "create schema if not exists ayunka" in CODIGO
    assert re.search(r"insert into storage\.buckets.*on conflict", CODIGO, re.S)
    assert "'archivos'" in CODIGO
    assert not re.search(r"\bdrop\s+(table|schema)\b|\btruncate\b|\bdelete\s+from\b", CODIGO, re.I)


def test_impresora_estado_trae_lo_que_escribe_el_puente():
    bloque = re.search(r"create table if not exists ayunka\.impresora_estado \((.*?)\n\);", CODIGO, re.S).group(1)
    for col in ("espacio", "estado", "capa_actual", "capa_total", "progreso", "actualizado"):
        assert re.search(rf"\b{col}\b", bloque), col


def test_cada_tabla_tiene_dueno_y_las_politicas_lo_exigen():
    tablas = re.findall(r"create table if not exists (ayunka\.\w+)", CODIGO)
    bloques = re.split(r"create table if not exists ", CODIGO)[1:]
    for b in bloques:
        cuerpo = b.split("\n);")[0] if "\n);" in b else b.split("));")[0]
        assert re.search(r"\bdueno\s+uuid", cuerpo), b[:30]
    # las tres de impresora_estado (lectura, alta y cambio) se revisan aparte, abajo
    politicas = re.findall(r"create policy (\w+) on ayunka\.(?!impresora_estado)\w+\s+for (\w+) to authenticated using \((.*?)\)(?: with check \((.*?)\))?;", CODIGO)
    assert len(politicas) == len(tablas) - 1
    for nombre, _, usando, _ in politicas:
        assert "dueno" in usando and "auth.uid()" in usando, nombre
    assert not re.search(r"using \(auth\.uid\(\) is not null\)", CODIGO)


def test_impresora_estado_la_escribe_la_cuenta_y_no_se_borra():
    bloque = re.search(r"create table if not exists ayunka\.impresora_estado \((.*?)\n\);", CODIGO, re.S).group(1)
    assert re.search(r"\bdueno\s+uuid default auth\.uid\(\)", bloque)
    assert "not null" not in re.search(r"\bdueno[^\n]*", bloque).group(0)  # sigue nullable: la llave de servicio escribe sin dueno
    alta = re.search(r"create policy impresora_estado_alta on ayunka\.impresora_estado\s+for insert to authenticated"
                     r" with check \(dueno = auth\.uid\(\)\);", CODIGO)
    cambio = re.search(r"create policy impresora_estado_cambio on ayunka\.impresora_estado\s+for update to authenticated"
                       r" using \(dueno = auth\.uid\(\)\) with check \(dueno = auth\.uid\(\)\);", CODIGO)
    assert alta and cambio
    lectura = re.search(r"create policy impresora_estado_lectura on ayunka\.impresora_estado\s+for select to authenticated"
                        r" using \(dueno is null or dueno = auth\.uid\(\)\);", CODIGO)
    assert lectura
    for nombre in ("alta", "cambio"):
        assert f"drop policy if exists impresora_estado_{nombre} on ayunka.impresora_estado" in CODIGO
    permisos = re.search(r"grant ([\w, ]+) on ayunka\.impresora_estado\s+to authenticated;", CODIGO).group(1)
    assert {x.strip() for x in permisos.split(",")} == {"select", "insert", "update"}
