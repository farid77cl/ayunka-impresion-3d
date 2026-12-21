'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const MODULOS = path.join(__dirname, '..', '..');
const doc = () => ({ querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, dispatchEvent() { return true; } });

function app(protocolo) {
  return cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js', 'studio/js/app.js'], {
    globales: { document: doc(), CustomEvent: class {}, location: { protocol: protocolo || 'http:' } },
  });
}
const respuesta = (status) => async () => ({ status, ok: status === 200 });

test('con generadores-3d instalado (HEAD 200) se muestran las tres entradas', async () => {
  const c = app();
  const pedidos = [];
  const hay = await c.App.detectarGeneradores(async (url, opc) => { pedidos.push([url, opc.method]); return { status: 200 }; });
  assert.equal(hay, true);
  assert.deepEqual(pedidos, [['../generadores-3d/index.html', 'HEAD']]);
  c.App.fijarGeneradores(hay);
  const catalogo = c.App.SALONES.find(s => s.id === 'catalogo');
  const hrefs = Array.from(c.App.vistasDe(catalogo)).filter(v => v.href).map(v => v.href).sort();
  assert.deepEqual(hrefs, [
    '../generadores-3d/index.html#disenos3d',
    '../generadores-3d/index.html#perfiles',
    '../generadores-3d/index.html#plantillas',
  ]);
});

test('sin generadores-3d (HEAD 404) las entradas quedan ocultas', async () => {
  const c = app();
  assert.equal(await c.App.detectarGeneradores(respuesta(404)), false);
  const catalogo = c.App.SALONES.find(s => s.id === 'catalogo');
  assert.deepEqual(Array.from(c.App.vistasDe(catalogo)).map(v => v.id), ['productos']);
});

test('si la consulta falla (sin red) las entradas quedan ocultas y no hay excepcion', async () => {
  const c = app();
  assert.equal(await c.App.detectarGeneradores(async () => { throw new Error('sin red'); }), false);
});

test('con doble clic (file://) no se consulta nada y las entradas quedan ocultas', async () => {
  const c = app('file:');
  let llamadas = 0;
  assert.equal(await c.App.detectarGeneradores(async () => { llamadas++; return { status: 200 }; }), false);
  assert.equal(llamadas, 0);
});

test('los enlaces apuntan a vistas que el enrutador de generadores-3d si conoce', () => {
  const src = fs.readFileSync(path.join(MODULOS, 'generadores-3d', 'pagina.js'), 'utf8');
  const ids = JSON.parse(src.match(/const IDS = (\[[^\]]*\])/)[1].replace(/'/g, '"'));
  const c = app();
  for (const v of c.App.VISTAS_GENERADORES) {
    assert.ok(ids.includes(v.href.split('#')[1]), v.href);
  }
});

test('Studio ya no lleva las vistas de generadores-3d ni sus archivos', () => {
  const c = app();
  assert.equal(c.window.Vistas.plantillas, undefined);
  assert.equal(c.window.Vistas.perfiles, undefined);
  assert.equal(c.window.Plantillas, undefined);
  assert.deepEqual(Array.from(c.App.NAV).map(v => v.id).filter(id => ['plantillas', 'disenos3d', 'perfiles'].includes(id)), []);
  for (const f of ['d3dformas.js', 'plantillamotor.js', 'perfil-reglas.js', 'lector-zip.js', 'verificadorgcode.js']) {
    assert.equal(fs.existsSync(path.join(__dirname, '..', 'js', f)), false, f);
  }
});

test('index.html no carga las bibliotecas 3D que Studio ya no usa y fija jsPDF con sri', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  for (const lib of ['three', 'opentype', 'clipper', 'qrcode']) assert.equal(html.includes(lib), false, lib);
  assert.match(html, /jspdf\/2\.5\.1\/jspdf\.umd\.min\.js"\s+integrity="sha384-/);
  assert.match(html, /<script src="config\.js" onerror="[^"]*"><\/script>/);
});
