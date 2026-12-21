'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const MODULOS = path.join(__dirname, '..', '..');
const doc = () => ({ querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, dispatchEvent() { return true; } });
const pdf = (cfg) => cargar(MODULOS, ['_comun/ui.js', 'studio/js/pdf.js'], { globales: { document: doc(), AYUNKA_CFG: cfg } });

test('sin config.js el negocio sale con los datos de ejemplo', () => {
  const n = pdf(undefined).PDF.negocio();
  assert.deepEqual({ ...n }, { nombre: 'Tu taller', usuario: '@tu.taller', telefono: '+56 9 0000 0000', lema: 'Hecho con cariño.' });
});

test('config.js cambia lo que dice, y un campo vacio vuelve al ejemplo', () => {
  const n = pdf({ negocio: { nombre: 'Taller Prueba', usuario: '', telefono: '+56 9 0000 0001' } }).PDF.negocio();
  assert.equal(n.nombre, 'Taller Prueba');
  assert.equal(n.usuario, '@tu.taller');
  assert.equal(n.telefono, '+56 9 0000 0001');
});

test('config.example.js se carga sin errores y deja la nube apagada', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'config.example.js'), 'utf8');
  const c = cargar(MODULOS, ['_comun/ui.js'], { globales: { document: doc() } });
  require('vm').runInContext(src, c);
  assert.equal(c.AYUNKA_CFG.supabase, null);
  assert.deepEqual({ ...c.AYUNKA_CFG.api }, { spoolman: null, tablero: null });
});

test('los textos de WhatsApp usan el nombre y el usuario de config.js', () => {
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/pdf.js', 'studio/js/vistas/whatsapp.js'], {
    globales: {
      document: Object.assign(doc(), { getElementById: () => null }),
      AYUNKA_CFG: { negocio: { nombre: 'Taller Prueba', usuario: '@taller.prueba' } },
    },
  });
  let html = '';
  c.A.$ = () => ({ set innerHTML(v) { html = v; } });
  c.Vistas.whatsapp.pintar();
  assert.match(html, /Gracias por escribir a Taller Prueba/);
  assert.match(html, /@taller\.prueba/);
  assert.doesNotMatch(html, /Ayunka\.Borda|Renca|Starken/);
});
