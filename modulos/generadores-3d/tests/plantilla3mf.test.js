/* node --test 'modulos/generadores-3d/tests/*.test.js'  ·  El 3MF de la plantilla de ejemplo del catálogo
 * (plantillas/llavero-ejemplo.json): piezas, bolsillo del chip, QR del reverso y mallas cerradas. */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { cargarApp, plantillaDeCatalogo } = require('./cargar');

const PL = plantillaDeCatalogo('llavero-ejemplo');

/** ZIP -> { nombre: Buffer }, stored o deflate. */
function abrirZip(buf) {
  const out = {};
  let o = 0;
  while (o + 30 <= buf.length && buf.readUInt32LE(o) === 0x04034b50) {
    const metodo = buf.readUInt16LE(o + 8), comp = buf.readUInt32LE(o + 18);
    const nl = buf.readUInt16LE(o + 26), el = buf.readUInt16LE(o + 28);
    const nombre = buf.slice(o + 30, o + 30 + nl).toString('utf8');
    const datos = buf.slice(o + 30 + nl + el, o + 30 + nl + el + comp);
    out[nombre] = metodo === 8 ? zlib.inflateRawSync(datos) : datos;
    o += 30 + nl + el + comp;
  }
  return out;
}
function partes(z) {
  const ms = z['Metadata/model_settings.config'].toString('utf8');
  return [...ms.matchAll(/<part id="(\d+)" subtype="(\w+)">\s*<metadata key="name" value="([^"]*)"\/>[\s\S]*?<metadata key="extruder" value="(\d+)"\/>/g)]
    .map(m => ({ id: +m[1], subtipo: m[2], nombre: m[3], extrusor: +m[4] }));
}
function mallas(z) {
  const xml = z['3D/Objects/object_1.model'].toString('utf8');
  const out = {};
  for (const m of xml.matchAll(/<object id="(\d+)"[^>]*>([\s\S]*?)<\/object>/g)) {
    const v = [...m[2].matchAll(/<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"\/>/g)].map(a => [+a[1], +a[2], +a[3]]);
    const t = [...m[2].matchAll(/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"/g)].map(a => [+a[1], +a[2], +a[3]]);
    out[m[1]] = { v, t };
  }
  return out;
}
function volumen({ v, t }) {
  let s = 0;
  for (const [a, b, c] of t) {
    const [x1, y1, z1] = v[a], [x2, y2, z2] = v[b], [x3, y3, z3] = v[c];
    s += x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1);
  }
  return s / 6;
}
function caja({ v }) {
  const r = [0, 1, 2].map(k => [Math.min(...v.map(p => p[k])), Math.max(...v.map(p => p[k]))]);
  return r.map(([a, b]) => [Math.round(a * 1e4) / 1e4, Math.round(b * 1e4) / 1e4]);
}

async function exportar(valores, variante) {
  const c = await cargarApp();
  const comp = await c.Plantillas.componer(MOCHILA, variante || 'nino', valores, { cargarBytes: c.cargarBytesLocal });
  const r = c.Plantilla3MF.exportar(MOCHILA, comp);
  return { c, comp, r, z: abrirZip(Buffer.from(r.datos)) };
}


async function exportar(valores, variante) {
  const c = await cargarApp();
  const comp = await c.Plantillas.componer(PL, variante || 'azul', valores, { cargarBytes: c.cargarBytesLocal });
  const r = c.Plantilla3MF.exportar(PL, comp);
  return { c, comp, r, z: abrirZip(Buffer.from(r.datos)) };
}

test('piezas, subtipos y extrusores sin teléfono; el nombre del archivo sale del patrón de la plantilla', async () => {
  const { z, r } = await exportar({ nombre: 'Luna' });
  assert.equal(r.nombreArchivo, 'Llavero ejemplo - azul LUNA.3mf');
  assert.deepEqual(JSON.parse(JSON.stringify(partes(z).map(p => [p.id, p.subtipo, p.extrusor]))),
    [[1, 'normal_part', 1], [2, 'normal_part', 3], [3, 'normal_part', 2], [4, 'normal_part', 2], [5, 'normal_part', 4], [6, 'negative_part', 0]]);
});

test('el bolsillo del chip: negative_part último, X/Y ±12,5 y Z 2,0–2,4', async () => {
  const { z } = await exportar({ nombre: 'Luna' });
  const ps = partes(z), neg = ps.filter(p => p.subtipo === 'negative_part');
  assert.equal(neg.length, 1);
  assert.equal(neg[0].id, Math.max(...ps.map(p => p.id)));
  assert.equal(neg[0].extrusor, 0);
  assert.deepEqual(caja(mallas(z)[neg[0].id]), [[-12.5, 12.5], [-12.5, 12.5], [2, 2.4]]);
  const comp = z['3D/3dmodel.model'].toString('utf8');
  assert.deepEqual([...comp.matchAll(/<component [^>]*objectid="(\d+)"/g)].map(m => +m[1]), ps.map(p => p.id));
});

test('la pausa queda en top_z 2.6 y el perfil trae un carrete por color', async () => {
  const { z } = await exportar({ nombre: 'Luna' });
  const cg = z['Metadata/custom_gcode_per_layer.xml'].toString('utf8');
  assert.deepEqual([...cg.matchAll(/<layer top_z="([\d.]+)"[^>]*gcode="([^"]*)"/g)].map(m => [m[1], m[2]]), [['2.6', 'PAUSE']]);
  const perfil = JSON.parse(z['Metadata/project_settings.config'].toString('utf8'));
  assert.deepEqual(perfil.filament_colour, ['#2F6FDB', '#111111', '#FFFFFF', '#F7C823']);
});

test('cada malla es cerrada: volumen = área × alto (triangulación que cubre la figura)', async () => {
  for (const [val, variante] of [[{ nombre: 'Luna' }, 'azul'], [{ nombre: 'Sofía', telefono: '+56900000000' }, 'rosa']]) {
    const { r, z } = await exportar(val, variante);
    const ms = mallas(z);
    for (const p of r.partes) {
      const vol = volumen(ms[p.id]);
      assert.ok(Math.abs(vol - p.esperado) / p.esperado < 1e-3, p.nombre + ': ' + vol.toFixed(3) + ' vs ' + p.esperado.toFixed(3));
    }
  }
});

test('con QR: 7 piezas, el negativo es el id 7, el reverso va espejado en X', async () => {
  const { z, comp } = await exportar({ nombre: 'Luna', telefono: '+56 9 0000 0000' });
  const ps = partes(z);
  assert.equal(ps.length, 7);
  assert.equal(ps[6].subtipo, 'negative_part'); assert.equal(ps[6].id, 7);
  assert.equal(ps[2].nombre, 'reverso QR fondo (BLANCO)');
  // la figura en lectura tiene su borde izquierdo en x1; en el archivo tiene que quedar en -x1
  const orig = comp.piezas.find(p => p.id === 'rev_oscuro').figs;
  const xsLect = orig.map(f => Math.min(...f.outer.map(p => p[0])));
  const m = mallas(z)['4'];
  assert.ok(Math.abs(Math.max(...m.v.map(p => p[0])) + Math.min(...xsLect)) < 1e-3, 'espejo en X');
});

test('verificar() relee el archivo escrito y pilla un negativo que no es el último', async () => {
  const { c, r } = await exportar({ nombre: 'Luna' });
  assert.equal(c.Plantilla3MF.verificar(r.datos, PL).ok, true);
  const roto = Buffer.from(r.datos).toString('latin1').replace('subtype="negative_part"', 'subtype="normal_part"');
  assert.equal(c.Plantilla3MF.verificar(Uint8Array.from(Buffer.from(roto, 'latin1')), PL).ok, false);
});

test('mallas cerradas y manifold: cada arista la comparten exactamente 2 triángulos (con y sin QR)', async () => {
  const casos = [[{ nombre: 'Luna' }, 'azul'], [{ nombre: 'Sofía', telefono: '+56900000000' }, 'rosa'],
    [{ nombre: 'Maximiliano', telefono: '+56900000001' }, 'azul'], [{ nombre: 'Alex', telefono: '+56900000002' }, 'rosa']];
  for (const [val, variante] of casos) {
    const { z, r } = await exportar(val, variante);
    const ms = mallas(z);
    for (const p of r.partes) {
      const e = new Map();
      for (const [a, b, c] of ms[p.id].t) for (const [u, v] of [[a, b], [b, c], [c, a]]) {
        const k = u < v ? u + ',' + v : v + ',' + u; e.set(k, (e.get(k) || 0) + 1);
      }
      const malas = [...e.values()].filter(n => n !== 2).length;
      assert.equal(malas, 0, val.nombre + ' / ' + p.nombre + ': ' + malas + ' aristas no compartidas por 2');
    }
  }
});

test('el 3MF de tests/fixtures (el que revisa el escáner de privacidad) pasa verificar() y no lleva rutas ni correos', async () => {
  const c = await cargarApp();
  const datos = Uint8Array.from(fs.readFileSync(path.join(__dirname, 'fixtures', 'llavero-ejemplo.3mf')));
  assert.equal(c.Plantilla3MF.verificar(datos, PL).ok, true);
  const todo = Object.values(abrirZip(Buffer.from(datos))).map(b => b.toString('utf8')).join('\n');
  assert.doesNotMatch(todo, /\/home\/|C:\\Users|@/);
});

// Para volver a generar el fixture: GENERAR_FIXTURE=1 node --test --test-name-pattern=fixture tests/plantilla3mf.test.js
test('regenerar el fixture (solo con GENERAR_FIXTURE=1)', async () => {
  if (!process.env.GENERAR_FIXTURE) return;
  const { r } = await exportar({ nombre: 'Al' });
  fs.writeFileSync(path.join(__dirname, 'fixtures', 'llavero-ejemplo.3mf'), Buffer.from(r.datos));
});

test('despegue del visor: solo la pieza que comparte cara con una anterior, en pasos fijos, sin crecer con el índice', async () => {
  const c = await cargarApp();
  const pz = (z0, z1, extra) => Object.assign({ z: [z0, z1], figs: [[[0, 0]]], subtipo: 'normal_part' }, extra);
  const piezas = [pz(0, 2), pz(2, 2.6), pz(1, 1.5), pz(2.6, 3), pz(2, 2.6), pz(0, 2, { subtipo: 'negative_part' })];
  for (let i = 0; i < 40; i++) piezas.push(pz(10 + i, 10.5 + i));
  const h = JSON.parse(JSON.stringify(c.Plantilla3MF.holguras(piezas)));  // otro realm del vm: se compara como dato
  assert.deepEqual(h[0], [0, 0], 'la primera no se mueve');
  assert.deepEqual(h[1], [0.01, 0], 'apoyada en el techo de la 0: sube su base un paso');
  assert.deepEqual(h[2], [0, 0], 'embutida sin cara compartida: no se toca');
  assert.deepEqual(h[3], [0.01, 0], 'apoyada en el techo de la 1');
  assert.deepEqual(h[4], [0.02, 0.02], 'su base toca dos caras (0 y 1) y su techo otras dos (1 y 3): dos pasos en cada una');
  assert.deepEqual(h[5], [0, 0], 'la negativa no se dibuja ni cuenta');
  assert.deepEqual(h[45], [0, 0], 'la pieza 45, sola en su plano, sigue en 0');
});
