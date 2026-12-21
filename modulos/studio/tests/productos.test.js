'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const MODULOS = path.join(__dirname, '..', '..');
const STUDIO = path.join(__dirname, '..');
const SEMILLA = JSON.parse(fs.readFileSync(path.join(STUDIO, 'datos', 'semilla.json'), 'utf8'));

/** Pinta la vista Productos con la base vacia y devuelve el HTML ya con el numero de la semilla puesto. */
async function vistaVacia() {
  const doc = { querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, dispatchEvent() { return true; } };
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js', 'calculadora/costos.js', 'studio/js/pdf.js', 'studio/js/vistas/productos.js'], {
    globales: {
      document: doc, CustomEvent: class {},
      fetch: async () => ({ ok: true, json: async () => JSON.parse(JSON.stringify(SEMILLA)) }),
    },
  });
  let html = '';
  const huecos = {};
  c.A.$ = (sel) => {
    if (sel === '#contenido') return { set innerHTML(v) { html = v; }, get innerHTML() { return html; } };
    if (sel === '#n-semilla' || sel === '#n-semilla-boton') return (huecos[sel] = huecos[sel] || { textContent: '…' });
    return null;
  };
  c.Vistas.productos.pintar();
  await new Promise(r => setTimeout(r, 20));
  return { html, huecos };
}

test('el estado vacio de Productos promete exactamente los productos de la semilla', async () => {
  const { html, huecos } = await vistaVacia();
  const n = String(SEMILLA.productos.length);
  assert.equal(huecos['#n-semilla'].textContent, n);
  assert.equal(huecos['#n-semilla-boton'].textContent, n);
  assert.match(html, /productos de ejemplo/);
});

test('el codigo de Productos no escribe ninguna cantidad de productos a mano ni habla de catalogo oficial', () => {
  const src = fs.readFileSync(path.join(STUDIO, 'js', 'vistas', 'productos.js'), 'utf8');
  assert.equal(/\b\d+\s+productos\b/i.test(src.replace(/\$\{[^}]*\}/g, '')), false, 'cifra literal junto a «productos»');
  assert.equal(/cat[aá]logo oficial/i.test(src), false);
});

test('ningun texto de Studio habla de un catalogo oficial', () => {
  const malos = /catálogo oficial|catalogo oficial/i;
  const revisar = (dir) => {
    for (const f of fs.readdirSync(dir, { withFileTypes: true })) {
      if (f.name === '.cache' || f.name === 'tests' || f.name.endsWith('.png')) continue;
      const p = path.join(dir, f.name);
      if (f.isDirectory()) revisar(p);
      else assert.equal(malos.test(fs.readFileSync(p, 'utf8')), false, p);
    }
  };
  revisar(STUDIO);
});
