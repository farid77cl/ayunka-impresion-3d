/* Cargador de pruebas de generadores-3d: corre en un vm los mismos scripts que carga index.html,
 * con las mismas bibliotecas de la CDN (misma versión). Las baja una sola vez a tests/.cache/
 * (ignorada por git) y comprueba cada archivo contra el sri sha384 de modulo.json antes de usarlo.
 * La parte común (el vm) es _comun/tests/cargar.js. */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { cargar } = require('../../_comun/tests/cargar.js');

const RAIZ = path.join(__dirname, '..');           // modulos/generadores-3d
const MODULOS = path.join(RAIZ, '..');             // modulos/
const CACHE = path.join(__dirname, '.cache');
const CDN = JSON.parse(fs.readFileSync(path.join(RAIZ, 'modulo.json'), 'utf8')).cdn;
const SCRIPTS = ['_comun/ui.js', 'generadores-3d/js/d3dformas.js', 'generadores-3d/js/d3dbuild.js',
  'generadores-3d/js/d3d3mf.js', 'generadores-3d/js/plantillamotor.js', 'generadores-3d/js/plantilla3mf.js'];

async function lib(c) {
  fs.mkdirSync(CACHE, { recursive: true });
  const f = path.join(CACHE, c.url.replace(/[^a-z0-9.]+/gi, '_'));
  if (!fs.existsSync(f)) {
    const r = await fetch(c.url);
    if (!r.ok) throw new Error('No pude bajar ' + c.url + ': ' + r.status);
    fs.writeFileSync(f, Buffer.from(await r.arrayBuffer()));
  }
  const sri = 'sha384-' + crypto.createHash('sha384').update(fs.readFileSync(f)).digest('base64');
  if (sri !== c.sri) { fs.rmSync(f); throw new Error(c.nombre + ': el archivo no coincide con su sri en modulo.json'); }
  return f;
}

let ctx = null;
async function cargarApp() {
  if (ctx) return ctx;
  const libs = [];
  for (const c of CDN) libs.push(await lib(c));
  ctx = cargar(MODULOS, SCRIPTS, { libs });
  // las fuentes se leen del disco, desde _comun/fuentes (donde las sirve la página: ../_comun/fuentes/)
  ctx.cargarBytesLocal = async (rel) => {
    const b = fs.readFileSync(path.resolve(RAIZ, rel));
    return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
  };
  return ctx;
}

/** Una plantilla propia del taller (no viaja en el repo): PLANTILLA_PROPIA=<ruta a su .json>. Sin ella, null. */
const RUTA_PROPIA = process.env.PLANTILLA_PROPIA || '';
function plantillaPropia() {
  return RUTA_PROPIA ? JSON.parse(fs.readFileSync(RUTA_PROPIA, 'utf8')) : null;
}
/** El catálogo del repo y cada una de sus plantillas. */
function catalogo() {
  return JSON.parse(fs.readFileSync(path.join(RAIZ, 'plantillas', 'catalogo.json'), 'utf8'));
}
function plantillaDeCatalogo(id) {
  return JSON.parse(fs.readFileSync(path.join(RAIZ, 'plantillas', id + '.json'), 'utf8'));
}

module.exports = { cargarApp, catalogo, plantillaDeCatalogo, plantillaPropia, RUTA_PROPIA, RAIZ };
