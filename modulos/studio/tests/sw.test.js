'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const vm = require('vm');
const { spawnSync } = require('child_process');

const STUDIO = path.join(__dirname, '..');
const SRC = fs.readFileSync(path.join(STUDIO, 'sw.js'), 'utf8');

function leerSw() {
  const eventos = {};
  const ctx = { self: { addEventListener: (n, f) => { eventos[n] = f; }, location: { origin: 'http://x' } }, caches: {}, URL, Response: {} };
  vm.createContext(ctx);
  return Object.assign(vm.runInContext(SRC + '\n;({ CACHE, ARCHIVOS })', ctx), { eventos });
}

test('el service worker sube a ayunka-studio-v3', () => {
  assert.equal(leerSw().CACHE, 'ayunka-studio-v3');
});

test('la lista de archivos cita _comun y calculadora, y no repite nada', () => {
  const { ARCHIVOS } = leerSw();
  assert.ok(ARCHIVOS.some(a => a.startsWith('../_comun/')));
  assert.ok(ARCHIVOS.includes('../calculadora/costos.js'));
  assert.ok(ARCHIVOS.includes('../calculadora/lector3mf.js'));
  assert.equal(new Set(ARCHIVOS).size, ARCHIVOS.length);
});

function existen(carpetaStudio, archivos) {
  return Array.from(archivos).filter(a => !fs.existsSync(path.resolve(carpetaStudio, a)));
}

test('cada ruta de la lista existe en el arbol de desarrollo', () => {
  assert.deepEqual(existen(STUDIO, leerSw().ARCHIVOS), []);
});

test('cada ruta de la lista existe tambien instalada con instalar.sh (studio, _comun y calculadora hermanas)', () => {
  const destino = fs.mkdtempSync(path.join(os.tmpdir(), 'studio-sw-'));
  try {
    const r = spawnSync('bash', [path.join(STUDIO, 'instalar.sh'), destino], { encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
    for (const d of ['studio', '_comun', 'calculadora']) assert.ok(fs.existsSync(path.join(destino, d)), d);
    assert.deepEqual(existen(path.join(destino, 'studio'), leerSw().ARCHIVOS), []);
  } finally { fs.rmSync(destino, { recursive: true, force: true }); }
});

test('todo script local que carga index.html esta en la lista (menos config.js, que es opcional)', () => {
  const html = fs.readFileSync(path.join(STUDIO, 'index.html'), 'utf8');
  const locales = [...html.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]).filter(s => !/^https?:/.test(s) && s !== 'config.js');
  const { ARCHIVOS } = leerSw();
  assert.deepEqual(locales.filter(s => !ARCHIVOS.includes(s)), []);
});

test('lo que index.html y manifest.webmanifest citan existe (hojas, iconos, scripts)', () => {
  const html = fs.readFileSync(path.join(STUDIO, 'index.html'), 'utf8');
  const citados = [...html.matchAll(/(?:src|href)="([^"#]+)"/g)].map(m => m[1])
    .filter(s => !/^(https?:|\/)/.test(s) && s !== 'config.js');
  const manifiesto = JSON.parse(fs.readFileSync(path.join(STUDIO, 'manifest.webmanifest'), 'utf8'));
  citados.push(...manifiesto.icons.map(i => i.src));
  assert.deepEqual(existen(STUDIO, citados), []);
});

test('las peticiones a /api/ no pasan por la copia: los servicios del taller van siempre en vivo', () => {
  const sw = leerSw();
  let respondio = false;
  sw.eventos.fetch({ request: { method: 'GET', url: 'http://x/api/tablero' }, respondWith() { respondio = true; } });
  assert.equal(respondio, false);
});
