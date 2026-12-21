/* Cargador de pruebas para los módulos de navegador: corre sus scripts clásicos en un vm,
 * con un `window` mínimo. Sin npm install ni red.
 *
 *   const { cargar } = require('../../_comun/tests/cargar.js');
 *   const ctx = cargar(RAIZ_MODULOS, ['_comun/ui.js', 'calculadora/costos.js']);
 *
 * raiz     carpeta que hace de modulos/ (los scripts se citan relativos a ella)
 * scripts  lista de scripts, en el orden en que los cargaría el index.html
 * opciones { almacenamiento: Map } comparte el localStorage entre dos cargas, para probar
 *          que lo guardado se relee al "recargar la página"
 *          { libs: [rutas absolutas] } bibliotecas de terceros que se corren antes que los scripts
 *          { globales: {…} } propiedades que se suman al sandbox (location, document, etc.)
 * Devuelve el sandbox: window, DB, Costos, etc. quedan como propiedades. */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

function cargar(raiz, scripts, opciones = {}) {
  const memoria = opciones.almacenamiento || new Map();
  const c = {
    console, TextEncoder, TextDecoder, setTimeout, clearTimeout, Math, Date, JSON,
    Uint8Array, Uint32Array, Float32Array, ArrayBuffer, DataView, Promise, URL,
  };
  c.window = c; c.self = c; c.globalThis = c;
  c.navigator = { userAgent: 'node' };
  c.location = { protocol: 'http:' };
  c.localStorage = {
    getItem: k => (memoria.has(k) ? memoria.get(k) : null),
    setItem: (k, v) => { memoria.set(k, String(v)); },
    removeItem: k => { memoria.delete(k); },
  };
  c.almacenamiento = memoria;
  c.document = { querySelector: () => null, querySelectorAll: () => [], addEventListener() {} };
  Object.assign(c, opciones.globales || {});
  vm.createContext(c);
  for (const l of opciones.libs || []) {
    vm.runInContext(fs.readFileSync(l, 'utf8'), c, { filename: path.basename(l) });
  }
  for (const s of scripts) {
    vm.runInContext(fs.readFileSync(path.join(raiz, s), 'utf8'), c, { filename: s });
  }
  return c;
}

module.exports = { cargar };
