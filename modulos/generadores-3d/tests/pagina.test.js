'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const RAIZ = path.join(__dirname, '..', '..');
const SCRIPTS = ['generadores-3d/pagina.js'];

// Carga pagina.js con un hash dado y con las tres vistas reemplazadas por espías.
function pagina(hash, protocolo = 'http:') {
  const llamadas = [];
  const oyentes = {};
  const contenido = { innerHTML: '' };
  const ctx = cargar(RAIZ, [], {
    globales: {
      location: { protocol: protocolo, hash },
      addEventListener: (ev, fn) => { (oyentes[ev] = oyentes[ev] || []).push(fn); },
      document: {
        querySelector: (s) => (s === '#contenido' ? contenido : null),
        querySelectorAll: () => [],
        addEventListener() {},
      },
    },
  });
  require('vm').runInContext(require('fs').readFileSync(path.join(RAIZ, SCRIPTS[0]), 'utf8'), ctx, { filename: SCRIPTS[0] });
  for (const id of ['disenos3d', 'plantillas', 'perfiles']) {
    ctx.Vistas[id] = { pintar: () => llamadas.push(id) };
  }
  return { ctx, llamadas, oyentes, contenido };
}

test('con #perfiles se pinta la vista perfiles, una sola vez', () => {
  const { ctx, llamadas } = pagina('#perfiles');
  ctx.Pagina.enrutar();
  assert.deepEqual(llamadas, ['perfiles']);
});

test('con un hash desconocido se pinta disenos3d', () => {
  const { ctx, llamadas } = pagina('#no-existe');
  ctx.Pagina.enrutar();
  assert.deepEqual(llamadas, ['disenos3d']);
});

test('sin hash también se pinta disenos3d, y #plantillas pinta plantillas', () => {
  const a = pagina('');
  a.ctx.Pagina.enrutar();
  assert.deepEqual(a.llamadas, ['disenos3d']);
  const b = pagina('#plantillas');
  b.ctx.Pagina.enrutar();
  assert.deepEqual(b.llamadas, ['plantillas']);
});

test('window.Vistas existe y la página se engancha a hashchange y a load', () => {
  const { ctx, oyentes } = pagina('#perfiles');
  assert.equal(typeof ctx.Vistas, 'object');
  assert.equal(oyentes.hashchange.length, 1);
  assert.equal(oyentes.load.length, 1);
});

test('por file:// no pinta nada y muestra el aviso del servidor local', () => {
  const { ctx, llamadas, contenido } = pagina('#perfiles', 'file:');
  ctx.Pagina.enrutar();
  assert.deepEqual(llamadas, []);
  assert.match(contenido.innerHTML, /python3 -m http\.server/);
});
